#!/usr/bin/env python3
"""Empirically validate person+offset -> attribute mapping using LIVE read-only memory.

Method: sample the global players vector, group by GK position rating (person+0x150),
and compare mean byte value at each attribute offset for GK vs non-GK players.
Real goalkeeper attributes must show a large positive separation for keepers.
"""
from __future__ import annotations
import ctypes, json, sys, struct
from pathlib import Path

FMRTE = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FMRTE))
sys.path.insert(0, str(FMRTE / "research"))
sys.path.insert(0, r"<fm27game>/scripts")

from backend.win32_mem import Win32ProcessMemory, find_module  # noqa: E402
import t25_live_broker as B  # noqa: E402

ORDER = """crossing dribbling finishing heading long_shots marking off_the_ball passing
penalty_taking tackling vision handling aerial_reach command_of_area communication kicking
throwing anticipation decisions one_on_ones positioning reflexes first_touch technique
left_foot right_foot flair corners teamwork work_rate long_throws eccentricity rushing_out
punching acceleration free_kicks strength stamina pace jumping_reach leadership dirtiness
balance bravery consistency aggression agility important_matches injury_proneness
versatility natural_fitness determination composure concentration""".split()
ATTR_BASE = 0x15F
GK_ATTRS = {"handling", "aerial_reach", "command_of_area", "communication", "kicking",
            "throwing", "one_on_ones", "reflexes", "eccentricity", "rushing_out", "punching"}
POS_ORDER = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR",
             "ST", "WBL", "WBR"]


def main(n_sample=6000, out="gk_attr_validate.json"):
    pid, mod, prof, mem = B.connect_fm(29412)
    base = mod.base
    B.check_ram_watchdog()
    with B.FileLock(B.LOCK_PATH):
        beg = int(B.read_u64(mem, base + 0x587B8B8) or 0)
        end = int(B.read_u64(mem, base + 0x587B8C0) or 0)
        if not B.valid_ptr(beg) or not B.valid_ptr(end) or end <= beg:
            raise SystemExit("player vector unavailable")
        count = (end - beg) // 8
        print(f"players vector {hex(beg)}..{hex(end)} count={count}")
        vec = mem.read_bytes(beg, min(count, 40000) * 8)
        ptrs = [p for p in struct.unpack_from(f"<{len(vec)//8}Q", vec, 0) if B.valid_ptr(p)]
        step = max(1, len(ptrs) // n_sample)
        sample = ptrs[::step][:n_sample]
        rows = []
        for p in sample:
            b = mem.read_bytes(p, 0x1A0)
            if not b or len(b) < 0x1A0:
                continue
            rows.append((b[0x150:0x15F], b[ATTR_BASE:ATTR_BASE + 54]))
    mem.close()
    print("sampled players:", len(rows))
    gk, field = [], []
    for pos, attrs in rows:
        if max(attrs) == 0:
            continue
        (gk if pos[0] >= 15 else field).append(attrs)
    print(f"GK-rated={len(gk)} field={len(field)}")
    stats = []
    for i, name in enumerate(ORDER):
        g = sum(a[i] for a in gk) / max(1, len(gk))
        f = sum(a[i] for a in field) / max(1, len(field))
        stats.append(dict(idx=i, off=hex(ATTR_BASE + i), attr=name, gk_mean=round(g, 2),
                          field_mean=round(f, 2), delta=round(g - f, 2),
                          is_gk_attr=name in GK_ATTRS))
    stats.sort(key=lambda d: -d["delta"])
    print(f"{'off':6s} {'attribute':18s} {'GK':>6s} {'field':>6s} {'delta':>7s}  gk?")
    for s in stats:
        print(f"{s['off']:6s} {s['attr']:18s} {s['gk_mean']:6.1f} {s['field_mean']:6.1f} "
              f"{s['delta']:7.2f}  {'GK' if s['is_gk_attr'] else ''}")
    pos_means = []
    for i in range(15):
        g = sum(a[i] for a in gk) / max(1, len(gk))
        pos_means.append(round(g, 2))
    Path(out).write_text(json.dumps(dict(sampled=len(rows), n_gk=len(gk), n_field=len(field),
                                         stats=stats, gk_position_means=pos_means,
                                         pos_order=POS_ORDER), indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
