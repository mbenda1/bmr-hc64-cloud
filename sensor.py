from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_HDO, DATA_MODES, DATA_ROOMS, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [BMRHDOSensor(coordinator)]

    for room in coordinator.data.get(DATA_ROOMS, []):
        entities.extend([
            BMRRoomSensor(coordinator, room["room"], "current_temperature", "Aktuální teplota", "mdi:thermometer", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
            BMRRoomSensor(coordinator, room["room"], "target_temperature", "Nastavená teplota", "mdi:thermostat", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
            BMRRoomSensor(coordinator, room["room"], "mode_name", "Režim", "mdi:thermostat-auto", None, None),
            BMRRoomSensor(coordinator, room["room"], "mode_temperature", "Teplota režimu", "mdi:thermometer-auto", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
            BMRRoomSensor(coordinator, room["room"], "user_offset", "Manuální offset", "mdi:thermometer-plus", None, UnitOfTemperature.CELSIUS),
            BMRRoomSensor(coordinator, room["room"], "raw_target_temperature", "Cílová teplota z HC64", "mdi:thermometer-check", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS),
            BMRRoomSensor(coordinator, room["room"], "status", "Stav okruhu", "mdi:information-outline", None, None),
            BMRRoomSensor(coordinator, room["room"], "warning", "Warning", "mdi:alert-outline", None, None),
        ])

    async_add_entities(entities)


class BMRBaseRoomSensor(CoordinatorEntity, SensorEntity):
    def __init__(self, coordinator, room_id: int):
        super().__init__(coordinator)
        self.room_id = room_id

    @property
    def _room(self):
        return next((r for r in self.coordinator.data.get(DATA_ROOMS, []) if r.get("room") == self.room_id), None)

    @property
    def device_info(self):
        room = self._room or {"name": f"Okruh {self.room_id:02d}"}
        return {
            "identifiers": {(DOMAIN, f"room_{self.room_id}")},
            "name": f"BMR – Okruh {self.room_id:02d} – {room.get('name', '')}".strip(" –"),
            "manufacturer": "BMR",
            "model": "HC64",
            "via_device": (DOMAIN, "hc64"),
        }


class BMRRoomSensor(BMRBaseRoomSensor):
    def __init__(self, coordinator, room_id, key, label, icon, device_class, unit):
        super().__init__(coordinator, room_id)
        self.key = key
        self._attr_name = label
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if device_class == SensorDeviceClass.TEMPERATURE:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_unique_id = f"bmr_hc64_room_{room_id}_{key}"

    @property
    def native_value(self):
        room = self._room
        return room.get(self.key) if room else None


class BMRHDOSensor(CoordinatorEntity, SensorEntity):
    _attr_name = "HDO"
    _attr_unique_id = "bmr_hc64_hdo"
    _attr_icon = "mdi:transmission-tower"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "hc64")},
            "name": "BMR HC64",
            "manufacturer": "BMR",
            "model": "HC64",
        }

    @property
    def native_value(self):
        return self.coordinator.data.get(DATA_HDO)
