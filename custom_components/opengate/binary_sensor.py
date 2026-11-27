"""Binary sensor platform for OpenGate."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import OpenGateConfigEntry
from .coordinator import OpenGateCoordinator
from .entity import OpenGateAddressEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: OpenGateConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up OpenGate binary sensor entities."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    if coordinator.data:
        for address in coordinator.data.addresses.values():
            if address.left_days is not None:
                entities.append(
                    OpenGateSubscriptionActiveBinarySensor(
                        coordinator, address.address_id
                    )
                )
    async_add_entities(entities)


class OpenGateSubscriptionActiveBinarySensor(OpenGateAddressEntity, BinarySensorEntity):
    """Binary sensor indicating whether the address subscription is active."""

    _attr_translation_key = "subscription_active"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
    ) -> None:
        """Initialize the subscription active binary sensor."""
        super().__init__(coordinator, address_id)
        self._attr_unique_id = f"{address_id}_subscription_active"

    @property
    def is_on(self) -> bool | None:
        """Return True if the subscription has days remaining."""
        addr = self.address
        if addr is None or addr.left_days is None:
            return None
        return addr.left_days > 0
