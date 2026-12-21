"""Tests for the SonoffLAN Cloud Power Refresh coordinator."""

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.sonoff_power_refresh.const import (
    DEFAULT_PERIOD_MIN,
    SONOFF_DOMAIN,
)
from custom_components.sonoff_power_refresh.coordinator import (
    RefreshCoordinator,
    async_refresh_devices,
)


async def test_async_refresh_devices_sends_all_payloads(hass: HomeAssistant) -> None:
    """Every configured device gets one refresh command, in order."""
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")

    await async_refresh_devices(hass, ["111", "222"], 10)

    assert [call.data for call in calls] == [
        {"device": "111", "mode": "api", "uiActive": 10},
        {"device": "222", "mode": "api", "uiActive": 10},
    ]


async def test_async_refresh_devices_missing_service_raises(
    hass: HomeAssistant,
) -> None:
    """A missing sonoff.send_command service raises HomeAssistantError."""
    with pytest.raises(HomeAssistantError):
        await async_refresh_devices(hass, ["111"], 10)


async def test_async_refresh_device_sends_single_payload(hass: HomeAssistant) -> None:
    """Manual per-device refresh sends exactly one command."""
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")
    coordinator = RefreshCoordinator(
        hass, ["111", "222"], DEFAULT_PERIOD_MIN, window_sec=10
    )

    await coordinator.async_refresh_device("111")

    assert [call.data for call in calls] == [
        {"device": "111", "mode": "api", "uiActive": 10}
    ]


async def test_start_schedules_immediate_then_periodic_refresh(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """async_start fires one refresh now and another after period_min minutes."""
    # async_block_till_done() does not wait for the timer-path refresh to
    # finish its real inter-device sleep, so remove the delay for this test.
    monkeypatch.setattr(
        "custom_components.sonoff_power_refresh.coordinator.DEVICE_DELAY_SEC", 0
    )
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")
    coordinator = RefreshCoordinator(
        hass, ["111", "222"], DEFAULT_PERIOD_MIN, window_sec=10
    )

    await coordinator.async_start()
    await hass.async_block_till_done()
    assert [call.data for call in calls] == [
        {"device": "111", "mode": "api", "uiActive": 10},
        {"device": "222", "mode": "api", "uiActive": 10},
    ]

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15))
    await hass.async_block_till_done()
    assert len(calls) == 4

    await coordinator.async_stop()
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15))
    await hass.async_block_till_done()
    assert len(calls) == 4
