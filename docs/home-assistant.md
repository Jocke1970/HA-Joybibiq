# Home Assistant (2026.12.0b8)

Read-only config flow supports Bluetooth discovery or manual MAC entry.
The coordinator updates the snapshot every two seconds; BLE stays notification-driven.
Existing entity IDs are retained. The dock and probe 1 have battery status entities
and status flags. Probe 2 decoding is independent; its entities are disabled by
default until a two-probe device is validated. Enable them in the entity registry
if needed. A fresh no-signal probe packet masks its live temperature, but its target
remains readable. Probe battery entities require a fresh packet with reception
flag set. Stale values become unavailable. Raw and decoded battery integers are optional diagnostics (disabled by default). No estimated voltage entities.
No percentage or timer controls. Standalone CI does not validate HA APIs;
physical HA and proxy tests are still required.

## Experimental controls (b6)

Existing read-only sensor IDs stay unchanged. Enable the new disabled-by-default
number (Set target temperature (beta)) and switch (Sound (beta)) explicitly in
the entity registry to test. No writes on startup/reconnect; no automatic retries.
The number targets probe 1 only, 0–100 °C in whole degrees, and selects manual
food ID 0 (as in the APK). Sound is available only in the two known safe dock
flags (C/F and sound); active timer, alarm or other mode bits block it.
Commands require fresh state and a writable characteristic under the known
service. Fresh checksum-valid readback in the same BLE session is required
within 8 seconds of sending. Errors are surfaced to HA; a timeout means the
result is unknown, not that the hardware necessarily ignored the command.
Test while idle using a small target change and compare the reported target;
then toggle sound and check that other settings are unchanged. The user confirmed probe 1 target and dock sound changes work without
noticeable delay on their device after b6. Other devices remain unverified. Do not rely on these experimental controls as a safety alarm.
