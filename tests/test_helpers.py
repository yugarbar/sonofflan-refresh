from types import SimpleNamespace

from custom_components.sonoff_power_refresh.helpers import (
    build_sonoff_device_options,
    merged_settings,
    validate_refresh_settings,
)


def test_build_sonoff_device_options_filters_and_sorts():
    devices = [
        SimpleNamespace(identifiers={("other", "x")}, name="Ignored"),
        SimpleNamespace(identifiers={("sonoff", "222")}, name="Plug B"),
        SimpleNamespace(identifiers={("sonoff", "111")}, name_by_user="Plug A"),
    ]
    options = build_sonoff_device_options(devices)
    assert options == [
        {"value": "111", "label": "Plug A"},
        {"value": "222", "label": "Plug B"},
    ]


def test_validate_refresh_settings_rejects_bad_values():
    assert validate_refresh_settings({"devices": [], "period_min": 15, "window_sec": 10}) == {"base": "no_devices"}
    assert validate_refresh_settings({"devices": ["111"], "period_min": 1, "window_sec": 120}) == {"base": "period_too_short"}


def test_merged_settings_prefers_options():
    entry = SimpleNamespace(
        data={"devices": ["111"], "period_min": 30, "window_sec": 20},
        options={"period_min": 45},
    )
    assert merged_settings(entry) == {"devices": ["111"], "period_min": 45, "window_sec": 20}
