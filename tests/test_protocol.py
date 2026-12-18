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
