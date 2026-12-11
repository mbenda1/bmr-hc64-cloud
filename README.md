# BMR HC64 Cloud

Home Assistant custom integration for BMR HC64 via the BMR XMPP cloud.

## 0.3.1

Adds normal Home Assistant climate control for each room:

- target temperature can be changed from the climate card;
- BMR temperature regimes can be selected as climate presets;
- after a write, the complete state is read back from HC64.

The regime assignment command is generalized from the assignment format already used by the previous integration for boiler mode switching.
