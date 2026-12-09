import io
import json
import sys

MASTER = r"<work-root>/fm24/reports/editor_schema/master.json"
RULES = r"<work-root>/fm24/reports/editor_schema/rule_groups.json"

with io.open(MASTER, encoding="utf-8") as f:
    master = json.load(f)
with io.open(RULES, encoding="utf-8") as f:
    rules = json.load(f)

needles = ("schedule", "break", "number_dates", "fixture_dates", "match_days")


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if isinstance(k, str) and any(n in k.lower() for n in needles):
                print("KEY", p, "=", json.dumps(v, ensure_ascii=False)[:500])
            walk(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk(v, f"{path}[{i}]")


print("=== master hits ===")
walk(master)
print("=== rule_groups hits ===")
walk(rules)
