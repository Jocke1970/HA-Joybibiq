import unittest
from functools import reduce
from operator import xor
from custom_components.joybibiq.protocol import decode, ProbeData, BaseData, UnknownData

def frame(payload):
    raw = bytes.fromhex("cc dd 0a " + payload)
    return raw + bytes([reduce(xor, raw, 0)])

class ProtocolTests(unittest.TestCase):
    def test_observed_probe(self):
        self.assertEqual(decode(bytes.fromhex("cc dd 0a 01 4a 62 00 66 0c 58")), ProbeData(24, 52, bytes.fromhex("62 00 0c")))

    def test_targets(self):
        for raw, expected in [("66", 52), ("6e", 60), ("7d", 75)]:
            self.assertEqual(decode(frame("01 52 80 07 " + raw + " 04")).target_c, expected)

    def test_units(self):
        for raw, expected in [("02", False), ("03", True)]:
            self.assertEqual(decode(frame("0f 01 2c 7d " + raw + " 01")).fahrenheit, expected)

    def test_unknown(self):
        self.assertIsInstance(decode(bytes.fromhex("cc dd 0a ff 10 15 0f 02 00 ec")), UnknownData)

    def test_invalid(self):
        good = frame("01 52 80 07 7d 04")
        for bad in [b"", good[:-1], good[:-1] + bytes([good[-1] ^ 1]), b"\x00" + good[1:]]:
            with self.assertRaises(ValueError):
                decode(bad)


    def test_dock_thresholds(self):
        for raw, status in [(0, "alarm"), (97, "alarm"), (98, "low"),
                            (135, "low"), (136, "half"), (152, "half"),
                            (153, "full"), (179, "full"), (180, "full"), (255, "full")]:
            with self.subTest(raw=raw):
                packet = decode(frame(f"0f 01 2c {raw:02x} 02 01"))
                self.assertEqual(packet.battery_value, raw + 122)
                self.assertEqual(packet.battery_status, status)
        self.assertAlmostEqual(decode(frame("0f 00 00 b3 00 01")).estimated_voltage, 3.01)
        self.assertIsNone(decode(frame("0f 00 00 ff 00 01")).estimated_voltage)

    def test_probe_thresholds_and_number(self):
        for raw, status in [(89, "alarm"), (90, "low"), (119, "low"),
                            (120, "half"), (137, "half"), (138, "full")]:
            for number in (1, 2):
                packet = decode(frame(f"{number:02x} 4a {raw:02x} 03 66 04"))
                self.assertEqual(packet.battery_value, raw + 122)
                self.assertEqual(packet.battery_status, status)
                self.assertEqual(packet.probe_id, number)
                self.assertEqual(packet.temperature_c, 24)
                self.assertEqual(packet.target_c, 52)
                self.assertEqual(packet.food_type, 3)

    def test_flags_independently(self):
        for bit, field in [(0, "low_battery"), (1, "high_temperature"),
                           (2, "received"), (3, "no_signal")]:
            packet = decode(frame(f"01 4a 62 00 66 {1 << bit:02x}"))
            for name in ("low_battery", "high_temperature", "received", "no_signal"):
                self.assertEqual(getattr(packet, name), name == field)
        for bit, field in [(0, "fahrenheit"), (1, "sound_enabled"),
                           (2, "study_mode"), (3, "timer_enabled"), (6, "alarm")]:
            packet = decode(frame(f"0f 01 2c b4 {1 << bit:02x} 02"))
            self.assertEqual(packet.timer_value, 300)
            self.assertEqual(packet.probe_count, 2)
            for name in ("fahrenheit", "sound_enabled", "study_mode", "timer_enabled", "alarm"):
                self.assertEqual(getattr(packet, name), name == field)
        observed = decode(bytes.fromhex("cc dd 0a 01 4a 62 00 66 0c 58"))
        self.assertTrue(observed.no_signal)
        self.assertTrue(observed.received)
