"""Speicher-Ruhe: längste Pause der großen Speicherbereinigung in der letzten Stunde (zum Vergleichen vorher/nachher)."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime

SCAN_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([LaengstePause(entry.runtime_data)])


class LaengstePause(SensorEntity):
    _attr_name = "Speicher-Ruhe längste Pause"
    _attr_unique_id = "speicher_ruhe_laengste_pause"
    _attr_icon = "mdi:timer-pause-outline"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, ruhe):
        self.ruhe = ruhe

    async def async_added_to_hass(self):
        self.async_on_remove(self.ruhe.horchen(self.async_schedule_update_ha_state))

    async def async_update(self):
        pause, anzahl = self.ruhe.stunde()
        self._attr_native_value = pause
        self._attr_extra_state_attributes = {
            "laeufe_letzte_stunde": anzahl,
            "eingefrorene_objekte": self.ruhe.eingefroren,
            "eingefroren_um": self.ruhe.eingefroren_um.isoformat() if self.ruhe.eingefroren_um else None,
            "aufraeumen_dauerte_s": self.ruhe.einfrieren_dauer,
        }
