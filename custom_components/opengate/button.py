"""Button platform for OpenGate."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util
from pyopengate import OpenGateAuthError, OpenGateCallError, OpenGateConnectionError

from . import OpenGateConfigEntry
from .const import (
    CONF_SEND_GATE_LOCATION,
    DEFAULT_SEND_GATE_LOCATION,
    EVENT_GATE_CALLED,
)
from .coordinator import OpenGateCoordinator
from .entity import OpenGateGateEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenGateConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up OpenGate gate opening button entities."""
    coordinator = entry.runtime_data
    entities: list[OpenGateOpenButton] = []
    if coordinator.data:
        for gate in coordinator.data.gates.values():
            entities.append(OpenGateOpenButton(coordinator, gate.address_id, gate.gate_id))
    async_add_entities(entities)


class OpenGateOpenButton(OpenGateGateEntity, ButtonEntity):
    """Button entity to trigger opening an OpenGate gate."""

    _attr_icon = "mdi:gate-open"

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
        gate_id: str,
    ) -> None:
        """Initialize the gate open button."""
        super().__init__(coordinator, address_id, gate_id)
        self._attr_unique_id = f"{gate_id}_open"
        self._last_call_result: Any = None
        self._last_called_at: datetime | None = None

    @property
    def name(self) -> str:
        """Return the button name."""
        gate = self.gate
        if gate:
            return f"Open {gate.name}"
        return f"Open Gate {self._gate_id[:6]}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra metadata about the gate."""
        gate = self.gate
        if gate is None:
            return {}
        attrs: dict[str, Any] = {
            "gate_id": gate.gate_id,
            "address_id": gate.address_id,
            "address": gate.address_name,
            "phone": gate.phone,
            "sip_phone": gate.sip_phone,
            "call_distance": gate.call_distance,
            "latitude": gate.latitude,
            "longitude": gate.longitude,
            "is_call_distance_allowed": gate.is_call_distance_allowed,
            "is_manager": gate.is_manager,
        }
        if self._last_called_at is not None:
            attrs["last_called_at"] = self._last_called_at.isoformat()
        if self._last_call_result is not None:
            attrs["last_call_result"] = self._last_call_result
        return attrs

    def _resolve_user_location(self) -> dict[str, float] | None:
        """Build userLocation payload when distance restriction is active."""
        gate = self.gate
        if gate is None:
            return None

        send_location = self.coordinator.config_entry.options.get(
            CONF_SEND_GATE_LOCATION, DEFAULT_SEND_GATE_LOCATION
        )
        if not send_location:
            return None

        if gate.is_call_distance_allowed and not gate.is_manager:
            if gate.latitude is not None and gate.longitude is not None:
                return {"latitude": gate.latitude, "longitude": gate.longitude}
            if (
                self.hass.config.latitude is not None
                and self.hass.config.longitude is not None
            ):
                return {
                    "latitude": float(self.hass.config.latitude),
                    "longitude": float(self.hass.config.longitude),
                }
        return None

    async def async_press(self) -> None:
        """Send the gate open request to OpenGate."""
        gate = self.gate
        if gate is None:
            raise HomeAssistantError(f"OpenGate gate {self._gate_id} is unavailable")

        user_location = self._resolve_user_location()
        try:
            result = await self.coordinator.client.async_call_gate(
                gate.gate_id,
                call_type="manualCall",
                user_location=user_location,
            )
        except OpenGateAuthError as err:
            self.coordinator.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except (OpenGateCallError, OpenGateConnectionError) as err:
            raise HomeAssistantError(str(err)) from err

        self._last_call_result = result
        self._last_called_at = dt_util.utcnow()
        self.async_write_ha_state()

        self.hass.bus.async_fire(
            EVENT_GATE_CALLED,
            {
                "entity_id": self.entity_id,
                "gate_id": gate.gate_id,
                "gate_name": gate.name,
                "address_id": gate.address_id,
                "address": gate.address_name,
                "result": result,
            },
        )
        _LOGGER.debug(
            "Triggered OpenGate gate %s (%s): %s", gate.name, gate.gate_id, result
        )
