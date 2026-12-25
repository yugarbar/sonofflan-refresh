"""Refresh coordinator for the SonoffLAN Cloud Power Refresh integration."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval

from .const import SONOFF_DOMAIN

# eWeLink's cloud API enforces a minimum interval between send_command calls.
DEVICE_DELAY_SEC = 0.6

_LOGGER = logging.getLogger(__name__)


async def _async_send_refresh(
    hass: HomeAssistant, device_id: str, window_sec: int
) -> None:
    """Send a single cloud refresh command for one device."""
    if not hass.services.has_service(SONOFF_DOMAIN, "send_command"):
        raise HomeAssistantError(
            f"Service {SONOFF_DOMAIN}.send_command is not available; "
            "the SonoffLAN integration must be loaded first"
        )
    await hass.services.async_call(
        SONOFF_DOMAIN,
        "send_command",
        {"device": device_id, "mode": "api", "uiActive": window_sec},
        blocking=True,
    )


async def async_refresh_devices(
    hass: HomeAssistant, devices: Sequence[str], window_sec: int
) -> None:
    """Refresh every device, spacing calls by the eWeLink minimum interval."""
    for index, device_id in enumerate(devices):
        if index:
            await asyncio.sleep(DEVICE_DELAY_SEC)
        await _async_send_refresh(hass, device_id, window_sec)


class RefreshCoordinator:
    """Periodically refresh the configured devices via SonoffLAN."""

    def __init__(
        self,
        hass: HomeAssistant,
        devices: Sequence[str],
        period_min: int,
        window_sec: int,
    ) -> None:
        """Store settings and prepare timer and task handles."""
        self.hass = hass
        self.devices = list(devices)
        self.period_min = period_min
        self.window_sec = window_sec
        self._unsub_timer: Callable[[], None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None

    async def async_start(self) -> None:
        """Start periodic refreshes, with the first pass immediately."""
        if self._unsub_timer is not None:
            return
        self._unsub_timer = async_track_time_interval(
            self.hass,
            self._async_timer_refresh,
            timedelta(minutes=self.period_min),
        )
        self._refresh_task = self.hass.async_create_task(self.async_refresh())

    async def async_stop(self) -> None:
        """Cancel the periodic timer and any in-flight refresh task."""
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        if self._refresh_task is not None:
            if not self._refresh_task.done():
                self._refresh_task.cancel()
            self._refresh_task = None

    async def async_refresh(self) -> None:
        """Refresh all configured devices.

        Runs as a background task, so a missing sonoff service (e.g. the
        SonoffLAN integration not loaded yet) is logged instead of raising
        an unretrieved task exception.
        """
        try:
            await async_refresh_devices(self.hass, self.devices, self.window_sec)
        except HomeAssistantError as err:
            _LOGGER.warning("Scheduled refresh failed: %s", err)

    async def async_refresh_device(self, device_id: str) -> None:
        """Refresh a single device."""
        await _async_send_refresh(self.hass, device_id, self.window_sec)

    async def _async_timer_refresh(self, now: datetime) -> None:
        """Handle a periodic timer tick."""
        await self.async_refresh()
