"""Speicher-Ruhe: Einfrieren, nächtliches Auffrischen und Messen der großen Speicherbereinigung."""
from __future__ import annotations

import collections
import gc
import logging
import threading
import time

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import NACHTS, WARTEN_NACH_START

_LOGGER = logging.getLogger(__name__)


class Ruhe:
    def __init__(self, hass):
        self.hass = hass
        self.laeufe = collections.deque(maxlen=2000)  # (zeit, dauer) der großen Speicherbereinigungen
        self.sperre = threading.Lock()
        self.lokal = threading.local()
        self.eingefroren_um = None
        self.einfrieren_dauer = None
        self.eingefroren = 0
        self.aktiv = False
        self._abmelden = []
        self._horcher = []

    # ------------------------------------------------------------ Ablauf
    def starten(self):
        self.aktiv = True
        gc.callbacks.append(self._gc)
        self._abmelden.append(async_at_started(self.hass, self._ha_laeuft))
        self._abmelden.append(async_track_time_change(self.hass, self._nachts, hour=NACHTS[0], minute=NACHTS[1],
                                                      second=0))

    @callback
    def _ha_laeuft(self, _hass):
        if self.aktiv:
            self._abmelden.append(async_call_later(self.hass, WARTEN_NACH_START, self._erstes_mal))

    @callback
    def _erstes_mal(self, _jetzt):
        self.einfrieren("nach dem Start")

    @callback
    def _nachts(self, _jetzt):
        self.einfrieren("nachts")

    def einfrieren(self, anlass):
        """Auftauen, einmal ganz aufräumen, alles Vorhandene einfrieren (hält HA einmal so lange an wie bisher)."""
        if not self.aktiv:
            return
        t = time.perf_counter()
        gc.unfreeze()
        gc.collect()
        gc.freeze()
        self.einfrieren_dauer = round(time.perf_counter() - t, 2)
        self.eingefroren = gc.get_freeze_count()
        self.eingefroren_um = dt_util.now()
        _LOGGER.info("Speicher-Ruhe (%s): %d Objekte eingefroren, Aufräumen dauerte %.2f s", anlass, self.eingefroren,
                     self.einfrieren_dauer)
        for h in list(self._horcher):
            h()

    def beenden(self):
        self.aktiv = False
        for ab in self._abmelden:
            try:
                ab()
            except Exception:  # noqa: BLE001 – schon abgelaufen
                pass
        self._abmelden = []
        try:
            gc.callbacks.remove(self._gc)
        except ValueError:
            pass
        gc.unfreeze()
        self.eingefroren = 0
        _LOGGER.info("Speicher-Ruhe beendet: alles wieder aufgetaut")

    def horchen(self, h):
        self._horcher.append(h)
        return lambda: self._horcher.remove(h)

    # ------------------------------------------------------------ Messen
    def _gc(self, phase, info):
        if info.get("generation") != 2:
            return
        if phase == "start":
            self.lokal.t0 = time.perf_counter()
            return
        t0 = getattr(self.lokal, "t0", None)
        if t0 is not None:
            with self.sperre:
                self.laeufe.append((time.time(), time.perf_counter() - t0))

    def stunde(self):
        """(längste Pause, Anzahl) der großen Speicherbereinigungen in der letzten Stunde."""
        grenze = time.time() - 3600
        with self.sperre:
            d = [x for t, x in self.laeufe if t >= grenze]
        return (round(max(d), 2) if d else 0.0), len(d)
