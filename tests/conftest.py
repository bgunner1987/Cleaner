"""Gemeinsames für die Tests mit echtem Home Assistant."""

from collections.abc import AsyncGenerator, Awaitable, Callable, Generator
import gc
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.speicher_ruhe.const import DOMAIN

type Einrichten = Callable[[], Awaitable[MockConfigEntry]]


@pytest.fixture(autouse=True)
def gc_bleibt_wie_vorher() -> Generator[None]:
    """Prüft nach jedem Test, dass die Speicherbereinigung des Testlaufs unverändert ist.

    pytest-homeassistant friert selbst vor jeder Testdatei ein. Für den Test wird das
    aufgetaut und danach wiederhergestellt.
    """
    eingefroren = gc.get_freeze_count()
    gc.unfreeze()
    horcher, schwellen, an = list(gc.callbacks), gc.get_threshold(), gc.isenabled()
    yield
    nachher = list(gc.callbacks), gc.get_threshold(), gc.isenabled()
    rest = gc.get_freeze_count()
    gc.callbacks[:] = horcher
    gc.set_threshold(*schwellen)
    gc.unfreeze()
    gc.collect()
    if eingefroren:
        gc.freeze()
    assert nachher == (horcher, schwellen, an)
    assert rest == 0


@pytest.fixture(autouse=True)
def eigene_integrationen(enable_custom_integrations: None) -> None:
    """custom_components laden."""


@pytest.fixture
def eintrag() -> MockConfigEntry:
    """Eintrag, wie ihn Version 1.0.0 angelegt hat."""
    return MockConfigEntry(domain=DOMAIN, title="Speicher-Ruhe", data={})


@pytest.fixture
async def einrichten(
    hass: HomeAssistant, eintrag: MockConfigEntry
) -> AsyncGenerator[Einrichten]:
    """Richtet den Eintrag über Home Assistant ein und entlädt ihn nach dem Test."""

    async def _einrichten() -> MockConfigEntry:
        eintrag.add_to_hass(hass)
        assert await hass.config_entries.async_setup(eintrag.entry_id)
        await hass.async_block_till_done()
        assert eintrag.state is ConfigEntryState.LOADED
        return eintrag

    yield _einrichten
    if eintrag.state is ConfigEntryState.LOADED:
        assert await hass.config_entries.async_unload(eintrag.entry_id)
        await hass.async_block_till_done()


@pytest.fixture
def mock_setup_entry() -> Generator[None]:
    """Nur den Dialog testen, nicht wirklich einrichten."""
    with patch(
        "custom_components.speicher_ruhe.async_setup_entry", return_value=True
    ) as mock:
        yield mock
