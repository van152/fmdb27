#!/usr/bin/env python3
"""Wave1 evidence-limited helpers. No unsupported extrapolation is made."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "captures/wave1/native_oracles_wave1.json"

def load_oracle(path=ORACLE):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def observed_position_penalty(mask: int, sum_minus_10: int, oracle=None) -> int:
    """Return penalty only for tested input pairs; rejects out-of-grid inputs.

    Deliberately an empirical oracle table, not a claimed generalized formula.
    """
    rows=(oracle or load_oracle())["pos_slot_penalty_0x0175C030"]
    for row in rows:
        if int(row["mask"]) == int(mask) and int(row["sum_minus_10"]) == int(sum_minus_10):
            return int(row["penalty"])
    raise ValueError("Input pair was not covered by the 234 native oracle cases")

def local_consistency_branch(raw: int, negative_flag: bool) -> int:
    """Local +0x2550CE0 branch transcription only (reported raw range 0..100)."""
    if not 0 <= raw <= 100:
        raise ValueError("raw must be in 0..100")
    if not negative_flag:
        return 75 if raw == 20 else 0
    if raw > 97:
        return 75
    q=max(1, ((raw+2)*103)//512)
    return 50 if q < 16 else 0

def corpus_stats(path=None):
    path=Path(path or ROOT/"captures/wave1/players_corpus_all.json")
    doc=json.loads(path.read_text(encoding="utf-8")); players=doc["players"]
    def hist(vals):
        out={}
        for v in vals: out[str(v)]=out.get(str(v),0)+1
        return dict(sorted(out.items(), key=lambda p:int(p[0])))
    pos_counts=[sum(int(x)>1 for x in p["pos15"]) for p in players]
    return {"players":len(players),"left_foot_raw_histogram":hist(p["left_foot_raw"] for p in players),
            "right_foot_raw_histogram":hist(p["right_foot_raw"] for p in players),
            "both_feet_100":sum(p["left_foot_raw"]==100 and p["right_foot_raw"]==100 for p in players),
            "positions_rating_gt1_count_histogram":hist(pos_counts),
            "players_with_2plus_positions_rating_gt1":sum(n>=2 for n in pos_counts),
            "height_u16_cm":{"min":min(p["height_u16"] for p in players),"max":max(p["height_u16"] for p in players),
                              "mean":round(sum(p["height_u16"] for p in players)/len(players),4),
                              "histogram":hist(p["height_u16"] for p in players)}}
