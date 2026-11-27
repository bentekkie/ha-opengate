"""Config flow and domain service tests for ha-opengate."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_integration import _install_ha_stubs

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.asyncio
async def test_config_flow_sms_uqid_reauth_and_options() -> None:
    """Verify SMS OTP flow, UQID flow, validation errors, reauth, and options flow."""
    _install_ha_stubs()
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    from pyopengate import OpenGateAuthError

    from custom_components.opengate.config_flow import (
        OpenGateConfigFlow,
        OpenGateOptionsFlow,
    )

    flow = OpenGateConfigFlow()
    flow.hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: None))

    # Menu offers sms_phone and uqid
    menu = await flow.async_step_user()
    assert menu["type"] == "menu"
    assert menu["menu_options"] == ["sms_phone", "uqid"]

    # Invalid phone rejected before API call
    res_bad = await flow.async_step_sms_phone({"ext": "972", "phone": "123"})
    assert res_bad["type"] == "form"
    assert res_bad["errors"]["phone"] == "invalid_phone"

    # Valid SMS phone -> OTP verify -> creates config entry
    fake_client = MagicMock()
    fake_client.async_generate_sms_code = AsyncMock(return_value=True)
    fake_client.async_verify_sms_code = AsyncMock(
        return_value={"_id": "u1", "uqid": "tok_sms", "phone": "0501234567"}
    )
    with patch(
        "custom_components.opengate.config_flow.OpenGateClient",
        return_value=fake_client,
    ):
        res_verify_form = await flow.async_step_sms_phone(
            {"ext": "+972", "phone": "0501234567"}
        )
        assert res_verify_form["step_id"] == "sms_verify"

        res_created = await flow.async_step_sms_verify({"sms_code": "1234"})
        assert res_created["type"] == "create_entry"
        assert res_created["data"]["uqid"] == "tok_sms"
        assert res_created["data"]["user_id"] == "u1"

    # Direct UQID flow with invalid token shows error, valid token succeeds
    uqid_flow = OpenGateConfigFlow()
    uqid_flow.hass = flow.hass
    bad_client = MagicMock()
    bad_client.async_is_logged = AsyncMock(side_effect=OpenGateAuthError("denied"))
    with patch(
        "custom_components.opengate.config_flow.OpenGateClient",
        return_value=bad_client,
    ):
        res_err = await uqid_flow.async_step_uqid({"uqid": "bad"})
        assert res_err["errors"]["uqid"] == "invalid_auth"

    good_client = MagicMock()
    good_client.async_is_logged = AsyncMock(
        return_value={"_id": "u2", "uqid": "tok_direct", "phone": "0507654321"}
    )
    with patch(
        "custom_components.opengate.config_flow.OpenGateClient",
        return_value=good_client,
    ):
        res_ok = await uqid_flow.async_step_uqid({"uqid": "tok_direct"})
        assert res_ok["type"] == "create_entry"
        assert res_ok["data"]["uqid"] == "tok_direct"

    # Reauth flow updates existing entry and aborts
    existing_entry = SimpleNamespace(
        entry_id="e1",
        data={"uqid": "old", "ext": "972", "phone": "0501234567"},
    )
    reauth_flow = OpenGateConfigFlow()
    reauth_flow.context = {"entry_id": "e1"}
    reauth_flow.hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_get_entry=lambda eid: existing_entry)
    )
    reauth_menu = await reauth_flow.async_step_reauth(existing_entry.data)
    assert reauth_menu["step_id"] == "reauth_confirm"
    with patch(
        "custom_components.opengate.config_flow.OpenGateClient",
        return_value=good_client,
    ):
        res_reauth = await reauth_flow.async_step_uqid({"uqid": "tok_direct"})
        assert res_reauth["type"] == "abort"
        assert res_reauth["reason"] == "reauth_successful"
        assert res_reauth["data"]["uqid"] == "tok_direct"

    # Options flow returns form and creates entry
    opt_flow = OpenGateOptionsFlow()
    opt_flow.config_entry = SimpleNamespace(options={})
    opt_form = await opt_flow.async_step_init()
    assert opt_form["type"] == "form"
    opt_done = await opt_flow.async_step_init(
        {"scan_interval": 120, "send_gate_location": False, "poll_call_history": True}
    )
    assert opt_done["type"] == "create_entry"
    assert opt_done["data"]["scan_interval"] == 120


@pytest.mark.asyncio
async def test_services_registration_and_handlers() -> None:
    """Verify domain services register, call pyopengate, and unregister cleanly."""
    _install_ha_stubs()
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    from custom_components.opengate.services import (
        ALL_SERVICES,
        async_register_services,
        async_unregister_services,
    )

    registered: dict[str, tuple] = {}

    class FakeServices:
        def has_service(self, domain: str, name: str) -> bool:
            return (domain, name) in registered

        def async_register(self, domain: str, name: str, handler, **kwargs) -> None:
            registered[(domain, name)] = (handler, kwargs)

        def async_remove(self, domain: str, name: str) -> None:
            registered.pop((domain, name), None)

    client = MagicMock()
    client.async_call_gate = AsyncMock(return_value="ok")
    client.async_open_parking_lot = AsyncMock(return_value={"status": "opened"})
    client.async_reset_addresses_cache = AsyncMock(return_value=True)
    client.async_get_call_history_raw = AsyncMock(return_value=[{"_id": "c1"}])

    coordinator = SimpleNamespace(
        client=client,
        config_entry=SimpleNamespace(async_start_reauth=MagicMock()),
        async_request_refresh=AsyncMock(),
    )
    entry = SimpleNamespace(entry_id="e1", runtime_data=coordinator)
    hass = SimpleNamespace(
        services=FakeServices(),
        config=SimpleNamespace(latitude=31.7672, longitude=34.6321),
        config_entries=SimpleNamespace(async_entries=lambda domain: [entry]),
    )

    async_register_services(hass)
    for svc in ALL_SERVICES:
        assert ("opengate", svc) in registered

    open_handler, _ = registered[("opengate", "open_gate")]
    resp = await open_handler(
        SimpleNamespace(data={"gate_id": "g1", "call_type": "manualCall"})
    )
    assert resp == {"gate_id": "g1", "result": "ok"}

    lot_handler, _ = registered[("opengate", "open_parking_lot")]
    lot_resp = await lot_handler(SimpleNamespace(data={}))
    assert lot_resp == {"status": "opened"}
    client.async_open_parking_lot.assert_awaited_once_with(31.7672, 34.6321)

    refresh_handler, _ = registered[("opengate", "refresh_cache")]
    await refresh_handler(SimpleNamespace(data={}))
    client.async_reset_addresses_cache.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()

    hist_handler, _ = registered[("opengate", "get_call_history")]
    hist_resp = await hist_handler(
        SimpleNamespace(data={"gate_phone": "0521234567", "address_id": "a1"})
    )
    assert hist_resp == {"calls": [{"_id": "c1"}]}

    async_unregister_services(hass)
    assert not registered
