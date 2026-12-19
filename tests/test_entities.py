"""Entity behavior with minimal HA API stubs; not a full HA runtime test."""
import importlib
import sys
import types
import unittest
from unittest.mock import patch
from custom_components.joybibiq.transport import Transport
from test_protocol import frame


def module(name, **attrs):
    result = types.ModuleType(name)
    result.__dict__.update(attrs)
    return result


class CommonEntity:
    available = True

    def __init__(self, entry, key):
        self.transport = entry.runtime_data[0]


class SensorEntity:
    pass


class BinarySensorEntity:
    pass


def constants(*names):
    return types.SimpleNamespace(**{name: name for name in names})


class EntityTests(unittest.TestCase):
    def setUp(self):
        modules = {
            "homeassistant": module("homeassistant"),
            "homeassistant.components": module("homeassistant.components"),
            "homeassistant.components.sensor": module(
                "homeassistant.components.sensor", SensorEntity=SensorEntity,
                SensorDeviceClass=constants("SIGNAL_STRENGTH", "TEMPERATURE", "ENUM", "VOLTAGE"),
                SensorStateClass=constants("MEASUREMENT")),
            "homeassistant.components.binary_sensor": module(
                "homeassistant.components.binary_sensor", BinarySensorEntity=BinarySensorEntity,
                BinarySensorDeviceClass=constants("CONNECTIVITY", "BATTERY", "PROBLEM")),
            "homeassistant.const": module(
                "homeassistant.const", UnitOfTemperature=constants("CELSIUS"),
                EntityCategory=constants("DIAGNOSTIC")),
            "custom_components.joybibiq.entity": module(
                "custom_components.joybibiq.entity", JoybibiqEntity=CommonEntity),
        }
        ctx = patch.dict(sys.modules, modules)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.sensor = importlib.import_module("custom_components.joybibiq.sensor")
        self.binary = importlib.import_module("custom_components.joybibiq.binary_sensor")
        for name in ("custom_components.joybibiq.sensor", "custom_components.joybibiq.binary_sensor"):
            self.addCleanup(sys.modules.pop, name, None)
        self.now = 100.0
        self.transport = Transport(lambda cb: None, clock=lambda: self.now)
        self.transport.state.connected = True
        self.entry = types.SimpleNamespace(data={"address": "test"}, runtime_data=(self.transport, None))

    def test_existing_entities_and_battery_gate(self):
        self.transport._notification(None, frame("0f 01 2c b4 02 01"))
        self.transport._notification(None, frame("01 4a 62 00 66 0c"))
        sensor = lambda key: self.sensor.JoybibiqSensor(self.entry, key)
        dock = sensor("base_battery_status")
        self.assertTrue(dock.available)
        self.assertEqual(dock.native_value, "full")
        self.assertEqual(sensor("base_raw_6").native_value, 180)
        self.assertFalse(sensor("probe_temperature").available)
        self.assertIsNone(sensor("probe_temperature").native_value)
        self.assertTrue(sensor("target_temperature").available)
        self.assertEqual(sensor("target_temperature").native_value, 52)
        self.assertTrue(sensor("probe_battery_status").available)
        self.assertEqual(sensor("probe_battery_status").native_value, "low")
        self.assertFalse(sensor("probe2_temperature").available)
        self.assertFalse(sensor("base_estimated_voltage")._attr_entity_registry_enabled_default)
        disconnected = self.binary.PacketFlagSensor(self.entry, "probe", "connected")
        self.assertTrue(disconnected.available)
        self.assertFalse(disconnected.is_on)
        self.transport._notification(None, frame("01 4a 62 00 66 00"))
        self.assertFalse(sensor("probe_battery_status").available)
        self.assertTrue(sensor("probe_temperature").available)
        self.assertTrue(disconnected.is_on)
        self.now += 16
        self.assertFalse(dock.available)
        self.assertFalse(disconnected.available)

    def test_probe2_independent_and_disabled_by_default(self):
        self.transport._notification(None, frame("02 43 90 03 66 04"))
        sensor = self.sensor.JoybibiqSensor(self.entry, "probe2_temperature")
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.native_value, 17)
        self.assertFalse(sensor._attr_entity_registry_enabled_default)
        self.assertFalse(self.sensor.JoybibiqSensor(self.entry, "probe_temperature").available)

    def test_entity_keys_translated(self):
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "custom_components/joybibiq"
        self.assertEqual(len(self.sensor.KEYS), len(set(self.sensor.KEYS)))
        for file in ("strings.json", "translations/en.json", "translations/sv.json"):
            entity = json.loads((root / file).read_text())["entity"]
            self.assertEqual(set(self.sensor.KEYS), set(entity["sensor"]))
            binary_keys = {"connected"} | {
                prefix + "_" + flag for prefix in ("probe", "probe2")
                for flag in self.binary.PROBE_FLAGS
            } | {"base_" + flag for flag in self.binary.BASE_FLAGS}
            self.assertEqual(binary_keys, set(entity["binary_sensor"]))
            for key in ("base_battery_status", "probe_battery_status", "probe2_battery_status"):
                self.assertEqual(set(entity["sensor"][key]["state"]), {"full", "half", "low", "alarm"})
