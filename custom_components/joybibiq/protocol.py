"""Decoder and experimental write encoder: observed packets and JOYBIBIQ 7.6.6 APK."""
from dataclasses import dataclass
from functools import reduce
from operator import xor


class ChecksumError(ValueError):
    """Frame has the wrong XOR checksum."""


def battery_status(raw: int, *, base: bool) -> str:
    """Apply the exact thresholds from RepeterTestFragment."""
    value = raw + 122
    full, half, low = (275, 258, 220) if base else (260, 242, 212)
    return "full" if value >= full else "half" if value >= half else "low" if value >= low else "alarm"


@dataclass(frozen=True)
class ProbeData:
    temperature_c: int
    target_c: int
    unknown: bytes  # Retained for existing diagnostics; bytes 5, 6, 8.
    probe_id: int = 1

    @property
    def battery_raw(self):
        return self.unknown[0]

    @property
    def battery_value(self):
        return self.battery_raw + 122

    @property
    def battery_status(self):
        return battery_status(self.battery_raw, base=False)

    @property
    def food_type(self):
        return self.unknown[1]

    @property
    def status(self):
        return self.unknown[2]

    @property
    def low_battery(self):
        return bool(self.status & 0x01)

    @property
    def high_temperature(self):
        return bool(self.status & 0x02)

    @property
    def received(self):
        return bool(self.status & 0x04)

    @property
    def no_signal(self):
        return bool(self.status & 0x08)


@dataclass(frozen=True)
class BaseData:
    fahrenheit: bool
    raw_payload: bytes

    @property
    def timer_value(self):
        return int.from_bytes(self.raw_payload[:2], "big")

    @property
    def battery_raw(self):
        return self.raw_payload[2]

    @property
    def battery_value(self):
        return self.battery_raw + 122

    @property
    def battery_status(self):
        return battery_status(self.battery_raw, base=True)

    @property
    def status(self):
        return self.raw_payload[3]

    @property
    def sound_enabled(self):
        return bool(self.status & 0x02)

    @property
    def study_mode(self):
        return bool(self.status & 0x04)

    @property
    def timer_enabled(self):
        return bool(self.status & 0x08)

    @property
    def alarm(self):
        return bool(self.status & 0x40)

    @property
    def probe_count(self):
        return self.raw_payload[4]


@dataclass(frozen=True)
class UnknownData:
    packet_type: int
    payload: bytes


def decode(data: bytes) -> ProbeData | BaseData | UnknownData:
    """Decode one complete frame; retain established checksum validation."""
    if len(data) != 10 or data[:2] != b"\xcc\xdd" or data[2] != len(data):
        raise ValueError("Invalid frame structure")
    if reduce(xor, data[:-1], 0) != data[-1]:
        raise ChecksumError("Invalid checksum")
    if data[3] in (1, 2):
        return ProbeData(data[4] - 50, data[7] - 50,
                         bytes((data[5], data[6], data[8])), data[3])
    if data[3] == 15:
        return BaseData(bool(data[7] & 1), bytes(data[4:9]))
    return UnknownData(data[3], bytes(data[4:9]))


def _outbound(packet_type: int, payload: bytes) -> bytes:
    data = bytes((0xCC, 0xAA, 10, packet_type)) + payload
    return data + bytes((reduce(xor, data, 0),))


def encode_target(packet: ProbeData, target: int) -> bytes:
    """APK send2BLE(1); custom target selects food ID 0."""
    if type(target) is not int or not 0 <= target <= 100:
        raise ValueError("Target must be a whole Celsius degree between 0 and 100")
    if packet.probe_id != 1 or packet.no_signal or not packet.received:
        raise ValueError("Probe 1 must have fresh reception")
    if packet.status & 0x80:
        raise ValueError("Unsupported probe mode")
    # APK casts decoded battery (raw + 122) to a Java byte, not raw.
    # Preserve taste level (upper nibble), omit incoming status flags.
    return _outbound(1, bytes((packet.temperature_c + 50,
                               packet.battery_value & 0xFF, 0,
                               target + 50, packet.status & 0xF0)))


def encode_sound(packet: BaseData, enabled: bool) -> bytes:
    """APK send2BLE(15); block active timers, alarms and unknown modes."""
    if type(enabled) is not bool:
        raise ValueError("Sound must be boolean")
    if packet.status & ~0x03:
        raise ValueError("Dock has an active timer, alarm or unsupported mode")
    flags = (packet.status & 0x01) | (0x02 if enabled else 0)
    return _outbound(15, packet.raw_payload[:2] + bytes((0, flags, 0)))
