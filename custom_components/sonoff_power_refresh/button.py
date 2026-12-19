"""Manual refresh buttons for the SonoffLAN Cloud Power Refresh integration."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import RefreshCoordinator
from .helpers import build_sonoff_device_options, merged_settings


class SonoffRefreshButton(ButtonEntity):
    """Button that triggers one cloud refresh for a single SonoffLAN device."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:cloud-refresh"

    def __init__(
        self,
        coordinator: RefreshCoordinator,
        entry: ConfigEntry[RefreshCoordinator],
        device_id: str,
        device_name: str,
    ) -> None:
        """Initialize the refresh button for one device."""
        self._coordinator = coordinator
        self._device_id = device_id
        self._attr_unique_id = f"{entry.entry_id}_{device_id}"
        self._attr_name = f"Refresh: {device_name}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="SonoffLAN Cloud Power Refresh",
        )

    async def async_press(self) -> None:
        """Send one cloud refresh command for this device."""
        await self._coordinator.async_refresh_device(self._device_id)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[RefreshCoordinator],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one refresh button per configured device."""
    coordinator = entry.runtime_data
    registry = dr.async_get(hass)
    names = {
        option["value"]: option["label"]
        for option in build_sonoff_device_options(registry.devices.values())
    }
    async_add_entities(
        SonoffRefreshButton(
            coordinator,
            entry,
            device_id,
            names.get(device_id, device_id),
        )
        for device_id in merged_settings(entry)["devices"]
    )
