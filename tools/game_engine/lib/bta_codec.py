"""Decode the observed seven-table FM27 ball-physics BTA dialect.

The tables are sparse rows of packed u32 words. Axis units, storage-order
assignment of A versus C, and word bitfield semantics are not established.
"""
from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass

_HEADER = struct.Struct('<HB6iBHB')
_AXES = struct.Struct('<9f')
_PREFIX = bytes.fromhex('0908000016000104')
_HEADER_CANDIDATE = re.compile(rb'(?=(?P<dims>..[\x0c\x19]).{24}[\x08\x0a](?P=dims))', re.S)


@dataclass(frozen=True)
class Axis:
    lower: float
    upper_exclusive: float
    step: float
    samples: int


@dataclass(frozen=True)
class Table:
    header_offset: int
    rows_offset: int
    axes_offset: int
    end_offset: int
    unknown_u16: int
    bounds_tenths: tuple[int, ...]
    row_limit: int
    axes: tuple[Axis, ...]
    row_offsets: tuple[int, ...]
    rows: tuple[tuple[int, ...], ...]

    def row_at(self, index: int) -> tuple[int, ...]:
        """Read by serialized row index; no unverified spatial axis order."""
        if not 0 <= index < len(self.rows):
            raise IndexError(index)
        return self.rows[index]


def _candidate_offsets(raw):
    for match in _HEADER_CANDIDATE.finditer(raw, len(_PREFIX)):
        offset = match.start()
        _, width, a, b, c, d, e, f, _, _, _ = _HEADER.unpack_from(raw, offset)
        if all(0 <= lo < hi <= 1000 for lo, hi in ((a, b), (c, d), (e, f))) and width <= 25:
            yield offset


def decode_bta(raw: bytes) -> tuple[Table, ...]:
    if not raw.startswith(_PREFIX):
        raise ValueError('unsupported BTA prefix')
    offsets = list(_candidate_offsets(raw))
    if len(offsets) != 7 or offsets[0] != len(_PREFIX):
        raise ValueError(f'expected seven BTA headers, found {offsets}')
    tables = []
    for offset, end in zip(offsets, offsets[1:] + [len(raw)]):
        u16, width, *bounds, limit, duplicate, width2 = _HEADER.unpack_from(raw, offset)
        if (u16, width) != (duplicate, width2):
            raise ValueError('BTA repeated header mismatch')
        start, stop = offset + _HEADER.size, end - _AXES.size
        if start > stop:
            raise ValueError('BTA table overlaps footer')
        values = _AXES.unpack_from(raw, stop)
        axes = []
        for i in range(3):
            lo, hi, step = values[3*i:3*i+3]
            if not all(math.isfinite(x) for x in (lo, hi, step)) or not (lo < hi and step > 0):
                raise ValueError('invalid BTA axis')
            n = (hi - lo)/step
            if not math.isclose(n, round(n), rel_tol=1e-6) or round(n) < 1:
                raise ValueError('BTA axis does not yield integer dimension')
            if any(not math.isclose(x*10, y, abs_tol=1e-4)
                   for x, y in zip((lo, hi), bounds[2*i:2*i+2])):
                raise ValueError('BTA axis/header bound mismatch')
            axes.append(Axis(lo, hi, step, round(n)))
        count = math.prod(axis.samples for axis in axes)
        if width != axes[1].samples or count > stop - start:
            raise ValueError('BTA row dimensions mismatch')
        pos = start
        row_offsets, rows = [], []
        for _ in range(count):
            if pos >= stop:
                raise ValueError('truncated BTA rows')
            n = raw[pos]
            after = pos + 1 + 4*n
            if n > limit or after > stop:
                raise ValueError(f'invalid BTA row at {pos:#x}')
            row_offsets.append(pos)
            rows.append(struct.unpack_from(f'<{n}I', raw, pos + 1))
            pos = after
        if pos != stop or max(map(len, rows)) not in (0, limit):
            raise ValueError('BTA rows did not close exactly at axis footer')
        tables.append(Table(offset, start, stop, end, u16, tuple(bounds), limit,
                            tuple(axes), tuple(row_offsets), tuple(rows)))
    return tuple(tables)


def encode_bta(tables: tuple[Table, ...]) -> bytes:
    out = bytearray(_PREFIX)
    for table in tables:
        width = table.axes[1].samples
        out += _HEADER.pack(table.unknown_u16, width, *table.bounds_tenths,
                            table.row_limit, table.unknown_u16, width)
        for row in table.rows:
            out += struct.pack(f'<B{len(row)}I', len(row), *row)
        out += _AXES.pack(*(x for a in table.axes for x in (a.lower, a.upper_exclusive, a.step)))
    return bytes(out)
