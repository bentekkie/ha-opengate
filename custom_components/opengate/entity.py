"""Base entity classes for the OpenGate integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from pyopengate import OpenGateAddress, OpenGateGate

from .const import DOMAIN
from .coordinator import OpenGateCoordinator


class OpenGateAddressEntity(CoordinatorEntity[OpenGateCoordinator]):
    """Base entity associated with an OpenGate address device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
    ) -> None:
        """Initialize the address entity."""
        super().__init__(coordinator)
        self._address_id = address_id

    @property
    def address(self) -> OpenGateAddress | None:
        """Return the current address object from coordinator data."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.addresses.get(self._address_id)

    @property
    def available(self) -> bool:
        """Return True if coordinator succeeded and address still exists."""
        return super().available and self.address is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return DeviceInfo for this OpenGate address."""
        addr = self.address
        return DeviceInfo(
            identifiers={(DOMAIN, self._address_id)},
            name=addr.address if addr else f"OpenGate {self._address_id[:6]}",
            manufacturer="OpenGate",
            model=addr.subscription_label if addr else "OpenGate Address",
        )


class OpenGateGateEntity(OpenGateAddressEntity):
    """Base entity associated with a specific gate under an OpenGate address."""

    def __init__(
        self,
        coordinator: OpenGateCoordinator,
        address_id: str,
        gate_id: str,
    ) -> None:
        """Initialize the gate entity."""
        super().__init__(coordinator, address_id)
        self._gate_id = gate_id

    @property
    def gate(self) -> OpenGateGate | None:
        """Return the current gate object from coordinator data."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.gates.get(self._gate_id)

    @property
    def available(self) -> bool:
        """Return True if coordinator succeeded and gate still exists."""
        return super().available and self.gate is not None
