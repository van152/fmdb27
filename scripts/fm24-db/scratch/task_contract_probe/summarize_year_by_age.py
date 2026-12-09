#!/usr/bin/env python3
"""Print expiry-year-by-age table from contract_length_by_age.json."""
import json
from pathlib import Path

P = Path(__file__).resolve().parent / "contract_length_by_age.json"
d = json.load(open(P, encoding="utf-8"))

yrs = ["2023", "2024", "2025", "2026", "2027", "2028", "2029", "2030"]
print("=== contract expiry YEAR share (%) by age at db freeze ===")
print(f"{'age':>4} {'n':>7} " + " ".join(f"{y:>6}" for y in yrs))
for age, c in d["expiry_year_by_age"].items():
    tot = sum(v["n"] for v in c.values())
    row = []
    for y in yrs:
        v = c.get(y)
        row.append(f"{v['pct']:>6}" if v else f"{'-':>6}")
    print(f"{age:>4} {tot:>7} " + " ".join(row))
