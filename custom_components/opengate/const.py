"""Constants for the OpenGate Home Assistant integration."""

from __future__ import annotations

from pyopengate import DEFAULT_EXT

DOMAIN = "opengate"

# Config entry keys
CONF_UQID = "uqid"
CONF_EXT = "ext"
CONF_PHONE = "phone"
CONF_SMS_CODE = "sms_code"
CONF_USER_ID = "user_id"

# Options keys
CONF_SCAN_INTERVAL = "scan_interval"
CONF_SEND_GATE_LOCATION = "send_gate_location"
CONF_POLL_CALL_HISTORY = "poll_call_history"

# Defaults
DEFAULT_DEVICE_TYPE = "homeassistant"
DEFAULT_SCAN_INTERVAL = 300  # seconds
MIN_SCAN_INTERVAL = 60
MAX_SCAN_INTERVAL = 3600
DEFAULT_SEND_GATE_LOCATION = True
DEFAULT_POLL_CALL_HISTORY = True

# Events
EVENT_GATE_CALLED = f"{DOMAIN}_gate_called"

# Services
SERVICE_OPEN_GATE = "open_gate"
SERVICE_OPEN_PARKING_LOT = "open_parking_lot"
SERVICE_REFRESH_CACHE = "refresh_cache"
SERVICE_GET_CALL_HISTORY = "get_call_history"
SERVICE_ADD_AUTHORIZED_CUSTOMER = "add_authorized_customer"
SERVICE_REMOVE_AUTHORIZED_CUSTOMER = "remove_authorized_customer"

__all__ = [
    "CONF_EXT",
    "CONF_PHONE",
    "CONF_POLL_CALL_HISTORY",
    "CONF_SCAN_INTERVAL",
    "CONF_SEND_GATE_LOCATION",
    "CONF_SMS_CODE",
    "CONF_UQID",
    "CONF_USER_ID",
    "DEFAULT_DEVICE_TYPE",
    "DEFAULT_EXT",
    "DEFAULT_POLL_CALL_HISTORY",
    "DEFAULT_SCAN_INTERVAL",
    "DEFAULT_SEND_GATE_LOCATION",
    "DOMAIN",
    "EVENT_GATE_CALLED",
    "MAX_SCAN_INTERVAL",
    "MIN_SCAN_INTERVAL",
    "SERVICE_ADD_AUTHORIZED_CUSTOMER",
    "SERVICE_GET_CALL_HISTORY",
    "SERVICE_OPEN_GATE",
    "SERVICE_OPEN_PARKING_LOT",
    "SERVICE_REFRESH_CACHE",
    "SERVICE_REMOVE_AUTHORIZED_CUSTOMER",
]
