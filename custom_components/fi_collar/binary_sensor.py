"""Binary sensors for the Fi Collar integration."""

from typing import override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FiConfigEntry
from .entity import FiEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FiConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new_collars() -> None:
        """Add binary sensors for collars that appeared since the last poll."""
        for pet_id in coordinator.data:
            if pet_id in known:
                continue
            known.add(pet_id)
            async_add_entities(
                [
                    ChargingSensor(coordinator, pet_id),
                    LostModeSensor(coordinator, pet_id),
                ]
            )

    add_new_collars()
    entry.async_on_unload(coordinator.async_add_listener(add_new_collars))


class ChargingSensor(FiEntity, BinarySensorEntity):
    """Whether a collar is charging."""

    _key = "charging"
    _attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING

    @property
    @override
    def is_on(self) -> bool | None:
        """Return if the collar is charging, or None if it does not report this."""
        return self.pet.charging


class LostModeSensor(FiEntity, BinarySensorEntity):
    """Whether lost dog mode is on."""

    _key = "lost_mode"
    _attr_translation_key = "lost_mode"

    @property
    @override
    def is_on(self) -> bool:
        """Return if lost dog mode is on."""
        return self.pet.lost_mode
