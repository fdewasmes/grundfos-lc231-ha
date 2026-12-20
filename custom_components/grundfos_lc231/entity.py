"""Shared device, identity, availability."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .coordinator import LC231Coordinator


class LC231Entity(CoordinatorEntity[LC231Coordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator, domain: str, key: str, name: str):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.address}_{key}"
        # Preferred entity ID for the provided dashboard (registry preserves renames).
        self.entity_id = f"{domain}.{DOMAIN}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            manufacturer="Grundfos", model="LC 231", name="Grundfos LC231",
        )
