#!/usr/bin/env python3
"""Summarise contract_length_by_age.json into the two headline tables."""
import json
from pathlib import Path

P = Path(__file__).resolve().parent / "contract_length_by_age.json"
d = json.load(open(P, encoding="utf-8"))

print("=== share of contracts with >= N years remaining, by age ===")
print(f"{'age':>4} {'n':>8} {'>=2y%':>8} {'>=3y%':>8} {'>=4y%':>8} {'>=5y%':>8}")
for age, c in d["by_age_at_db_freeze"].items():
    tot = sum(v["n"] for v in c.values())

    def sh(k):
        return round(100 * sum(v["n"] for kk, v in c.items() if int(kk) >= k) / tot, 1)

    print(f"{age:>4} {tot:>8} {sh(2):>8} {sh(3):>8} {sh(4):>8} {sh(5):>8}")

print()
print("=== contract type Pces share by age (1=FullTime 3=Youth 0=PartTime 2=Amateur) ===")
for age, c in d["contract_type_Pces_by_age"].items():
    print(f"{age:>4}", {k: v["pct"] for k, v in c.items()})
