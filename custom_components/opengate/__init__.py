"""The OpenGate integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from pyopengate import OpenGateClient

from .const import CONF_UQID, DOMAIN
from .coordinator import OpenGateCoordinator
from .services import async_register_services, async_unregister_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
]

type OpenGateConfigEntry = ConfigEntry[OpenGateCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the OpenGate integration."""
    async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: OpenGateConfigEntry) -> bool:
    """Set up OpenGate from a config entry."""
    session = async_get_clientsession(hass)
    client = OpenGateClient(session=session, uqid=entry.data[CONF_UQID])
    coordinator = OpenGateCoordinator(hass, client, entry)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_register_services(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: OpenGateConfigEntry) -> None:
    """Reload OpenGate when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: OpenGateConfigEntry) -> bool:
    """Unload an OpenGate config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        loaded_entries = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != entry.entry_id and getattr(e, "runtime_data", None) is not None
        ]
        if not loaded_entries:
            async_unregister_services(hass)
    return unload_ok
