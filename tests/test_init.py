"""Einrichten, Zeitplan und Entladen in echtem Home Assistant."""

from datetime import datetime, timedelta
import gc
from unittest.mock import patch
from zoneinfo import ZoneInfo

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.speicher_ruhe.const import WARTEN_NACH_START

from .conftest import Einrichten


async def _vergehen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, sekunden: float
) -> None:
    freezer.tick(timedelta(seconds=sekunden))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_friert_zehn_minuten_nach_dem_einrichten_ein(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Läuft HA schon, zählen die 10 Minuten ab dem Einrichten; genau einmal."""
    schwellen = gc.get_threshold()
    entry = await einrichten()
    assert entry.runtime_data._gc in gc.callbacks

    await _vergehen(hass, freezer, WARTEN_NACH_START - 5)
    assert gc.get_freeze_count() == 0
    await _vergehen(hass, freezer, 10)
    assert gc.get_freeze_count() > 100_000
    assert entry.runtime_data.eingefroren > 100_000
    erstes = entry.runtime_data.eingefroren_um
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert entry.runtime_data.eingefroren_um == erstes
    # Die Einstellungen der Speicherbereinigung bleiben unangetastet.
    assert gc.get_threshold() == schwellen
    assert gc.isenabled()


async def test_wartet_auf_das_ende_des_starts(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Startet HA noch, beginnen die 10 Minuten erst, wenn es ganz da ist."""
    hass.set_state(CoreState.starting)
    entry = await einrichten()
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert gc.get_freeze_count() == 0

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    await _vergehen(hass, freezer, WARTEN_NACH_START - 5)
    assert entry.runtime_data.eingefroren_um is None
    await _vergehen(hass, freezer, 10)
    assert entry.runtime_data.eingefroren_um is not None
    assert gc.get_freeze_count() > 100_000


async def test_nachts_um_halb_vier_ortszeit(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Jede Nacht um 3:30 Uhr Ortszeit wird neu eingefroren."""
    berlin = ZoneInfo("Europe/Berlin")
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(datetime(2026, 12, 26, 3, 0, tzinfo=berlin))
    entry = await einrichten()
    await _vergehen(hass, freezer, WARTEN_NACH_START + 1)
    erstes = entry.runtime_data.eingefroren_um
    assert erstes is not None

    for tag in (26, 27):
        freezer.move_to(datetime(2026, 12, tag, 3, 29, 58, tzinfo=berlin))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert entry.runtime_data.eingefroren_um == erstes
        await _vergehen(hass, freezer, 3)
        erstes = entry.runtime_data.eingefroren_um
        assert (erstes.day, erstes.hour, erstes.minute) == (tag, 3, 30)


async def test_deaktivieren_taut_auf_und_meldet_alles_ab(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Nach dem Entladen ist nichts mehr eingefroren, eingehängt oder geplant."""
    entry = await einrichten()
    ruhe = entry.runtime_data
    await _vergehen(hass, freezer, WARTEN_NACH_START + 1)
    assert gc.get_freeze_count() > 0
    stand = ruhe.eingefroren_um

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert gc.get_freeze_count() == 0
    assert ruhe.eingefroren == 0
    assert ruhe._gc not in gc.callbacks
    assert ruhe._horcher == []
    await _vergehen(hass, freezer, 25 * 3600)
    assert gc.get_freeze_count() == 0
    assert ruhe.eingefroren_um == stand


async def test_deaktivieren_waehrend_des_starts(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Wird vor dem Ende des Starts entladen, friert später nichts mehr ein."""
    hass.set_state(CoreState.starting)
    entry = await einrichten()
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert gc.get_freeze_count() == 0


async def test_neu_laden(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Neu laden hängt die Messung nicht doppelt ein und plant neu."""
    entry = await einrichten()
    anzahl = len(gc.callbacks)
    alt = entry.runtime_data
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data is not alt
    assert len(gc.callbacks) == anzahl
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert entry.runtime_data.eingefroren_um is not None
    assert alt.eingefroren_um is None


async def test_scheitert_das_einrichten_bleibt_nichts_haengen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, eintrag: MockConfigEntry
) -> None:
    """Scheitert die Sensor-Plattform, läuft weder Messung noch Zeitplan weiter."""
    horcher = list(gc.callbacks)
    eintrag.add_to_hass(hass)
    with patch.object(
        hass.config_entries, "async_forward_entry_setups", side_effect=RuntimeError
    ):
        assert not await hass.config_entries.async_setup(eintrag.entry_id)
    assert eintrag.state is ConfigEntryState.SETUP_ERROR
    assert gc.callbacks == horcher
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert gc.get_freeze_count() == 0


async def test_scheitert_das_entladen_laeuft_alles_weiter(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Bleibt der Sensor stehen, wird auch nicht halb aufgeräumt."""
    entry = await einrichten()
    ruhe = entry.runtime_data
    with patch.object(
        hass.config_entries, "async_unload_platforms", return_value=False
    ):
        assert not await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.FAILED_UNLOAD
    assert ruhe.aktiv
    assert ruhe._gc in gc.callbacks
    await _vergehen(hass, freezer, WARTEN_NACH_START + 5)
    assert gc.get_freeze_count() > 0
    ruhe.beenden()
