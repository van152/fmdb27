#!/usr/bin/env python3
"""Evidence-bounded T37 PPM mask helpers; no unproven mutex semantics inferred."""
from __future__ import annotations
import json, struct
from pathlib import Path

MASK64 = (1 << 64) - 1
ROOT = Path(__file__).resolve().parent
PREV = ROOT.parents[1] / "t36_deep_all_64_ppm_mechanics_and_conflicts" / "out"
SNAP = PREV / "live_snapshot"

def load_static_pairs():
    evidence = json.loads((PREV / "ppm_static_evidence.json").read_text(encoding="utf-8"))
    records = evidence["rva_0x4f1bd50_table"]["records"]
    return tuple((int(r["mask_a"], 16), int(r["mask_b"], 16)) for r in records)

def load_snapshot_masks():
    """Read every pointer-array record in the previously collected read-only snapshot."""
    records = json.loads((SNAP / "players_sample.json").read_text(encoding="utf-8"))
    raw = (SNAP / "players_sample.bin").read_bytes()
    result = []
    for r in records:
        offset = int(r["bin_offset"]) + 0x348 + int(r["shift"])
        if offset < 0 or offset + 8 > len(raw):
            raise ValueError(f"out-of-bounds PPM field at record {r['idx']}")
        result.append(struct.unpack_from("<Q", raw, offset)[0])
    return result

def active_bits(mask: int) -> tuple[int, ...]:
    if not isinstance(mask, int) or mask < 0:
        raise ValueError("mask must be a non-negative integer")
    mask &= MASK64
    return tuple(i for i in range(64) if mask & (1 << i))

def evaluate_raw_pair(mask: int, pair: tuple[int, int]) -> bool:
    """Raw predicate only: both stored masks intersect input; not called a mutex rule."""
    a, b = pair
    return bool(mask & a) and bool(mask & b)

def cooccurrence_matrix(masks):
    counts = [[0] * 64 for _ in range(64)]
    for mask in masks:
        bits = active_bits(mask)
        for i, a in enumerate(bits):
            for b in bits[i + 1:]:
                counts[a][b] += 1
                counts[b][a] += 1
    return counts
