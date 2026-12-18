# Joybibiq Premium card

For development testing, copy `custom_components/joybibiq/www/joybibiq-card.js` to `/config/www/joybibiq-card.js`, then register `/local/joybibiq-card.js` as a JavaScript module in dashboard resources. Automatic installation is not implemented yet.

```yaml
type: custom:joybibiq-card
probe: sensor.joybibiq_probe_temperature
target: sensor.joybibiq_target_temperature
connected: binary_sensor.joybibiq_connected
rssi: sensor.joybibiq_rssi
invalid_frames: sensor.joybibiq_invalid_frames
```

Replace entity IDs with actual IDs. Optional keys: valid_frames, connection_attempts, sessions, probe_raw_5, base_raw_6. History is collected in the open card for up to two hours (1800 samples); no recorder history fetch yet. Target indicator is current temperature divided by target, not cooking completion. No ETA or battery percentage. Swedish and English follow HA language. Browser rendering remains unverified.
