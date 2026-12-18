# Joybibiq protocol (draft 0.1)

Observed device: Apkezel 768657033382, advertising name JOYBIBIQ.
Service: `01020304-0506-1000-8000-00805f9b34fb`.
Notifications: `000084cf-f7e3-55b4-6c4c-9fd140100a17`.
Write characteristic: `000084cf-f7e3-55b4-6c4c-9fd140100a16` (untested; do not write).

Observed frames: CC DD, length 0A, type, five payload bytes, XOR of preceding nine bytes.
Zero-based offsets:

| Type | Offset | Interpretation |
|---|---|---|
| 01 | 4 | Probe temperature in Celsius, raw minus 50 |
| 01 | 7 | Target temperature in Celsius, raw minus 50 |
| 0F | 7 bit 0 | Display Fahrenheit flag |
| 0F | 4–5 | Possible timer seconds, unverified |
| 0F | 6 | Possible battery raw value, unverified |
| 01 | 5 | Possible battery raw value, unverified |

Other fields remain unknown. No ambient sensor has been confirmed.
Temperature mapping is based on reported sweep comparisons, not validated across the full advertised range. Unknown and potentially sentinel values require further investigation before exposing HA sensors. No OEM compatibility beyond the observed device is established.
