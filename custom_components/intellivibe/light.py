"""Light platform for Pentair IntelliVibe zones."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from pyintellivibe import COLOR_SHOWS, IntelliVibeDevice, Light

from .const import DOMAIN, WRITE_SETTLE_SECONDS
from .coordinator import IntelliVibeConfigEntry, IntelliVibeCoordinator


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
    """A single IntelliVibe light zone."""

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

    @property
    def available(self) -> bool:
        return super().available and self._light is not None

    @property
    def name(self) -> str | None:  # type: ignore[override]
        light = self._light
        return light.name if light and light.name else f"Zone {self._zone}"

    @property
    def is_on(self) -> bool | None:
        return self._light.on if self._light else None

    @property
    def brightness(self) -> int | None:
        return _device_to_ha_brightness(self._light.brightness) if self._light else None

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        return self._light.rgb if self._light else None

    @property
    def effect(self) -> str | None:
        return self._light.color_show_name if self._light else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, optionally setting brightness, colour, or a colour show."""
        call: dict[str, Any] = {"on": True}
        if (brightness := kwargs.get(ATTR_BRIGHTNESS)) is not None:
            call["brightness"] = _ha_to_device_brightness(brightness)
        if (effect := kwargs.get(ATTR_EFFECT)) is not None:
            # A colour show and a single colour are mutually exclusive; the
            # library clears the colour when a show is set.
            call["color_show"] = effect
        elif (rgb := kwargs.get(ATTR_RGB_COLOR)) is not None:
            call["color"] = "#{:02x}{:02x}{:02x}".format(*rgb)
        await self._async_write(call)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._async_write({"on": False})

    async def _async_write(self, call: dict[str, Any]) -> None:
        await self.hass.async_add_executor_job(
            lambda: self.coordinator.client.set_light(self._device_id, self._zone, **call)
        )
        # Writes take a few seconds to propagate; refresh shortly after.
        async_call_later(
            self.hass, WRITE_SETTLE_SECONDS, self._delayed_refresh
        )

    @callback
    def _delayed_refresh(self, _now: Any) -> None:
        self.hass.async_create_task(self.coordinator.async_request_refresh())
