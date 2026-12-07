from __future__ import annotations

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature
from homeassistant.components.climate.const import HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_MODES, DATA_ROOMS, DOMAIN

BOILER_ROOM = 3
BOILER_MODE_ON_INDEX = 3   # BMR mode 04 = 60 °C
BOILER_MODE_OFF_INDEX = 2  # BMR mode 03 = 10 °C
BOILER_TARGET_ON = 60.0
BOILER_TARGET_OFF = 10.0


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        BMRClimate(coordinator, room)
        for room in coordinator.data[DATA_ROOMS]
        if "name" in room
    ])


class BMRClimate(CoordinatorEntity, ClimateEntity):
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
    )
    _attr_min_temp = 5
    _attr_max_temp = 35
    _attr_target_temperature_step = 0.5
    _attr_icon = "mdi:radiator"

    def __init__(self, coordinator, room):
        super().__init__(coordinator)
        self.room = room["room"]
        self._attr_unique_id = f"bmr_hc64_cloud_room_{self.room}"
        self._attr_name = f"BMR {room['name']}"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "hc64")},
            "name": "BMR HC64",
            "manufacturer": "BMR",
            "model": "HC64",
        }

    @property
    def room_data(self):
        return next(
            (r for r in self.coordinator.data[DATA_ROOMS]
             if r.get("room") == self.room),
            {},
        )

    @property
    def min_temp(self):
        if self.room == BOILER_ROOM:
            return BOILER_TARGET_OFF
        return self._attr_min_temp

    @property
    def max_temp(self):
        if self.room == BOILER_ROOM:
            return BOILER_TARGET_ON
        return self._attr_max_temp

    @property
    def target_temperature_step(self):
        if self.room == BOILER_ROOM:
            return 1.0
        return self._attr_target_temperature_step

    @property
    def native_current_temperature(self):
        return self.room_data.get("current_temperature")

    @property
    def native_target_temperature(self):
        return self.room_data.get("target_temperature")

    @property
    def hvac_mode(self):
        room = self.room_data

        # For the boiler circuit, HEAT/OFF represents the assigned BMR
        # temperature mode, not the instantaneous relay state. This is what
        # makes the climate card show the real ON/OFF state after a restart.
        if self.room == BOILER_ROOM:
            mode_index = room.get("mode_index")
            if mode_index == BOILER_MODE_ON_INDEX:
                return HVACMode.HEAT
            if mode_index == BOILER_MODE_OFF_INDEX:
                return HVACMode.OFF

            # Fallback to the target temperature if the mode index is not
            # available yet. /wholeRoom provides this value on every poll.
            try:
                target = float(room.get("target_temperature"))
            except (TypeError, ValueError):
                target = None

            if target is not None:
                if abs(target - BOILER_TARGET_ON) < 0.1:
                    return HVACMode.HEAT
                if abs(target - BOILER_TARGET_OFF) < 0.1:
                    return HVACMode.OFF

            return HVACMode.OFF

        return HVACMode.HEAT if room.get("heating") else HVACMode.OFF

    @property
    def preset_modes(self):
        """BMR HC64 režimy jako předvolby přímo v climate entitě."""
        return list(self.coordinator.data.get(DATA_MODES, []))

    @property
    def preset_mode(self):
        """Aktuální BMR režim této konkrétní místnosti."""
        room = self.room_data
        return room.get("mode_name")

    @property
    def extra_state_attributes(self):
        room = self.room_data
        return {
            "room": self.room,
            "mode_temperature": room.get("mode_temperature"),
            "manual_offset": room.get("user_offset"),
            "raw_target_temperature": room.get("raw_target_temperature"),
            "bmr_mode_index": room.get("mode_index"),
            "bmr_mode": room.get("mode_name"),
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
                self.room,
                float(temperature),
            )

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode not in (HVACMode.HEAT, HVACMode.OFF):
            return

        if self.room == BOILER_ROOM:
            option = "ON" if hvac_mode == HVACMode.HEAT else "OFF"
            await self.coordinator.async_set_boiler_mode(option)
            return

        # For ordinary heating circuits the previous integration behavior is
        # retained: direct HVAC ON/OFF is not yet implemented.
        return

    async def async_set_preset_mode(self, preset_mode):
        # Read-only for now. The exact BMR /saveMode parameter
        # must be verified before enabling writes.
        return
