"""Conservative decoder for the FM27 role-registry memory span.

The native binary-search routine establishes an 0x58-byte record stride. This
module deliberately treats records as opaque; field meanings/weight formulas
must be established from native consumers or live data before interpretation.
"""
from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import Iterable

ENTRY_SIZE = 0x58

@dataclass(frozen=True)
class RegistrySpan:
    begin: int
    end: int
    entry_size: int = ENTRY_SIZE

    @property
    def byte_length(self) -> int:
        return self.end - self.begin

    @property
    def count(self) -> int:
        if self.entry_size <= 0 or self.byte_length < 0 or self.byte_length % self.entry_size:
            raise ValueError("registry bounds are not an integral number of records")
        return self.byte_length // self.entry_size


def decode_span(raw: bytes, begin: int = 0, end: int | None = None) -> list[bytes]:
    """Split contiguous records; no unsupported field interpretation."""
    if end is None:
        end = begin + len(raw)
    span = RegistrySpan(begin, end)
    if span.byte_length != len(raw):
        raise ValueError("read length does not match [begin,end)")
    n = span.count
    return [raw[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE] for i in range(n)]


def position_names(mask: int, bit_names: dict[str, int]) -> tuple[str, ...]:
    """Translate a verified position bitmask; unknown bits are not discarded."""
    return tuple(name for name, bit in bit_names.items() if mask & bit)


def pointer_stride_count(begin: int, end: int) -> int:
    """Legacy erroneous interpretation, retained solely to expose the bug."""
    if end < begin or (end - begin) % 8:
        raise ValueError("invalid pointer-array span")
    return (end - begin) // 8


def audit_capture(begin: int, end: int) -> dict[str, int | bool]:
    """Recalculate the previously recorded bounds without reading process memory."""
    span = RegistrySpan(begin, end)
    legacy_count = (end - begin) // 8
    return {
        "byte_length": span.byte_length,
        "record_count_0x58": span.count,
        "legacy_pointer_count_8": legacy_count,
        "legacy_count_is_wrong": legacy_count != span.count,
    }


def f32_fields(record: bytes, offsets: Iterable[int]) -> dict[int, float]:
    """Decode explicitly requested float offsets; semantics remain caller-owned."""
    if len(record) != ENTRY_SIZE:
        raise ValueError("record must be exactly 0x58 bytes")
    return {off: struct.unpack_from('<f', record, off)[0] for off in offsets}
