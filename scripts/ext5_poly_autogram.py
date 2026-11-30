"""Trace-assisted poly-reader grammar derivation for table_extra_3.

For each polymorphic tag occurrence the slot-18 reader is emulated by Unicorn
against the real payload bytes (scripts/ext5_unicorn_trace.py machinery), the
(offset, size) list is converted into a grammar:
  fixed fields, ('blob', off) for u32-len strings, and ver-gated choices are
already resolved (DB version is fixed at 4000).  The derived grammar is cached
per tag in scratch/ext5_server_extra/poly_grammars.json and re-used for every
later occurrence; a mismatch on a later object raises immediately.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

CACHE = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'poly_grammars.json'
VTMAP = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'poly_vtables.json'
TAGMAP = cfg.SCRATCH_DIR / 'ext5_server_extra' / 'poly_tag_map.json'

READER_VA = {t: int(v, 16) for t, (_, v) in
             json.loads(TAGMAP.read_text()).items()}
VTABLE_VA = {t: int(v, 16) for t, v in json.loads(VTMAP.read_text()).items()
             if v}


def trace_reader(payload: bytes, offset: int, tag: int):
    """Emulate the tag reader at `offset`; return (ops, consumed)."""
    from ext5_unicorn_trace import Tracer
    t = Tracer(payload)
    vptr = VTABLE_VA.get(str(tag), 0)
    res = t.run(READER_VA[str(tag)], offset, 0, 0, 0, 0, a1_vptr=vptr,
                timeout_s=300)
    if res['reason'] != 'returned' or res['stream_error']:
        raise RuntimeError(f'tag {tag} reader trace failed: {res["reason"]}')
    return res['reads'], res['final_offset'] - offset


def trace_to_grammar(reads):
    """Convert a read list into grammar ops.

    ('f', size) fixed field; ('b',) u32-length blob (its u32 + content consumed
    as one unit); ('c', n, inner) count loop (u32 count + n x inner unit).
    """
    ops = []
    i = 0
    while i < len(reads):
        off, size, buf = reads[i]
        if size == 4:
            # possible blob length prefix: next read = content of len(off+4)?
            if i + 1 < len(reads):
                noff, nsize, _ = reads[i + 1]
                import struct
                # length value is taken from payload by caller; detect by
                # checking the next read starts exactly at off+4
                if noff == off + 4:
                    ops.append(('b',))
                    i += 2
                    # absorb any further reads that belong to the same blob
                    # (none: the stub consumes the whole blob in one read)
                    continue
        ops.append(('f', size))
        i += 1
    return ops


def grammar_consumes(ops, data, pos):
    """Validate the grammar against data at pos; return consumed bytes or None."""
    c = pos
    ln = len(data)

    def rd(n):
        nonlocal c
        if c + n > ln:
            raise IndexError
        c += n

    try:
        for op in ops:
            if op[0] == 'f':
                rd(op[1])
            elif op[0] == 'b':
                import struct
                n = int.from_bytes(data[c:c + 4], 'little')
                rd(4)
                rd(n)
            elif op[0] == 'c':
                _, cnt_off, inner = op
                # not used yet
    except IndexError:
        return None
    return c - pos
