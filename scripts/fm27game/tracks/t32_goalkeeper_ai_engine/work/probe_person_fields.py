#!/usr/bin/env python3
"""Live probe: dump person (player) internal fields 0xC0..0x1A0 for GK-rated players
to determine semantics of the fields referenced by 0x02858270 / 0x02867960."""
from __future__ import annotations
import json, sys, struct
from pathlib import Path

FMRTE = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FMRTE))
sys.path.insert(0, str(FMRTE / "research"))
sys.path.insert(0, r"<fm27game>/scripts")

import t25_live_broker as B  # noqa: E402

FIELDS = [0x12E, 0x145, 0x146, 0x147, 0x14D, 0x14E, 0x14F, 0x15B, 0x15D, 0x15E,
          0x167, 0x172, 0x175, 0x176, 0x177, 0x178, 0x179, 0x17A, 0x183, 0x185]


def main(n_sample=4000):
    pid, mod, prof, mem = B.connect_fm(29412)
    base = mod.base
    B.check_ram_watchdog()
    with B.FileLock(B.LOCK_PATH):
        beg = int(B.read_u64(mem, base + 0x587B8B8) or 0)
        end = int(B.read_u64(mem, base + 0x587B8C0) or 0)
        cnt = (end - beg) // 8
        vec = mem.read_bytes(beg, min(cnt, 40000) * 8)
        ptrs = [p for p in struct.unpack_from(f"<{len(vec)//8}Q", vec, 0) if B.valid_ptr(p)]
        step = max(1, len(ptrs) // n_sample)
        sample = ptrs[::step][:n_sample]
        gks = []
        for p in sample:
            b = mem.read_bytes(p, 0x1C0)
            if not b or len(b) < 0x1C0:
                continue
            if b[0x150] >= 15:
                gks.append((p, b))
    mem.close()
    print("GK-rated sampled:", len(gks))
    print(f"{'field':7s} " + " ".join(f"{i:>4d}" for i in range(len(gks[:10]))))
    for off in FIELDS:
        vals = [b[off] for _, b in gks[:10]]
        uniq = sorted(set(b[off] for _, b in gks))
        print(f"+0x{off:03X}  " + " ".join(f"{v:4d}" for v in vals) +
              f"   distinct={len(uniq)} range={uniq[:8]}")
    # how many GK have one_on_ones-style fields == 1
    for off in FIELDS:
        n1 = sum(1 for _, b in gks if b[off] == 1)
        n0 = sum(1 for _, b in gks if b[off] == 0)
        print(f"+0x{off:03X}: zero={n0}/{len(gks)} one={n1}/{len(gks)}")
    out = Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/person_fields_live.json")
    out.write_text(json.dumps(dict(n_gk=len(gks),
                                   per_field={hex(o): sorted({b[o] for _, b in gks})
                                              for o in FIELDS}), indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
