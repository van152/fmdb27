#!/usr/bin/env python3
"""FM27 CA/RCA research artifact. Unknown formula branches are deliberately held."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scratch/w8_deep_overnight/o6_ca_pa_rca_formula/out"
POSITIONS = ["GK", "DR", "DL", "DC", "WBR", "WBL", "DMC", "MR", "ML", "MC", "AMR", "AML", "AMC", "ST", "UNKNOWN_15"]
ATTR_CODES = "PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc".split()

class FormulaUnavailable(RuntimeError):
    pass

def calc_rca(attrs, positions):
    """Calculate FM27 RCA only when an evidenced weight matrix is available.

    attrs: mapping from 54 attribute FourCCs to values; positions: iterable of
    position identifiers. Raises FormulaUnavailable instead of inventing weights.
    """
    if set(attrs) != set(ATTR_CODES):
        missing, extra = set(ATTR_CODES)-set(attrs), set(attrs)-set(ATTR_CODES)
        raise ValueError(f"expected exactly 54 attributes; missing={sorted(missing)}, extra={sorted(extra)}")
    if any(not isinstance(v, (int, float)) or not 0 <= v <= 20 for v in attrs.values()):
        raise ValueError("attribute values must be numeric in [0,20]")
    if not positions:
        raise ValueError("at least one position is required")
    raise FormulaUnavailable("FM27 v27.0.1 RCA weights/formula are not evidenced; no score returned")

def build_artifacts():
    """Do not overwrite the empirical artifacts; run o6_ca_pa_rca_empirical.py to rebuild."""
    matrix = OUT / "weight_matrix.json"
    if not matrix.exists():
        raise FileNotFoundError(f"Run scripts/o6_ca_pa_rca_empirical.py first: {matrix}")

def selftest():
    build_artifacts()
    d = json.loads((OUT / "weight_matrix.json").read_text(encoding="utf-8"))
    assert len(d["attribute_order"]) == 54 and len(d["slots"]) == 14
    try:
        calc_rca({c: 10 for c in ATTR_CODES}, ["ST"])
    except FormulaUnavailable:
        return 0
    return 1

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    try:
        if args.selftest:
            return selftest()
        build_artifacts()
        return 0
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    raise SystemExit(main())
