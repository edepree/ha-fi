"""Sensors for the Fi Collar integration."""

from datetime import datetime
from typing import override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FiConfigEntry
from .entity import FiEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FiConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new_collars() -> None:
        """Add sensors for collars that appeared since the last poll."""
        for pet_id in coordinator.data:
            if pet_id in known:
                continue
            known.add(pet_id)
            async_add_entities(
                [
                    BatterySensor(coordinator, pet_id),
                    LastConnectionSensor(coordinator, pet_id),
                ]
            )

    add_new_collars()
    entry.async_on_unload(coordinator.async_add_listener(add_new_collars))


class BatterySensor(FiEntity, SensorEntity):
    """Battery level of a collar."""

    _key = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    @override
    def native_value(self) -> int:
        """Return the battery level."""
        return self.pet.battery_percent


class LastConnectionSensor(FiEntity, SensorEntity):
    """Time a collar last connected."""

    _key = "last_connection"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "last_connection"

    @property
    @override
    def native_value(self) -> datetime:
        """Return the time of the last connection."""
        return self.pet.last_connection
