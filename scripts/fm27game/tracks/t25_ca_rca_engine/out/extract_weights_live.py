#!/usr/bin/env python3
"""T25 - read the FM27 per-position attribute weight table out of a running fm.exe.

Chain recovered from game_plugin.dll (Steam build 26797085):

  0x0175CC50  "best position / recommended CA" selector
      for p in POS_ORDER[14]            ; u8[14] @ RVA 0x04E98EAE
          if p == 1 (SW): continue
          if rating[p] < 12: continue
          ca_p = 0x017590D0(person, level, p, 0)
          keep the maximum -> (best position, recommended CA)

  0x017590D0(person, level, mode, flags) -> u16
      builds a 69-byte vector (15 position ratings + 54 attributes),
      forces the target position to 20 and the rest to 0,
      calls 0x017581E0 to accumulate the weighted attribute vector,
      then averages the non-zero entries and scales.

  0x017581E0(person, out[69 x 3 floats], weights_vector, mode)
      out[a] += W[p][a] * (rating[p] - 10) / 10     for every position p with rating >= 10
      W = int8 at (weights_vector[p] + 0x17 + a)

The weights vector is the global std::vector<Record*> at RVA 0x05882A50.

STRICTLY READ-ONLY: uses t25_live_broker's FileLock + Win32ProcessMemory(read_only=True).
No debugger, no breakpoints, no thread suspension, no writes, no bulk dumps.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(ROOT / "scripts"))

import t25_live_broker as B  # noqa: E402

OUT = Path(__file__).resolve().parent

WEIGHTS_VECTOR_RVA = 0x05882A50
POS_ORDER_RVA = 0x04E98EAE
POS_FALLBACK_RVA = 0x04E98ED8
THRESHOLDS_RVA = 0x04E98EA0

ATTRS = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "left_foot", "right_foot", "flair", "corners",
    "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]
POS_ARRAY = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
             "AML", "AMC", "AMR", "ST", "WBL", "WBR"]
REC_ATTR_OFF = 0x17          # int8 weight of attribute a lives at record + 0x17 + a
REC_SIZE = 0x60


def u64(mem, va):
    b = mem.read_bytes(va, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None


def main():
    with B.FileLock(B.LOCK_PATH):
        pid, mod, prof, mem = B.connect_fm()
        try:
            base = mod.base
            print(f"pid={pid} base={base:#x} free_ram={B.free_ram_gb():.2f} GB")

            vec = u64(mem, base + WEIGHTS_VECTOR_RVA)
            print(f"weights vector object ptr = {vec:#x}")
            if not B.valid_ptr(vec):
                raise SystemExit("weights vector pointer not readable / not initialised")
            beg = u64(mem, vec)
            end = u64(mem, vec + 8)
            print(f"weights vector: beg={beg:#x} end={end:#x}")
            if not (B.valid_ptr(beg) and B.valid_ptr(end) and end >= beg):
                raise SystemExit("weights vector not readable / not initialised")
            cnt = (end - beg) // 8
            print(f"  entries = {cnt}")
            if cnt > 64:
                raise SystemExit(f"unexpected vector length {cnt}")

            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt * 8))
            records = []
            for i, p in enumerate(ptrs):
                if not B.valid_ptr(p):
                    print(f"  [{i}] invalid ptr {p:#x}")
                    continue
                raw = mem.read_bytes(p, REC_SIZE)
                if not raw or len(raw) < REC_SIZE:
                    print(f"  [{i}] short read at {p:#x}")
                    continue
                pos_bytes = list(raw[0x08:0x17])
                w = list(struct.unpack_from("<54b", raw, REC_ATTR_OFF))
                records.append({
                    "index": i,
                    "position": POS_ARRAY[i] if i < len(POS_ARRAY) else f"idx{i}",
                    "ptr": hex(p),
                    "record_head": raw[:0x08].hex(),
                    "position_bytes": pos_bytes,
                    "weights_int8": w,
                    "weights_nonzero": sum(1 for x in w if x != 0),
                    "weights_sum": sum(w),
                })
                print(f"  [{i:2d}] {records[-1]['position']:4s} ptr={p:#x} "
                      f"nnz={records[-1]['weights_nonzero']:2d} sum={records[-1]['weights_sum']:4d}")

            out = {
                "source": "live read of fm.exe, read-only",
                "pid": pid,
                "module_base": hex(base),
                "profile": prof["name"],
                "weights_vector_rva": hex(WEIGHTS_VECTOR_RVA),
                "weights_vector_beg": hex(beg),
                "weights_vector_end": hex(end),
                "entry_count": cnt,
                "record_layout": {
                    "attribute_weight_offset": hex(REC_ATTR_OFF),
                    "attribute_weight_type": "int8",
                    "attribute_count": 54,
                    "position_bytes_offset": "0x08",
                    "position_count": 15,
                },
                "position_array_order": POS_ARRAY,
                "attributes": ATTRS,
                "records": records,
            }
            (OUT / "weights_live_raw.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
            print(f"\nwrote {OUT / 'weights_live_raw.json'}")
        finally:
            mem.close()


if __name__ == "__main__":
    main()
