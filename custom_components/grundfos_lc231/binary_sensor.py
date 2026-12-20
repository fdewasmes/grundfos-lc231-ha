"""Alarm and warning flags; raw nonzero words exposed as attributes, not decoded causes."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from .entity import LC231Entity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        LC231Fault(entry.runtime_data, "alarme", "Alarme générale", "mots_alarme"),
        LC231Fault(entry.runtime_data, "avertissement", "Avertissement", "mots_avertissement"),
    ])


class LC231Fault(LC231Entity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator, key, name, words_key):
        super().__init__(coordinator, "binary_sensor", key, name)
        self.words_key = words_key

    @property
    def is_on(self):
        return bool(self.coordinator.data[self.words_key])

    @property
    def extra_state_attributes(self):
        return {"mots_bruts": self.coordinator.data[self.words_key]}
