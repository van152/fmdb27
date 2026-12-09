# -*- coding: utf-8 -*-
import glob
import io
import json
import os

base = r"<work-root>/fm24/scratch/merge_spring_summer"
orig = glob.glob(os.path.join(base, "validate_orig", "*.json"))[0]
new = glob.glob(os.path.join(base, "validate_out", "*.json"))[0]

def load(p):
    with io.open(p, encoding="utf-8") as f:
        return json.load(f)

o = load(orig)
n = load(new)
print("orig keys:", list(o.keys()))
print("new keys:", list(n.keys()))
for label, d in (("orig", o), ("new", n)):
    print("==", label)
    print(" summary:", d.get("summary"))
    warns = d.get("warnings") or d.get("issues") or []
    print(" warning count:", len(warns))
    # show first few raw if dicts
    for w in warns[:5]:
        print("  ", w)

# Try to diff warning signatures
def sig(w):
    if isinstance(w, dict):
        return json.dumps(w, ensure_ascii=False, sort_keys=True)
    return str(w)

ow = [sig(w) for w in (o.get("warnings") or o.get("issues") or [])]
nw = [sig(w) for w in (n.get("warnings") or n.get("issues") or [])]
from collections import Counter
oc, nc = Counter(ow), Counter(nw)
print("\nonly in orig:")
for k, c in (oc - nc).items():
    print(" ", c, k[:400])
print("\nonly in new:")
for k, c in (nc - oc).items():
    print(" ", c, k[:400])
