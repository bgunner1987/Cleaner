"""Wirkt das Einfrieren? Geprüft an der echten Speicherbereinigung dieses Pythons."""

from collections import deque
from collections.abc import Generator
import gc
import threading
import time

from homeassistant.core import HomeAssistant
import pytest

from custom_components.speicher_ruhe.ruhe import Ruhe


class Zustand:
    """Langlebiges Objekt, wie sie Home Assistant viele hat."""

    def __init__(self, i: int) -> None:
        """Ein paar verschachtelte Werte."""
        self.eid = f"sensor.x{i}"
        self.attr = {"a": i, "b": [i, i + 1], "c": {"d": str(i)}}


def grosse_bereinigung() -> float:
    """Dauer einer großen Speicherbereinigung."""
    t = time.perf_counter()
    gc.collect(2)
    return time.perf_counter() - t


@pytest.fixture
def heap() -> Generator[list[Zustand]]:
    """„Home Assistant“: viele langlebige Objekte."""
    objekte = [Zustand(i) for i in range(300_000)]
    gc.collect()
    yield objekte
    objekte.clear()


@pytest.fixture
async def ruhe(hass: HomeAssistant) -> Generator[Ruhe]:
    """Gestartet, nach dem Test beendet."""
    r = Ruhe(hass)
    r.starten()
    yield r
    r.beenden()


async def test_einfrieren_verkuerzt_grosse_bereinigung(
    heap: list[Zustand], ruhe: Ruhe
) -> None:
    """Nach dem Einfrieren dauert die große Bereinigung nur einen Bruchteil."""
    vorher = sorted(grosse_bereinigung() for _ in range(3))[1]
    ruhe.einfrieren("Test")
    assert ruhe.eingefroren > 900_000
    assert ruhe.eingefroren_um is not None
    assert ruhe.einfrieren_dauer > 0
    nachher = sorted(grosse_bereinigung() for _ in range(3))[1]
    assert nachher < vorher / 10
    pause, anzahl = ruhe.stunde()
    assert anzahl >= 7
    assert pause > 0


async def test_automatische_laeufe_lassen_eingefrorenes_aus(
    heap: list[Zustand], ruhe: Ruhe
) -> None:
    """Auch die von Python selbst gestarteten großen Läufe werden kurz und gezählt."""
    vorher = sorted(grosse_bereinigung() for _ in range(3))[1]
    ruhe.einfrieren("Test")
    gc.collect()  # danach entscheidet Python nur noch nach den neuen Objekten
    ruhe.laeufe.clear()
    neu = [[i] for i in range(500_000)]
    _, anzahl = ruhe.stunde()
    assert anzahl >= 1
    # Im ersten Lauf sind es höchstens rund 250.000 neue statt über 900.000 Objekte.
    assert ruhe.laeufe[0][1] < vorher
    assert gc.get_freeze_count() > 900_000
    del neu


async def test_nachts_wird_muell_unter_eingefrorenen_frei(
    heap: list[Zustand], ruhe: Ruhe
) -> None:
    """Ringe unter eingefrorenen Objekten werden erst beim nächsten Mal frei."""
    ruhe.einfrieren("nach dem Start")
    vorher = gc.get_freeze_count()
    alt = heap[:1000]
    for z in alt:
        z.selbst = z  # Ring: wird nur von der Speicherbereinigung frei
    del heap[:1000], alt, z
    gc.collect()
    assert gc.get_freeze_count() > vorher - 100  # bis nachts eingefroren
    ruhe.einfrieren("nachts")
    assert ruhe.eingefroren < vorher - 1000


async def test_beenden_taut_alles_auf(ruhe: Ruhe) -> None:
    """Nach dem Beenden ist alles aufgetaut, und Einfrieren tut nichts mehr."""
    ruhe.einfrieren("nach dem Start")
    assert gc.get_freeze_count() > 0
    ruhe.beenden()
    assert gc.get_freeze_count() == 0
    assert ruhe._gc not in gc.callbacks
    ruhe.einfrieren("nach dem Beenden")
    assert gc.get_freeze_count() == 0


async def test_misst_nur_grosse_laeufe(ruhe: Ruhe) -> None:
    """Die kleinen Läufe (Generation 0 und 1) zählen nicht."""
    ruhe.laeufe.clear()
    gc.collect(0)
    gc.collect(1)
    assert ruhe.stunde() == (0.0, 0)
    gc.collect(2)
    assert ruhe.stunde()[1] == 1


async def test_halber_lauf_wird_nicht_gezaehlt(hass: HomeAssistant) -> None:
    """Hängt sich die Messung mitten in einen Lauf ein, fehlt dessen Beginn."""
    r = Ruhe(hass)
    r._gc("stop", {"generation": 2, "collected": 0, "uncollectable": 0})
    assert r.stunde() == (0.0, 0)


async def test_nur_die_letzte_stunde_zaehlt(hass: HomeAssistant) -> None:
    """Ältere Läufe fallen aus dem Wert heraus."""
    r = Ruhe(hass)
    jetzt = time.monotonic()
    r.laeufe.extend([(jetzt - 3601, 1.75), (jetzt - 3500, 0.456), (jetzt, 0.2)])
    assert r.stunde() == (0.46, 2)


class _LaufMittendrin(deque):
    """Beim Lesen kommt genau dann eine große Speicherbereinigung dazwischen."""

    def __iter__(self):
        gc.collect(2)
        return super().__iter__()

    def copy(self):
        gc.collect(2)
        return deque(super().__iter__())


async def test_speicherbereinigung_waehrend_des_auslesens(ruhe: Ruhe) -> None:
    """Ein großer Lauf mitten in stunde() darf nicht zum Stillstand führen.

    Version 1.0.0 wartete dabei auf eine Sperre, die sie selbst hielt: Home Assistant
    blieb für immer stehen.
    """
    ruhe.laeufe = _LaufMittendrin([(time.monotonic(), 0.5)])
    ergebnis: list[tuple[float, int]] = []
    faden = threading.Thread(target=lambda: ergebnis.append(ruhe.stunde()), daemon=True)
    faden.start()
    faden.join(10)
    assert not faden.is_alive(), "stunde() hängt"
    assert ergebnis[0][0] == 0.5


async def test_auslesen_unter_dauernden_laeufen(ruhe: Ruhe) -> None:
    """Dasselbe ohne Nachhilfe: Python bereinigt ständig, während gelesen wird."""
    ruhe.einfrieren("Test")
    gc.collect()
    ruhe.laeufe.clear()
    fertig: list[int] = []

    def lesen() -> None:
        neu = []
        for i in range(5000):
            neu.append([i])
            ruhe.stunde()
        fertig.append(len(neu))

    schwellen = gc.get_threshold()
    gc.set_threshold(5, 1, 1)
    try:
        faden = threading.Thread(target=lesen, daemon=True)
        faden.start()
        faden.join(30)
    finally:
        gc.set_threshold(*schwellen)
    assert fertig == [5000]
    assert len(ruhe.laeufe) > 10
