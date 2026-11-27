"""Domain services for the OpenGate integration."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from pyopengate import OpenGateAuthError, OpenGateCallError, OpenGateConnectionError

from .const import (
    DOMAIN,
    SERVICE_ADD_AUTHORIZED_CUSTOMER,
    SERVICE_GET_CALL_HISTORY,
    SERVICE_OPEN_GATE,
    SERVICE_OPEN_PARKING_LOT,
    SERVICE_REFRESH_CACHE,
    SERVICE_REMOVE_AUTHORIZED_CUSTOMER,
)
from .coordinator import OpenGateCoordinator

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_GATE_ID = "gate_id"
ATTR_CALL_TYPE = "call_type"
ATTR_LATITUDE = "latitude"
ATTR_LONGITUDE = "longitude"
ATTR_GATE_PHONE = "gate_phone"
ATTR_ADDRESS_ID = "address_id"
ATTR_PHONE = "phone"
ATTR_NICKNAME = "nickname"
ATTR_CAR_ID = "car_id"
ATTR_START_DATE = "start_date"
ATTR_END_DATE = "end_date"
ATTR_IS_FREE_ENTRANCE = "is_free_entrance"

OPEN_GATE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_GATE_ID): cv.string,
        vol.Optional(ATTR_CALL_TYPE, default="manualCall"): cv.string,
        vol.Optional(ATTR_LATITUDE): vol.Coerce(float),
        vol.Optional(ATTR_LONGITUDE): vol.Coerce(float),
    }
)

OPEN_PARKING_LOT_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_LATITUDE): vol.Coerce(float),
        vol.Optional(ATTR_LONGITUDE): vol.Coerce(float),
    }
)

REFRESH_CACHE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)

GET_CALL_HISTORY_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_GATE_PHONE): cv.string,
        vol.Required(ATTR_ADDRESS_ID): cv.string,
    }
)

ADD_AUTHORIZED_CUSTOMER_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_ADDRESS_ID): cv.string,
        vol.Required(ATTR_PHONE): cv.string,
        vol.Required(ATTR_GATE_PHONE): cv.string,
        vol.Optional(ATTR_NICKNAME, default=""): cv.string,
        vol.Optional(ATTR_CAR_ID, default=""): cv.string,
        vol.Optional(ATTR_START_DATE): cv.string,
        vol.Optional(ATTR_END_DATE): cv.string,
        vol.Optional(ATTR_IS_FREE_ENTRANCE, default=False): cv.boolean,
    }
)

REMOVE_AUTHORIZED_CUSTOMER_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_ADDRESS_ID): cv.string,
        vol.Required(ATTR_PHONE): cv.string,
        vol.Required(ATTR_GATE_PHONE): cv.string,
    }
)

ALL_SERVICES = (
    SERVICE_OPEN_GATE,
    SERVICE_OPEN_PARKING_LOT,
    SERVICE_REFRESH_CACHE,
    SERVICE_GET_CALL_HISTORY,
    SERVICE_ADD_AUTHORIZED_CUSTOMER,
    SERVICE_REMOVE_AUTHORIZED_CUSTOMER,
)


def _get_coordinator(hass: HomeAssistant, entry_id: str | None) -> OpenGateCoordinator:
    """Resolve the target OpenGateCoordinator from an optional config_entry_id."""
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if getattr(e, "runtime_data", None) is not None
    ]
    if not entries:
        raise ServiceValidationError("No OpenGate integration is currently loaded")

    if entry_id:
        for entry in entries:
            if entry.entry_id == entry_id:
                return entry.runtime_data
        raise ServiceValidationError(f"OpenGate config entry '{entry_id}' not found")

    if len(entries) > 1:
        raise ServiceValidationError(
            "Multiple OpenGate accounts are configured; please specify config_entry_id"
        )
    return entries[0].runtime_data


def async_register_services(hass: HomeAssistant) -> None:
    """Register OpenGate domain services if not already registered."""
    if hass.services.has_service(DOMAIN, SERVICE_OPEN_GATE):
        return

    async def handle_open_gate(call: ServiceCall) -> ServiceResponse:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        gate_id: str = call.data[ATTR_GATE_ID]
        call_type: str = call.data[ATTR_CALL_TYPE]
        lat = call.data.get(ATTR_LATITUDE)
        lng = call.data.get(ATTR_LONGITUDE)
        if (lat is None) != (lng is None):
            raise ServiceValidationError(
                "Both latitude and longitude must be provided together"
            )
        user_location = {"latitude": lat, "longitude": lng} if lat is not None else None

        try:
            result = await coordinator.client.async_call_gate(
                gate_id,
                call_type=call_type,
                user_location=user_location,
            )
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except (OpenGateCallError, OpenGateConnectionError) as err:
            raise HomeAssistantError(str(err)) from err
        return {"gate_id": gate_id, "result": result}

    async def handle_open_parking_lot(call: ServiceCall) -> ServiceResponse:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        lat = call.data.get(ATTR_LATITUDE, hass.config.latitude)
        lng = call.data.get(ATTR_LONGITUDE, hass.config.longitude)
        if lat is None or lng is None:
            raise ServiceValidationError(
                "Latitude and longitude are required when Home Assistant location is not set"
            )
        try:
            result = await coordinator.client.async_open_parking_lot(float(lat), float(lng))
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except (OpenGateCallError, OpenGateConnectionError) as err:
            raise HomeAssistantError(str(err)) from err
        return result

    async def handle_refresh_cache(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        try:
            await coordinator.client.async_reset_addresses_cache()
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except OpenGateConnectionError as err:
            raise HomeAssistantError(str(err)) from err
        await coordinator.async_request_refresh()

    async def handle_get_call_history(call: ServiceCall) -> ServiceResponse:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        try:
            records = await coordinator.client.async_get_call_history_raw(
                call.data[ATTR_GATE_PHONE],
                call.data[ATTR_ADDRESS_ID],
            )
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except OpenGateConnectionError as err:
            raise HomeAssistantError(str(err)) from err
        return {"calls": records}

    async def handle_add_authorized_customer(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        try:
            await coordinator.client.async_add_authorized_customer(
                address_id=call.data[ATTR_ADDRESS_ID],
                phone=call.data[ATTR_PHONE],
                gate_phone=call.data[ATTR_GATE_PHONE],
                nickname=call.data[ATTR_NICKNAME],
                car_id=call.data[ATTR_CAR_ID],
                start_date=call.data.get(ATTR_START_DATE),
                end_date=call.data.get(ATTR_END_DATE),
                is_free_entrance=call.data[ATTR_IS_FREE_ENTRANCE],
            )
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except (OpenGateCallError, OpenGateConnectionError) as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_remove_authorized_customer(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
        try:
            await coordinator.client.async_remove_authorized_customer(
                address_id=call.data[ATTR_ADDRESS_ID],
                phone=call.data[ATTR_PHONE],
                gate_phone=call.data[ATTR_GATE_PHONE],
            )
        except OpenGateAuthError as err:
            coordinator.config_entry.async_start_reauth(hass)
            raise HomeAssistantError(f"OpenGate authentication failed: {err}") from err
        except OpenGateConnectionError as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(
        DOMAIN,
        SERVICE_OPEN_GATE,
        handle_open_gate,
        schema=OPEN_GATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_OPEN_PARKING_LOT,
        handle_open_parking_lot,
        schema=OPEN_PARKING_LOT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_CACHE,
        handle_refresh_cache,
        schema=REFRESH_CACHE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_CALL_HISTORY,
        handle_get_call_history,
        schema=GET_CALL_HISTORY_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_AUTHORIZED_CUSTOMER,
        handle_add_authorized_customer,
        schema=ADD_AUTHORIZED_CUSTOMER_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_AUTHORIZED_CUSTOMER,
        handle_remove_authorized_customer,
        schema=REMOVE_AUTHORIZED_CUSTOMER_SCHEMA,
    )


def async_unregister_services(hass: HomeAssistant) -> None:
    """Unregister all OpenGate domain services."""
    for service_name in ALL_SERVICES:
        if hass.services.has_service(DOMAIN, service_name):
            hass.services.async_remove(DOMAIN, service_name)
