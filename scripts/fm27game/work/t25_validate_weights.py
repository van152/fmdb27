#!/usr/bin/env python3
"""Offline check: does the live-extracted 15x54 int8 weight table explain real CA?

Uses only the frozen snapshot players_sample.bin (no live process access).
"""
from __future__ import annotations
import json, struct
from pathlib import Path
import numpy as np

ROOT = Path(r"<fm27game>")
SNAP = ROOT / "runtime/live_t25/snapshot_t0"
W = ROOT / "tracks/t25_ca_rca_engine/out/weights_live_raw.json"

CA_OFF, PA_OFF, POS_OFF, SHIFT_OFF = 0x264, 0x266, 0x150, 0x288
ATTR_OFF = {}
# from fmrte layout.toml [player.attributes]
import re
lay = Path(r"<work-root>/fmrte/fmrte2.0/profiles/fm27/layout.toml").read_text(encoding="utf-8")
blk = lay.split("[player.attributes]")[1]
for line in blk.splitlines():
    m = re.match(r"^(\w+)\s*=\s*(0x[0-9A-Fa-f]+)", line.strip())
    if m:
        ATTR_OFF[m.group(1)] = int(m.group(2), 16)
    elif line.strip().startswith("["):
        break

wd = json.loads(W.read_text())
names = wd["attributes"]
recs = {r["index"]: r for r in wd["records"]}
order = wd["position_array_order"]
wt = np.zeros((15, 54), dtype=np.float64)
for idx, r in recs.items():
    wt[idx] = np.array(r["weights_int8"], dtype=np.float64)

meta = json.loads((SNAP / "meta.json").read_text())
pj = json.loads((SNAP / "players_sample.json").read_text())
buf = (SNAP / "players_sample.bin").read_bytes()

rows = []
for p in pj:
    off, size, shift = p["bin_offset"], p["bin_size"], p["shift"]
    raw = buf[off:off + size]
    if len(raw) < 0x400:
        continue
    ca = struct.unpack_from("<H", raw, CA_OFF)[0]
    pa = struct.unpack_from("<h", raw, PA_OFF)[0]
    if not (1 <= ca <= 200):
        continue
    attrs = np.zeros(54)
    ok = True
    for i, n in enumerate(names):
        o = ATTR_OFF.get(n)
        if o is None:
            ok = False
            break
        ro = o + shift
        if ro >= len(raw):
            ok = False
            break
        attrs[i] = max(1, min(20, (raw[ro] + 2) // 5))
    if not ok:
        continue
    pos = list(raw[POS_OFF + shift: POS_OFF + shift + 15])
    rows.append((p["idx"], p["uid"], ca, pa, attrs, pos))

print("players with CA + attrs:", len(rows))
missing = [n for n in names if n not in ATTR_OFF]
print("attr names missing from layout:", missing)

A = np.array([r[4] for r in rows])
ca = np.array([r[2] for r in rows], dtype=float)
print("CA stats: min %d max %d mean %.1f" % (ca.min(), ca.max(), ca.mean()))

# per-position weighted sum, and correlation of CA with it
for idx in sorted(recs):
    s = A @ wt[idx]
    c = np.corrcoef(s, ca)[0, 1]
    ratio = np.median(ca / s)
    print(f"pos {order[idx]:>4} r={c:+.4f} median_ratio={ratio:.4f} mean_s={s.mean():.1f}")

# also: global least squares on all 15 rows summed (no position info)
print("\n-- per-player positional rating sample --")
for r in rows[:5]:
    print(r[0], "CA", r[2], "pos", r[5])