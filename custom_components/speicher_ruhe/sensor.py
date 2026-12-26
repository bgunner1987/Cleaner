"""Speicher-Ruhe: längste Pause der großen Speicherbereinigung der letzten Stunde.

Zum Vergleichen vorher/nachher.
"""

from datetime import timedelta
from typing import override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.loader import async_get_loaded_integration

from . import RuheConfigEntry
from .const import DOMAIN

# Liest nur Werte aus dem Speicher, es gibt nichts zu begrenzen.
PARALLEL_UPDATES = 0
# Der Wert gilt für die letzte Stunde, eine Minute ist dafür fein genug.
SCAN_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RuheConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Den einen Sensor anlegen."""
    async_add_entities(
        [LaengstePause(entry, str(async_get_loaded_integration(hass, DOMAIN).version))]
    )


class LaengstePause(SensorEntity):
    """Längste große Speicherbereinigung der letzten Stunde."""

    _attr_has_entity_name = True
    _attr_translation_key = "laengste_pause"
    # Bleibt so, sonst verlöre der vorhandene Sensor seinen Verlauf.
    _attr_unique_id = "speicher_ruhe_laengste_pause"  # pylint: disable=home-assistant-entity-unique-id-redundant-domain
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: RuheConfigEntry, version: str) -> None:
        """Sensor am Dienst „Speicher-Ruhe“ anlegen."""
        self.ruhe = entry.runtime_data
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Speicher-Ruhe",
            entry_type=DeviceEntryType.SERVICE,
            sw_version=version,
        )

    @override
    async def async_added_to_hass(self) -> None:
        """Sofort einen Wert zeigen und nach jedem Einfrieren auffrischen."""
        await super().async_added_to_hass()
        self.async_on_remove(self.ruhe.horchen(self._eingefroren))
        self._lesen()

    @override
    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Nichts hängt an der entity_id: Umbenennen geht ohne neu anlegen."""
        super().async_entity_id_changed(old_entity_id)

    async def async_update(self) -> None:
        """Jede Minute: das Fenster der letzten Stunde wandert weiter."""
        self._lesen()

    @callback
    def _eingefroren(self) -> None:
        self._lesen()
        self.async_write_ha_state()

    @callback
    def _lesen(self) -> None:
        pause, anzahl = self.ruhe.stunde()
        um = self.ruhe.eingefroren_um
        self._attr_native_value = pause
        self._attr_extra_state_attributes = {
            "laeufe_letzte_stunde": anzahl,
            "eingefrorene_objekte": self.ruhe.eingefroren,
            "eingefroren_um": um.isoformat() if um else None,
            "aufraeumen_dauerte_s": self.ruhe.einfrieren_dauer,
        }
