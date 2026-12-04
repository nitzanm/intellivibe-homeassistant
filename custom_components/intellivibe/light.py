"""Light platform for Pentair IntelliVibe zones."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from pyintellivibe import COLOR_SHOWS, IntelliVibeDevice, Light

from .const import (
    DOMAIN,
    OPTIMISTIC_TIMEOUT_SECONDS,
    RECONCILE_RETRY_SECONDS,
    WRITE_SETTLE_SECONDS,
)
from .coordinator import IntelliVibeConfigEntry, IntelliVibeCoordinator

_MISSING = object()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntelliVibeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one light entity per enabled zone, across all controllers."""
    coordinator = entry.runtime_data
    entities = [
        IntelliVibeLight(coordinator, device.device_id, light.zone)
        for device in coordinator.data.values()
        for light in device.lights
    ]
    async_add_entities(entities)


def _ha_to_device_brightness(value: int) -> int:
    return max(1, round(value / 255 * 100))


def _device_to_ha_brightness(value: int | None) -> int | None:
    if value is None:
        return None
    return round(value / 100 * 255)


class IntelliVibeLight(CoordinatorEntity[IntelliVibeCoordinator], LightEntity):
    """A single IntelliVibe light zone.

    Control is over the Pentair cloud, and a write takes a few seconds before a
    read reflects it. To avoid the UI flapping back to the old value, each command
    sets an *optimistic* override that the state properties return until a real
    poll (scheduled ``WRITE_SETTLE_SECONDS`` later) has had time to catch up.
    """

    _attr_has_entity_name = True
    _attr_name = None  # the device (zone) name is the entity name
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(COLOR_SHOWS.values())

    def __init__(
        self, coordinator: IntelliVibeCoordinator, device_id: str, zone: int
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._zone = zone
        self._attr_unique_id = f"{device_id}_zone{zone}"
        self._optimistic: dict[str, Any] | None = None
        self._optimistic_expiry = 0.0
        self._cancel_settle: CALLBACK_TYPE | None = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer="Pentair",
            model="IntelliVibe",
            name=self._device.name if self._device else device_id,
        )

    @property
    def _device(self) -> IntelliVibeDevice | None:
        return self.coordinator.data.get(self._device_id)

    @property
    def _light(self) -> Light | None:
        device = self._device
        if device is None:
            return None
        return next((light for light in device.lights if light.zone == self._zone), None)

    def _opt(self, key: str) -> Any:
        """Return the optimistic override for ``key`` while active, else ``_MISSING``."""
        if self._optimistic is not None and time.monotonic() < self._optimistic_expiry:
            return self._optimistic.get(key, _MISSING)
        return _MISSING

    @property
    def available(self) -> bool:
        return super().available and self._light is not None

    @property
    def name(self) -> str | None:  # type: ignore[override]
        light = self._light
        return light.name if light and light.name else f"Zone {self._zone}"

    @property
    def is_on(self) -> bool | None:
        if (value := self._opt("on")) is not _MISSING:
            return value
        return self._light.on if self._light else None

    @property
    def brightness(self) -> int | None:
        if (value := self._opt("brightness")) is not _MISSING:
            return value
        return _device_to_ha_brightness(self._light.brightness) if self._light else None

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        if (value := self._opt("rgb")) is not _MISSING:
            return value
        return self._light.rgb if self._light else None

    @property
    def effect(self) -> str | None:
        if (value := self._opt("effect")) is not _MISSING:
            return value
        return self._light.color_show_name if self._light else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, optionally setting brightness, colour, or a colour show."""
        call: dict[str, Any] = {"on": True}
        optimistic: dict[str, Any] = {"on": True}
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is not None:
            call["brightness"] = _ha_to_device_brightness(brightness)
            optimistic["brightness"] = brightness
        if (effect := kwargs.get(ATTR_EFFECT)) is not None:
            # A colour show and a single colour are mutually exclusive; the
            # library clears the colour when a show is set.
            call["color_show"] = effect
            optimistic["effect"] = effect
            optimistic["rgb"] = None
        elif (rgb := kwargs.get(ATTR_RGB_COLOR)) is not None:
            call["color"] = "#{:02x}{:02x}{:02x}".format(*rgb)
            optimistic["rgb"] = rgb
            optimistic["effect"] = None
        await self._async_write(call, optimistic)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._async_write({"on": False}, {"on": False})

    async def _async_write(self, call: dict[str, Any], optimistic: dict[str, Any]) -> None:
        # Show the commanded value immediately, and hold it until a real poll
        # (after the device has propagated) can confirm it.
        self._optimistic = optimistic
        self._optimistic_expiry = time.monotonic() + OPTIMISTIC_TIMEOUT_SECONDS
        self.async_write_ha_state()
        try:
            await self.coordinator.async_set_light(self._device_id, self._zone, **call)
        except Exception:
            # The write failed — drop the optimistic value so the UI reverts.
            self._clear_optimistic()
            self.async_write_ha_state()
            raise
        if self._cancel_settle is not None:
            self._cancel_settle()
        self._cancel_settle = async_call_later(
            self.hass, WRITE_SETTLE_SECONDS, self._async_settle
        )

    async def _async_settle(self, _now: Any) -> None:
        self._cancel_settle = None
        # Pull fresh data (the device has had time to propagate the write).
        await self.coordinator.async_request_refresh()
        # The cloud is eventually consistent: a read in the seconds after a write
        # can still return the pre-write value. If the fresh on/off state
        # disagrees with what we just commanded, treat it as lag — keep holding
        # the optimistic value and poll again, until a read confirms it or the
        # optimistic window expires. This stops a stale read from emitting a
        # phantom state change that a two-way sync automation would amplify into
        # a real, opposite command (the "flips back ~10s later" bug).
        intended_on = self._optimistic.get("on") if self._optimistic else None
        light = self._light
        if (
            intended_on is not None
            and light is not None
            and light.on != intended_on
            and time.monotonic() < self._optimistic_expiry
        ):
            self._cancel_settle = async_call_later(
                self.hass, RECONCILE_RETRY_SECONDS, self._async_settle
            )
            return
        # Confirmed, or the optimistic window expired (accept reality): drop the
        # override so the real value is shown. Interim polls do NOT clear it, so
        # an unrelated refresh mid-propagation can't flap.
        self._clear_optimistic()
        self.async_write_ha_state()

    @callback
    def _clear_optimistic(self) -> None:
        self._optimistic = None
        self._optimistic_expiry = 0.0

    async def async_will_remove_from_hass(self) -> None:
        if self._cancel_settle is not None:
            self._cancel_settle()
            self._cancel_settle = None
        await super().async_will_remove_from_hass()
