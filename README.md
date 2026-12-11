# BMR HC64 Cloud

Home Assistant custom integration for reading data from a BMR HC64 through the BMR XMPP cloud service.

## Current version

**0.3.0 – read-only**

This version intentionally contains no commands that write settings back to the HC64.

## What it reads

### Configuration data

- HC64 room/circuit count
- room/circuit numbers and names
- temperature modes and their names

Configuration data is refreshed periodically because room and mode definitions normally change only occasionally.

### Per-room data

- current temperature
- calculated target temperature
- mode temperature
- manual temperature offset
- raw target temperature reported by HC64
- programmed mode index and name
- room status
- heating state
- window-heating state
- card state
- warning field
- low mode
- summer mode
- cooling state
- raw `/wholeRoom` response for diagnostic purposes

### Global data

- HDO value

## Installation through HACS

Add the GitHub repository as a custom repository in HACS using category **Integration**. Install **BMR HC64 Cloud**, restart Home Assistant, and add the integration from **Settings → Devices & services**.

## Notes

The integration communicates with the HC64 through the BMR cloud using XMPP over WebSocket. It does not currently provide any write/command functionality.
