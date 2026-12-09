# -*- coding: utf-8 -*-
import glob
import io
import json
import os

base = r"<work-root>/fm24/scratch/merge_spring_summer"
for sub in ("validate_orig", "validate_out"):
    p = glob.glob(os.path.join(base, sub, "*.json"))[0]
    with io.open(p, encoding="utf-8") as f:
        d = json.load(f)
    print("==", sub, "==")
    audit = d.get("db_changes_audit")
    print(json.dumps(audit, ensure_ascii=False, indent=2)[:4000])
    print()
