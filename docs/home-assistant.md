# Home Assistant (2026.12.0b5)

Read-only config flow supports Bluetooth discovery or manual MAC entry.
The coordinator updates the snapshot every two seconds; BLE stays notification-driven.
Existing entity IDs are retained. The dock and probe 1 have battery status entities
and status flags. Probe 2 decoding is independent; its entities are disabled by
default until a two-probe device is validated. Enable them in the entity registry
if needed. A fresh no-signal probe packet masks its live temperature, but its target
remains readable. Probe battery entities require a fresh packet with reception
flag set. Stale values become unavailable. Raw and decoded battery integers are optional diagnostics (disabled by default). No estimated voltage entities.
No percentage, timer controls or writes. Standalone CI does not validate HA APIs;
physical HA and proxy tests are still required.
