"""The SonoffLAN Cloud Power Refresh integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import RefreshCoordinator
from .helpers import merged_settings

PLATFORMS = [Platform.BUTTON]


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[RefreshCoordinator]
) -> bool:
    """Set up SonoffLAN Cloud Power Refresh from a config entry."""
    settings = merged_settings(entry)
    coordinator = RefreshCoordinator(
        hass, settings["devices"], settings["period_min"], settings["window_sec"]
    )
    await coordinator.async_start()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ConfigEntry[RefreshCoordinator]
) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_stop()
    return unload_ok
