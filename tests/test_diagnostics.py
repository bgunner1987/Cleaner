"""Diagnose zum Herunterladen."""

import gc
import platform
import time

from homeassistant.core import HomeAssistant
from pytest_homeassistant.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant.typing import ClientSessionGenerator

from .conftest import Einrichten


async def test_diagnose(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, einrichten: Einrichten
) -> None:
    """Vor und nach dem Einfrieren, über die echte Download-Adresse."""
    entry = await einrichten()
    ruhe = entry.runtime_data
    daten = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert daten["python"] == platform.python_version()
    assert daten["speicherbereinigung"]["schwellen"] == list(gc.get_threshold())
    assert daten["speicherbereinigung"]["eingeschaltet"] is True
    assert daten["speicherbereinigung"]["eingefroren_jetzt"] == 0
    assert daten["letztes_einfrieren"] == {
        "um": None,
        "objekte": 0,
        "aufraeumen_dauerte_s": None,
    }

    ruhe.einfrieren("Test")
    ruhe.laeufe.append((time.monotonic() - 100, 1.7501))
    daten = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert daten["speicherbereinigung"]["eingefroren_jetzt"] > 0
    assert daten["letztes_einfrieren"]["objekte"] == ruhe.eingefroren
    assert daten["letztes_einfrieren"]["um"] == ruhe.eingefroren_um.isoformat()
    assert daten["letzte_stunde"]["laengste_pause_s"] == 1.75
    assert {"vor_s": 100, "dauer_s": 1.75} in daten["letzte_laeufe"]
