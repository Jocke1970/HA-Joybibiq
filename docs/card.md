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
# Optional overrides (enabled controls are normally discovered automatically):
# target_control: number.joybibiq_target_setting
# sound_control: switch.joybibiq_sound_setting
```

Replace entity IDs with actual IDs. Optional diagnostics: valid_frames, connection_attempts, sessions, probe_raw_5, base_raw_6, base_battery_status, probe_battery_status.

The single-row header shows temperature, signed target minus temperature (negative means above target), target, and Bluetooth status. Target gently pulses at 2–5 °C remaining, faster below 2 °C, is green at target and red above. Reduced-motion disables animation. The target in the header opens the Temperature panel; direct sound toggle is beside Bluetooth. Target adjustment and presets sit below the graph, no extra confirmation or optimistic update. Enabled controls are resolved from the same Joybibiq device and translation key (probe 1 only); optional target_control/sound_control override automatic discovery. Disabled/unavailable controls send nothing. Only errors are surfaced. Both collapsed expanders appear side by side only when connected; the selected panel spans the full width. The progress indicator is current temperature divided by target, not cooking completion.

History uses Home Assistant's authenticated history REST API (Recorder), loaded when the graph opens or the range changes, refreshed every five minutes while open and merged with live state changes. Choose 1, 2, 6, 12 or 24 hours (default: 2, configurable using history_hours). Known unknown/unavailable states leave gaps. Constant recorded states remain horizontal; outages without any recorded availability change cannot be reconstructed. The dotted line represents the current target, not historical targets. Recorder must include the probe entity; an API error or missing history is shown explicitly. Period selection resets to the configured default when the card is recreated. No separate database.

The header uses the bundled JOYBIBIQ icon at `/joybibiq/icon.png`, with the thermometer icon as a fallback. No external image host is required. Swedish and English follow HA language. No ETA or battery percentage. Browser rendering and real HA Recorder behavior require physical validation.

## Quick presets

The card defaults to temperature-only presets (manual food ID 0), **not OEM
food programs**. Whole beef/pork cuts: 63 °C plus at least 3 minutes rest;
ground beef/pork: 72 °C (rounded up); poultry: 74 °C; fish: 63 °C. These
are based on [FoodSafety.gov minimum internal temperatures](https://www.foodsafety.gov/food-safety-charts/safe-minimum-internal-temperatures).
Place the probe correctly; the target and alarm are not a guarantee of safe
cooking. Follow applicable local food-safety advice.

Icons, labels and temperatures can be replaced per card. Values are whole °C
(0–100), displayed in the control's configured unit. A preset sends a single
number.set_value action immediately. No save or confirmation popup, and no
optimistic change of state. The back end still waits for validated BLE readback.
Manual adjustment uses +/- or a numeric field (Enter/blur commits). Controls
are locked during a pending action; a failure displays a message. The selected
preset uses a solid accent background and checkmark. Only one preset can
be selected: a unique temperature match is highlighted automatically; for
duplicate temperatures (e.g. fish and whole cuts at 63 °C), the last explicit
choice is remembered in the card instance while its target still matches.
After a reload, disconnect or target change, an ambiguous match is not marked.

```yaml
presets:
  - name: Mäskning
    icon: mdi:beer
    temperature: 66
  - name: Kylning
    icon: mdi:snowflake
    temperature: 20
```

Set `presets: []` to hide the quick presets. Keep the existing resource URL.
