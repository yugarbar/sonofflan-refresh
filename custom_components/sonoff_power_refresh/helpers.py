"""Helpers for Sonoff device options and refresh settings."""

from collections.abc import Iterable, Mapping
from typing import Any

from .const import (
    CONF_DEVICES,
    CONF_PERIOD_MIN,
    CONF_WINDOW_SEC,
    DEFAULT_PERIOD_MIN,
    DEFAULT_WINDOW_SEC,
    SONOFF_DOMAIN,
)


def build_sonoff_device_options(devices: Iterable[Any]) -> list[dict[str, str]]:
    """Build select options for the devices registered by SonoffLAN."""
    options: list[dict[str, str]] = []
    for device in devices:
        for domain, deviceid in device.identifiers:
            if domain != SONOFF_DOMAIN:
                continue
            label = (
                getattr(device, "name_by_user", None)
                or getattr(device, "name", None)
                or deviceid
            )
            options.append({"value": deviceid, "label": label})
            break
    options.sort(key=lambda option: option["label"].lower())
    return options


def validate_refresh_settings(data: Mapping[str, Any]) -> dict[str, str]:
    """Validate refresh settings, returning flow errors or an empty dict."""
    if not data.get(CONF_DEVICES):
        return {"base": "no_devices"}
    period_min = data.get(CONF_PERIOD_MIN, DEFAULT_PERIOD_MIN)
    window_sec = data.get(CONF_WINDOW_SEC, DEFAULT_WINDOW_SEC)
    if period_min < 1:
        return {"base": "period_too_short"}
    if window_sec < 1:
        return {"base": "window_too_short"}
    if period_min * 60 < window_sec:
        return {"base": "period_too_short"}
    return {}


def merged_settings(entry: Any) -> dict[str, Any]:
    """Merge entry options over entry data over defaults."""
    merged: dict[str, Any] = {}
    for key, default in (
        (CONF_DEVICES, []),
        (CONF_PERIOD_MIN, DEFAULT_PERIOD_MIN),
        (CONF_WINDOW_SEC, DEFAULT_WINDOW_SEC),
    ):
        if key in entry.options:
            merged[key] = entry.options[key]
        elif key in entry.data:
            merged[key] = entry.data[key]
        else:
            merged[key] = default
    return merged
