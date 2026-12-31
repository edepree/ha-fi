"""Coordinator for the Fi Collar integration."""

from datetime import timedelta
import logging
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import FiAuthError, FiClient, FiError, PetStatus
from .const import CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES, DOMAIN

_LOGGER = logging.getLogger(__name__)

type FiConfigEntry = ConfigEntry[FiCoordinator]


class FiCoordinator(DataUpdateCoordinator[dict[str, PetStatus]]):
    """Fetch the status of every readable collar, by pet ID."""

    def __init__(self, hass: HomeAssistant, entry: FiConfigEntry) -> None:
        """Initialize the coordinator."""
        minutes = entry.options.get(CONF_POLL_MINUTES, DEFAULT_POLL_MINUTES)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=minutes),
        )

        # not the shared session, because Fi keeps the login in a cookie
        session = async_create_clientsession(hass)
        self.client = FiClient(
            entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD], session
        )

    @override
    async def _async_update_data(self) -> dict[str, PetStatus]:
        """Fetch the latest status."""
        try:
            return await self.client.fetch_pets()
        except FiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FiError as err:
            raise UpdateFailed(str(err)) from err
