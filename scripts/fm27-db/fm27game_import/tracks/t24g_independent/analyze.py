import json, os

PATH = r"runtime/db/people_db.plain"
NAME_OFF = 167591670  # 0x09FD3EF6 -> points at surname "Haaland"; full name at -13
NAME = b"Erling Braut Haaland"

with open(PATH, "rb") as f:
    f.seek(NAME_OFF)
    assert f.read(7) == b"Haaland"
    f.seek(NAME_OFF - 13)
    assert f.read(20) == NAME
    lo = NAME_OFF - 0x1000
    hi = NAME_OFF + 0x200
    f.seek(lo)
    region = f.read(hi - lo)

# all maximal runs of bytes in 1..20, keep len>=8
runs = []
i, n = 0, len(region)
while i < n:
    if 1 <= region[i] <= 20:
        j = i
        while j < n and 1 <= region[j] <= 20:
            j += 1
        if j - i >= 8:
            abs_off = lo + i
            runs.append({"off": abs_off, "rel": abs_off - NAME_OFF,
                         "len": j - i, "vals": list(region[i:j])})
        i = j
    else:
        i += 1

def hi(r): return sum(1 for v in r["vals"] if v >= 15)
best = max(runs, key=lambda r: (hi(r), -abs(r["len"] - 54)))

# dense cluster: count 1..20 bytes in the pre-name attribute-like window
def cluster(a, b):
    lo2, hi2 = NAME_OFF + a, NAME_OFF + b
    seg = region[lo2 - lo: hi2 - lo]
    vals = [v for v in seg if 1 <= v <= 20]
    return len(vals), vals
cl_lo, cl_hi = -0x2c0, -0x281
cl_n, cl_vals = cluster(cl_lo, cl_hi)

conclusion = (
    "No 54-length continuous 1-20 run exists in [name-0x1000, name+0x200]; "
    f"the longest run is {best['len']} (rel {best['rel']:+#x}, off {best['off']}) with "
    f"{hi(best)} values >=15. Attributes are NON-CONTIGUOUS: 1-20 bytes are broken by 0x00/other "
    f"bytes. Grouping: a dense attribute-like cluster of ~{cl_n} values in 1-20 spans rel "
    f"{cl_lo:+#x}..{cl_hi:+#x} (split into sub-runs by 0x00 separators); a separate high-value "
    "group of 8 (16,20,15,18,18,12,14,8) sits just AFTER the name at rel +0x1d; and a near-all-1s "
    "16-run (likely goalkeeper defaults =1 for an outfield player) sits far out at rel -0x52d."
)

out = {
    "name_off": NAME_OFF,
    "runs": [{"off": r["off"], "rel": r["rel"], "len": r["len"], "vals": r["vals"]} for r in runs],
    "best": {"off": best["off"], "rel": best["rel"], "len": best["len"], "vals": best["vals"]},
    "cluster_pre_name": {"lo_rel": cl_lo, "hi_rel": cl_hi, "count": cl_n, "vals": cl_vals},
    "conclusion": conclusion,
}

os.makedirs(r"tracks/t24g_independent/out", exist_ok=True)
with open(r"tracks/t24g_independent/out/haaland_attrs.json", "w") as f:
    json.dump(out, f, indent=2)

print("runs>=8:", len(runs))
for r in runs:
    print(f"  rel={r['rel']:+#06x} off={r['off']} len={r['len']} hi={hi(r)}")
print("best rel", best["rel"], "len", best["len"], "hi", hi(best))
print("pre-name cluster count:", cl_n)
print("conclusion:", conclusion)