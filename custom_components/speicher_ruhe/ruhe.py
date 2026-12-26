"""Speicher-Ruhe: Einfrieren, nächtliches Auffrischen und Messen."""

from collections import deque
from collections.abc import Callable
from datetime import datetime
import gc
import logging
import time
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import NACHTS, WARTEN_NACH_START

_LOGGER = logging.getLogger(__name__)


class Ruhe:
    """Friert ein, taut auf und misst die große Speicherbereinigung."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Noch nichts tun, erst starten() hängt sich ein."""
        self.hass = hass
        # (Zeit, Dauer) der großen Speicherbereinigungen
        self.laeufe: deque[tuple[float, float]] = deque(maxlen=2000)
        self.eingefroren_um: datetime | None = None
        self.einfrieren_dauer: float | None = None
        self.eingefroren = 0
        self.aktiv = False
        self._beginn: float | None = None
        self._abmelden: list[CALLBACK_TYPE] = []
        self._horcher: list[Callable[[], None]] = []

    # ------------------------------------------------------------ Ablauf
    @callback
    def starten(self) -> None:
        """Messung einhängen und das Einfrieren planen."""
        self.aktiv = True
        gc.callbacks.append(self._gc)
        self._abmelden.append(async_at_started(self.hass, self._ha_laeuft))
        self._abmelden.append(
            async_track_time_change(
                self.hass, self._nachts, hour=NACHTS[0], minute=NACHTS[1], second=0
            )
        )

    @callback
    def _ha_laeuft(self, _hass: HomeAssistant) -> None:
        # cancel_on_shutdown: beim Herunterfahren nicht noch einmal anhalten
        self._abmelden.append(
            async_call_later(
                self.hass,
                WARTEN_NACH_START,
                HassJob(self._erstes_mal, cancel_on_shutdown=True),
            )
        )

    @callback
    def _erstes_mal(self, _jetzt: datetime) -> None:
        self.einfrieren("nach dem Start")

    @callback
    def _nachts(self, _jetzt: datetime) -> None:
        self.einfrieren("nachts")

    @callback
    def einfrieren(self, anlass: str) -> None:
        """Auftauen, einmal ganz aufräumen, alles Vorhandene einfrieren.

        Hält HA einmal so lange an wie eine große Speicherbereinigung ohne
        Einfrieren. Ein eigener Thread würde das nicht ändern: gc.collect() gibt
        die Sperre des Interpreters (GIL) bis zum Ende nicht her.
        """
        if not self.aktiv:
            return
        t = time.perf_counter()
        gc.unfreeze()
        gc.collect()
        gc.freeze()
        self.einfrieren_dauer = round(time.perf_counter() - t, 2)
        self.eingefroren = gc.get_freeze_count()
        self.eingefroren_um = dt_util.now()
        _LOGGER.info(
            "Speicher-Ruhe (%s): %d Objekte eingefroren, Aufräumen dauerte %.2f s",
            anlass,
            self.eingefroren,
            self.einfrieren_dauer,
        )
        for h in list(self._horcher):
            h()

    @callback
    def beenden(self) -> None:
        """Alles abmelden und auftauen."""
        self.aktiv = False
        while self._abmelden:
            self._abmelden.pop()()
        if self._gc in gc.callbacks:
            gc.callbacks.remove(self._gc)
        gc.unfreeze()
        self.eingefroren = 0
        _LOGGER.info("Speicher-Ruhe beendet: alles wieder aufgetaut")

    @callback
    def horchen(self, h: Callable[[], None]) -> CALLBACK_TYPE:
        """Nach jedem Einfrieren h aufrufen; gibt das Abmelden zurück."""
        self._horcher.append(h)
        return lambda: self._horcher.remove(h)

    # ------------------------------------------------------------ Messen
    def _gc(self, phase: str, info: dict[str, Any]) -> None:
        """Von Python vor und nach jeder Speicherbereinigung aufgerufen.

        Das passiert mitten in beliebigem Code und in jedem Thread. Deshalb darf
        hier nie auf eine Sperre gewartet werden: Hält der unterbrochene Code sie
        selbst, steht Home Assistant für immer. deque.append braucht keine, und
        zwei Speicherbereinigungen laufen nie gleichzeitig.
        """
        if info["generation"] != 2:
            return
        jetzt = time.perf_counter()
        if phase == "start":
            self._beginn = jetzt
        elif self._beginn is not None:
            self.laeufe.append((time.monotonic(), jetzt - self._beginn))
            self._beginn = None

    def stunde(self) -> tuple[float, int]:
        """(längste Pause, Anzahl) der großen Bereinigungen der letzten Stunde."""
        grenze = time.monotonic() - 3600
        # Erst kopieren (am Stück, in C): beim Durchgehen der deque selbst könnte
        # _gc etwas anhängen, und Python bräche mit einem RuntimeError ab.
        d = [dauer for zeit, dauer in self.laeufe.copy() if zeit >= grenze]
        return round(max(d, default=0.0), 2), len(d)
