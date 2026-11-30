"""Bounded W1 replay: retain allocation-relative destinations and pointer paths."""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
import struct

import fm27_config as cfg
import w1_01_unicorn_master as u


class Replay(u.EditorEmulator):
    def __init__(self, image, vtables):
        super().__init__(image)
        self.vtables = frozenset(vtables)

    def construct(self, tid, flag):
        self.destinations = []
        return super().construct(tid, flag)

    def read(self, stream, dst, n, caller, kind=None):
        self.destinations.append(dst)
        return super().read(stream, dst, n, caller, kind)

    def archive(self, source):
        self.stream_flags = source['stream_flags']
        self.mu.mem_write(0x1420CDC0A, bytes([source['compact_ref_mode']]))
        v = source['archive_version']
        self.mu.mem_write(u.CTX+0x720, struct.pack('<HH', v['version'], v['revision']))
        self.mu.mem_write(0x1420CDBDA, struct.pack('<HH', v['revision'], v['version']))

    def row_paths(self, archive, tid, payload, row, expected=None):
        start, end = row['offset'], row['end_offset']
        self.payload, self.pos, self.end = payload, start+1, end
        self.row(tid, row['flag'], int(archive == 'server'), row['ordinal'], 17)
        if self.pos != end or (expected is not None and self.reads != expected):
            raise ValueError(f'{archive}/{tid} ordinal {row["ordinal"]}: replay differs')
        if (not self.reads or self.reads[-1]['obj_off'] != 8 or
                (self.reads[-1]['wire_pos'], self.reads[-1]['n']) != (end-12, 12)):
            raise ValueError(f'{archive}/{tid} ordinal {row["ordinal"]}: identity read differs')
        return self.paths()

    def paths(self):
        starts = sorted(self.allocs)

        def allocation(ptr):
            i = bisect_right(starts, ptr)-1
            if i >= 0 and ptr < starts[i]+self.allocs[starts[i]]:
                return starts[i]
            return None

        needed = {allocation(dst) for dst in self.destinations} - {None, self.obj}
        paths = defaultdict(set)

        def walk(addr, path, seen):
            if addr in needed:
                paths[addr].add(path)
            if len(path) == 4:
                return
            data = self.mu.mem_read(addr, self.allocs[addr])
            for i in range(0, len(data)-7, 8):
                ptr, = struct.unpack_from('<Q', data, i)
                target = allocation(ptr)
                if target is not None and target not in seen:
                    walk(target, (*path, (i, ptr-target)), seen | {target})

        if needed:
            walk(self.obj, (), {self.obj})
        out = []
        for rd, dst in zip(self.reads, self.destinations, strict=True):
            addr = allocation(dst)
            loc = None
            if addr is not None:
                vptr = self.qread(addr) if self.allocs[addr] >= 8 else 0
                loc = dict(inner=dst-addr, routes=sorted(paths[addr]),
                           vptr=hex(vptr) if vptr in self.vtables else None,
                           alloc_size=self.allocs[addr])
            out.append((rd, loc))
        return out


def selftest():
    # Tests for the full emulator and pointer-path round trip are driven by the join CLI.
    return int(cfg.DB_VERSION != 4000)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true', required=True)
    parser.parse_args()
    raise SystemExit(selftest())
