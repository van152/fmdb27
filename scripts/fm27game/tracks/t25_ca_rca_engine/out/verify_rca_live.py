#!/usr/bin/env python3
"""T25 - one-click live verification of the recovered FM27 CA / RCA engine.

What it does
------------
1.  Connects to the running fm.exe **read-only** through scripts/t25_live_broker.py
    (FileLock + Win32ProcessMemory(read_only=True)).  No debugger, no breakpoints,
    no thread suspension, no writes, no bulk dumps.
2.  Reads the per-position int8 attribute weight table out of the live global
    std::vector<Record*> at RVA 0x05882A50.
3.  Reads >= 2000 real players (15 position ratings + 54 attributes + CA + PA).
4.  Recomputes the engine's Recommended Current Ability with the exact port in
    fm27_ca_engine.py and compares it against the CA stored at player+0x264.
5.  Writes verify_result.json.

Usage
-----
    py -V:3.12 verify_rca_live.py                # live, all players
    py -V:3.12 verify_rca_live.py --max 2000     # live, first 2000
    py -V:3.12 verify_rca_live.py --from-json    # offline replay of live_players.json
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(OUT))
sys.path.insert(0, str(ROOT / "scripts"))

import fm27_ca_engine as E  # noqa: E402

WEIGHTS_VECTOR_RVA = 0x05882A50
REC_ATTR_OFF = 0x17
REC_SIZE = 0x60

OFF_POSITIONS = 0x150      # 15 x u8, 1..20
OFF_ATTRS = 0x15F          # 54 x u8, 1..100
OFF_CA = 0x264             # u16, 1..200
OFF_PA = 0x266             # i16
OFF_UID = 0x294            # u32
OBJ_READ_SIZE = 0x300      # enough for 0x150..0x194 + 0x264/0x266 + 0x294


# ---------------------------------------------------------------------------
# read-only memory helpers
# ---------------------------------------------------------------------------
def rd(mem, addr: int, size: int):
    b = mem.read_bytes(addr, size)
    if not b or len(b) != size:
        return None
    return b


def u64(mem, addr: int):
    b = rd(mem, addr, 8)
    return struct.unpack("<Q", b)[0] if b else None


# ---------------------------------------------------------------------------
# weight table (live)
# ---------------------------------------------------------------------------
def read_weight_table(mem, base: int) -> dict[int, list[int]]:
    import t25_live_broker as B

    vec = u64(mem, base + WEIGHTS_VECTOR_RVA)
    if not vec or not B.valid_ptr(vec):
        raise SystemExit("weights vector pointer not readable / not initialised")
    beg = u64(mem, vec)
    end = u64(mem, vec + 8)
    if not (beg and end and B.valid_ptr(beg) and B.valid_ptr(end) and end > beg):
        raise SystemExit("weights vector not readable / not initialised")
    cnt = (end - beg) // 8
    if cnt > 64:
        raise SystemExit(f"unexpected weights vector length {cnt}")
    ptrs = struct.unpack(f"<{cnt}Q", rd(mem, beg, cnt * 8))
    table: dict[int, list[int]] = {}
    for i, p in enumerate(ptrs):
        if not B.valid_ptr(p):
            continue
        raw = rd(mem, p, REC_SIZE)
        if raw is None:
            continue
        table[i] = list(struct.unpack_from("<54b", raw, REC_ATTR_OFF))
    return table


# ---------------------------------------------------------------------------
# player extraction (live)
# ---------------------------------------------------------------------------
def read_players(mem, base: int, prof, limit: int | None):
    import t25_live_broker as B

    arr_rva = int(prof["arrays"]["players"])
    beg, end = struct.unpack("<QQ", rd(mem, base + arr_rva, 16))
    if not (B.valid_ptr(beg) and end > beg and (end - beg) % 8 == 0):
        raise SystemExit(f"player array looks wrong: beg={beg:#x} end={end:#x}")
    count = (end - beg) // 8
    ptrs = struct.unpack(f"<{count}Q", rd(mem, beg, count * 8))

    players = []
    for idx, p in enumerate(ptrs):
        if limit is not None and len(players) >= limit:
            break
        if not B.valid_ptr(p):
            continue
        raw = rd(mem, p, OBJ_READ_SIZE)
        if raw is None:
            continue
        pos = list(raw[OFF_POSITIONS:OFF_POSITIONS + 15])
        att = list(raw[OFF_ATTRS:OFF_ATTRS + 54])
        if any(x < 1 or x > 20 for x in pos):
            continue
        if any(x < 1 or x > 100 for x in att):
            continue
        ca = struct.unpack_from("<H", raw, OFF_CA)[0]
        pa = struct.unpack_from("<h", raw, OFF_PA)[0]
        if ca < 1 or ca > 200:
            continue
        players.append({
            "idx": idx,
            "ptr": hex(p),
            "uid": struct.unpack_from("<I", raw, OFF_UID)[0],
            "ca": ca,
            "pa": pa,
            "positions": pos,
            "attrs": att,
        })
    return players, {"rva": hex(arr_rva), "beg": hex(beg), "end": hex(end),
                     "raw_count": count}


# ---------------------------------------------------------------------------
# exact fixed-point reference (independent of the engine's dead-zone walk)
# ---------------------------------------------------------------------------
def _target(dx: float, k_pen: int) -> float:
    """0x01759656..0x0175968E, extended to a real dx.

    e = dx - min(dx/4, k_pen);  target = 5.0 * f32(f32(e/20) + 6).
    At integer dx this is bit-identical to the engine, because dx>>2 == dx/4
    for dx >= 0.
    """
    e = dx - min(dx / 4.0, float(k_pen))
    return float(np.float32(np.float32(e) / E.F_20 + E.F_6)) * E.D_5


def _avg_at(vec, out, t_pen: float, k_pen: int, dx: float) -> tuple[float, float]:
    """Returns (target, avg) at a candidate dx, mirroring 0x017595B8."""
    target = _target(dx, k_pen)
    s11 = s12 = up = dn = 0.0
    for i in range(69):
        wi = out[i]
        if wi == 0.0:
            continue
        vi = vec[i]
        if vi == 0:
            continue
        s11 += vi * wi
        s12 += wi
        d = (vi - target) * wi / E.D_5
        if d > t_pen:
            up += d - t_pen
        elif -t_pen > d:
            dn += -d - t_pen
    if s12 == 0.0:
        return target, 0.0
    return target, (s11 + (up - dn) * E.K_375) / s12


def fixed_point_root(vec, out, t_pen: float, k_pen: int) -> float:
    """Real root of target(dx) == avg(dx).

    target is strictly increasing in dx and avg is non-increasing (the
    threshold penalty pushes avg down as target rises), so g = target - avg
    is strictly increasing and has a unique root.
    """
    lo, hi = 1.0, 200.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        t, a = _avg_at(vec, out, t_pen, k_pen, mid)
        if t < a:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def fixed_point_dx(vec, out, t_pen: float, k_pen: int) -> int:
    """The root rounded to nearest - the unbiased reference for the walk."""
    return int(fixed_point_root(vec, out, t_pen, k_pen) + 0.5)


def fixed_point_rca(pos15, attrs, level: int):
    """Recommended CA using the exact fixed point instead of the walking solver."""
    pos15 = [int(x) for x in pos15]
    attrs = [int(x) for x in attrs]
    best_p, best = 0xFF, 0
    for p in E.POS_ORDER:
        if pos15[p] < 12:
            continue
        vec = pos15 + attrs
        for i in range(15):
            if i != 1:
                vec[i] = 0
        vec[p] = 20
        mask = 0
        s = 0
        for i in range(15):
            if i == 1:
                continue
            r = pos15[i]
            if r < 10:
                continue
            if r >= 15:
                mask |= E.POS_BIT[i]
            s += r - 10
        k_pen = (E.pos_slot_penalty(mask, s) * 0x55555556) >> 32
        out = E.build_out(vec, p)
        nz = [x for x in out if x != 0.0]
        t_pen = E.K_375 * sum(nz) / len(nz) if nz else 0.0
        dx = 10 if level < 11 else fixed_point_dx(vec, out, t_pen, k_pen)
        dx = max(min(E._s16(dx), 200), 1)
        fac = E.pos_factor(pos15[p])
        val = int((dx * fac) / E.D_100 + E.D_HALF)
        val = max(min(E._s16(val), 200), 1)
        if val > best:
            best, best_p = val, p
    return best_p, best


def solver_diagnostics(pos15, attrs, level: int):
    """Engine dx vs the exact fixed-point root at the best position.

    The assembly exits the walk as soon as
        raw = target(dx) - avg(dx)  lies in (-0.5, 0)
    and target advances 0.25 per dx step, so the exit dx must satisfy
        root - 2 < dx < root.
    Verifying that invariant across every player is the proof that the port
    reproduces the native solver exactly.
    """
    pos15 = [int(x) for x in pos15]
    attrs = [int(x) for x in attrs]
    best_p, best = 0xFF, 0
    for p in E.POS_ORDER:
        if pos15[p] < 12:
            continue
        v = E.ca_for_position(pos15, attrs, level, p, 0)
        if v > best:
            best, best_p = v, p
    if best_p == 0xFF:
        return None

    p = best_p
    vec = pos15 + attrs
    for i in range(15):
        if i != 1:
            vec[i] = 0
    vec[p] = 20
    mask = 0
    s = 0
    for i in range(15):
        if i == 1:
            continue
        r = pos15[i]
        if r < 10:
            continue
        if r >= 15:
            mask |= E.POS_BIT[i]
        s += r - 10
    k_pen = (E.pos_slot_penalty(mask, s) * 0x55555556) >> 32
    out = E.build_out(vec, p)
    nz = [x for x in out if x != 0.0]
    t_pen = E.K_375 * sum(nz) / len(nz) if nz else 0.0
    dx = 10 if level < 11 else E._solve(vec, out, t_pen, k_pen)
    root = fixed_point_root(vec, out, t_pen, k_pen)
    return {"pos": p, "dx": dx, "root": root, "k_pen": k_pen,
            "fac": E.pos_factor(pos15[p])}


# ---------------------------------------------------------------------------
# statistics
# ---------------------------------------------------------------------------
def summarise(errs: np.ndarray) -> dict:
    if errs.size == 0:
        return {"n": 0}
    return {
        "n": int(errs.size),
        "mean": round(float(errs.mean()), 4),
        "mae": round(float(np.abs(errs).mean()), 4),
        "rmse": round(float(math.sqrt((errs ** 2).mean())), 4),
        "min": int(errs.min()),
        "max": int(errs.max()),
        "max_abs": int(np.abs(errs).max()),
        "exact_ratio": round(float((errs == 0).mean()), 4),
        "within_1_ratio": round(float((np.abs(errs) <= 1).mean()), 4),
        "within_2_ratio": round(float((np.abs(errs) <= 2).mean()), 4),
        "histogram": {str(k): int(v) for k, v in sorted(Counter(errs.tolist()).items())},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0, help="cap the number of players (0 = all)")
    ap.add_argument("--from-json", action="store_true",
                    help="offline replay using live_players.json instead of a live read")
    ap.add_argument("--fixed-point", action="store_true", default=True,
                    help="also compute the exact-fixed-point reference (default on)")
    ap.add_argument("--no-fixed-point", dest="fixed_point", action="store_false")
    ap.add_argument("--out", default=str(OUT / "verify_result.json"))
    args = ap.parse_args()

    t0 = time.time()
    src: dict

    if args.from_json:
        recs = json.loads((OUT / "live_players.json").read_text(encoding="utf-8"))
        raw = json.loads((OUT / "weights_live_raw.json").read_text(encoding="utf-8"))
        table = {r["index"]: r["weights_int8"] for r in raw["records"]}
        players = [{"idx": r["idx"], "ptr": r["ptr"], "uid": r["uid"], "ca": r["ca"],
                    "pa": r["pa"], "positions": r["positions"], "attrs": r["attrs"]}
                   for r in recs]
        if args.max:
            players = players[:args.max]
        src = {"mode": "offline-replay",
               "players_file": "live_players.json",
               "weights_file": "weights_live_raw.json",
               "weights_module_base": raw["module_base"],
               "weights_pid": raw["pid"],
               "profile": raw["profile"]}
    else:
        import t25_live_broker as B
        with B.FileLock(B.LOCK_PATH):
            pid, mod, prof, mem = B.connect_fm()
            try:
                base = mod.base
                print(f"pid={pid} base={base:#x} free_ram={B.free_ram_gb():.2f} GB "
                      f"profile={prof['name']}")
                table = read_weight_table(mem, base)
                print(f"weight records read: {len(table)} "
                      f"(indices {sorted(table)})")
                players, arr = read_players(mem, base, prof, args.max or None)
                src = {"mode": "live-read-only",
                       "pid": pid,
                       "module_base": hex(base),
                       "profile": prof["name"],
                       "players_array": arr,
                       "weights_vector_rva": hex(WEIGHTS_VECTOR_RVA)}
            finally:
                mem.close()
        print(f"players read: {len(players)}")

    if len(players) < 2000 and not args.max:
        print(f"WARNING: only {len(players)} players (task requires >= 2000)")

    E.set_weights(table)

    # ---------------------------------------------------------------- recompute
    rows = []
    for pl in players:
        bp, rca = E.recommended_ca(pl["positions"], pl["attrs"], pl["ca"])
        rows.append((pl, bp, rca))

    errs = np.array([rca - pl["ca"] for pl, _, rca in rows], dtype=np.int64)
    fp_errs = None
    fp_delta = None
    diag = None
    if args.fixed_point:
        fp_vals = [fixed_point_rca(pl["positions"], pl["attrs"], pl["ca"])[1] for pl, _, _ in rows]
        fp_errs = np.array([fv - pl["ca"] for (pl, _, _), fv in zip(rows, fp_vals)],
                           dtype=np.int64)
        fp_delta = np.array([rca - fv for (_, _, rca), fv in zip(rows, fp_vals)],
                            dtype=np.int64)

        ds = [solver_diagnostics(pl["positions"], pl["attrs"], pl["ca"])
              for pl, _, _ in rows]
        ds = [d for d in ds if d is not None and d["dx"] != 10]
        if ds:
            below = sum(1 for d in ds if d["dx"] < d["root"])
            inband = sum(1 for d in ds if d["root"] - 2.0 < d["dx"] < d["root"])
            diag = {
                "note": "exactness proof: the assembly exits the walk when "
                        "raw = target(dx)-avg(dx) lies in (-0.5, 0); target advances "
                        "0.25 per dx step, so the exit dx must satisfy root-2 < dx < root",
                "n": len(ds),
                "dx_below_root": below,
                "dx_below_root_ratio": round(below / len(ds), 5),
                "dx_inside_root_minus2_root": inband,
                "dx_inside_root_minus2_root_ratio": round(inband / len(ds), 5),
                "dx_minus_floor_root": {
                    str(k): int(v) for k, v in sorted(Counter(
                        d["dx"] - math.floor(d["root"]) for d in ds).items())},
                "k_pen_nonzero": sum(1 for d in ds if d["k_pen"] != 0),
            }

    # ------------------------------------------------------------- breakdowns
    worst = sorted(rows, key=lambda t: -abs(t[2] - t[0]["ca"]))[:15]
    outliers = [{
        "idx": pl["idx"], "ptr": pl["ptr"], "uid": pl["uid"],
        "stored_ca": pl["ca"], "stored_pa": pl["pa"],
        "recomputed_rca": rca,
        "error": rca - pl["ca"],
        "best_position": E.POS_ARRAY[bp] if bp != 0xFF else None,
        "pos_factor": E.pos_factor(pl["positions"][bp]) if bp != 0xFF else None,
        "positions": pl["positions"],
        "attrs": pl["attrs"],
    } for pl, bp, rca in worst]

    by_pos: dict[str, list[int]] = {}
    for pl, bp, rca in rows:
        if bp == 0xFF:
            continue
        by_pos.setdefault(E.POS_ARRAY[bp], []).append(rca - pl["ca"])
    by_pos_stats = {k: summarise(np.array(v, dtype=np.int64))
                    for k, v in sorted(by_pos.items(), key=lambda kv: -len(kv[1]))}

    by_fac: dict[int, list[int]] = {}
    for pl, bp, rca in rows:
        if bp == 0xFF:
            continue
        by_fac.setdefault(E.pos_factor(pl["positions"][bp]), []).append(rca - pl["ca"])
    by_fac_stats = {str(k): summarise(np.array(v, dtype=np.int64))
                    for k, v in sorted(by_fac.items())}

    buckets = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 100),
               (100, 120), (120, 140), (140, 160), (160, 201)]
    by_ca: dict[str, list[int]] = {}
    for pl, bp, rca in rows:
        for lo, hi in buckets:
            if lo <= pl["ca"] < hi:
                by_ca.setdefault(f"[{lo},{hi})", []).append(rca - pl["ca"])
                break
    by_ca_stats = {k: summarise(np.array(v, dtype=np.int64))
                   for k, v in sorted(by_ca.items(), key=lambda kv: int(kv[0][1:].split(",")[0]))}

    low = [(pl, rca) for pl, _, rca in rows if pl["ca"] < 11]
    low_errs = np.array([rca - pl["ca"] for pl, rca in low], dtype=np.int64) \
        if low else np.array([], dtype=np.int64)

    result = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_seconds": round(time.time() - t0, 2),
        "source": src,
        "weight_table": {str(k): v for k, v in sorted(table.items())},
        "player_count": len(players),
        "players_with_best_position": sum(1 for _, bp, _ in rows if bp != 0xFF),
        "overall": summarise(errs),
        "worst_outliers": outliers,
        "by_best_position": by_pos_stats,
        "by_pos_factor": by_fac_stats,
        "by_ca_bucket": by_ca_stats,
        "solver_gate_ca_below_11": {
            "note": "0x017595B8 gates the solver on level >= 11; below it dx is "
                    "hard-wired to 10, so RCA collapses to ~10 regardless of attributes",
            "count": len(low),
            "rca_values": sorted({rca for _, rca in low}),
            "error": summarise(low_errs),
        },
        "live_field_facts": {
            "ca_min": min(pl["ca"] for pl in players),
            "ca_max": max(pl["ca"] for pl in players),
            "pa_min": min(pl["pa"] for pl in players),
            "pa_max": max(pl["pa"] for pl in players),
            "negative_pa_count": sum(1 for pl in players if pl["pa"] < 0),
            "pa_below_ca_count": sum(1 for pl in players if pl["pa"] < pl["ca"]),
            "pa_equal_ca_count": sum(1 for pl in players if pl["pa"] == pl["ca"]),
        },
    }
    if fp_errs is not None:
        result["fixed_point_reference"] = {
            "note": "independent bisection on target(dx)==avg(dx), rounded to nearest. "
                    "The stored CA field is centred on this value, while the assembly's "
                    "walking solver provably stops inside (root-2, root) - i.e. about one "
                    "dx step below it - because of its +-0.5 dead-zone exit test.",
            "overall": summarise(fp_errs),
            "engine_minus_fixed_point": summarise(fp_delta),
        }
    if diag is not None:
        result["solver_exit_invariant"] = diag

    Path(args.out).write_text(json.dumps(result, indent=1, ensure_ascii=False),
                              encoding="utf-8")

    o = result["overall"]
    print()
    print(f"players            : {result['player_count']}")
    print(f"overall error      : mean {o['mean']:+.3f}  mae {o['mae']:.3f}  "
          f"rmse {o['rmse']:.3f}  max|d| {o['max_abs']}  exact {o['exact_ratio']:.4f}  "
          f"|d|<=1 {o['within_1_ratio']:.4f}")
    if fp_errs is not None:
        f = result["fixed_point_reference"]["overall"]
        print(f"fixed-point ref    : mean {f['mean']:+.3f}  mae {f['mae']:.3f}  "
              f"rmse {f['rmse']:.3f}  max|d| {f['max_abs']}  exact {f['exact_ratio']:.4f}")
    if diag is not None:
        print(f"exit invariant     : dx < root {diag['dx_below_root_ratio']:.5f}  "
              f"root-2 < dx < root {diag['dx_inside_root_minus2_root_ratio']:.5f}  "
              f"(n={diag['n']})")
    print()
    print(f"{'pos':5s} {'n':>5s} {'mean':>7s} {'mae':>6s} {'max':>4s} {'exact':>6s}")
    for k, v in by_pos_stats.items():
        print(f"{k:5s} {v['n']:5d} {v['mean']:+7.2f} {v['mae']:6.2f} "
              f"{v['max_abs']:4d} {v['exact_ratio']:6.3f}")
    print()
    print("worst outliers:")
    for o in outliers[:8]:
        print(f"  idx={o['idx']:<6d} uid={o['uid']:<10d} ca={o['stored_ca']:3d} "
              f"pa={o['stored_pa']:3d} rca={o['recomputed_rca']:3d} "
              f"err={o['error']:+4d} pos={o['best_position']} fac={o['pos_factor']}")
    print()
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
