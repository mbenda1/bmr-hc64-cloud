# BMR HC64 XMPP – Home Assistant 0.2.15

Custom Home Assistant integration for BMR HC64 using the BMR cloud XMPP/WebSocket interface.

## Current functionality

- BMR HC64 cloud connection over XMPP/WebSocket.
- Persistent cloud session shared by polling and write operations.
- Serialized access to the synchronous WebSocket connection.
- Automatic reconnect and retry after a broken cloud session.
- Existing BMR climate entities and HDO sensor.
- Direct boiler ON/OFF control in the boiler's `climate` entity.
- Boiler state readback after HA restart and after a SET operation.

## Boiler climate control

The user's boiler is represented in HC64 as heating circuit/room `03`, not as a separate
DHW/boiler object.

The HTS64DIN relay is controlled by the BMR room's target temperature. To provide a
stable ON/OFF control in Home Assistant, the integration switches the BMR temperature
mode assigned to room `03`.

### Mode mapping

| Climate state | BMR mode | Target temperature |
|---|---:|---:|
| `HEAT` / ON | `04` | 60 °C |
| `OFF` | `03` | 10 °C |

These temperatures are the values configured in the user's HC64 temperature modes.

### Cloud SET commands

The verified BMR cloud function is:

```text
/saveAssignmentModes
```

The verified parameters are:

```text
030104-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1
030103-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1
```

The first value is used for ON (BMR mode `04`); the second is used for OFF (BMR mode
`03`).

### State detection

For room `03`, the climate entity determines `hvac_mode` as follows:

1. If `mode_index` is available:
   - `3` → BMR mode `04` → `HEAT`
   - `2` → BMR mode `03` → `OFF`
2. Otherwise, the requested room temperature is used as fallback:
   - 60 °C → `HEAT`
   - 10 °C → `OFF`

The instantaneous `heating`/flame state is not used to determine the ON/OFF state of
the boiler climate entity. The climate state represents the selected BMR assignment
mode.

### Persistent connection

Boiler control uses the same persistent XMPP/WebSocket connection as the rest of the
integration. A new cloud connection is not opened for every ON/OFF operation.

After a successful SET, the room state is read back through the same connection.

## Installation

Install the integration at:

```text
/config/custom_components/bmr_hc64_cloud/
```

Copy the complete `bmr_hc64_cloud` directory from the ZIP into the Home Assistant
`custom_components` directory and restart Home Assistant.

No YAML configuration is required when using the Config Entry.
