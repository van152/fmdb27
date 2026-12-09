#!/usr/bin/env python3
"""T22G independent reproduction (cross-validation, no peer reports, no anchors.json).

Reads the live editor.exe (PID 21340) and independently derives:
  1. module base/size
  2. attribute-name string pool (Crossing/Dribbling/Finishing/Concentration cluster)
  3. player name hits (Haaland/Mbapp/Bellingham) + who points to them (find_pointers)
  4. candidate attribute runs (>=10 bytes all in 0..20) inside each 512B context
  5. attr_runs classification (does the 64B window look like a 1..20 attribute array)

Read-only. Never writes process memory. Reproducible: a fresh run yields the same facts.

  py -V:3.12 -B scripts/t22g_independent.py            # compute + write JSON
  py -V:3.12 -B scripts/t22g_independent.py --selftest # re-derive live + assert
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, r"<fm27game>/lib")
import live_mem as lm  # noqa: E402

ROOT = r"<fm27game>"
OUT_DIR = os.path.join(ROOT, "tracks", "t22g_independent", "out")
OUT_JSON = os.path.join(OUT_DIR, "independent_findings.json")
PID = 21340
ATTR_NAMES = ["Crossing", "Dribbling", "Finishing", "Concentration"]
PLAYERS = ["Haaland", "Mbapp", "Bellingham"]
RUN_MIN = 10          # >=10 consecutive bytes in 0..20
RUN_LO, RUN_HI = 0, 20
CTX_LEN = 0x200       # 512-byte context
POOL_HALF = 0x1000    # read 4096 bytes before/after the pool centre


def find_runs(data: bytes, base: int, minlen: int = RUN_MIN,
              lo: int = RUN_LO, hi: int = RUN_HI):
    """Maximal runs of bytes in [lo,hi] with length >= minlen -> [(addr, len)]."""
    out = []
    i, n = 0, len(data)
    while i < n:
        if lo <= data[i] <= hi:
            j = i
            while j < n and lo <= data[j] <= hi:
                j += 1
            if j - i >= minlen:
                out.append((base + i, j - i))
            i = j
        else:
            i += 1
    return out


def classify_attr_array(b: bytes):
    """Heuristic: a real attribute array is mostly 1..20 with only occasional 0."""
    vals = list(b)
    in12 = sum(1 for v in vals if 1 <= v <= 20)
    zeros = sum(1 for v in vals if v == 0)
    big = sum(1 for v in vals if v > 20)
    plausible = in12 >= 40 and big <= 8 and zeros <= 24
    return {"in_1_20": in12, "zeros": zeros, "gt_20": big, "plausible": plausible}


def get_module(p, name):
    mods = p.modules()
    for k, v in mods.items():
        if k.lower() == name.lower():
            return {"base": v[0], "size": v[1], "path": v[2]}
    raise KeyError(name)


def build_attr_pool(p):
    hits = {n: p.scan_ascii(n) for n in ATTR_NAMES}
    # find a Crossing hit whose +/-0x200 window also contains the other three names
    centre = None
    for c in hits["Crossing"]:
        if all(any(abs(h - c) < 0x200 for h in hits[n]) for n in ATTR_NAMES[1:]):
            centre = c
            break
    if centre is None:
        # fall back: the image-resident Crossing hit
        base = get_module(p, "editor.exe")["base"]
        cand = [c for c in hits["Crossing"] if c >= base]
        centre = cand[0] if cand else hits["Crossing"][0]

    start = centre - POOL_HALF
    data = p.read(start, POOL_HALF * 2)
    names = []
    off = 0
    for s in data.split(b"\x00"):
        if 3 <= len(s) <= 32 and all(32 <= c < 127 for c in s):
            names.append(s.decode("ascii"))
        off += len(s) + 1
    return {
        "addr": centre,
        "window_start": start,
        "count": len(names),
        "names": names,
        "names_first60": names[:60],
        "hits": {n: [hex(a) for a in hits[n]] for n in ATTR_NAMES},
    }


def build_players(p):
    players = []
    for name in PLAYERS:
        hits = p.scan_ascii(name)
        if not hits:
            players.append({"name": name, "str": None, "hit_count": 0,
                            "ptr_count": 0, "runs": []})
            continue
        str_addr = hits[0]
        ptrs = p.find_pointers(str_addr, limit=5)
        # contexts: one per pointer; if none (offset-referenced build) use the
        # string's own 512B window so the run scan still has a context.
        contexts = [(hex(pt), pt) for pt in ptrs]
        if not contexts:
            contexts = [("self", str_addr)]
        runs = []
        for ptr_tag, ctx_base in contexts:
            ctx = p.read(ctx_base, CTX_LEN)
            for run_addr, run_len in find_runs(ctx, ctx_base):
                runs.append({
                    "player": name,
                    "str": hex(str_addr),
                    "ptr": ptr_tag,
                    "ptr_addr": (ctx_base if ptr_tag != "self" else None),
                    "context_base": hex(ctx_base),
                    "run_offset": run_addr - ctx_base,
                    "run_addr": hex(run_addr),
                    "run_len": run_len,
                    "bytes": list(ctx[run_addr - ctx_base: run_addr - ctx_base + run_len]),
                })
        players.append({
            "name": name,
            "str": hex(str_addr),
            "hit_count": len(hits),
            "ptr_count": len(ptrs),
            "runs": runs,
        })
    return players


def build_attr_runs(p, players):
    attr_runs = []
    for pl in players:
        for r in pl["runs"]:
            b = p.read(int(r["run_addr"], 16), 64)
            cls = classify_attr_array(b)
            attr_runs.append({
                "addr": r["run_addr"],
                "len": r["run_len"],
                "player": pl["name"],
                "plausible": cls["plausible"],
                "in_1_20": cls["in_1_20"],
                "zeros": cls["zeros"],
                "gt_20": cls["gt_20"],
                "bytes64": list(b),
            })
    return attr_runs


def compute():
    t0 = time.time()
    p = lm.Proc(PID)
    mod = get_module(p, "editor.exe")
    modules = {"editor.exe": {"base": hex(mod["base"]), "size": hex(mod["size"])}}
    pool = build_attr_pool(p)
    players = build_players(p)
    attr_runs = build_attr_runs(p, players)
    findings = {
        "pid": PID,
        "modules": modules,
        "attr_pool": {
            "addr": hex(pool["addr"]),
            "window_start": hex(pool["window_start"]),
            "count": pool["count"],
            "names": pool["names"],
            "names_first60": pool["names_first60"],
            "hits": pool["hits"],
        },
        "players": players,
        "attr_runs": attr_runs,
        "elapsed_s": round(time.time() - t0, 2),
    }
    return findings


def save(findings):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(findings, f, indent=1, ensure_ascii=False)
    return OUT_JSON


def selftest():
    f = compute()
    base = int(f["modules"]["editor.exe"]["base"], 16)
    assert base != 0, "module base is 0"
    names = f["attr_pool"]["names"]
    assert "Crossing" in names, "Crossing missing from pool"
    assert "Concentration" in names, "Concentration missing from pool"
    for pl in f["players"]:
        assert pl["str"] is not None, f"{pl['name']} has no string hit"
    total_runs = sum(len(pl["runs"]) for pl in f["players"])
    max_run = max((r["run_len"] for pl in f["players"] for r in pl["runs"]), default=0)
    assert max_run >= RUN_MIN, f"no run_len >= {RUN_MIN} (max={max_run})"
    # cross-check the on-disk JSON matches a fresh derivation on the key facts
    if os.path.exists(OUT_JSON):
        with open(OUT_JSON, encoding="utf-8") as fh:
            j = json.load(fh)
        assert j["modules"]["editor.exe"]["base"] == f["modules"]["editor.exe"]["base"]
        assert j["attr_pool"]["addr"] == f["attr_pool"]["addr"]
    print(f"[selftest] base={f['modules']['editor.exe']['base']} "
          f"pool={f['attr_pool']['addr']} count={f['attr_pool']['count']} "
          f"players={len(f['players'])} runs={total_runs} max_run={max_run} "
          f"({f['elapsed_s']}s)")
    print("[DONE] task=T22G selftest rc=0")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return 0
    f = compute()
    path = save(f)
    print(f"[write] {path}")
    print(f"[summary] base={f['modules']['editor.exe']['base']} "
          f"pool={f['attr_pool']['addr']} count={f['attr_pool']['count']} "
          f"players={len(f['players'])} attr_runs={len(f['attr_runs'])} "
          f"({f['elapsed_s']}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())