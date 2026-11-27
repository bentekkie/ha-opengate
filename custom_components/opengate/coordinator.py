"""DataUpdateCoordinator for the OpenGate integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pyopengate import (
    OpenGateAccountSnapshot,
    OpenGateAuthError,
    OpenGateClient,
    OpenGateConnectionError,
)

from .const import (
    CONF_POLL_CALL_HISTORY,
    CONF_SCAN_INTERVAL,
    DEFAULT_POLL_CALL_HISTORY,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class OpenGateCoordinator(DataUpdateCoordinator[OpenGateAccountSnapshot]):
    """Coordinator for polling OpenGate addresses, gates, and optional call history."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: OpenGateClient,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        scan_interval = config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client

    async def _async_update_data(self) -> OpenGateAccountSnapshot:
        """Fetch the latest OpenGate account snapshot via pyopengate."""
        poll_history = self.config_entry.options.get(
            CONF_POLL_CALL_HISTORY, DEFAULT_POLL_CALL_HISTORY
        )
        try:
            return await self.client.async_fetch_snapshot(
                poll_call_history=poll_history
            )
        except OpenGateAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except OpenGateConnectionError as err:
            raise UpdateFailed(str(err)) from err
