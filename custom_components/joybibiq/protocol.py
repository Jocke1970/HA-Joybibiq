"""Read-only decoder: observed packets and JOYBIBIQ 7.6.6 APK."""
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


def estimated_voltage(raw: int) -> float | None:
    """APK helper scale; physical units on this model are not yet measured."""
    return None if raw == 255 else (raw + 122) / 100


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
    def estimated_voltage(self):
        return estimated_voltage(self.battery_raw)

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
    def estimated_voltage(self):
        return estimated_voltage(self.battery_raw)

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
