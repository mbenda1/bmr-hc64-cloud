from __future__ import annotations

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature
from homeassistant.components.climate.const import HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_MODES, DATA_ROOMS, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        BMRClimate(coordinator, room)
        for room in coordinator.data.get(DATA_ROOMS, [])
        if room.get("name")
    )


class BMRClimate(CoordinatorEntity, ClimateEntity):
    """BMR room control using the normal Home Assistant climate card."""

    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
    )
    _attr_min_temp = 5.0
    _attr_max_temp = 35.0
    _attr_target_temperature_step = 0.5
    _attr_icon = "mdi:radiator"

    def __init__(self, coordinator, room):
        super().__init__(coordinator)
        self.room_id = int(room["room"])
        self._attr_unique_id = f"bmr_hc64_cloud_climate_{self.room_id}"
        self._attr_name = f"BMR {room['name']}"

    @property
    def device_info(self):
        room = self.room_data
        return {
            "identifiers": {(DOMAIN, f"room_{self.room_id}")},
            "name": f"BMR – Okruh {self.room_id:02d} – {room.get('name', '')}".strip(" –"),
            "manufacturer": "BMR",
            "model": "HC64",
            "via_device": (DOMAIN, "hc64"),
        }

    @property
    def room_data(self):
        return next(
            (
                room
                for room in self.coordinator.data.get(DATA_ROOMS, [])
                if room.get("room") == self.room_id
            ),
            {},
        )

    @property
    def native_current_temperature(self):
        return self.room_data.get("current_temperature")

    @property
    def native_target_temperature(self):
        return self.room_data.get("target_temperature")

    @property
    def hvac_mode(self):
        return HVACMode.HEAT

    @property
    def preset_modes(self):
        return list(self.coordinator.data.get(DATA_MODES, []))

    @property
    def preset_mode(self):
        return self.room_data.get("mode_name")

    @property
    def extra_state_attributes(self):
        room = self.room_data
        return {
            "room": self.room_id,
            "mode_temperature": room.get("mode_temperature"),
            "manual_offset": room.get("user_offset"),
            "raw_target_temperature": room.get("raw_target_temperature"),
            "bmr_mode_index": room.get("mode_index"),
            "bmr_mode": room.get("mode_name"),
            "bmr_mode_number": room.get("mode_number"),
            "bmr_mode_index": room.get("mode_index"),
            "bmr_mode_count": len(self.coordinator.data.get(DATA_MODES, [])),
            "raw_room_settings": room.get("raw_settings"),
            "status": room.get("status"),
            "heating": room.get("heating"),
            "window_heating": room.get("window_heating"),
            "card": room.get("card"),
            "warning": room.get("warning"),
            "low_mode": room.get("low_mode"),
            "summer_mode": room.get("summer_mode"),
            "cooling": room.get("cooling"),
        }

    async def async_set_temperature(self, **kwargs):
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is not None:
            await self.coordinator.async_set_temperature(
                self.room_id,
                float(temperature),
            )

    async def async_set_preset_mode(self, preset_mode: str):
        modes = self.coordinator.data.get(DATA_MODES, [])
        if preset_mode not in modes:
            raise ValueError(f"Neznámý BMR režim: {preset_mode}")

        mode_index = modes.index(preset_mode)
        await self.coordinator.async_set_room_mode(
            self.room_id,
            mode_index,
        )
