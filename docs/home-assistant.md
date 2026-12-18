# Home Assistant (dev3)

Experimental config flow supports Bluetooth discovery and manual MAC entry. Manual entry validates format only. Five entities are provided: probe temperature, target temperature, display unit, invalid frame count and connection status. Coordinator polls the in-memory snapshot every two seconds; BLE remains notification-driven. Stale temperatures become unavailable. No writes, battery percentages or timer controls. HA runtime, config flow and proxy routing still require testing; standalone CI does not validate HA APIs. No HACS release yet.
