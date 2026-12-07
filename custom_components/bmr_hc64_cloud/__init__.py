from __future__ import annotations

from datetime import timedelta
import logging
import threading

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.helpers import entity_registry as er

from .bmr import BMRException, BMRXMPP
from .const import (
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    DATA_HDO,
    DATA_MODES,
    DATA_ROOMS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.CLIMATE, Platform.SENSOR, Platform.SELECT]


class BMRDataUpdateCoordinator(DataUpdateCoordinator):
    """Maintain one persistent BMR XMPP session for the whole integration.

    v0.2.11 deliberately serializes all XMPP traffic. The underlying
    websocket-client object is synchronous, so all access is protected by a
    threading.RLock while running in HA's executor.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.username = entry.data[CONF_USERNAME]
        self.password = entry.data[CONF_PASSWORD]

        self._client = BMRXMPP(self.username, self.password)
        self._client_lock = threading.RLock()

        super().__init__(
            hass,
            _LOGGER,
            name="BMR HC64",
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.data.get(
                    CONF_SCAN_INTERVAL,
                    DEFAULT_SCAN_INTERVAL,
                )
            ),
        )

    def _ensure_connected(self) -> None:
        if self._client.ws is None:
            _LOGGER.info("BMR HC64: vytvářím nové cloudové spojení")
            self._client.connect()

    def _run_with_reconnect(self, operation):
        """Run an XMPP operation; reconnect once after a connection failure."""
        with self._client_lock:
            self._ensure_connected()

            try:
                return operation(self._client)
            except Exception as first_err:
                _LOGGER.warning(
                    "BMR HC64: spojení selhalo (%s), provádím reconnect",
                    first_err,
                )
                try:
                    self._client.disconnect()
                except Exception:
                    pass

                self._client.connect()
                return operation(self._client)

    @staticmethod
    def _read_snapshot(client: BMRXMPP):
        rooms = client.get_rooms()
        modes = client.get_modes()

        for room in rooms:
            mode = client.get_room_mode(room["room"], modes)
            room["mode_index"] = mode["mode_index"]
            room["mode_name"] = mode["mode_name"]
            room["raw_settings"] = mode["raw_settings"]

            _LOGGER.debug(
                'BMR HC64 room %02d: mode=%02d "%s"',
                room["room"],
                room["mode_index"],
                room["mode_name"],
            )

        return {
            DATA_ROOMS: rooms,
            DATA_HDO: client.get_hdo(),
            DATA_MODES: modes,
        }

    def _read_data_sync(self):
        return self._run_with_reconnect(self._read_snapshot)

    async def _async_update_data(self):
        try:
            return await self.hass.async_add_executor_job(
                self._read_data_sync
            )
        except Exception as err:
            raise UpdateFailed(f"BMR HC64: {err}") from err

    def _set_temperature_sync(self, room_id: int, temperature: float):
        def operation(client: BMRXMPP):
            client.set_temperature(room_id, temperature)

            # Read back the complete state through the SAME connection.
            return self._read_snapshot(client)

        return self._run_with_reconnect(operation)

    def _set_boiler_mode_sync(self, option: str):
        def operation(client: BMRXMPP):
            result = client.set_boiler_mode(option)
            # Read back the complete state through the SAME connection.
            return self._read_snapshot(client)

        return self._run_with_reconnect(operation)

    async def async_set_boiler_mode(self, option: str) -> None:
        try:
            fresh_data = await self.hass.async_add_executor_job(
                self._set_boiler_mode_sync,
                option,
            )

            # Publish exactly the state obtained after the SET.
            self.async_set_updated_data(fresh_data)

            _LOGGER.debug(
                "BMR HC64 fresh state after boiler %s: %s",
                option,
                [
                    (
                        r.get("room"),
                        r.get("mode_index"),
                        r.get("mode_name"),
                    )
                    for r in fresh_data[DATA_ROOMS]
                ],
            )
        except Exception as err:
            _LOGGER.error(
                "BMR HC64 boiler %s failed: %s",
                option,
                err,
            )
            raise

    async def async_set_temperature(
        self,
        room_id: int,
        temperature: float,
    ) -> None:
        try:
            fresh_data = await self.hass.async_add_executor_job(
                self._set_temperature_sync,
                room_id,
                float(temperature),
            )

            # Publish exactly the state obtained after the SET. This avoids
            # an additional refresh racing with the write.
            self.async_set_updated_data(fresh_data)

            _LOGGER.debug(
                "BMR HC64 fresh state after SET room %02d: %s",
                room_id,
                [
                    (
                        r.get("room"),
                        r.get("target_temperature"),
                        r.get("mode_index"),
                        r.get("mode_name"),
                    )
                    for r in fresh_data[DATA_ROOMS]
                ],
            )
        except Exception as err:
            _LOGGER.error(
                "BMR HC64 SET room %02d failed: %s",
                room_id,
                err,
            )
            raise

    async def async_shutdown(self) -> None:
        """Close the persistent cloud connection."""
        def disconnect():
            with self._client_lock:
                self._client.disconnect()

        await self.hass.async_add_executor_job(disconnect)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    # Odstranění starých samostatných select entit z verzí 0.2.2/0.2.3.
    # Režim je nyní součástí Climate entity jako preset.
    registry = er.async_get(hass)
    for room in range(4):
        old_unique_id = f"bmr_hc64_cloud_room_{room}_mode"
        old_entity_id = registry.async_get_entity_id(
            "select",
            DOMAIN,
            old_unique_id,
        )
        if old_entity_id:
            registry.async_remove(old_entity_id)
            _LOGGER.info(
                "Odstraněna stará BMR mode entity: %s",
                old_entity_id,
            )

    coordinator = BMRDataUpdateCoordinator(hass, entry)

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as err:
        await coordinator.async_shutdown()
        raise ConfigEntryNotReady(
            f"Nepodařilo se připojit k BMR HC64: {err}"
        ) from err

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry,
        PLATFORMS,
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS,
    )

    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)

    if unloaded and coordinator is not None:
        await coordinator.async_shutdown()
        hass.data[DOMAIN].pop(entry.entry_id, None)

    return unloaded
