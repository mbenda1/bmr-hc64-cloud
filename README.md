# BMR HC64 XMPP – Home Assistant 0.2.14

Custom Home Assistant integration for BMR HC64 using the BMR cloud XMPP/WebSocket interface.

## Installation

The integration is installed as:

```text
/config/custom_components/bmr_hc64_cloud/
```

The ZIP contains the `custom_components/bmr_hc64_cloud` directory. Copy that directory into
the `custom_components` directory of the Home Assistant configuration directory.

Typical final path:

```text
/config/custom_components/bmr_hc64_cloud/manifest.json
```

Do **not** put the ZIP itself into `custom_components`.

After replacing an existing version:

1. Copy/replace the whole `bmr_hc64_cloud` directory.
2. Restart Home Assistant.
3. The existing Config Entry should remain; no YAML configuration is required.

Use:

**Nastavení → Zařízení a služby → BMR HC64 XMPP**

## Version history

### v0.2.15

Packaging/documentation update. The implementation and boiler functionality introduced in
v0.2.13 are retained. The package version is now consistently `0.2.14` and the README
is updated to document the current functionality.

### v0.2.13 – Boiler climate control

The HC64 heating circuit/room `03` used for the user's boiler is controlled directly
through the existing `climate` entity.

The boiler is **not** controlled as a separate DHW/boiler object. It is a normal HC64
heating circuit with an HTS64DIN relay and temperature sensor. ON/OFF is implemented by
switching the temperature mode assigned to that room.

#### Boiler modes

| Climate state | BMR assignment mode | Target temperature in the user's HC64 |
|---|---:|---:|
| `HEAT` / ON | mode `04` | 60 °C |
| `OFF` | mode `03` | 10 °C |

The exact BMR cloud operation used for the assignment is:

```text
/saveAssignmentModes
```

with the observed parameters:

```text
ON : 030104-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1
OFF: 030103-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1-1
```

The values above are specific to the verified HC64 configuration used during
integration development.

#### Reading the boiler state

After Home Assistant starts, the climate entity determines the boiler ON/OFF state from
the BMR room data:

1. `mode_index` is used when available:
   - index `3` corresponds to BMR mode `04` → ON
   - index `2` corresponds to BMR mode `03` → OFF
2. If the mode index is not available yet, the requested room temperature is used as a
   fallback:
   - 60 °C → ON
   - 10 °C → OFF

This means the climate card can restore the correct ON/OFF state after an HA restart,
instead of showing `Unknown`.

The instantaneous heating/relay indication is deliberately not used as the ON/OFF
state of the climate entity. The climate state represents the assigned BMR mode.

#### Changing the boiler state

The climate card uses:

- **ON / HEAT** → `/saveAssignmentModes` with mode `04`
- **OFF** → `/saveAssignmentModes` with mode `03`

After a successful SET operation, the integration reads the room state back through the
same cloud session.

### v0.2.11 – Persistent cloud connection

The previous implementation could create a new XMPP/WebSocket connection for every poll
and temperature change. This could cause the BMR cloud connection to be dropped when
several changes were made in a short period.

The integration instead maintains one persistent XMPP/WebSocket session:

```text
one persistent XMPP/WebSocket session
        ↓
serialized requests
        ↓
all polling and writes use the same session
```

Access to the synchronous `websocket-client` connection is serialized with a lock.
If the connection is lost, the integration closes the broken session, reconnects and
retries the operation.

The boiler ON/OFF commands use this same persistent session. They do **not** create a
new cloud connection for each click.

### v0.2.10

Fixed a temperature-change bug where the variable `room` was reused inside a loop,
causing `UnboundLocalError`.

### v0.2.9 and earlier

See the previous package/version history.

## HACS installation

This repository is structured for HACS. After publishing it to GitHub:

1. Open **HACS → Integrations**.
2. Open the three-dot menu → **Custom repositories**.
3. Add the GitHub repository URL.
4. Select category **Integration**.
5. Install **BMR HC64 XMPP**.
6. Restart Home Assistant.

For later releases, HACS can offer the new version as an update.

### Repository layout

```text
repository/
├── hacs.json
├── README.md
├── CHANGELOG.md
└── custom_components/
    └── bmr_hc64_cloud/
```
