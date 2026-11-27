"""Config flow for the OpenGate integration."""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pyopengate import OpenGateAuthError, OpenGateClient, OpenGateConnectionError

from .const import (
    CONF_EXT,
    CONF_PHONE,
    CONF_POLL_CALL_HISTORY,
    CONF_SCAN_INTERVAL,
    CONF_SEND_GATE_LOCATION,
    CONF_SMS_CODE,
    CONF_UQID,
    CONF_USER_ID,
    DEFAULT_DEVICE_TYPE,
    DEFAULT_EXT,
    DEFAULT_POLL_CALL_HISTORY,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SEND_GATE_LOCATION,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _count_digits(value: str) -> int:
    """Count numeric digits in a phone string."""
    return len(re.findall(r"\d", value))


class OpenGateConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for OpenGate."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow state."""
        self._ext: str = DEFAULT_EXT
        self._phone: str = ""
        self._reauth_entry: ConfigEntry | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OpenGateOptionsFlow:
        """Return the options flow handler."""
        return OpenGateOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose authentication method (SMS OTP or existing uqid token)."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["sms_phone", "uqid"],
        )

    async def async_step_sms_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1 of SMS OTP auth: request a verification code."""
        errors: dict[str, str] = {}

        if user_input is not None:
            ext = str(user_input[CONF_EXT]).lstrip("+").strip()
            phone = str(user_input[CONF_PHONE]).strip()

            if not ext.isdigit():
                errors[CONF_EXT] = "invalid_ext"
            elif _count_digits(phone) < 9:
                errors[CONF_PHONE] = "invalid_phone"
            else:
                client = OpenGateClient(async_get_clientsession(self.hass))
                try:
                    await client.async_generate_sms_code(ext, phone)
                except OpenGateConnectionError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Unexpected error requesting OpenGate SMS code")
                    errors["base"] = "unknown"
                else:
                    self._ext = ext
                    self._phone = phone
                    return await self.async_step_sms_verify()

        default_ext = self._ext
        default_phone = self._phone
        if self._reauth_entry is not None:
            default_ext = self._reauth_entry.data.get(CONF_EXT, default_ext)
            default_phone = self._reauth_entry.data.get(CONF_PHONE, default_phone)

        schema = vol.Schema(
            {
                vol.Required(CONF_EXT, default=default_ext): str,
                vol.Required(CONF_PHONE, default=default_phone): str,
            }
        )
        return self.async_show_form(
            step_id="sms_phone",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_sms_verify(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2 of SMS OTP auth: verify the code and obtain uqid."""
        errors: dict[str, str] = {}

        if user_input is not None:
            sms_code = str(user_input[CONF_SMS_CODE]).strip()
            client = OpenGateClient(async_get_clientsession(self.hass))
            try:
                user_info = await client.async_verify_sms_code(
                    self._ext,
                    self._phone,
                    sms_code,
                    device_type=DEFAULT_DEVICE_TYPE,
                )
            except OpenGateAuthError:
                errors[CONF_SMS_CODE] = "invalid_sms_code"
            except OpenGateConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error verifying OpenGate SMS code")
                errors["base"] = "unknown"
            else:
                return await self._async_finish_auth(
                    uqid=str(user_info["uqid"]),
                    user_info=user_info,
                    ext=self._ext,
                    phone=self._phone,
                )

        schema = vol.Schema({vol.Required(CONF_SMS_CODE): str})
        return self.async_show_form(
            step_id="sms_verify",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "phone": f"+{self._ext} {self._phone}",
            },
        )

    async def async_step_uqid(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Authenticate directly with an existing OpenGate uqid token."""
        errors: dict[str, str] = {}

        if user_input is not None:
            uqid = str(user_input[CONF_UQID]).strip()
            client = OpenGateClient(async_get_clientsession(self.hass), uqid=uqid)
            try:
                user_info = await client.async_is_logged()
            except OpenGateAuthError:
                errors[CONF_UQID] = "invalid_auth"
            except OpenGateConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error validating OpenGate uqid")
                errors["base"] = "unknown"
            else:
                return await self._async_finish_auth(
                    uqid=uqid,
                    user_info=user_info,
                    ext=str(user_info.get("ext") or DEFAULT_EXT),
                    phone=str(user_info.get("phone") or ""),
                )

        schema = vol.Schema({vol.Required(CONF_UQID): str})
        return self.async_show_form(
            step_id="uqid",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when uqid expires or is rejected."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how to reauthenticate an expired OpenGate account."""
        return self.async_show_menu(
            step_id="reauth_confirm",
            menu_options=["sms_phone", "uqid"],
        )

    async def _async_finish_auth(
        self,
        *,
        uqid: str,
        user_info: dict[str, Any],
        ext: str,
        phone: str,
    ) -> ConfigFlowResult:
        """Create or update the config entry after successful authentication."""
        user_id = str(user_info.get("_id") or phone or uqid[:12])
        display_phone = str(user_info.get("phone") or phone or user_id)

        data: dict[str, Any] = {
            CONF_UQID: uqid,
            CONF_USER_ID: user_id,
            CONF_EXT: ext,
            CONF_PHONE: display_phone,
        }

        if self._reauth_entry is not None:
            return self.async_update_reload_and_abort(
                self._reauth_entry,
                data={**self._reauth_entry.data, **data},
            )

        await self.async_set_unique_id(user_id)
        self._abort_if_unique_id_configured()

        title = f"OpenGate ({display_phone})"
        return self.async_create_entry(title=title, data=data)


class OpenGateOptionsFlow(OptionsFlow):
    """Handle OpenGate integration options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage OpenGate options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Required(
                    CONF_SEND_GATE_LOCATION,
                    default=options.get(
                        CONF_SEND_GATE_LOCATION, DEFAULT_SEND_GATE_LOCATION
                    ),
                ): bool,
                vol.Required(
                    CONF_POLL_CALL_HISTORY,
                    default=options.get(CONF_POLL_CALL_HISTORY, DEFAULT_POLL_CALL_HISTORY),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
