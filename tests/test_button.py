"""Tests for the SonoffLAN Cloud Power Refresh buttons."""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.sonoff_power_refresh.const import DOMAIN, SONOFF_DOMAIN

DEVICE_ID_1 = "1111111111"
DEVICE_ID_2 = "2222222222"

ENTRY_DATA = {
    "devices": [DEVICE_ID_1, DEVICE_ID_2],
    "period_min": 15,
    "window_sec": 10,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations for every test in this module."""
    yield


async def _setup_entry_with_devices(hass: HomeAssistant):
    """Register two SonoffLAN devices and set up a config entry for them."""
    calls = async_mock_service(hass, SONOFF_DOMAIN, "send_command")
    sonoff_entry = MockConfigEntry(domain=SONOFF_DOMAIN)
    sonoff_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=sonoff_entry.entry_id,
        identifiers={(SONOFF_DOMAIN, DEVICE_ID_1)},
        name="Living Room Plug",
    )
    device_registry.async_get_or_create(
        config_entry_id=sonoff_entry.entry_id,
        identifiers={(SONOFF_DOMAIN, DEVICE_ID_2)},
        name="Bedroom Plug",
    )
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, calls


def _entry_entities(hass: HomeAssistant, entry: MockConfigEntry) -> list:
    """Return the entity registry entries created for the config entry."""
    entity_registry = er.async_get(hass)
    return er.async_entries_for_config_entry(entity_registry, entry.entry_id)


async def test_two_buttons_with_stable_unique_ids(hass: HomeAssistant) -> None:
    """One button per configured device with <entry_id>_<deviceid> unique IDs."""
    entry, _ = await _setup_entry_with_devices(hass)

    unique_ids = sorted(e.unique_id for e in _entry_entities(hass, entry))
    assert unique_ids == sorted(
        [f"{entry.entry_id}_{DEVICE_ID_1}", f"{entry.entry_id}_{DEVICE_ID_2}"]
    )


async def test_button_names_and_shared_device(hass: HomeAssistant) -> None:
    """Friendly names contain the device names; buttons share one device."""
    entry, _ = await _setup_entry_with_devices(hass)

    entities = _entry_entities(hass, entry)
    assert sorted(e.original_name for e in entities) == sorted(
        ["Refresh: Living Room Plug", "Refresh: Bedroom Plug"]
    )

    device_registry = dr.async_get(hass)
    device_ids = {e.device_id for e in entities}
    assert len(device_ids) == 1
    device = device_registry.async_get(device_ids.pop())
    assert device.identifiers == {(DOMAIN, entry.entry_id)}
    assert device.name == "SonoffLAN Cloud Power Refresh"

    # The state machine exposes the same friendly names.
    for entity in entities:
        state = hass.states.get(entity.entity_id)
        assert state is not None
        assert "Refresh: " in state.attributes["friendly_name"]


async def test_pressing_button_sends_one_refresh_command(
    hass: HomeAssistant,
) -> None:
    """Pressing a button calls sonoff.send_command once with the payload."""
    entry, calls = await _setup_entry_with_devices(hass)
    assert len(calls) == 2  # immediate refresh of both devices on setup

    target = next(
        e
        for e in _entry_entities(hass, entry)
        if e.unique_id == f"{entry.entry_id}_{DEVICE_ID_1}"
    )

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": target.entity_id},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert len(calls) == 3
    assert calls[-1].data == {"device": DEVICE_ID_1, "mode": "api", "uiActive": 10}
