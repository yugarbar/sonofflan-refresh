"""Config and options flow for the SonoffLAN Cloud Power Refresh integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import selector

from .const import (
    CONF_DEVICES,
    CONF_PERIOD_MIN,
    CONF_WINDOW_SEC,
    DEFAULT_PERIOD_MIN,
    DEFAULT_WINDOW_SEC,
    DOMAIN,
)
from .helpers import (
    build_sonoff_device_options,
    merged_settings,
    validate_refresh_settings,
)


async def _async_sonoff_device_options(hass: HomeAssistant) -> list[dict[str, str]]:
    """Build select options for the devices registered by SonoffLAN."""
    registry = dr.async_get(hass)
    return build_sonoff_device_options(registry.devices.values())


def _build_form_schema(
    device_options: list[dict[str, str]], defaults: dict[str, Any]
) -> vol.Schema:
    """Build the shared user/options form with prefill defaults."""
    return vol.Schema(
        {
            vol.Required(CONF_DEVICES, default=defaults.get(CONF_DEVICES, [])): (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=device_options, multiple=True
                    )
                )
            ),
            vol.Required(
                CONF_PERIOD_MIN,
                default=defaults.get(CONF_PERIOD_MIN, DEFAULT_PERIOD_MIN),
            ): vol.All(
                selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, step=1, mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Coerce(int),
            ),
            vol.Required(
                CONF_WINDOW_SEC,
                default=defaults.get(CONF_WINDOW_SEC, DEFAULT_WINDOW_SEC),
            ): vol.All(
                selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, step=1, mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Coerce(int),
            ),
        }
    )


class SonoffPowerRefreshConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration of SonoffLAN Cloud Power Refresh."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the user step."""
        device_options = await _async_sonoff_device_options(self.hass)
        if not device_options:
            return self.async_abort(reason="no_sonoff_devices")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = validate_refresh_settings(user_input)
            if not errors:
                return self.async_create_entry(
                    title="SonoffLAN Cloud Power Refresh", data=user_input
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_build_form_schema(
                device_options, user_input if errors else {}
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> SonoffPowerRefreshOptionsFlow:
        """Create the options flow handler."""
        return SonoffPowerRefreshOptionsFlow()


class SonoffPowerRefreshOptionsFlow(config_entries.OptionsFlowWithReload):
    """Handle options for an existing SonoffLAN Cloud Power Refresh entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage the options."""
        device_options = await _async_sonoff_device_options(self.hass)
        if not device_options:
            return self.async_abort(reason="no_sonoff_devices")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = validate_refresh_settings(user_input)
            if not errors:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_form_schema(
                device_options,
                user_input if errors else merged_settings(self.config_entry),
            ),
            errors=errors,
        )
