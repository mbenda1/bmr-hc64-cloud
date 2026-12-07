from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_HDO, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BMRHDOSensor(coordinator)])


class BMRHDOSensor(CoordinatorEntity, SensorEntity):
    _attr_name = "BMR HDO"
    _attr_unique_id = "bmr_hc64_cloud_hdo"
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
