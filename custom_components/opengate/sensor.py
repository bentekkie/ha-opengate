"""Sensor platform for OpenGate."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import OpenGateConfigEntry
from .coordinator import OpenGateCoordinator
from .entity import OpenGateAddressEntity, OpenGateGateEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenGateConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up OpenGate sensor entities."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []
    if coordinator.data:
        for address in coordinator.data.addresses.values():
            if address.left_days is not None:
                entities.append(
                    OpenGateSubscriptionDaysSensor(coordinator, address.address_id)
                )
        for gate in coordinator.data.gates.values():
            if gate.is_manager:
                entities.append(
                    OpenGateLastCallSensor(coordinator, gate.address_id, gate.gate_id)
                )
    async_add_entities(entities)


class OpenGateSubscriptionDaysSensor(OpenGateAddressEntity, SensorEntity):
    """Sensor reporting remaining subscription/trial days for an address."""

    _attr_translation_key = "subscription_days_remaining"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
    ) -> None:
        """Initialize the subscription days sensor."""
        super().__init__(coordinator, address_id)
        self._attr_unique_id = f"{address_id}_subscription_days"

    @property
    def native_value(self) -> int | float | None:
        """Return remaining subscription days."""
        addr = self.address
        return addr.left_days if addr else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return subscription metadata."""
        addr = self.address
        if addr is None:
            return {}
        return {
            "address_id": addr.address_id,
            "subscription_type": addr.subscription_type,
            "subscription_label": addr.subscription_label,
            "is_manager": addr.is_manager,
            "is_renew": addr.is_renew,
            "asked_to_stop_subscription": addr.asked_to_stop_subscription,
            "gate_count": len(addr.gates),
        }


class OpenGateLastCallSensor(OpenGateGateEntity, SensorEntity):
    """Sensor reporting the timestamp and caller of the most recent gate call."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:history"

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
        gate_id: str,
    ) -> None:
        """Initialize the last call sensor."""
        super().__init__(coordinator, address_id, gate_id)
        self._attr_unique_id = f"{gate_id}_last_call"

    @property
    def name(self) -> str:
        """Return the sensor name."""
        gate = self.gate
        if gate:
            return f"{gate.name} Last Call"
        return f"Gate {self._gate_id[:6]} Last Call"

    @property
    def native_value(self) -> datetime | None:
        """Return timestamp of the latest call in call history."""
        gate = self.gate
        if gate and gate.call_history:
            return gate.call_history[0].created_at
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return details of the latest call and top 5 recent calls."""
        gate = self.gate
        if gate is None or not gate.call_history:
            return {}

        latest = gate.call_history[0]
        return {
            "caller_phone": latest.user_phone,
            "caller_nickname": latest.nickname,
            "speed": latest.speed,
            "recent_calls": [
                {
                    "id": rec.call_id,
                    "caller_phone": rec.user_phone,
                    "caller_nickname": rec.nickname,
                    "speed": rec.speed,
                    "created_at": rec.created_at.isoformat() if rec.created_at else None,
                }
                for rec in gate.call_history[:5]
            ],
        }
