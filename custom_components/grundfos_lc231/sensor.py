"""Level, energy, per-pump cumulative and diagnostic statistics."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfLength, UnitOfEnergy, UnitOfTime
from homeassistant.helpers.entity import EntityCategory
from .entity import LC231Entity

MEAS = SensorStateClass.MEASUREMENT
TOTAL = SensorStateClass.TOTAL_INCREASING
DURATION = SensorDeviceClass.DURATION

# key, friendly name, unit, device class, state class, icon, experimental semantics
SPECS = [
    ("niveau", "Niveau d'eau", UnitOfLength.CENTIMETERS, SensorDeviceClass.DISTANCE, MEAS, "mdi:waves", True),
    ("energie", "Énergie totale", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, TOTAL, "mdi:lightning-bolt", False),
]
for p, n in (("p1", 1), ("p2", 2)):
    prefix = f"Pompe {n} – "
    SPECS.extend([
        (f"{p}_energie", prefix+"Énergie cumulée", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, TOTAL, "mdi:lightning-bolt", True),
        (f"{p}_demarrages_total", prefix+"Démarrages cumulés", None, None, TOTAL, "mdi:counter", False),
        (f"{p}_demarrages_1h", prefix+"Démarrages dernière heure (à confirmer)", None, None, MEAS, "mdi:counter", True),
        (f"{p}_compteur_brut_6", prefix+"Compteur brut offset 6", None, None, None, "mdi:counter", True),
        (f"{p}_duree_totale", prefix+"Temps de fonctionnement cumulé", UnitOfTime.HOURS, DURATION, TOTAL, "mdi:timer-outline", False),
        (f"{p}_dernier_cycle", prefix+"Durée dernier cycle", UnitOfTime.SECONDS, DURATION, MEAS, "mdi:timer-outline", False),
        (f"{p}_duree_moyenne", prefix+"Durée moyenne historique", UnitOfTime.SECONDS, DURATION, MEAS, "mdi:timer-outline", True),
        (f"{p}_duree_brute_12", prefix+"Durée brute offset 12", UnitOfTime.SECONDS, DURATION, None, "mdi:timer-outline", True),
        (f"{p}_demarrages_intervalle", prefix+"Démarrages détectés entre lectures", None, None, None, "mdi:pump", True),
        (f"{p}_duree_cycle_observe", prefix+"Durée par cycle observé", UnitOfTime.SECONDS, DURATION, None, "mdi:timer-check-outline", True),
        (f"{p}_duree_moyenne_7j", prefix+"Durée moyenne observée sur 7 jours", UnitOfTime.SECONDS, DURATION, MEAS, "mdi:chart-line", True),
    ])


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([LC231Sensor(entry.runtime_data, spec) for spec in SPECS])


class LC231Sensor(LC231Entity, SensorEntity):
    def __init__(self, coordinator, spec):
        key, name, unit, device_class, state_class, icon, experimental = spec
        super().__init__(coordinator, "sensor", key, name)
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        self._attr_icon = icon
        self.experimental = experimental
        if key.endswith(("_compteur_brut_6", "_duree_brute_12", "_demarrages_1h")):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_enabled_default = False
        if key.endswith("_demarrages_intervalle"):
            self._attr_force_update = True

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key)

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        attrs = {"decodage_experimental": self.experimental}
        if self.key == "niveau":
            attrs["seuils_cm"] = data["seuils_cm"]
        if self.key.endswith("_demarrages_intervalle"):
            attrs["intervalle_observe_s"] = data["intervalle_observe_s"]
            attrs["date_detection"] = data["date_mesure"]
            attrs["horodatage_approximatif"] = True
        if self.key.endswith("_duree_cycle_observe"):
            prefix = self.key[:2]
            attrs["cycles_dans_groupe"] = data.get(f"{prefix}_cycles_observes")
            attrs["date_detection"] = data["date_mesure"]
            attrs["horodatage_approximatif"] = True
        if self.key.endswith("_duree_moyenne_7j"):
            attrs["cycles_observes_7j"] = data.get(f"{self.key[:2]}_cycles_7j", 0)
        return attrs
