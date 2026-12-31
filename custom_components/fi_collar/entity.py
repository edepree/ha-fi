"""Base entity for the Fi Collar integration."""

from typing import override

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import PetStatus
from .const import DOMAIN
from .coordinator import FiCoordinator


class FiEntity(CoordinatorEntity[FiCoordinator]):
    """A reading of one collar."""

    _attr_has_entity_name = True
    _key: str

    def __init__(self, coordinator: FiCoordinator, pet_id: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._pet_id = pet_id
        self._attr_unique_id = f"{pet_id}_{self._key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, pet_id)},
            name=self.pet.name,
            manufacturer="Fi",
        )

    @property
    def pet(self) -> PetStatus:
        """Return the latest status, which exists while the entity is available."""
        return self.coordinator.data[self._pet_id]

    @property
    @override
    def available(self) -> bool:
        """Return if Fi still returns a readable status for the collar."""
        return super().available and self._pet_id in self.coordinator.data
