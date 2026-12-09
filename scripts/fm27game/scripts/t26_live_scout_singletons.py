#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读扫描 SCOUT_MANAGER / SHORTLIST_MANAGER 全局单件。"""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH  # noqa: E402

TARGETS = {
    0x4F8A4F8: "SCOUT_MANAGER@vt0", 0x4F8A508: "SCOUT_MANAGER@vt1",
    0x4F8A538: "SCOUT_MANAGER@vt2", 0x4F8A8B8: "MANUAL_SINGLETON<SCOUT_MANAGER>",
    0x4E1E150: "SHORTLIST_MANAGER@vt0", 0x4E1E168: "SHORTLIST_MANAGER@vt1",
    0x4E1F2C8: "MANUAL_SINGLETON<SHORTLIST_MANAGER>",
}
SECS = [(0x57E8000, 0xFA000), (0x58E2000, 0x1A9000), (0x5A8B000, 0xD000),
        (0x5A98000, 0x1000), (0x5A99000, 0x52000)]

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        found = {}
        scanned = 0
        try:
            for rva, size in SECS:
                pos = 0
                CH = 1 << 20
                while pos < size:
                    n = min(CH, size - pos)
                    buf = mem.read_bytes(base + rva + pos, n)
                    if not buf:
                        pos += n; continue
                    scanned += n
                    for off in range(0, len(buf) - 7, 8):
                        p = struct.unpack_from("<Q", buf, off)[0]
                        if not (0x10000 <= p < 0x00007FFFFFFFFFFF):
                            continue
                        vh = mem.read_bytes(p, 8)
                        if not vh or len(vh) != 8:
                            continue
                        v = struct.unpack("<Q", vh)[0]
                        vr = v - base if base <= v < base + mod.size else 0
                        if vr in TARGETS:
                            glob = rva + pos + off
                            found.setdefault(TARGETS[vr], []).append(
                                {"global_rva": hex(glob), "obj": hex(p), "vt_rva": hex(vr)})
                    pos += n
            print(json.dumps({"pid": pid, "base": hex(base), "scanned_bytes": scanned,
                              "found": found}, indent=2))
        finally:
            mem.close()

if __name__ == "__main__":
    main()
