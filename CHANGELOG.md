# Changelog

## 0.3.2
- Fix XMPP response matching so asynchronous cloud responses cannot be assigned to the wrong request.
- Fix BMR mode numbering: `/roomSettings` mode numbers are mapped correctly to the zero-based Home Assistant preset list.
- Prevent valid 32nd mode from being shown as `Režim 33`.

## 0.3.1
- Added target temperature control from Home Assistant.
- Added BMR temperature mode selection from the standard climate entity.
