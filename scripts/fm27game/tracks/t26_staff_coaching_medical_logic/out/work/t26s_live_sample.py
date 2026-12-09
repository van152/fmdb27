#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04 read-only live staff sampler. Uses t25_live_broker (READ_ONLY, no debugger/writes)."""
from __future__ import annotations
import argparse, json, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, connect_fm, LOCK_PATH  # noqa: E402

STAFF_ARRAY_RVA = 0x587B900

ATTR = {
    "determination": 0x1D, "discipline": 0x1E, "authority": 0x14, "wwy": 0x1C,
    "goalkeeping": 0x2B, "judging_ability": 0x2C, "judging_potential": 0x2D,
    "people_management": 0x2E, "motivating": 0x2F, "physiotherapy": 0x30,
    "tactical_knowledge": 0x31, "attacking": 0x32, "defending": 0x33,
    "fitness": 0x34, "possession": 0x35, "technical": 0x36, "tactical": 0x37,
    "data_analysis": 0x3C, "sports_science": 0x3F, "negotiating": 0x41,
    "judging_staff": 0x42, "set_pieces": 0x43,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--limit", type=int, default=1500)
    ap.add_argument("--out", default=r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work/staff_live_sample.json")
    args = ap.parse_args()
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        try:
            base = mod.base
            beg, end = struct.unpack("<QQ", mem.read_bytes(base + STAFF_ARRAY_RVA, 16))
            n = (end - beg) // 8
            print("staff count", n)
            ptrs = struct.unpack(f"<{n}Q", mem.read_bytes(beg, n * 8))
            step = max(1, n // args.limit)
            recs = []
            vt_hist = {}
            for i in range(0, n, step):
                p = ptrs[i]
                if not (0x10000 <= p < 0x00007FFFFFFFFFFF):
                    continue
                raw = mem.read_bytes(p, 0x200)
                if not raw or len(raw) < 0x200:
                    continue
                vt = struct.unpack_from("<Q", raw, 0)[0]
                vt_rva = vt - base if base <= vt < base + mod.size else 0
                vt_hist[hex(vt_rva)] = vt_hist.get(hex(vt_rva), 0) + 1
                uid = struct.unpack_from("<I", raw, 0x10C)[0]
                rec = {"idx": i, "ptr": hex(p), "vt": hex(vt_rva), "uid": uid}
                for k, o in ATTR.items():
                    rec[k] = raw[o]
                rec["ca"] = struct.unpack_from("<H", raw, 0xDA)[0]
                rec["pa"] = struct.unpack_from("<h", raw, 0xDC)[0]
                rec["home_rep"] = struct.unpack_from("<H", raw, 0xD4)[0]
                rec["cur_rep"] = struct.unpack_from("<H", raw, 0xD6)[0]
                rec["world_rep"] = struct.unpack_from("<H", raw, 0xD8)[0]
                rec["personality8"] = list(raw[0x170:0x178])
                rec["hexdump_head"] = raw[:0x200].hex()
                recs.append(rec)
            print("sampled", len(recs))
            print("vtable hist", sorted(vt_hist.items(), key=lambda kv: -kv[1])[:10])
            Path(args.out).write_text(json.dumps({"meta": {"pid": pid, "base": hex(base), "staff_count": n,
                                                           "sampled": len(recs)},
                                                  "records": recs}, indent=0), encoding="utf-8")
            print("WROTE", args.out)
        finally:
            mem.close()


if __name__ == "__main__":
    main()
