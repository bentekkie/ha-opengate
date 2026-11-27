"""Diagnostics support for the OpenGate integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import OpenGateConfigEntry

TO_REDACT = {
    "uqid",
    "phone",
    "userPhone",
    "payingPhone",
    "tokenCard",
    "pushDeviceId",
    "sipPhone",
    "sip_phone",
    "caller_phone",
    "user_phone",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: OpenGateConfigEntry,
) -> dict[str, Any]:
    """Return redacted diagnostics for a config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data

    payload: dict[str, Any] = {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "data": None,
    }

    if data is not None:
        payload["data"] = {
            "user_info": data.user_info,
            "addresses": {
                addr_id: asdict(addr) for addr_id, addr in data.addresses.items()
            },
            "gate_count": len(data.gates),
        }

    return async_redact_data(payload, TO_REDACT)
