# Joybibiq Premium card

After setting up the integration, register `/joybibiq/joybibiq-card.js` as a JavaScript module in dashboard resources. The bundled file is served automatically; resource registration is manual.

```yaml
type: custom:joybibiq-card
probe: sensor.joybibiq_probe_temperature
target: sensor.joybibiq_target_temperature
connected: binary_sensor.joybibiq_connected
rssi: sensor.joybibiq_rssi
invalid_frames: sensor.joybibiq_invalid_frames
```

Replace entity IDs with actual IDs. Optional keys: valid_frames, connection_attempts, sessions, probe_raw_5, base_raw_6. History is collected in the open card for up to two hours (1800 samples); no recorder history fetch yet. Target indicator is current temperature divided by target, not cooking completion. No ETA or battery percentage. Swedish and English follow HA language. Browser rendering remains unverified.


The header uses the bundled JOYBIBIQ icon at `/joybibiq/icon.png`, with the thermometer icon as a fallback. No external image host is required.
