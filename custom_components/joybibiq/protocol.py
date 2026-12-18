"""Pure decoder for observed Joybibiq frames."""
from dataclasses import dataclass
from functools import reduce
from operator import xor

@dataclass(frozen=True)
class ProbeData:
    temperature_c: int
    target_c: int
    unknown: bytes

@dataclass(frozen=True)
class BaseData:
    fahrenheit: bool
    raw_payload: bytes

@dataclass(frozen=True)
class UnknownData:
    packet_type: int
    payload: bytes

def decode(data: bytes) -> ProbeData | BaseData | UnknownData:
    """Decode one complete frame; reject malformed frames."""
    if len(data) != 10 or data[:2] != b"\xcc\xdd" or data[2] != len(data):
        raise ValueError("Invalid frame structure")
    if reduce(xor, data[:-1], 0) != data[-1]:
        raise ValueError("Invalid checksum")
    if data[3] == 1:
        return ProbeData(data[4] - 50, data[7] - 50, bytes((data[5], data[6], data[8])))
    if data[3] == 15:
        return BaseData(bool(data[7] & 1), bytes(data[4:9]))
    return UnknownData(data[3], bytes(data[4:9]))
