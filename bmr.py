from __future__ import annotations

import base64
import logging
import re
import time
import uuid

import websocket

_LOGGER = logging.getLogger(__name__)

DOMAIN = "xmpp.bmr.cz"
WS_URL = "wss://xmpp.bmr.cz:5281/websocket"


class BMRException(Exception):
    """BMR communication or protocol error."""


def uid() -> str:
    return str(uuid.uuid4().int)[:8]


def extract_result(message: str):
    match = re.search(r"\[RESULT\](.*?)\[/RESULT\]", message, re.S)
    return match.group(1) if match else None


def response_matches_uid(message: str, request_id: str) -> bool:
    """Return True only for the response belonging to this request.

    The HC64 cloud can have several outstanding XMPP messages. Matching only
    on the presence of [RESULT] can therefore consume a response for another
    request (for example /listOfModes while waiting for /wholeRoom).
    """
    return f"[UID]{request_id}[/UID]" in message


class BMRXMPP:
    """Read-only XMPP client for BMR HC64 cloud."""

    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self.hc64 = f"{username}@{DOMAIN}/hc64"
        self.ws = None

    def connect(self):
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

        _LOGGER.info("BMR HC64: cloudové připojení OK")

    def _recv_until(self, text: str, timeout: float = 15):
        end = time.time() + timeout
        while time.time() < end:
            message = self.ws.recv()
            if text in message:
                return message
        raise BMRException(f"Timeout při čekání na {text}")

    def request(self, function: str, param: str = ""):
        if self.ws is None:
            raise BMRException("BMR cloud není připojen")

        request_id = uid()
        xml = (
            f"<message type='chat' id='{request_id}' "
            f"to='{self.hc64}' xmlns='jabber:client'>"
            "<body xmlns='jabber:client'>"
            f"[UID]{request_id}[/UID]"
            "[TYPE]get[/TYPE]"
            f"[FCE]{function}[/FCE]"
            f"[PARAM]{param}[/PARAM]"
            "</body></message>"
        )

        _LOGGER.debug("BMR HC64 request: %s param=%s", function, param)
        self.ws.send(xml)

        end = time.time() + 15
        while time.time() < end:
            message = self.ws.recv()
            result = extract_result(message)
            if (
                result is not None
                and self.hc64 in message
                and response_matches_uid(message, request_id)
            ):
                return result

        raise BMRException(f"Timeout při BMR funkci {function}")

    def get_room_count(self) -> int:
        result = self.request("/numOfRooms")
        try:
            return int(result)
        except (TypeError, ValueError) as err:
            raise BMRException(f"Neplatný počet okruhů: {result!r}") from err

    def get_room(self, room: int):
        result = self.request("/wholeRoom", f"{int(room):02d}")
        data = self.parse_room(result)
        if data is None:
            raise BMRException(f"Nelze rozparsovat okruh {room}: {result!r}")
        data["room"] = int(room)
        return data

    def get_rooms(self):
        count = self.get_room_count()
        return [self.get_room(room) for room in range(count)]

    def get_modes(self):
        result = self.request("/listOfModes")
        modes = [item.strip() for item in re.findall(r".{1,13}", result) if item.strip()]
        if not modes:
            raise BMRException(f"Seznam režimů je prázdný: {result!r}")
        return modes

    def get_room_mode(self, room: int, modes: list[str]):
        result = self.request("/roomSettings", f"{int(room):02d}")
        if not result or len(result) < 4:
            raise BMRException(
                f"Neplatná odpověď /roomSettings pro okruh {int(room):02d}: {result!r}"
            )

        try:
            mode_number = int(result[2:4])
        except ValueError as err:
            raise BMRException(
                f"Nelze určit režim okruhu {int(room):02d}: {result!r}"
            ) from err

        # /roomSettings returns the BMR mode number as 1..N, while Home
        # Assistant/Python lists use a zero-based index.  A value of 0 is
        # retained as index 0 for compatibility with controllers that may
        # report an unassigned/default mode this way.
        if 1 <= mode_number <= len(modes):
            mode_index = mode_number - 1
        elif mode_number == 0 and modes:
            mode_index = 0
        else:
            mode_index = mode_number

        mode_name = (
            modes[mode_index]
            if 0 <= mode_index < len(modes)
            else f"Režim {mode_number}"
        )
        return {
            "mode_index": mode_index,
            "mode_number": mode_number,
            "mode_name": mode_name,
            "raw_settings": result,
        }

    def get_hdo(self):
        result = self.request("/loadHDO")
        try:
            return int(result)
        except (TypeError, ValueError):
            return result

    def _set(self, function: str, param: str = ""):
        request_id = uid()
        xml = (
            f"<message type='chat' id='{request_id}' "
            f"to='{self.hc64}' xmlns='jabber:client'>"
            "<body xmlns='jabber:client'>"
            f"[UID]{request_id}[/UID]"
            "[TYPE]SET[/TYPE]"
            f"[FCE]{function}[/FCE]"
            f"[PARAM]{param}[/PARAM]"
            "</body></message>"
        )

        _LOGGER.debug("BMR HC64 SET: %s param=%s", function, param)
        self.ws.send(xml)

        end = time.time() + 15
        while time.time() < end:
            message = self.ws.recv()
            result = extract_result(message)
            if (
                result is not None
                and self.hc64 in message
                and response_matches_uid(message, request_id)
            ):
                return result

        raise BMRException(f"Timeout při SET {function}")

    def set_temperature(self, room: int, temperature: float):
        room = int(room)
        temperature = float(temperature)

        current = self.get_room(room)
        desired_offset = round(temperature - current["mode_temperature"], 1)

        if abs(desired_offset - current["user_offset"]) < 0.05:
            return True

        tenths = int(round(abs(desired_offset) * 10))
        sign = "+" if desired_offset >= 0 else "-"
        param = f"{room:02d}{sign}{tenths:03d}"
        self._set("/saveManualTemp", param)

        time.sleep(2)
        updated = self.get_room(room)
        if abs(updated["user_offset"] - desired_offset) > 0.05:
            raise BMRException(
                f"HC64 nepotvrdil požadovanou teplotu: {updated['user_offset']:+.1f}"
            )

        return True

    def set_room_mode(self, room: int, mode_index: int):
        """Assign one temperature regime to a room.

        The parameter format is generalized from the known HC64 assignment
        command used by the previous integration: room + fixed assignment
        slot 01 + one-based mode number + twenty unused slots set to -1.
        The result is read back by the coordinator after the write.
        """
        room = int(room)
        mode_index = int(mode_index)
        if mode_index < 0 or mode_index > 31:
            raise BMRException(f"Neplatný index BMR režimu: {mode_index}")

        param = f"{room:02d}01{mode_index + 1:02d}" + "-1" * 20
        return self._set("/saveAssignmentModes", param)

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
                raise ValueError(f"Neplatné znaménko režimové teploty: {mode_sign!r}")
            mode_temperature = float(mode_sign + result[20:22])

            raw_target_temperature = float(result[22:27])
            user_offset = float(result[27:32])
            max_offset = None  # Pole 32:36 zatím není interpretováno.

            target_temperature = round(mode_temperature + user_offset, 1)
            flags_start = 36

            heating = result[flags_start] == "1"
            window_heating = result[flags_start + 1] == "1"
            card = result[flags_start + 2] == "1"
            warning = result[flags_start + 3:flags_start + 6]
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
        if not self.ws:
            return
        try:
            self.ws.send("<close xmlns='urn:ietf:params:xml:ns:xmpp-framing'/>")
        except Exception:
            pass
        try:
            self.ws.close()
        except Exception:
            pass
        self.ws = None
