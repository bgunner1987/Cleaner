"""Speicher-Ruhe ohne Home Assistant prüfen (Platzhalter in tests/stubs)."""
import gc
import os
import sys
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HIER, "stubs"), os.path.join(HIER, "..", "custom_components")]

from homeassistant.helpers import event  # noqa: E402
from speicher_ruhe.const import NACHTS, WARTEN_NACH_START  # noqa: E402
from speicher_ruhe.ruhe import Ruhe  # noqa: E402


class Zustand:
    def __init__(self, i):
        self.eid = f"sensor.x{i}"
        self.attr = {"a": i, "b": [i, i + 1], "c": {"d": str(i)}}


def grosse_bereinigung():
    t = time.perf_counter()
    gc.collect(2)
    return time.perf_counter() - t


class SpeicherRuhe(unittest.TestCase):
    def setUp(self):
        event.GEPLANT.clear()
        gc.unfreeze()
        self.heap = [Zustand(i) for i in range(300_000)]  # „Home Assistant“: viele langlebige Objekte
        gc.collect()
        self.ruhe = Ruhe(object())

    def tearDown(self):
        self.ruhe.beenden()
        del self.heap
        gc.unfreeze()
        gc.collect()

    def test_plant_einfrieren_nach_start_und_nachts(self):
        self.ruhe.starten()
        self.assertEqual([(a, s) for a, s, _ in event.GEPLANT], [("spaeter", WARTEN_NACH_START), ("uhr", NACHTS)])

    def test_einfrieren_verkuerzt_grosse_bereinigung(self):
        vorher = sorted(grosse_bereinigung() for _ in range(3))[1]
        self.ruhe.starten()
        event.GEPLANT[0][2](None)  # 10 Minuten nach dem Start
        self.assertGreater(self.ruhe.eingefroren, 900_000)
        self.assertIsNotNone(self.ruhe.eingefroren_um)
        nachher = sorted(grosse_bereinigung() for _ in range(3))[1]
        self.assertLess(nachher, vorher / 10)
        pause, anzahl = self.ruhe.stunde()
        self.assertGreaterEqual(anzahl, 4)
        self.assertGreater(pause, 0)

    def test_nachts_wird_muell_unter_eingefrorenen_frei(self):
        self.ruhe.starten()
        event.GEPLANT[0][2](None)
        vorher = gc.get_freeze_count()
        alt = self.heap[:1000]
        for z in alt:
            z.selbst = z  # Ring: wird nur von der Speicherbereinigung frei
        del self.heap[:1000], alt
        gc.collect()
        self.assertEqual(gc.get_freeze_count(), vorher)  # bis nachts eingefroren
        event.GEPLANT[1][2](None)  # 3:30 Uhr
        self.assertLess(self.ruhe.eingefroren, vorher - 1000)

    def test_beenden_taut_alles_auf(self):
        self.ruhe.starten()
        event.GEPLANT[0][2](None)
        self.ruhe.beenden()
        self.assertEqual(gc.get_freeze_count(), 0)
        self.assertNotIn(self.ruhe._gc, gc.callbacks)
        self.ruhe.einfrieren("nach dem Beenden")  # darf nichts mehr tun
        self.assertEqual(gc.get_freeze_count(), 0)


if __name__ == "__main__":
    unittest.main()
