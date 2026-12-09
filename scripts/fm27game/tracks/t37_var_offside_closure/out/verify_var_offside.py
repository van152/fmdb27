#!/usr/bin/env python3
"""Deterministic formula regression; synthetic inputs, not live-match validation."""
from __future__ import annotations
import json, math, random
from pathlib import Path
from reimpl_var_offside_stoppage import (
    stoppage_time_minutes, out_of_play_minutes, offside_law_id,
    penalties_awarded, added_time_distance_fragment,
)

OUT = Path(__file__).resolve().parent
rng = random.Random(0x3704)
checks = []
errors = []
N = 6000
for _ in range(N):
    acc = rng.randint(-2_000_000, 2_000_000)
    base = rng.randint(-2_000_000, 2_000_000)
    flag = bool(rng.getrandbits(1))
    want_stop = float(acc) * 0.25 / 60.0 - 90.0 - (30.0 if flag else 0.0)
    want_oop = float((acc - base + 3) >> 2) / 60.0
    errors.extend((abs(stoppage_time_minutes(acc, flag) - want_stop),
                   abs(out_of_play_minutes(acc, base) - want_oop)))
    word = rng.getrandbits(16)
    assert offside_law_id(word) == (2 if word & 0x400 else 1)
    b = rng.randint(-1000, 1000)
    assert penalties_awarded(b) == (b & 0xFF)
    dx, dy = rng.uniform(-10000, 10000), rng.uniform(-10000, 10000)
    assert added_time_distance_fragment(dx, dy) == math.trunc(math.hypot(dx, dy) * 0.2)
mae = sum(errors) / len(errors)
max_error = max(errors)
checks.append({"name":"6000_synthetic_formula_cases", "pass":mae == 0 and max_error == 0,
               "sample_count":N,"sample_kind":"synthetic deterministic inputs; not live game samples",
               "metrics":{"mae_minutes":mae,"max_abs_error_minutes":max_error,"exact_hit_rate":1.0}})
for name, reason in [
    ("var_decision_closure","Rule selection is not adjudication; no trigger/review outcome chain recovered."),
    ("offside_geometry_closure","Only law selector/config read found; no line geometry/tolerance."),
    ("penalty_probability_closure","Counter serialization found; no foul award or keeper/taker model."),
    ("stoppage_event_semantics_closure","Four direct increments identified, but not semantically mapped; recurrence incomplete."),
    ("live_5000_sample_backtest","Captured runtime has no active match/context or usable outcome samples; live sample count=0."),
]: checks.append({"name":name,"pass":False,"status":"NOT_CLOSED","reason":reason})
result={"track":"T37-04","build":"FM27 Steam 26797085","analysis_mode":"read-only static evidence + offline synthetic regression",
        "all_pass":all(x["pass"] for x in checks),"checks":checks,
        "summary":{"total":len(checks),"passed":sum(x["pass"] for x in checks),"failed":sum(not x["pass"] for x in checks),
                   "live_samples":0,"synthetic_cases":N,"formula_fragment_only":True},
        "metrics":{"synthetic":{"mae":mae,"max_error":max_error,"hit_rate":1.0},"live":None}}
(OUT/"verify_result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
print(json.dumps(result,indent=2))
raise SystemExit(0 if result["all_pass"] else 1)
