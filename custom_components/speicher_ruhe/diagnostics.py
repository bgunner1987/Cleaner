"""Speicher-Ruhe: Diagnose zum Herunterladen. Enthält nur Zahlen, nichts Persönliches."""

import gc
import platform
import time
from typing import Any

from homeassistant.core import HomeAssistant

from . import RuheConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RuheConfigEntry
) -> dict[str, Any]:
    """Stand der Speicherbereinigung und die letzten großen Läufe."""
    ruhe = entry.runtime_data
    pause, anzahl = ruhe.stunde()
    jetzt = time.monotonic()
    return {
        "python": platform.python_version(),
        "speicherbereinigung": {
            "eingeschaltet": gc.isenabled(),
            "schwellen": list(gc.get_threshold()),
            "zaehler": list(gc.get_count()),
            "statistik": gc.get_stats(),
            "eingefroren_jetzt": gc.get_freeze_count(),
        },
        "letztes_einfrieren": {
            "um": ruhe.eingefroren_um.isoformat() if ruhe.eingefroren_um else None,
            "objekte": ruhe.eingefroren,
            "aufraeumen_dauerte_s": ruhe.einfrieren_dauer,
        },
        "letzte_stunde": {"laengste_pause_s": pause, "laeufe": anzahl},
        "letzte_laeufe": [
            {"vor_s": round(jetzt - zeit), "dauer_s": round(dauer, 3)}
            for zeit, dauer in list(ruhe.laeufe)[-50:]
        ],
    }
