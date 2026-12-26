"""Einrichten über die Oberfläche."""

from unittest.mock import AsyncMock

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.speicher_ruhe.const import DOMAIN


async def test_nur_bestaetigen(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    """Formular ohne Felder, danach ist der Eintrag da."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert not result["data_schema"]

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Speicher-Ruhe"
    assert result["data"] == {}
    assert result["options"] == {}
    # Ein Eintrag reicht (single_config_entry), deshalb gibt es keine eindeutige ID.
    assert result["result"].unique_id is None
    assert len(mock_setup_entry.mock_calls) == 1


async def test_kein_zweiter_eintrag(
    hass: HomeAssistant, mock_setup_entry: AsyncMock, eintrag: MockConfigEntry
) -> None:
    """Home Assistant bricht ab, wenn es schon einen Eintrag gibt."""
    eintrag.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
    assert result["translation_domain"] == HOMEASSISTANT_DOMAIN
    assert hass.config_entries.async_entries(DOMAIN) == [eintrag]


async def test_zwei_offene_dialoge(
    hass: HomeAssistant, mock_setup_entry: AsyncMock
) -> None:
    """Auch zwei gleichzeitig offene Dialoge ergeben nur einen Eintrag."""
    erster, zweiter = [
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        for _ in range(2)
    ]
    await hass.config_entries.flow.async_configure(erster["flow_id"], {})
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert zweiter["type"] is FlowResultType.FORM
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
