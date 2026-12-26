"""Speicher-Ruhe: ein Eintrag ohne Eingaben (nur bestätigen).

Einen zweiten Eintrag verhindert "single_config_entry" im Manifest.
"""

from typing import Any, override

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class RuheFlow(ConfigFlow, domain=DOMAIN):
    """Einrichten über die Oberfläche."""

    VERSION = 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Nur bestätigen lassen, es gibt nichts einzugeben."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Speicher-Ruhe", data={})
