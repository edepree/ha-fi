"""The Fi Collar integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .coordinator import FiConfigEntry, FiCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: FiConfigEntry) -> bool:
    """Set up a Fi account from a config entry."""
    coordinator = FiCoordinator(hass, entry)

    # set before the first refresh, so diagnostics can be downloaded when it fails
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FiConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: FiConfigEntry, device: DeviceEntry
) -> bool:
    """Allow deleting any collar. A reload brings back one that Fi still returns."""
    return True
