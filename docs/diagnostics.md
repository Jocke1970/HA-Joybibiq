# Diagnostics (dev5)

Counters are session-runtime only and reset on integration reload. Raw byte sensors are disabled by default and have no battery units. A 45-second valid-notification watchdog reconnects silent sessions; individual measurement freshness remains 15 seconds. Diagnostic export omits address and entry metadata. No persistent connection history is stored. HA runtime and physical dock/undock behavior still require validation.
