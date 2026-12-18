# HA Bluetooth routing (dev4)

The adapter resolves a connectable BLEDevice through HA on every connection attempt and uses bleak-retry-connector with one attempt; the transport owns exponential backoff. ESPHome proxies must support active connections and have a free slot. HA selects the route. RSSI is the last connectable advertisement, not a live connection measurement. No direct proxy configuration or firmware writes. Physical proxy failover and HA API compatibility are not yet verified.
