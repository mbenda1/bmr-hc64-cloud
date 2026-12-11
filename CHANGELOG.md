# Changelog

## 0.3.3
- Fix delayed XMPP responses being consumed by the following request.
- Match cloud responses by BMR function and UID when available.
- Keep unmatched BMR responses queued instead of treating a SET result such as `true` as a `/numOfRooms` response.
- Add diagnostic climate attributes for raw `/roomSettings`, BMR mode number, mode index, and mode count.
- Keep room-mode write mapping unchanged pending confirmation of the HC64 `/roomSettings` protocol.


## 0.3.2
- Fix XMPP response matching so asynchronous cloud responses cannot be assigned to the wrong request.
- Fix BMR mode numbering: `/roomSettings` mode numbers are mapped correctly to the zero-based Home Assistant preset list.
- Prevent valid 32nd mode from being shown as `Režim 33`.

## 0.3.1
- Added target temperature control from Home Assistant.
- Added BMR temperature mode selection from the standard climate entity.
