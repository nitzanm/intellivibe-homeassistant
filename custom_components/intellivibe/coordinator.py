"""Data update coordinator for Pentair IntelliVibe."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pyintellivibe import (
    IntelliVibeApiError,
    IntelliVibeAuthError,
    IntelliVibeClient,
    IntelliVibeDevice,
)

from .const import DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

# Plain alias (valid on 3.10+); HA runs 3.12+ where a PEP 695 `type` statement
# would also work, but this keeps one ruff target across the repo.
IntelliVibeConfigEntry = ConfigEntry["IntelliVibeCoordinator"]


class IntelliVibeCoordinator(DataUpdateCoordinator[dict[str, IntelliVibeDevice]]):
    """Polls all IntelliVibe controllers on the account, keyed by device_id."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: IntelliVibeConfigEntry,
        client: IntelliVibeClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        # All cloud calls share one pypentair account object (tokens, SigV4
        # signer, refresh). Serialise them so concurrent writes can't reach the
        # cloud out of order (which made rapid colour changes land on the wrong
        # value) and a poll can't race a write's token refresh.
        self._api_lock = asyncio.Lock()

    async def _async_update_data(self) -> dict[str, IntelliVibeDevice]:
        try:
            async with self._api_lock:
                devices = await self.hass.async_add_executor_job(self.client.get_devices)
        except IntelliVibeAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except IntelliVibeApiError as err:
            raise UpdateFailed(str(err)) from err
        return {device.device_id: device for device in devices}

    async def async_set_light(self, device_id: str, zone: int, **call: Any) -> Any:
        """Write one zone's state, serialised against all other cloud calls."""
        async with self._api_lock:
            return await self.hass.async_add_executor_job(
                lambda: self.client.set_light(device_id, zone, **call)
            )
