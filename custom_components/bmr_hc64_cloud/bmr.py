from __future__ import annotations

import base64
import re
import time
import uuid

import websocket
import logging


_LOGGER = logging.getLogger(__name__)

DOMAIN = "xmpp.bmr.cz"
WS_URL = "wss://xmpp.bmr.cz:5281/websocket"


class BMRException(Exception):
    pass


def uid() -> str:
    return str(uuid.uuid4().int)[:8]


def extract_result(message: str):
    match = re.search(r"\[RESULT\](.*?)\[/RESULT\]", message, re.S)
    return match.group(1) if match else None


class BMRXMPP:
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self.hc64 = f"{username}@{DOMAIN}/hc64"
        self.web = f"{username}@{DOMAIN}/web"
        self.ws = None
        _LOGGER.info("BMR HC64 XMPP: odpojeno")

    def connect(self):
        _LOGGER.info("BMR HC64 XMPP: připojuji resource=homeassistant")
        self.ws = websocket.create_connection(
            WS_URL,
            subprotocols=["xmpp"],
            timeout=15,
        )

        self.ws.send(
            "<open xmlns='urn:ietf:params:xml:ns:xmpp-framing' "
            "to='xmpp.bmr.cz' version='1.0'/>"
        )
        self._recv_until("stream:features")

        auth = base64.b64encode(
            f"\x00{self.username}\x00{self.password}".encode()
        ).decode()

        self.ws.send(
            "<auth xmlns='urn:ietf:params:xml:ns:xmpp-sasl' "
            f"mechanism='PLAIN'>{auth}</auth>"
        )

        response = self.ws.recv()
        if "<success" not in response:
            raise BMRException("XMPP autentizace selhala")

        self.ws.send(
            "<open xmlns='urn:ietf:params:xml:ns:xmpp-framing' "
            "to='xmpp.bmr.cz' version='1.0'/>"
        )
        self._recv_until("stream:features")

        self.ws.send(
            "<iq type='set' id='bind1'>"
            "<bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'>"
            "<resource>homeassistant</resource>"
            "</bind>"
            "</iq>"
        )
        self._recv_until("bind1")

        self.ws.send(
            "<iq type='set' id='session1'>"
            "<session xmlns='urn:ietf:params:xml:ns:xmpp-session'/>"
            "</iq>"
        )
        self._recv_until("session1")

        self.ws.send("<presence/>")
        _LOGGER.info("BMR HC64 XMPP: připojení OK")

    def _recv_until(self, text: str, timeout: float = 15):
        end = time.time() + timeout
        while time.time() < end:
            message = self.ws.recv()
            if text in message:
                return message
        raise BMRException(f"Timeout při čekání na {text}")

    def request(self, function: str, param: str = ""):
        request_id = uid()

        xml = (
            f"<message type='chat' id='{request_id}' "
            f"to='{self.hc64}' xmlns='jabber:client'>"
            f"<body xmlns='jabber:client'>"
            f"[UID]{request_id}[/UID]"
            f"[TYPE]get[/TYPE]"
            f"[FCE]{function}[/FCE]"
            f"[PARAM]{param}[/PARAM]"
            f"</body>"
            f"</message>"
        )

        _LOGGER.info(
            "BMR HC64 XMPP request: %s param=%s",
            function,
            param,
        )
        self.ws.send(xml)

        end = time.time() + 15
        while time.time() < end:
            message = self.ws.recv()
            result = extract_result(message)
            if result is not None and self.hc64 in message:
                return result

        raise BMRException(f"Timeout při BMR funkci {function}")

    def _set(self, function: str, param: str = ""):
        request_id = uid()

        xml = (
            f"<message type='chat' id='{request_id}' "
            f"to='{self.hc64}' xmlns='jabber:client'>"
            f"<body xmlns='jabber:client'>"
            f"[UID]{request_id}[/UID]"
            f"[TYPE]SET[/TYPE]"
            f"[FCE]{function}[/FCE]"
            f"[PARAM]{param}[/PARAM]"
            f"</body>"
            f"</message>"
        )

        self.ws.send(xml)

        end = time.time() + 15
        while time.time() < end:
            message = self.ws.recv()
            result = extract_result(message)
            if result is not None and self.hc64 in message:
                return result

        raise BMRException(f"Timeout při SET {function}")

    def get_room(self, room: int):
        result = self.request("/wholeRoom", f"{int(room):02d}")
        data = self.parse_room(result)
        if data is None:
            raise BMRException(f"Nelze rozparsovat místnost {room}: {result}")
        data["room"] = int(room)
        return data

    def get_rooms(self):
        count = int(self.request("/numOfRooms"))
        rooms = []
        for room in range(count):
            rooms.append(self.get_room(room))
        return rooms

    def get_hdo(self):
        result = self.request("/loadHDO")
        try:
            return int(result)
        except ValueError:
            return result

    def get_modes(self):
        result = self.request("/listOfModes")
        return [item.strip() for item in re.findall(r".{1,13}", result) if item.strip()]

    def get_room_mode(self, room: int, modes=None):
        """Načte aktuální režim konkrétní místnosti z /roomSettings."""
        result = self.request("/roomSettings", f"{int(room):02d}")

        if not result or len(result) < 4:
            raise BMRException(
                f"Neplatná odpověď /roomSettings pro místnost "
                f"{int(room):02d}: {result!r}"
            )

        try:
            mode_index = int(result[2:4])
        except ValueError as err:
            raise BMRException(
                f"Nelze určit režim místnosti {int(room):02d}: {result!r}"
            ) from err

        if modes is None:
            modes = self.get_modes()

        if 0 <= mode_index < len(modes):
            mode_name = modes[mode_index]
        else:
            mode_name = f"Rezim {mode_index + 1}"

        return {
            "mode_index": mode_index,
            "mode_name": mode_name,
            "raw_settings": result,
        }

    def get_rooms_with_modes(self):
        """Načte místnosti včetně aktuálního režimu."""
        modes = self.get_modes()
        rooms = self.get_rooms()

        for room in rooms:
            mode = self.get_room_mode(room["room"], modes)
            room["mode_index"] = mode["mode_index"]
            room["mode_name"] = mode["mode_name"]
            room["raw_settings"] = mode["raw_settings"]

        return rooms, modes

    def set_boiler_mode(self, option: str):
        """Set the boiler heating circuit by switching its assigned BMR mode.

        The exact commands were captured from the BMR HC64 web application:
        mode 04 = boiler ON, mode 03 = boiler OFF.
        """
        commands = {
            "ON": "030104-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1",
            "OFF": "030103-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1",
        }

        try:
            param = commands[option]
        except KeyError as err:
            raise BMRException(
                f"Nepodporovaný režim bojleru: {option!r}"
            ) from err

        _LOGGER.info(
            "BMR HC64 boiler: nastavuji %s přes /saveAssignmentModes, param=%s",
            option,
            param,
        )

        return self._set("/saveAssignmentModes", param)

    def set_temperature(self, room: int, temperature: float):
        room = int(room)
        temperature = float(temperature)

        current = self.get_room(room)
        mode_temperature = current["mode_temperature"]

        desired_offset = round(temperature - mode_temperature, 1)

        if desired_offset == current["user_offset"]:
            return True

        tenths = int(round(abs(desired_offset) * 10))
        sign = "+" if desired_offset >= 0 else "-"
        param = f"{room:02d}{sign}{tenths:03d}"

        result = self._set("/saveManualTemp", param)

        # HC64 potřebuje chvíli na uložení.
        time.sleep(2)

        # Ověření skutečného stavu.
        updated = self.get_room(room)
        if abs(updated["user_offset"] - desired_offset) > 0.05:
            raise BMRException(
                f"HC64 nepotvrdil požadovaný offset: "
                f"požadováno {desired_offset:+.1f}, "
                f"skutečnost {updated['user_offset']:+.1f}"
            )

        return result

    @staticmethod
    def parse_room(result: str):
        if not result:
            return None

        result = result.rstrip()

        try:
            status = result[0]
            name = result[1:14].strip()
            current_temperature = float(result[14:19])

            mode_sign = result[19]
            if mode_sign not in "+-":
                raise ValueError(
                    f"Neplatné znaménko režimové teploty: {mode_sign!r}"
                )

            mode_temperature = float(mode_sign + result[20:22])

            raw_target_temperature = float(result[22:27])
            user_offset = float(result[27:32])

            # Pole 32:36 zatím není interpretováno jako °C.
            max_offset = None

            target_temperature = round(
                mode_temperature + user_offset, 1
            )

            flags_start = 36

            heating = result[flags_start] == "1"
            window_heating = result[flags_start + 1] == "1"
            card = result[flags_start + 2] == "1"

            warning = result[
                flags_start + 3:
                flags_start + 6
            ]

            low_mode = result[flags_start + 6] == "1"
            summer_mode = result[flags_start + 7] == "1"
            cooling = result[flags_start + 8] == "1"

            return {
                "status": status,
                "name": name,
                "current_temperature": current_temperature,
                "mode_temperature": mode_temperature,
                "target_temperature": target_temperature,
                "raw_target_temperature": raw_target_temperature,
                "user_offset": user_offset,
                "max_offset": max_offset,
                "heating": heating,
                "window_heating": window_heating,
                "card": card,
                "warning": warning,
                "low_mode": low_mode,
                "summer_mode": summer_mode,
                "cooling": cooling,
                "raw": result,
            }

        except (ValueError, IndexError) as err:
            raise BMRException(
                f"CHYBA PARSOVÁNÍ /wholeRoom: {err}; RAW: {result}"
            ) from err

    def disconnect(self):
        """Close the current XMPP/WebSocket session safely."""
        if not self.ws:
            return

        try:
            self.ws.send(
                "<close xmlns='urn:ietf:params:xml:ns:xmpp-framing'/>"
            )
        except Exception:
            pass

        try:
            self.ws.close()
        except Exception:
            pass

        self.ws = None
