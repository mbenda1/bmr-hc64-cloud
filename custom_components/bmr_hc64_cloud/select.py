from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_ROOMS, DOMAIN

BOILER_ROOM = 3
BOILER_MODE_ON_INDEX = 3   # BMR mode 04
BOILER_MODE_OFF_INDEX = 2   # BMR mode 03
BOILER_TARGET_ON = 60.0
BOILER_TARGET_OFF = 10.0


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]

    # The boiler is the HC64 heating circuit/room 03.
    if any(r.get("room") == BOILER_ROOM for r in coordinator.data.get(DATA_ROOMS, [])):
        async_add_entities([BMRBoilerSelect(coordinator)])


class BMRBoilerSelect(CoordinatorEntity, SelectEntity):
    """BMR HC64 boiler control via temperature-mode assignment.

    ON  = assignment mode 04 (60 °C in the user's HC64 configuration)
    OFF = assignment mode 03 (10 °C in the user's HC64 configuration)

    Both writes use the existing persistent XMPP/WebSocket connection.
    """

    _attr_options = ["ON", "OFF"]
    _attr_icon = "mdi:water-boiler"

    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = "bmr_hc64_cloud_boiler_mode"
        self._attr_name = "BMR Bojler"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, "hc64")},
            "name": "BMR HC64",
            "manufacturer": "BMR",
            "model": "HC64",
        }

    @property
    def current_option(self):
        room = next(
            (
                r
                for r in self.coordinator.data.get(DATA_ROOMS, [])
                if r.get("room") == BOILER_ROOM
            ),
            {},
        )
        mode_index = room.get("mode_index")

        # Primární indikace: přiřazený režim 04/03.
        if mode_index == BOILER_MODE_ON_INDEX:
            return "ON"
        if mode_index == BOILER_MODE_OFF_INDEX:
            return "OFF"

        # Záložní indikace podle požadované teploty místnosti.
        # Toto je důležité po restartu HA: /wholeRoom obsahuje aktuální
        # požadovanou teplotu i v případě, že /roomSettings vrátí hodnotu,
        # kterou neumíme jednoznačně interpretovat jako index režimu.
        try:
            target = float(room.get("target_temperature"))
        except (TypeError, ValueError):
            target = None

        if target is not None:
            if abs(target - BOILER_TARGET_ON) < 0.1:
                return "ON"
            if abs(target - BOILER_TARGET_OFF) < 0.1:
                return "OFF"

        return None

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            raise ValueError(f"Nepodporovaný režim bojleru: {option}")

        await self.coordinator.async_set_boiler_mode(option)
