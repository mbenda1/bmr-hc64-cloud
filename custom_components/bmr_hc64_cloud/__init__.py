from __future__ import annotations

from datetime import timedelta
import logging
import threading
import time

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .bmr import BMRException, BMRXMPP
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    CONFIG_REFRESH_INTERVAL,
    DATA_HDO,
    DATA_MODES,
    DATA_ROOMS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.CLIMATE, Platform.SENSOR, Platform.BINARY_SENSOR]


class BMRDataUpdateCoordinator(DataUpdateCoordinator):
    """Single persistent read-only BMR XMPP session."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.username = entry.data[CONF_USERNAME]
        self.password = entry.data[CONF_PASSWORD]
        self._client = BMRXMPP(self.username, self.password)
        self._client_lock = threading.RLock()
        self._modes: list[str] | None = None
        self._last_config_refresh = 0.0

        super().__init__(
            hass,
            _LOGGER,
            name="BMR HC64",
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )

    def _ensure_connected(self) -> None:
        if self._client.ws is None:
            self._client.connect()

    def _run_with_reconnect(self, operation):
        with self._client_lock:
            self._ensure_connected()
            try:
                return operation(self._client)
            except Exception as first_err:
                _LOGGER.warning("BMR HC64: spojení selhalo (%s), reconnect", first_err)
                try:
                    self._client.disconnect()
                except Exception:
                    pass
                self._client.connect()
                return operation(self._client)

    def _read_snapshot(self, client: BMRXMPP):
        now = time.monotonic()
        refresh_config = self._modes is None or now - self._last_config_refresh >= CONFIG_REFRESH_INTERVAL

        if refresh_config:
            modes = client.get_modes()
            self._modes = modes
            self._last_config_refresh = now
            _LOGGER.info("BMR HC64: načteno %d teplotních režimů", len(modes))
        else:
            modes = self._modes

        rooms = client.get_rooms()
        for room in rooms:
            mode = client.get_room_mode(room["room"], modes)
            room.update(mode)

        return {
            DATA_ROOMS: rooms,
            DATA_MODES: list(modes),
            DATA_HDO: client.get_hdo(),
        }

    def _read_data_sync(self):
        return self._run_with_reconnect(self._read_snapshot)

    async def _async_update_data(self):
        try:
            return await self.hass.async_add_executor_job(self._read_data_sync)
        except Exception as err:
            raise UpdateFailed(f"BMR HC64: {err}") from err

    def _set_temperature_sync(self, room_id: int, temperature: float):
        def operation(client: BMRXMPP):
            client.set_temperature(room_id, temperature)
            return self._read_snapshot(client)

        return self._run_with_reconnect(operation)

    def _set_room_mode_sync(self, room_id: int, mode_index: int):
        def operation(client: BMRXMPP):
            client.set_room_mode(room_id, mode_index)
            return self._read_snapshot(client)

        return self._run_with_reconnect(operation)

    async def async_set_temperature(self, room_id: int, temperature: float) -> None:
        fresh_data = await self.hass.async_add_executor_job(
            self._set_temperature_sync, room_id, float(temperature)
        )
        self.async_set_updated_data(fresh_data)

    async def async_set_room_mode(self, room_id: int, mode_index: int) -> None:
        fresh_data = await self.hass.async_add_executor_job(
            self._set_room_mode_sync, room_id, int(mode_index)
        )
        self.async_set_updated_data(fresh_data)

    async def async_shutdown(self) -> None:
        def disconnect():
            with self._client_lock:
                self._client.disconnect()
        await self.hass.async_add_executor_job(disconnect)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = BMRDataUpdateCoordinator(hass, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        await coordinator.async_shutdown()
        raise ConfigEntryNotReady(f"Nepodařilo se připojit k BMR HC64: {err}") from err

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if unloaded and coordinator is not None:
        await coordinator.async_shutdown()
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
