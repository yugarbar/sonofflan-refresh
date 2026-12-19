"""Tests for SonoffLAN Cloud Power Refresh setup and unload."""

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.sonoff_power_refresh.const import (
    DEFAULT_PERIOD_MIN,
    DEFAULT_WINDOW_SEC,
    DOMAIN,
    SONOFF_DOMAIN,
)
from custom_components.sonoff_power_refresh.coordinator import RefreshCoordinator

DEVICE_ID = "1234567890"

ENTRY_DATA = {"devices": [DEVICE_ID], "period_min": 15, "window_sec": 10}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations for every test in this module."""
    yield


async def test_setup_entry_stores_started_coordinator(hass: HomeAssistant) -> None:
    """Setup stores a RefreshCoordinator built from merged settings."""
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = entry.runtime_data
    assert isinstance(coordinator, RefreshCoordinator)
    assert coordinator.devices == [DEVICE_ID]
    assert coordinator.period_min == DEFAULT_PERIOD_MIN
    assert coordinator.window_sec == DEFAULT_WINDOW_SEC
    # The coordinator starts immediately, refreshing all devices once.
    assert [call.data for call in calls] == [
        {"device": DEVICE_ID, "mode": "api", "uiActive": DEFAULT_WINDOW_SEC}
    ]


async def test_unload_entry_cancels_timer(hass: HomeAssistant) -> None:
    """Unloading stops the periodic timer without errors."""
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls) == 1

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15))
    await hass.async_block_till_done()
    assert len(calls) == 1
