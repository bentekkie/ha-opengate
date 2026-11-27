"""Validation and unit tests for the ha-opengate Marketplace custom integration."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
COMPONENT_DIR = REPO_ROOT / "custom_components" / "opengate"


def test_marketplace_repository_structure() -> None:
    """Validate Marketplace / HACS required files, manifest, translations, and brand assets."""
    hacs_json = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs_json["name"] == "OpenGate"
    assert "homeassistant" in hacs_json

    manifest = json.loads((COMPONENT_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "opengate"
    assert manifest["name"] == "OpenGate"
    assert manifest["config_flow"] is True
    assert manifest["version"] == "0.1.0"
    assert manifest["requirements"] == ["pyopengate==0.1.0"]
    assert manifest["categories"] == ["blinds_curtains"]
    assert manifest["issue_tracker"].startswith("https://")
    assert manifest["documentation"].startswith("https://")

    # hassfest requires manifest keys after domain & name to be alphabetically sorted
    keys = list(manifest.keys())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])

    strings = json.loads((COMPONENT_DIR / "strings.json").read_text(encoding="utf-8"))
    en_trans = json.loads(
        (COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    assert strings == en_trans

    icons = json.loads((COMPONENT_DIR / "icons.json").read_text(encoding="utf-8"))
    assert "open_gate" in icons["services"]

    for asset in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png"):
        path = COMPONENT_DIR / "brand" / asset
        assert path.is_file()
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    assert (COMPONENT_DIR / "services.yaml").is_file()
    import yaml

    services_yaml = yaml.safe_load(
        (COMPONENT_DIR / "services.yaml").read_text(encoding="utf-8")
    )
    assert set(services_yaml.keys()) == {
        "open_gate",
        "open_parking_lot",
        "refresh_cache",
        "get_call_history",
        "add_authorized_customer",
        "remove_authorized_customer",
    }
    assert (REPO_ROOT / "README.md").is_file()


def _install_ha_stubs() -> None:
    """Install minimal Home Assistant module stubs if homeassistant is not installed."""
    if "homeassistant" in sys.modules:
        return

    def make_mod(name: str) -> ModuleType:
        mod = ModuleType(name)
        sys.modules[name] = mod
        return mod

    make_mod("homeassistant")

    const_mod = make_mod("homeassistant.const")

    class Platform:
        BINARY_SENSOR = "binary_sensor"
        BUTTON = "button"
        SENSOR = "sensor"

    class EntityCategory:
        DIAGNOSTIC = "diagnostic"

    class UnitOfTime:
        DAYS = "d"

    const_mod.Platform = Platform
    const_mod.EntityCategory = EntityCategory
    const_mod.UnitOfTime = UnitOfTime

    exc_mod = make_mod("homeassistant.exceptions")

    class HomeAssistantError(Exception):
        pass

    class ConfigEntryAuthFailed(HomeAssistantError):
        pass

    class ServiceValidationError(HomeAssistantError):
        pass

    exc_mod.HomeAssistantError = HomeAssistantError
    exc_mod.ConfigEntryAuthFailed = ConfigEntryAuthFailed
    exc_mod.ServiceValidationError = ServiceValidationError

    core_mod = make_mod("homeassistant.core")
    core_mod.HomeAssistant = object
    core_mod.ServiceCall = SimpleNamespace
    core_mod.ServiceResponse = dict
    core_mod.callback = lambda fn: fn

    class SupportsResponse:
        NONE = "none"
        OPTIONAL = "optional"
        ONLY = "only"

    core_mod.SupportsResponse = SupportsResponse

    ce_mod = make_mod("homeassistant.config_entries")

    class ConfigEntry:
        def __class_getitem__(cls, item):
            return cls

    class ConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs):
            cls.domain = domain

        async def async_set_unique_id(self, uid: str) -> None:
            self._unique_id = uid

        def _abort_if_unique_id_configured(self) -> None:
            pass

        def async_show_menu(self, *, step_id: str, menu_options: list[str]) -> dict:
            return {"type": "menu", "step_id": step_id, "menu_options": menu_options}

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema=None,
            errors=None,
            description_placeholders=None,
        ) -> dict:
            return {
                "type": "form",
                "step_id": step_id,
                "errors": errors or {},
                "description_placeholders": description_placeholders or {},
            }

        def async_create_entry(self, *, title: str, data: dict) -> dict:
            return {"type": "create_entry", "title": title, "data": data}

        def async_update_reload_and_abort(self, entry, *, data: dict) -> dict:
            return {"type": "abort", "reason": "reauth_successful", "data": data}

    class OptionsFlow:
        def async_show_form(self, *, step_id: str, data_schema=None) -> dict:
            return {"type": "form", "step_id": step_id}

        def async_create_entry(self, *, title: str, data: dict) -> dict:
            return {"type": "create_entry", "title": title, "data": data}

    ce_mod.ConfigEntry = ConfigEntry
    ce_mod.ConfigFlow = ConfigFlow
    ce_mod.ConfigFlowResult = dict
    ce_mod.OptionsFlow = OptionsFlow

    make_mod("homeassistant.helpers")
    aio_mod = make_mod("homeassistant.helpers.aiohttp_client")
    aio_mod.async_get_clientsession = lambda hass: MagicMock()

    typing_mod = make_mod("homeassistant.helpers.typing")
    typing_mod.ConfigType = dict

    cv_mod = make_mod("homeassistant.helpers.config_validation")
    cv_mod.string = str
    cv_mod.boolean = bool
    cv_mod.config_entry_only_config_schema = lambda domain: (lambda cfg: cfg)

    dr_mod = make_mod("homeassistant.helpers.device_registry")
    dr_mod.DeviceInfo = dict

    ep_mod = make_mod("homeassistant.helpers.entity_platform")
    ep_mod.AddEntitiesCallback = object

    uc_mod = make_mod("homeassistant.helpers.update_coordinator")

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, logger, *, name, config_entry=None, update_interval=None):
            self.hass = hass
            self.logger = logger
            self.name = name
            self.config_entry = config_entry
            self.update_interval = update_interval
            self.data = None
            self.last_update_success = True

        async def async_request_refresh(self):
            self.data = await self._async_update_data()

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

        @property
        def available(self) -> bool:
            return self.coordinator.last_update_success

        def async_write_ha_state(self) -> None:
            pass

    uc_mod.DataUpdateCoordinator = DataUpdateCoordinator
    uc_mod.CoordinatorEntity = CoordinatorEntity
    uc_mod.UpdateFailed = UpdateFailed

    make_mod("homeassistant.components")
    btn_mod = make_mod("homeassistant.components.button")

    class ButtonEntity:
        entity_id = "button.test_gate"

    btn_mod.ButtonEntity = ButtonEntity

    sens_mod = make_mod("homeassistant.components.sensor")
    sens_mod.SensorEntity = type("SensorEntity", (), {})
    sens_mod.SensorDeviceClass = SimpleNamespace(TIMESTAMP="timestamp")
    sens_mod.SensorStateClass = SimpleNamespace(MEASUREMENT="measurement")

    bs_mod = make_mod("homeassistant.components.binary_sensor")
    bs_mod.BinarySensorEntity = type("BinarySensorEntity", (), {})
    bs_mod.BinarySensorDeviceClass = SimpleNamespace(CONNECTIVITY="connectivity")

    diag_mod = make_mod("homeassistant.components.diagnostics")

    def redact(data, keys):
        if isinstance(data, dict):
            return {
                k: "**REDACTED**" if k in keys else redact(v, keys)
                for k, v in data.items()
            }
        if isinstance(data, list):
            return [redact(item, keys) for item in data]
        return data

    diag_mod.async_redact_data = redact

    util_mod = make_mod("homeassistant.util")
    from datetime import UTC, datetime

    dt_mod = make_mod("homeassistant.util.dt")
    dt_mod.utcnow = lambda: datetime.now(UTC)
    util_mod.dt = dt_mod


@pytest.mark.asyncio
async def test_coordinator_button_sensors_and_diagnostics() -> None:
    """Verify coordinator, button press, sensors, binary sensors, and diagnostics redaction."""
    _install_ha_stubs()
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    from datetime import UTC, datetime

    from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
    from pyopengate import (
        OpenGateAccountSnapshot,
        OpenGateAddress,
        OpenGateAuthError,
        OpenGateCallError,
        OpenGateCallRecord,
        OpenGateGate,
    )

    from custom_components.opengate.binary_sensor import (
        OpenGateSubscriptionActiveBinarySensor,
    )
    from custom_components.opengate.button import OpenGateOpenButton
    from custom_components.opengate.coordinator import OpenGateCoordinator
    from custom_components.opengate.diagnostics import async_get_config_entry_diagnostics
    from custom_components.opengate.sensor import (
        OpenGateLastCallSensor,
        OpenGateSubscriptionDaysSensor,
    )

    gate = OpenGateGate(
        gate_id="g1",
        address_id="a1",
        address_name="Home Building",
        name="Parking Gate",
        phone="0521234567",
        sip_phone=None,
        call_distance=500,
        latitude=31.7672,
        longitude=34.6321,
        is_call_distance_allowed=True,
        is_manager=False,
        call_history=[
            OpenGateCallRecord(
                call_id="c1",
                user_phone="0501112222",
                gate_phone="0521234567",
                nickname="Ben",
                speed=3,
                created_at=datetime(2026, 11, 27, 11, 0, tzinfo=UTC),
            )
        ],
    )
    addr = OpenGateAddress(
        address_id="a1",
        address="Home Building",
        subscription_type="parking",
        subscription_label="Annual Parking",
        left_days=45,
        is_manager=False,
        is_call_distance_allowed=True,
        is_just_call=False,
        is_renew=True,
        asked_to_stop_subscription=False,
        gates=[gate],
    )
    snapshot = OpenGateAccountSnapshot(
        user_info={"_id": "u1", "uqid": "secret_uqid", "phone": "0501112222"},
        addresses={"a1": addr},
        gates={"g1": gate},
    )

    client = MagicMock()
    client.async_fetch_snapshot = AsyncMock(return_value=snapshot)
    client.async_call_gate = AsyncMock(return_value={"status": "calling"})

    fired_events: list[tuple[str, dict]] = []
    hass = SimpleNamespace(
        config=SimpleNamespace(latitude=31.7672, longitude=34.6321),
        bus=SimpleNamespace(async_fire=lambda ev, data: fired_events.append((ev, data))),
    )
    entry = SimpleNamespace(
        entry_id="entry_1",
        title="OpenGate (0501112222)",
        data={"uqid": "secret_uqid", "phone": "0501112222"},
        options={"scan_interval": 300, "send_gate_location": True, "poll_call_history": True},
        runtime_data=None,
        async_start_reauth=MagicMock(),
    )

    coordinator = OpenGateCoordinator(hass, client, entry)
    entry.runtime_data = coordinator
    await coordinator.async_request_refresh()
    assert coordinator.data is snapshot

    # Button press sends gate coordinates because is_call_distance_allowed=True & not manager
    btn = OpenGateOpenButton(coordinator, "a1", "g1")
    btn.hass = hass
    assert btn.name == "Open Parking Gate"
    await btn.async_press()
    client.async_call_gate.assert_awaited_once_with(
        "g1",
        call_type="manualCall",
        user_location={"latitude": 31.7672, "longitude": 34.6321},
    )
    assert len(fired_events) == 1
    assert fired_events[0][0] == "opengate_gate_called"

    # Button surfaces OpenGateCallError as HomeAssistantError
    client.async_call_gate = AsyncMock(
        side_effect=OpenGateCallError("clocksModeIsActive_protectGate", "Shabbat mode active")
    )
    with pytest.raises(HomeAssistantError, match="Shabbat mode active"):
        await btn.async_press()

    # Sensors & binary sensor
    days_sensor = OpenGateSubscriptionDaysSensor(coordinator, "a1")
    assert days_sensor.native_value == 45
    assert days_sensor.extra_state_attributes["subscription_label"] == "Annual Parking"

    active_sensor = OpenGateSubscriptionActiveBinarySensor(coordinator, "a1")
    assert active_sensor.is_on is True

    last_call_sensor = OpenGateLastCallSensor(coordinator, "a1", "g1")
    assert last_call_sensor.native_value == datetime(2026, 11, 27, 11, 0, tzinfo=UTC)
    assert last_call_sensor.extra_state_attributes["caller_nickname"] == "Ben"

    # Diagnostics redacts sensitive tokens and phones
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"]["uqid"] == "**REDACTED**"
    assert diag["entry"]["data"]["phone"] == "**REDACTED**"
    assert diag["data"]["user_info"]["uqid"] == "**REDACTED**"

    # Auth error in coordinator triggers ConfigEntryAuthFailed
    client.async_fetch_snapshot = AsyncMock(side_effect=OpenGateAuthError("denied"))
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
