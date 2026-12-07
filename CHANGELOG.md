# Changelog

## 0.2.14
- HACS-ready packaging and updated documentation.
- Keeps the v0.2.13 boiler climate functionality.
- Version metadata is consistently set to 0.2.14.

## 0.2.13
- Boiler control integrated directly into the HC64 climate entity.
- ON/HEAT uses assignment mode 04 (60 °C in the verified configuration).
- OFF uses assignment mode 03 (10 °C in the verified configuration).
- Boiler state is read back from HC64 room data after restart/change.

## 0.2.12
- Added boiler ON/OFF select control using HC64 assignment modes.

## 0.2.11
- Added persistent XMPP/WebSocket cloud connection with serialized requests and reconnect handling.

## 0.2.15
- Renamed the Home Assistant integration domain from `bmr_hc64` to `bmr_hc64_cloud` to avoid an installation-directory/domain collision with an existing BMR integration.
- The Home Assistant installation directory is now `custom_components/bmr_hc64_cloud/`.
