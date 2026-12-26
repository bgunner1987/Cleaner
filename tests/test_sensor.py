"""Der Sensor in echtem Home Assistant."""

from datetime import timedelta
import time

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.speicher_ruhe.const import DOMAIN

from .conftest import Einrichten

DEUTSCH = "sensor.speicher_ruhe_langste_pause"
UNIQUE_ID = "speicher_ruhe_laengste_pause"


@pytest.fixture(autouse=True)
def sprache(hass: HomeAssistant) -> None:
    """Home Assistant auf Deutsch."""
    hass.config.language = "de"


async def test_werte_gleich_nach_dem_einrichten(
    hass: HomeAssistant,
    einrichten: Einrichten,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Name, entity_id, Klassen, Gerät und ein Wert ohne eine Minute Wartezeit."""
    entry = await einrichten()
    state = hass.states.get(DEUTSCH)
    assert float(state.state) >= 0
    assert dict(state.attributes) | {"laeufe_letzte_stunde": 0} == {
        "state_class": "measurement",
        "laeufe_letzte_stunde": 0,
        "eingefrorene_objekte": 0,
        "eingefroren_um": None,
        "aufraeumen_dauerte_s": None,
        "unit_of_measurement": "s",
        "device_class": "duration",
        "friendly_name": "Speicher-Ruhe Längste Pause",
    }
    eintrag = entity_registry.async_get(DEUTSCH)
    assert eintrag.unique_id == UNIQUE_ID
    assert eintrag.entity_category is EntityCategory.DIAGNOSTIC
    geraet = device_registry.async_get(eintrag.device_id)
    assert geraet.identifiers == {(DOMAIN, entry.entry_id)}
    assert geraet.name == "Speicher-Ruhe"
    assert geraet.entry_type is dr.DeviceEntryType.SERVICE
    assert geraet.sw_version == "1.1.0"


async def test_vorhandener_sensor_bleibt(
    hass: HomeAssistant,
    eintrag: MockConfigEntry,
    einrichten: Einrichten,
    entity_registry: er.EntityRegistry,
) -> None:
    """Wer von 1.0.0 kommt, behält entity_id und eigenen Namen, auch auf Englisch."""
    hass.config.language = "en"
    eintrag.add_to_hass(hass)
    alt = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        UNIQUE_ID,
        config_entry=eintrag,
        object_id_base="Speicher-Ruhe längste Pause",
        original_name="Speicher-Ruhe längste Pause",
    )
    assert alt.entity_id == DEUTSCH
    entity_registry.async_update_entity(DEUTSCH, name="Mein Name")

    await einrichten()
    neu = entity_registry.async_get(DEUTSCH)
    assert neu.id == alt.id
    assert neu.name == "Mein Name"
    assert hass.states.async_entity_ids("sensor") == [DEUTSCH]


async def test_nach_dem_einfrieren_sofort_aktuell(
    hass: HomeAssistant, einrichten: Einrichten
) -> None:
    """Der Sensor zeigt das Einfrieren sofort, nicht erst bei der nächsten Abfrage."""
    entry = await einrichten()
    entry.runtime_data.einfrieren("Test")
    state = hass.states.get(DEUTSCH)
    assert (
        state.attributes["eingefrorene_objekte"] == entry.runtime_data.eingefroren > 0
    )
    assert (
        state.attributes["eingefroren_um"]
        == entry.runtime_data.eingefroren_um.isoformat()
    )
    assert state.attributes["aufraeumen_dauerte_s"] >= 0
    assert state.attributes["laeufe_letzte_stunde"] >= 1


async def test_fenster_wandert_jede_minute(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, einrichten: Einrichten
) -> None:
    """Der Wert folgt den Läufen der letzten Stunde, abgefragt einmal pro Minute."""
    entry = await einrichten()
    entry.runtime_data.laeufe.append((time.monotonic(), 1.754))
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(DEUTSCH).state == "1.75"

    freezer.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert float(hass.states.get(DEUTSCH).state) < 1.75


async def test_umbenennen_ohne_neu_anlegen(
    hass: HomeAssistant, einrichten: Einrichten, entity_registry: er.EntityRegistry
) -> None:
    """Nach dem Ändern der entity_id kommen neue Werte unter dem neuen Namen an."""
    entry = await einrichten()
    horcher = list(entry.runtime_data._horcher)
    entity_registry.async_update_entity(DEUTSCH, new_entity_id="sensor.pause")
    await hass.async_block_till_done()
    assert entry.runtime_data._horcher == horcher
    assert hass.states.get(DEUTSCH) is None
    entry.runtime_data.einfrieren("Test")
    assert hass.states.get("sensor.pause").attributes["eingefrorene_objekte"] > 0
