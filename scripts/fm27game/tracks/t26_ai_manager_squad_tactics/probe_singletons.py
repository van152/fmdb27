#!/usr/bin/env python3
"""T26 read-only probe: dump key AI-manager/tactic singleton object heads from fm.exe (PID 2436)."""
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

# (name, global_rva, vtable_expect_rva, dump_len)
TARGETS = [
    ("MANAGER_MANAGER", 0x587C6E8, 0x4F240E8, 0x220),
    ("TACTICS_MANAGER", 0x586F940, 0x50369F8, 0x220),
    ("TACTIC_SERVER", 0x587C588, 0x4DFC5E0, 0x120),
    ("TRANSFER_MANAGER#1", 0x586B520, 0x4DFF2F8, 0x120),
    ("TRANSFER_MANAGER#2", 0x586CA40, 0x4DFF338, 0x220),
    ("MATCHDAY_MANAGER", 0x586B518, 0x4DFD180, 0x120),
    ("FINANCE_MANAGER", 0x587C600, 0x4EF65F0, 0x120),
    ("TEAM_BLEND_MANAGER", 0x587C548, 0x5094F48, 0x120),
    ("PLAYER_INSTRUCTIONS_MANAGER", 0x587C560, 0x5095750, 0x120),
    ("MATCH_COORDINATOR", 0x586B690, 0x4E1D4E0, 0x120),
    ("MATCH_SYSTEM", 0x587E408, 0x50E1640, 0x120),
]


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def main():
    out = []
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        try:
            for name, grva, vtexp, dlen in TARGETS:
                ptr = rd(mem, base + grva, "<Q")
                entry = {"name": name, "global_rva": hex(grva), "ptr": hex(ptr) if ptr else None,
                         "vtable_expect_rva": hex(vtexp)}
                if ptr and valid_ptr(ptr):
                    vt = rd(mem, ptr, "<Q")
                    vt_rva = (vt - base) if vt and base <= vt < base + mod.size else 0
                    entry["vtable_rva_live"] = hex(vt_rva) if vt_rva else None
                    entry["vtable_matches_expect"] = (vt_rva == vtexp)
                    raw = mem.read_bytes(ptr, dlen)
                    entry["head_hex"] = raw.hex() if raw else None
                    # first few u64 fields
                    fields = []
                    if raw and len(raw) >= 0x40:
                        for i in range(0, min(len(raw), 0x40), 8):
                            fields.append(hex(struct.unpack_from("<Q", raw, i)[0]))
                    entry["head_u64"] = fields
                out.append(entry)
            print(json.dumps({"pid": pid, "base": hex(base), "size_of_image": hex(mod.size),
                              "targets": out}, indent=2))
        finally:
            mem.close()


if __name__ == "__main__":
    main()
