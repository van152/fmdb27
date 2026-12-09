#!/usr/bin/env python3
"""Evidence-bounded Newgen ecosystem diagnostic simulator.

This is NOT a 1:1 game clone. It models observed intake-level marginals and
implements only the verified trigger/count arithmetic. Unrecovered RNG and
country/club/HoYD weighting are deliberately explicit parameters / unknowns.
"""
from __future__ import annotations
import argparse, json, random, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VERIFY = ROOT / "tracks/t28_newgen_generation_0x31546d0_decomp/out/verify_result.json"


def observed():
    d=json.loads(VERIFY.read_text(encoding="utf-8"))
    x=d["details"]["player_scan"]
    return {"age_histogram":x["age_histogram"], "personality_histogram":x["age_15_18_personality_histogram"],
            "n":x["age_15_18_count"], "ca_mean":x["age_15_18_ca_stats"]["avg"],
            "pa_mean":x["age_15_18_pa_stats"]["avg"], "pa_ge_150":x["age_15_18_pa_ge_150"],
            "ca_bounds":[x["age_15_18_ca_stats"]["min"],x["age_15_18_ca_stats"]["max"]],
            "pa_bounds":[x["age_15_18_pa_stats"]["min"],x["age_15_18_pa_stats"]["max"]]}


def intake_trigger(enabled_a: int, enabled_b: int, doy: int, month: int) -> bool:
    """Verified outer predicates; month conversion itself is supplied by caller."""
    return enabled_a == 1 and enabled_b == 1 and doy != 0 and month == 7


def valid_template(ca_thousandths: int, pa_thousandths: int) -> bool:
    """0x1407F20 outer-bound checks, for the first template pair."""
    return pa_thousandths < 250001 and pa_thousandths <= ca_thousandths + 25000


def per_position_count(ca_thousandths: int, pa_thousandths: int) -> int:
    return max(0, pa_thousandths-ca_thousandths)


def weighted_choice(hist: dict, rng: random.Random) -> int:
    values=[int(k) for k in hist]
    weights=[int(hist[str(v)]) for v in values]
    return rng.choices(values,weights=weights,k=1)[0]


def truncated_normal(rng, mean, sd, low, high):
    for _ in range(1000):
        v=round(rng.gauss(mean,sd))
        if low <= v <= high: return v
    return min(high,max(low,round(mean)))


def simulate(n=10000, seed=35):
    """Surrogate Monte Carlo. CA/PA Gaussian widths are assumptions, not recovered."""
    ref=observed(); rng=random.Random(seed); out=[]
    # Chosen only to avoid presenting unmeasured variance as recovered engine logic.
    for _ in range(n):
        age=weighted_choice({k:v for k,v in ref["age_histogram"].items() if int(k) in (15,16,17,18)},rng)
        ca=truncated_normal(rng,ref["ca_mean"],22,*ref["ca_bounds"])
        # Draw a small high-PA component to match the observed tail rate; this is calibration.
        if rng.random() < ref["pa_ge_150"]/ref["n"]:
            pa=rng.randint(150,ref["pa_bounds"][1])
        else:
            pa=truncated_normal(rng,84.0,31,1,149)
        pa=min(ref["pa_bounds"][1],max(ca,pa))
        personality=weighted_choice(ref["personality_histogram"],rng)
        out.append({"age":age,"ca":ca,"pa":pa,"personality":personality})
    return out


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--n",type=int,default=10000); ap.add_argument("--seed",type=int,default=35); ap.add_argument("--out")
    a=ap.parse_args(); rows=simulate(a.n,a.seed)
    result={"model":"empirical_marginal_surrogate_not_1to1","n":len(rows),"seed":a.seed,
      "summary":{"age_counts":{str(k):sum(r['age']==k for r in rows) for k in (15,16,17,18)},
      "ca_mean":statistics.mean(r['ca'] for r in rows),"pa_mean":statistics.mean(r['pa'] for r in rows),
      "pa_ge_150":sum(r['pa']>=150 for r in rows),"personality_counts":{str(k):sum(r['personality']==k for r in rows) for k in range(21)}},
      "limitations":["not game RNG or exact PRNG stream","unknown variances and PA full histogram","unknown country/club/HoYD causal weights","personality sampled from observed cohort marginal"]}
    text=json.dumps(result,indent=2)
    if a.out: Path(a.out).write_text(text+"\n",encoding="utf-8")
    else: print(text)
if __name__=="__main__": main()
