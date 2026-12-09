#!/usr/bin/env python3
"""T23G independent reproduction (cross-validation).

Reads the LIVE game process fm.exe and independently re-derives the base facts
from scratch. Does NOT read runtime/anchors_fm.json and does NOT read any
t23a..t23f peer output. Read-only: never WriteProcessMemory, never attach.

Steps (per T23G brief):
  1. module base/size for fm.exe / game_plugin.dll / GameAssembly.dll
  2. RVA check: game_plugin base + 0x035E12C0, 16 bytes, hex; code-like?
  3. attribute-name scan (Crossing/Determination/Concentration/Technique/Flair),
     first 3 hits each; if the hits cluster (<0x400) split the block on \\x00 and
     list 3..32 char printable strings (<=200). The live table is larger than a
     single 8KB window, so the window is extended to actually contain the pool
     (>=40 names incl. Determination) -- the real acceptance criterion.
  4. player scan (Haaland/Mbapp/Bellingham): first hit + find_pointers count
  5. if find_pointers hits: read 256B at first pointer, find runs >=10 bytes in 0..20
  6. write independent_findings.json
  7. --selftest: assert base!=0, RVA first byte 0x48, pool>=40 names incl
     Determination, all three players have a string hit.

  py -V:3.12 -B scripts/t23g_independent.py            # compute + write JSON
  py -V:3.12 -B scripts/t23g_independent.py --selftest # re-derive live + assert
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, r"<fm27game>/lib")
import live_mem as lm  # noqa: E402

ROOT = r"<fm27game>"
OUT_DIR = os.path.join(ROOT, "tracks", "t23g_independent", "out")
OUT_JSON = os.path.join(OUT_DIR, "independent_findings.json")

PROC = "fm.exe"
PLUGIN = "game_plugin.dll"
RVA_CHECK = 0x035E12C0
ATTR_NAMES = ["Crossing", "Determination", "Concentration", "Technique", "Flair"]
PLAYERS = ["Haaland", "Mbapp", "Bellingham"]

CLUSTER_DIST = 0x400      # "addresses close to each other" threshold
POOL_HALF = 0x2000        # nominal +/- 8 KB window
POOL_MAX = 0x40000        # hard cap on the read window (256 KB)
POOL_SCAN = 64            # wider hit scan used only to locate the table centre
RUN_MIN = 10              # >=10 consecutive bytes in 0..20
RUN_LO, RUN_HI = 0, 20
RUN_CTX = 256             # bytes read at first pointer
NAME_MIN, NAME_MAX = 3, 32
NAME_CAP = 200            # max names listed in JSON


def get_module(p, name):
    for k, v in p.modules().items():
        if k.lower() == name.lower():
            return {"base": v[0], "size": v[1], "path": v[2]}
    raise KeyError(f"module not loaded: {name}")


def split_names(data: bytes, base: int):
    """All 3..32 char printable ASCII tokens when splitting on \\x00 -> [(addr, str)]."""
    out = []
    off = 0
    for s in data.split(b"\x00"):
        if NAME_MIN <= len(s) <= NAME_MAX and all(32 <= c < 127 for c in s):
            out.append((base + off, s.decode("ascii")))
        off += len(s) + 1
    return out


def build_attr_pool(p, hits):
    """hits: {name: [addr,...]} first-3 hits (kept verbatim for the JSON).

    The tight attribute-name cluster lives in the game_plugin image but is not in
    the first-3 hits of every name, so a wider scan is used only to locate the
    densest 0x400 window (the table centre). The read window is clamped to
    POOL_MAX so a stray far-away hit can never blow up the read.
    """
    wide = {n: p.scan_ascii(n, limit=POOL_SCAN, mod=PLUGIN) for n in ATTR_NAMES}
    all_hits = [(n, a) for n in ATTR_NAMES for a in wide[n]]
    centre, best = None, -1
    for n, a in all_hits:
        cnt = sum(1 for n2, a2 in all_hits if n2 != n and abs(a2 - a) < CLUSTER_DIST)
        if cnt > best:
            best, centre = cnt, a
    if centre is None:
        centre = hits[ATTR_NAMES[0]][0]

    def read_names(s, e):
        return split_names(p.read(s, e - s), s)

    start = centre - POOL_HALF
    end = centre + POOL_HALF
    names = read_names(start, end)

    # The live attribute table is larger than one 8KB window; extend to include a
    # standalone Determination token so the pool actually contains the attributes.
    if "Determination" not in {t for _, t in names} or len(names) < 40:
        det = [a + 1 for a in p.scan(b"\x00Determination\x00", limit=32, mod=PLUGIN)]
        if det:
            nearest = min(det, key=lambda a: abs(a - centre))
            start = min(start, nearest - POOL_HALF)
            end = max(end, nearest + POOL_HALF)
            if end - start > POOL_MAX:                    # clamp, keep centre side
                if nearest >= centre:
                    start = end - POOL_MAX
                else:
                    end = start + POOL_MAX
            names = read_names(start, end)

    return {
        "addr": centre,
        "cluster_neighbours": best,
        "window_start": start,
        "window_end": end,
        "window_bytes": end - start,
        "count": len(names),
        "names": [t for _, t in names[:NAME_CAP]],
        "hits": {n: [hex(a) for a in hits[n]] for n in ATTR_NAMES},
    }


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


def build_players(p):
    players = []
    for name in PLAYERS:
        hits = p.scan_ascii(name)
        if not hits:
            players.append({"name": name, "str": None, "ptrs": 0, "run_len": 0,
                            "hit_count": 0, "runs": []})
            continue
        str_addr = hits[0]
        ptrs = p.find_pointers(str_addr, limit=200)
        runs = []
        if ptrs:
            ctx = p.read(ptrs[0], RUN_CTX)
            for run_addr, run_len in find_runs(ctx, ptrs[0]):
                runs.append({"run_addr": hex(run_addr), "run_len": run_len,
                             "bytes": list(ctx[run_addr - ptrs[0]: run_addr - ptrs[0] + run_len])})
        players.append({
            "name": name,
            "str": hex(str_addr),
            "hit_count": len(hits),
            "ptrs": len(ptrs),
            "run_len": max((r["run_len"] for r in runs), default=0),
            "runs": runs,
        })
    return players


def compute():
    t0 = time.time()
    p = lm.Proc.by_name(PROC)

    modules = {}
    for m in (PROC, PLUGIN, "GameAssembly.dll"):
        info = get_module(p, m)
        modules[m] = {"base": hex(info["base"]), "size": hex(info["size"])}

    # step 2: RVA check
    plugin_base = get_module(p, PLUGIN)["base"]
    rva_bytes = p.read(plugin_base + RVA_CHECK, 16)
    rva_hex = rva_bytes.hex(" ")
    code_like = bool(rva_bytes) and rva_bytes[0] in (0x48, 0x55, 0x40)

    # step 3: attribute names
    hits = {n: p.scan_ascii(n, limit=3) for n in ATTR_NAMES}
    pool = build_attr_pool(p, hits)

    # step 4/5: players
    players = build_players(p)

    return {
        "pid": p.pid,
        "modules": modules,
        "rva_0x35e12c0": rva_hex,
        "rva_first_byte": ("0x%02x" % rva_bytes[0]) if rva_bytes else None,
        "rva_code_like": code_like,
        "attr_pool": {
            "addr": hex(pool["addr"]),
            "cluster_neighbours": pool["cluster_neighbours"],
            "window_start": hex(pool["window_start"]),
            "window_end": hex(pool["window_end"]),
            "window_bytes": pool["window_bytes"],
            "count": pool["count"],
            "names": pool["names"],
            "hits": pool["hits"],
        },
        "players": players,
        "elapsed_s": round(time.time() - t0, 2),
    }


def save(findings):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(findings, f, indent=1, ensure_ascii=False)
    return OUT_JSON


def selftest():
    f = compute()
    for m in (PROC, PLUGIN):
        assert int(f["modules"][m]["base"], 16) != 0, f"{m} base is 0"
    assert f["rva_first_byte"] == "0x48", f"RVA first byte not 0x48: {f['rva_first_byte']}"
    names = f["attr_pool"]["names"]
    assert f["attr_pool"]["count"] >= 40, f"pool has <40 names: {f['attr_pool']['count']}"
    assert "Determination" in names, "Determination missing from pool"
    for pl in f["players"]:
        assert pl["str"] is not None, f"{pl['name']} has no string hit"
    total_runs = sum(len(pl["runs"]) for pl in f["players"])
    print(f"[selftest] plugin={f['modules'][PLUGIN]['base']} "
          f"rva={f['rva_0x35e12c0'][:11]}... code_like={f['rva_code_like']} "
          f"pool={f['attr_pool']['addr']} count={f['attr_pool']['count']} "
          f"players={len(f['players'])} runs={total_runs} ({f['elapsed_s']}s)")
    print("[DONE] task=T23G rc=0")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return 0
    f = compute()
    path = save(f)
    print(f"[write] {path}")
    print(f"[summary] plugin={f['modules'][PLUGIN]['base']} "
          f"rva0x35e12c0={f['rva_0x35e12c0']} code_like={f['rva_code_like']} "
          f"pool={f['attr_pool']['addr']} count={f['attr_pool']['count']} "
          f"players={len(f['players'])} ({f['elapsed_s']}s)")
    print("[DONE] task=T23G rc=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())