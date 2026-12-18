# BLE transport (dev2)

Read-only notification subscription. Discovery matches the observed advertising name or service UUID; matching is a candidate filter, not proof of compatibility.
The transport accepts a synchronous client factory receiving a disconnect callback. The standalone adapter uses Bleak; Home Assistant Bluetooth and ESPHome proxy routing are not yet implemented.
Reconnect delay grows from 1 to 60 seconds and resets after a session lasting at least 30 seconds. Connect and subscription have timeouts. Probe and base freshness are tracked independently (15 seconds by default); retained values must not be exposed as available when stale or disconnected.
No application characteristic writes or firmware operations are performed.
Mock tests cover subscription, decoding, invalid frames, freshness, discovery and shutdown. Physical device and reconnect behavior still require verification.
