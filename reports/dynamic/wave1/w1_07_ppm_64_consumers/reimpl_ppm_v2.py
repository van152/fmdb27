#!/usr/bin/env python3
"""Conservative helpers for FM27 PPM mask census; no inferred gameplay semantics."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
MASK64 = (1 << 64) - 1

def load_live_masks():
    doc = json.loads((PROJECT / "captures/wave1/players_corpus_all.json").read_text(encoding="utf-8"))
    players = doc["players"]
    masks = [int(p["ppm_mask"], 0) for p in players]
    if doc["count"] != len(players) or any(m < 0 or m > MASK64 for m in masks):
        raise ValueError("invalid live PPM corpus/count/u64 mask")
    return players, masks

def active_bits(mask: int) -> tuple[int, ...]:
    if not isinstance(mask, int) or mask < 0 or mask > MASK64:
        raise ValueError("mask must be u64")
    return tuple(i for i in range(64) if mask & (1 << i))

def matrix_and_marginals(masks):
    matrix = [[0] * 64 for _ in range(64)]
    marginals = [0] * 64
    for mask in masks:
        bits = active_bits(mask)
        for i in bits:
            marginals[i] += 1
            matrix[i][i] += 1
        for n, a in enumerate(bits):
            for b in bits[n+1:]:
                matrix[a][b] += 1
                matrix[b][a] += 1
    return marginals, matrix

def load_pairs():
    path = PROJECT / "legacy_mirror/fm27game/tracks/t36_deep_all_64_ppm_mechanics_and_conflicts/out/ppm_static_evidence.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc["rva_0x4f1bd50_table"]["records"]

def pair_counts(masks, records):
    out = []
    for n, r in enumerate(records):
        a, b = int(r["mask_a"], 0), int(r["mask_b"], 0)
        count = sum(bool(m & a) and bool(m & b) for m in masks)
        out.append({"index": n, "rva": r["rva"], "mask_a": f"0x{a:016x}", "mask_b": f"0x{b:016x}", "bit_a": (a.bit_length()-1 if a and a&(a-1)==0 else None), "bit_b": (b.bit_length()-1 if b and b&(b-1)==0 else None), "both_intersecting_players": count})
    return out
