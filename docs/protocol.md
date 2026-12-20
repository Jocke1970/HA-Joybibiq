# Joybibiq protocol (APK-backed draft 0.2)

Sources: physical captures from Apkezel 768657033382 (advertising name JOYBIBIQ)
and decompiled JOYBIBIQ Android app 7.6.6, particularly
`RepeterTestFragment.characteristicChange`, `StringUtils`, `HexUtil`
and `BluetoothUtils`. APK evidence is not a hardware test.

## Physical device (keep existing transport)

- Service: `01020304-0506-1000-8000-00805f9b34fb`
- Notify: `000084cf-f7e3-55b4-6c4c-9fd140100a17`
- Write: `000084cf-f7e3-55b4-6c4c-9fd140100a16` (experimental; opt-in and GATT checked before use).
- APK constants FFF1/FFF2 and FF11/FF12 may belong to a different
  device/version. Do not replace physical UUIDs without GATT evidence.

## Incoming frames

CC DD 0A, type, five payload bytes, checksum. Offsets are zero-based.
Physical captures validate XOR of bytes 0–8 against byte 9.
The examined app receive handler does not itself enforce XOR.
Retain existing strict validation for this device and count checksum errors
separately. Do not promote rejected frames to fresh data.

| Type | Offset | Meaning |
|---|---|---|
| 01/02 | 3 | Probe number |
| 01/02 | 4 | Temperature, Celsius = raw - 50 |
| 01/02 | 5 | Probe battery raw |
| 01/02 | 6 | Food type ID |
| 01/02 | 7 | Target Celsius = raw - 50 |
| 01/02 | 8 | Status |
| 0F | 4–5 | Big-endian timer value (units to confirm) |
| 0F | 6 | Dock battery raw |
| 0F | 7 | Status |
| 0F | 8 | Probe count |
| FF | 8 | Contact/protocol version in APK; not exposed yet |

Probe status byte: bit 0 low-battery alarm, bit 1 high-temperature alarm,
bit 2 reception flag, bit 3 no signal (app masks live temperature).
The app only updates the probe battery display when bit 2 is set.
Higher bits are not exposed until their interpretation is verified.
Dock status byte: bit 0 Fahrenheit (0 Celsius), bit 1 sound, bit 2 study
mode, bit 3 timer active, bit 6 alarm. Higher/other mode bits are deferred.
The two probe slots have distinct timestamps. A fresh packet is not the
same as a connected probe: the no-signal flag masks live temperature.

## Battery

The app decodes voltage-related integer as raw + 122. The exact icon
thresholds below are applied to the **raw byte**, independently per type.

| State | Dock raw | Probe raw |
|---|---:|---:|
| Full | >=153 | >=138 |
| Half | 136–152 | 120–137 |
| Low | 98–135 | 90–119 |
| Alarm | 0–97 | 0–89 |

Raw dock 180 and 179 map to integer 302 and 301, respectively; both are
full according to the icon logic. No percentage or actual charge state is inferred.
Actual battery voltage has not been verified and is not exposed. Raw bytes
and APK status thresholds remain available.

## Experimental write formats (b6)

Outbound app frames use CC AA 0A and XOR across bytes 0–8. Dock writes
use type 0F, timer big-endian and flags for display unit, sound, timer
and alarm. Probe writes use types 01/02. b6 supports only probe 1 manual
target and dock sound through opt-in entities. Source: APK send2BLE and
characteristicChange. Target payload is current raw temperature, decoded
battery (raw + 122) modulo 256, food ID 0, target + 50, current taste
nibble (status & 0xF0). Unknown signed upper mode rejected. Dock sound
payload is current timer MSB/LSB, zero, C/F bit and requested sound bit,
zero. Reject other dock flags (including timer and alarm). No optimistic state,
no replay across reconnects. Physical writes are not yet tested.

## Future wakeup research (not implemented)

The APK can advertise a wake-up packet using FBB0, manufacturer ID
0x42AA, bytes A1 0D 81 00 followed by six MAC bytes and checksum
(sum of the ten preceding bytes + 236) modulo 256. Physical effect and
adapter support unverified. No advertising in this release.

No ambient sensor, percentage curve or other OEM compatibility is confirmed.
