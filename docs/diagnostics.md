# Diagnostics

Counters are session-runtime only and reset on integration reload. Raw byte sensors remain disabled by default and have no battery units. Battery icon states follow APK thresholds; optional estimated voltage sensors remain disabled until physically verified. The checksum_errors counter is a subset of invalid_frames, and malformed frames never refresh measurements. Probe 2 is independently tracked. Probe battery readings require the reception flag. A 45-second valid-notification watchdog reconnects silent sessions; individual measurement freshness remains 15 seconds.

The diagnostic export includes the current transport phase, retry delay, last error type and phase of the last failure (retained after recovery). The Bluetooth section shows the age and RSSI of the latest connectable advertisement and the advertisement used for the last attempted connection. Scanner sources are anonymized as session-local labels; these identify advertisement sources, not necessarily the actual connection route.

Diagnostic export omits device and scanner addresses and entry metadata. No persistent connection history is stored. HA runtime and physical dock/undock behavior still require validation.

