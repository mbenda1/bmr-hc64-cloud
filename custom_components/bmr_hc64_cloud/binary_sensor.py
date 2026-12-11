from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_ROOMS, DOMAIN


FLAGS = (
    ("heating", "Topení", "mdi:radiator", BinarySensorDeviceClass.HEAT),
    ("window_heating", "Okenní režim", "mdi:window-open-variant", None),
    ("card", "Karta", "mdi:card-account-details-outline", None),
    ("low_mode", "Nízký režim", "mdi:weather-night", None),
    ("summer_mode", "Letní režim", "mdi:weather-sunny", None),
    ("cooling", "Chlazení", "mdi:snowflake", None),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for room in coordinator.data.get(DATA_ROOMS, []):
        for key, label, icon, device_class in FLAGS:
            entities.append(BMRRoomBinarySensor(coordinator, room["room"], key, label, icon, device_class))
    async_add_entities(entities)


class BMRRoomBinarySensor(CoordinatorEntity, BinarySensorEntity):
    def __init__(self, coordinator, room_id, key, label, icon, device_class):
        super().__init__(coordinator)
        self.room_id = room_id
        self.key = key
        self._attr_name = label
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_unique_id = f"bmr_hc64_room_{room_id}_{key}"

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

    @property
    def is_on(self):
        room = self._room
        return room.get(self.key) if room else None
