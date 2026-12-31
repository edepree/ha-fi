"""Diagnostics for the Fi Collar integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import FiConfigEntry

REDACT_KEYS = {
    "id",
    "moduleId",
    "name",
    "email",
    "firstName",
    "lastName",
    "phoneNumber",
    "serialNumber",
    "ssid",
    "wifiNetworkNames",
    "credentialPackHash",
    "bootSessionKey",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FiConfigEntry
) -> dict[str, Any]:
    """Return the options and the latest answer from Fi."""
    last_response = entry.runtime_data.client.last_response

    return {
        "options": dict(entry.options),
        "last_response": async_redact_data(last_response, REDACT_KEYS),
    }
