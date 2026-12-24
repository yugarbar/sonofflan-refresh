"""Tests for the SonoffLAN Cloud Power Refresh config and options flows."""

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sonoff_power_refresh.const import DOMAIN, SONOFF_DOMAIN

DEVICE_ID = "1234567890"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations for every test in this module."""
    yield


async def _add_sonoff_device(hass: HomeAssistant) -> None:
    """Register a SonoffLAN device in the device registry."""
    sonoff_entry = MockConfigEntry(domain=SONOFF_DOMAIN)
    sonoff_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=sonoff_entry.entry_id,
        identifiers={(SONOFF_DOMAIN, DEVICE_ID)},
        name="Sonoff Plug",
    )


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    """A valid user submission creates a config entry with the expected data."""
    await _add_sonoff_device(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"devices": [DEVICE_ID], "period_min": 15, "window_sec": 10},
    )
    await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "devices": ["1234567890"],
        "period_min": 15,
        "window_sec": 10,
    }


async def test_user_flow_aborts_without_sonoff_devices(
    hass: HomeAssistant,
) -> None:
    """With no SonoffLAN devices registered, the user flow aborts."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "no_sonoff_devices"


async def test_user_flow_rejects_empty_devices(hass: HomeAssistant) -> None:
    """Submitting no devices re-shows the form with the no_devices error."""
    await _add_sonoff_device(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"devices": [], "period_min": 15, "window_sec": 10},
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "no_devices"}


async def test_options_flow_updates_entry(hass: HomeAssistant) -> None:
    """Submitting options updates the entry options."""
    await _add_sonoff_device(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"devices": [DEVICE_ID], "period_min": 15, "window_sec": 10},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"devices": [DEVICE_ID], "period_min": 20, "window_sec": 10},
    )
    await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "devices": ["1234567890"],
        "period_min": 20,
        "window_sec": 10,
    }
    assert entry.options == {
        "devices": ["1234567890"],
        "period_min": 20,
        "window_sec": 10,
    }
