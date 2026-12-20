# Joybibiq Premium card

After setting up the integration, register `/joybibiq/joybibiq-card.js` as a JavaScript module in dashboard resources. The bundled file is served automatically; resource registration is manual. Keep the resource URL fixed; no manual version query parameters. The static route disables caching.

```yaml
type: custom:joybibiq-card
probe: sensor.joybibiq_probe_temperature
target: sensor.joybibiq_target_temperature
connected: binary_sensor.joybibiq_connected
rssi: sensor.joybibiq_rssi
invalid_frames: sensor.joybibiq_invalid_frames
base_battery_status: sensor.joybibiq_base_battery_status
probe_battery_status: sensor.joybibiq_probe_battery_status
history_hours: 2
# Optional, after explicitly enabling experimental write entities:
# target_control: number.joybibiq_target_setting
# sound_control: switch.joybibiq_sound_setting
```

Replace entity IDs with actual IDs. Optional diagnostics: valid_frames, connection_attempts, sessions, probe_raw_5, base_raw_6, base_battery_status, probe_battery_status.

The single-row header shows temperature, signed target minus temperature (negative means above target), target, and Bluetooth status. Target gently pulses at 2–5 °C remaining, faster below 2 °C, is green at target and red above. Reduced-motion disables animation. Optional target_control and sound_control open HA more-info controls; otherwise readings remain read-only. Both collapsed expanders appear side by side only when connected; the selected panel spans the full width. The progress indicator is current temperature divided by target, not cooking completion.

History uses Home Assistant's authenticated history REST API (Recorder), loaded when the graph opens or the range changes, refreshed every five minutes while open and merged with live state changes. Choose 1, 2, 6, 12 or 24 hours (default: 2, configurable using history_hours). Known unknown/unavailable states leave gaps. Constant recorded states remain horizontal; outages without any recorded availability change cannot be reconstructed. The dotted line represents the current target, not historical targets. Recorder must include the probe entity; an API error or missing history is shown explicitly. Period selection resets to the configured default when the card is recreated. No separate database.

The header uses the bundled JOYBIBIQ icon at `/joybibiq/icon.png`, with the thermometer icon as a fallback. No external image host is required. Swedish and English follow HA language. No ETA or battery percentage. Browser rendering and real HA Recorder behavior require physical validation.
