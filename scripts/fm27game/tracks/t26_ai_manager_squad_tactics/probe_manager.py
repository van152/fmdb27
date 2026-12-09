#!/usr/bin/env python3
"""T26 read-only probe: walk MANAGER_MANAGER to find MANAGER objects (AI managers)."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).parent
FM27 = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))
sys.path.insert(0, str(FM27 / "scripts"))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0")))
sys.path.insert(0, str(Path(r"<work-root>/fmrte/fmrte2.0/research")))

from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

BASE = 0x7FF9BBE50000


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        try:
            # MANAGER_MANAGER singleton
            mgr_mgr_ptr = rd(mem, base + 0x587C6E8, "<Q")
            print("MANAGER_MANAGER ptr:", hex(mgr_mgr_ptr) if mgr_mgr_ptr else None)
            if not mgr_mgr_ptr or not valid_ptr(mgr_mgr_ptr):
                return
            raw = mem.read_bytes(mgr_mgr_ptr, 0x200)
            fields = []
            for i in range(0, min(len(raw), 0x200), 8):
                fields.append(hex(struct.unpack_from("<Q", raw, i)[0]))
            print("MANAGER_MANAGER head u64:")
            for i, f in enumerate(fields[:40]):
                print(f"  +0x{i*8:02X}: {f}")

            # Guess manager array: look at +0x28, +0x30 as (begin, end) candidate pairs
            cands = []
            for off in (0x28, 0x30, 0x38, 0x40, 0x48, 0x50, 0x58):
                v = struct.unpack_from("<Q", raw, off)[0] if len(raw) > off + 7 else 0
                if valid_ptr(v):
                    cands.append((off, v))
            print("candidate ptr fields in MANAGER_MANAGER:", [(hex(o), hex(v)) for o, v in cands])

            # Try reading objects at candidate pointers (look for a vtable in module range)
            for off, v in cands:
                h = mem.read_bytes(v, 0x30)
                if not h:
                    continue
                vt = struct.unpack_from("<Q", h, 0)[0]
                vt_rva = vt - base if base <= vt < base + mod.size else -1
                print(f"  at +0x{off:02X} ptr={hex(v)} vt_rva={hex(vt_rva) if vt_rva>=0 else 'out-of-module'}")
        finally:
            mem.close()


if __name__ == "__main__":
    main()
