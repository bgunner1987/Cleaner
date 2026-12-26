"""Speicher-Ruhe: macht Pythons große Speicherbereinigung in Home Assistant kurz.

Gemessen am 24.12.2026 (Hänger-Sonde): Etwa alle 10 bis 15 Minuten ging Python
bei der großen Speicherbereinigung (Generation 2) alle Objekte von Home Assistant
durch und hielt dabei ganz HA 1,6 bis 1,75 Sekunden an.

Diese Integration räumt 10 Minuten nach dem Start einmal auf und friert dann alles
ein (gc.freeze), was Home Assistant bis dahin angelegt hat (Entitäten, Register,
geladene Integrationen …). Die Speicherbereinigung geht diese Objekte danach nicht
mehr durch, nur noch, was später dazukommt. Nachts um 3:30 Uhr wird einmal
aufgetaut, aufgeräumt und neu eingefroren, damit auch unter den alten Objekten kein
Müll liegen bleibt (z. B. nach dem Neuladen einer Integration).

Ausschalten: Einstellungen → Geräte & Dienste → Speicher-Ruhe → ⋮ → Deaktivieren
(sofort, ohne Neustart; alles wird aufgetaut).
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .ruhe import Ruhe

PLATFORMS = [Platform.SENSOR]

type RuheConfigEntry = ConfigEntry[Ruhe]


async def async_setup_entry(hass: HomeAssistant, entry: RuheConfigEntry) -> None:
    """Messen und Einfrieren starten, dann den Sensor anlegen."""
    ruhe = Ruhe(hass)
    entry.runtime_data = ruhe
    # Vor dem Starten anmelden: läuft beim Entladen und auch, wenn das Einrichten
    # danach noch scheitert. Sonst bliebe die Messung bis zum Neustart angehängt.
    entry.async_on_unload(ruhe.beenden)
    ruhe.starten()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: RuheConfigEntry) -> None:
    """Sensor entladen; danach ruft Home Assistant Ruhe.beenden auf."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
