"""Speicher-Ruhe: macht Pythons große Speicherbereinigung in Home Assistant kurz (gc.freeze).

Gemessen am 24.12.2026 (Hänger-Sonde): Etwa alle 10–15 Minuten ging Python bei der großen Speicherbereinigung
(Generation 2) alle Objekte von Home Assistant durch und hielt dabei ganz HA 1,6–1,75 Sekunden an.

Diese Integration räumt 10 Minuten nach dem Start einmal auf und friert dann alles ein, was Home Assistant bis dahin
angelegt hat (Entitäten, Register, geladene Integrationen …). Die Speicherbereinigung geht diese Objekte danach nicht
mehr durch, nur noch, was später dazukommt. Nachts um 3:30 Uhr wird einmal aufgetaut, aufgeräumt und neu eingefroren,
damit auch unter den alten Objekten kein Müll liegen bleibt (z. B. nach dem Neuladen einer Integration).

Ausschalten: Einstellungen → Geräte & Dienste → Speicher-Ruhe → ⋮ → Deaktivieren (sofort, ohne Neustart; alles wird
aufgetaut). Ganz entfernen: den Eintrag löschen und den Ordner custom_components/speicher_ruhe löschen."""
from __future__ import annotations

from homeassistant.const import Platform

from .const import DOMAIN  # noqa: F401
from .ruhe import Ruhe

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass, entry):
    ruhe = Ruhe(hass)
    entry.runtime_data = ruhe
    ruhe.starten()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    entry.runtime_data.beenden()
    return ok
