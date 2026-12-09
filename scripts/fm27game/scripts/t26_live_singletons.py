#!/usr/bin/env python3
"""T26: locate finance/board/transfer manager singletons by read-only pointer scan."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "runtime" / "live_t25"))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH  # noqa: E402

TARGETS = {
    0x4EF65F0: "FINANCE_MANAGER",
    0x4EF6918: "MANUAL_SINGLETON<FINANCE_MANAGER>",
    0x5091D68: "BOARD_TAKEOVER_MANAGER",
    0x5091F18: "MANUAL_SINGLETON<BOARD_TAKEOVER_MANAGER>",
    0x4DFF338: "TRANSFER_MANAGER",
    0x4E096C0: "MANUAL_SINGLETON<TRANSFER_MANAGER>",
    0x4E52C38: "CLUB_FINANCE",
    0x4E1AC78: "CLUB_STATURE_CONFIDENCE",
}
# writable data sections of game_plugin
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
                        pos += n
                        continue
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
