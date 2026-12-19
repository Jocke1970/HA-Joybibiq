# BLE transport

Read-only notification subscription. Discovery matches the observed advertising name or service UUID; matching is a candidate filter, not proof of compatibility.

The HA adapter gates each connection attempt on a fresh connectable advertisement and resolves a current route. The transport accepts an optional asynchronous device gate and a synchronous client factory receiving a disconnect callback. The standalone adapter uses Bleak without the HA gate.

The worker transitions through WAITING_FOR_DEVICE, CONNECTING, SUBSCRIBING, CONNECTED, DISCONNECTING and BACKOFF. STOPPED means the worker has been unloaded. Connection attempts are counted only after the device gate opens; connected is true only after successful subscription. Each attempt owns its own callbacks; callbacks from old sessions are ignored. Current link state is also checked every five seconds, even if a disconnect callback is missed.

Reconnect delay grows from 1 to 60 seconds and resets only after at least 30 seconds in a subscribed session with valid notifications. Connect, subscription and cleanup have timeouts. A 45-second valid-notification watchdog reconnects silent sessions. Probe and base freshness are tracked independently (15 seconds by default); retained values must not be exposed as available when stale or disconnected.

No application characteristic writes or firmware operations are performed. Mock tests cover subscription, decoding, invalid frames, freshness, discovery, retry, stale callbacks, missing callbacks, advertisement waiting and shutdown. Physical reconnect behavior still requires verification.
