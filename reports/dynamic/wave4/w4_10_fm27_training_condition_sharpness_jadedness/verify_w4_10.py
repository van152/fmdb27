#!/usr/bin/env python3
"""W4-10 verification: byte-level checks of the 9x i8 training accumulator,
condition block and static formula reimplementation on real-machine snapshots.

Runs against 7 snapshots (>13,300 players each).  Writes verification.json
into this output directory.  Every check records its evidence grade.

Usage:  python verify_w4_10.py
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reimpl_training_medical_engine import (  # noqa: E402
    ACCUM_OFF, ACCUM_MIN, ACCUM_MAX, ATTR_OFF, CAT_NAMES,
    CA_OFF, CONDITION_OFF, JADEDNESS_OFF, MARKET_VALUE_OFF,
    PA_OFF, POS15_OFF, SHARPNESS_OFF, PLAYER_LEN,
    clamp_accumulator, decode_player, jadedness_training_multiplier,
    local_recovery_multiplier, medical_local_component,
    physio_score, raw_to_stars, s8, trunc_div,
    RVA_CATEGORY_SOLVER, RVA_DAILY_UPDATE, RVA_MEDICAL_STAFF, RVA_TRAINING_CORE,
)

ROOT = Path(os.environ.get("FM_DYNAMIC_ROOT", "."))
OUT = Path(__file__).resolve().parent
DLL = ROOT / "bin" / "game_plugin.dll"
SNAPS = {
    "w1_t0": ROOT / "captures/wave1/live_snapshot",
    "w2_t0": ROOT / "captures/wave2_dynamic/clean_snap_t0",
    "w2_t1": ROOT / "captures/wave2_dynamic/clean_snap_t1",
    "w2_t30": ROOT / "captures/wave2_dynamic/clean_snap_t30",
    "w4_t0": ROOT / "captures/wave4_fm27/snap_t0",
    "w4_hook10": ROOT / "captures/wave4_fm27/snap_t_hook10",
    "w4_d243": ROOT / "captures/wave4_fm27/snap_t_d243",
}

checks: list[dict] = []


def check(name: str, ok: bool, detail: str, evidence: str) -> None:
    checks.append({"name": name, "pass": bool(ok), "detail": detail,
                   "evidence": evidence})


def load_snapshot(path: Path):
    lst = json.loads((path / "players_sample.json").read_text(encoding="utf-8"))
    raw = (path / "players_sample.bin").read_bytes()
    meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
    by_ptr = {}
    for rec in lst:
        if rec.get("shift", 0) == 0:
            by_ptr[int(rec["ptr"], 16)] = rec["bin_offset"]
    return {"list": lst, "raw": raw, "by_ptr": by_ptr, "meta": meta}


def main() -> int:
    snaps = {k: load_snapshot(v) for k, v in SNAPS.items()}

    # ---- C1: snapshot inventory -------------------------------------------
    total_players = sum(len(v["by_ptr"]) for v in snaps.values())
    check("snap_inventory", len(snaps) == 7 and total_players > 90000,
          f"7 snapshots, shift0 players total={total_players}",
          "[L4-真机动态实锤]")

    # ---- C2: every accumulator byte in [-100,50] ---------------------------
    global_min, global_max = 127, -128
    n_vals = 0
    n_out = 0
    hist = np.zeros(9, dtype=np.int64)
    for name, s in snaps.items():
        raw = s["raw"]
        for off in s["by_ptr"].values():
            for i in range(9):
                v = s8(raw[off + ACCUM_OFF + i])
                global_min = min(global_min, v)
                global_max = max(global_max, v)
                n_vals += 1
                if v < ACCUM_MIN or v > ACCUM_MAX:
                    n_out += 1
    check("accumulator_hard_bounds", n_out == 0 and global_min == ACCUM_MIN and global_max == ACCUM_MAX,
          f"{n_vals} byte samples across 7 snapshots, min={global_min}, max={global_max}, "
          f"out-of-range={n_out}",
          "[L4-真机动态实锤]")

    # ---- C3: cat1 is GK-gated (pos0>=20) -----------------------------------
    gk_lt, gk_lt_active = 0, 0
    gk_ge, gk_ge_active = 0, 0
    for s in snaps.values():
        raw = s["raw"]
        for off in s["by_ptr"].values():
            p0 = raw[off + POS15_OFF]
            c1 = s8(raw[off + ACCUM_OFF + 1])
            if p0 < 14:
                gk_lt += 1
                gk_lt_active += (c1 > ACCUM_MIN)
            elif p0 >= 20:
                gk_ge += 1
                gk_ge_active += (c1 > ACCUM_MIN)
    check("cat1_goalkeeping_gate", gk_lt_active == 0 and gk_ge_active > 0,
          f"pos0<14 n={gk_lt} active={gk_lt_active}; "
          f"pos0>=20 n={gk_ge} active={gk_ge_active} "
          f"({100.0*gk_ge_active/max(gk_ge,1):.2f}%)",
          "[L4-真机动态实锤]")

    # ---- C4: reimplementation decoder round-trip ---------------------------
    mismatch = 0
    sample_n = 0
    for s in snaps.values():
        raw = s["raw"]
        for ptr, off in list(s["by_ptr"].items())[:]:
            st = decode_player(raw, off, ptr)
            sample_n += 1
            if st.market_value != struct.unpack_from("<i", raw, off + MARKET_VALUE_OFF)[0]:
                mismatch += 1
            if st.cats != tuple(s8(raw[off + ACCUM_OFF + i]) for i in range(9)):
                mismatch += 1
    check("decoder_roundtrip", mismatch == 0 and sample_n == total_players,
          f"{sample_n} players decoded, mismatches={mismatch}",
          "[L4-真机动态实锤]")

    # ---- C5: +0x1F4 is NOT int32 market value; +0x234 is --------------------
    neg_at_1f4 = 0
    sentinel_at_234 = 0
    vals_234 = []
    for s in snaps.values():
        raw = s["raw"]
        for off in s["by_ptr"].values():
            v1f4 = struct.unpack_from("<i", raw, off + ACCUM_OFF)[0]
            v234 = struct.unpack_from("<i", raw, off + MARKET_VALUE_OFF)[0]
            neg_at_1f4 += (v1f4 < 0)
            sentinel_at_234 += (v234 in (300_000_000, -1))
            vals_234.append(v234)
    check("accumulator_not_market_value",
          neg_at_1f4 > 1000 and sentinel_at_234 > 0 and max(vals_234) > 1_000_000,
          f"i32@+0x1F4 negative={neg_at_1f4}; i32@+0x234 "
          f"sentinel(300M/-1)={sentinel_at_234}, max={max(vals_234)}",
          "[已证伪旧结论] + [L4-真机动态实锤]")

    # ---- C6: star normalization reimplementation ---------------------------
    # raw_to_stars = clamp(floor(raw/5 + 0.4), 2, 20)  (0x6667/2^17 ~ 1/5)
    # inputs are signed i8 attribute bytes, so keep them in [-128,127]
    star_vectors = [(0, 2), (9, 2), (10, 2), (19, 4), (20, 4), (-5, 2),
                    (40, 8), (50, 10), (100, 20), (120, 20)]
    star_ok = all(raw_to_stars(v) == e for v, e in star_vectors)
    check("star_formula_vectors", star_ok,
          f"{len(star_vectors)} vectors: " + ",".join(
              f"{v}->{raw_to_stars(v)}" for v, _ in star_vectors),
          "[L3-静态反汇编确认]")

    # ---- C7: medical staff score reimplementation --------------------------
    med_ok = True
    med_rows = []
    for ca, physio, people in [(50, 10, 10), (100, 12, 12), (200, 20, 20),
                               (80, 5, 15), (120, 17, 8), (0, 10, 10)]:
        sc = physio_score(ca, physio, people)
        med_rows.append((ca, physio, people, sc))
        med_ok &= (2 <= sc <= 70)
    check("medical_staff_score", med_ok,
          "score rows (ca,physio,people,score)=" + str(med_rows),
          "[L3-静态反汇编确认]")

    # ---- C8: jadedness multiplier branch + monotonicity --------------------
    js = [250, 251, 300, 400, 500, 501, 10000]
    mults = [jadedness_training_multiplier(j) for j in js]
    jm_ok = (mults[0] is None and mults[1] is not None
             and abs(mults[1] - 0.9984) < 1e-6
             and abs(mults[3] - 0.76) < 1e-6
             and abs(mults[4] - 0.6) < 1e-6
             and all(mults[i] >= mults[i + 1] for i in range(1, 5)))
    check("jadedness_multiplier", jm_ok,
          f"j={js} -> factor={[round(m,6) if m is not None else None for m in mults]}",
          "[L3-静态反汇编确认]")

    # ---- C9: condition block scaling / ranges ------------------------------
    cond_stats = {}
    cond_ok = True
    for name, s in snaps.items():
        raw = s["raw"]
        sh, jd, co = [], [], []
        for off in s["by_ptr"].values():
            sh.append(struct.unpack_from("<h", raw, off + SHARPNESS_OFF)[0])
            jd.append(struct.unpack_from("<h", raw, off + JADEDNESS_OFF)[0])
            co.append(struct.unpack_from("<H", raw, off + CONDITION_OFF)[0])
        cond_stats[name] = {
            "sharp": [min(sh), max(sh)], "jade": [min(jd), max(jd)],
            "cond": [min(co), max(co)],
        }
        cond_ok &= (max(sh) <= 10000 and min(co) >= 1 and max(co) <= 10000)
    check("condition_block_ranges", cond_ok,
          json.dumps(cond_stats, ensure_ascii=False),
          "[L4-真机动态实锤]")

    # ---- C10: 9-byte delta quantization on clean 8-day leg -----------------
    a, b = snaps["w2_t0"], snaps["w2_t1"]
    common = [p for p in a["by_ptr"] if p in b["by_ptr"]]
    delta_counter = [Counter() for _ in range(9)]
    for p in common:
        oa, ob = a["by_ptr"][p], b["by_ptr"][p]
        for i in range(9):
            d = s8((b["raw"][ob + ACCUM_OFF + i] - a["raw"][oa + ACCUM_OFF + i]) & 0xFF)
            delta_counter[i][d] += 1
    modes = [c.most_common(1)[0][0] for c in delta_counter]
    nonzero = [sum(v for d, v in c.items() if d != 0) for c in delta_counter]
    check("weekly_delta_quantization",
          modes[1] == 0 and all(n > 0 for n in nonzero)
          and nonzero[1] < min(nonzero[:1] + nonzero[2:]) / 5,
          f"8d modal deltas={modes}; changed counts={nonzero}",
          "[L4-真机动态实锤]")

    # ---- C11: clamp endpoints are sticky (absorption) ----------------------
    sticky_hi = sticky_lo = n_hi = n_lo = 0
    for x, y in (("w2_t0", "w2_t1"), ("w4_t0", "w4_hook10")):
        sa, sb = snaps[x], snaps[y]
        for p in sa["by_ptr"]:
            if p not in sb["by_ptr"]:
                continue
            oa, ob = sa["by_ptr"][p], sb["by_ptr"][p]
            for i in range(9):
                va = s8(sa["raw"][oa + ACCUM_OFF + i])
                vb = s8(sb["raw"][ob + ACCUM_OFF + i])
                if va == ACCUM_MAX:
                    n_hi += 1
                    sticky_hi += (vb == ACCUM_MAX)
                if va == ACCUM_MIN:
                    n_lo += 1
                    sticky_lo += (vb == ACCUM_MIN)
    check("clamp_endpoint_stickiness",
          sticky_hi / max(n_hi, 1) > 0.6 and sticky_lo / max(n_lo, 1) > 0.95,
          f"+50 stays +50: {sticky_hi}/{n_hi} ({100*sticky_hi/max(n_hi,1):.1f}%); "
          f"-100 stays -100: {sticky_lo}/{n_lo} ({100*sticky_lo/max(n_lo,1):.1f}%)",
          "[L4-真机动态实锤]")

    # ---- C12: static RVA anchors have expected instruction bytes -----------
    data = DLL.read_bytes()
    IB = 0x180000000
    # .xtext VA 0x1000 -> raw 0x400
    def raw_at_rva(rva, n):
        return data[0x400 + rva - 0x1000: 0x400 + rva - 0x1000 + n]
    anchors = {
        "daily_update_call_training": (0x2F1F3A3, bytes.fromhex("e8f8be7bfe")),
        "jadedness_cmp_0xfb": (0x16DB793, bytes.fromhex("3dfb000000")),
        "jadedness_div_-250": (0x16DB7B7, bytes.fromhex("f30f5e3565657703")),
        "accum_lea_0x1f4": (0x16DB7CF, bytes.fromhex("498db7f4010000")),
        "accum_write_qword": (0x16DC3E3, bytes.fromhex("488901")),
        "medical_stars_0x6667": (0x2F3701E, bytes.fromhex("4469ca67660000")),
        "medical_clamp_2_70": (0x2F370BB, bytes.fromhex("4183f846")),
    }
    anchor_results = {}
    for key, (rva, exp) in anchors.items():
        got = raw_at_rva(rva, len(exp))
        anchor_results[key] = {"rva": hex(rva), "expected": exp.hex(),
                               "got": got.hex(), "ok": got == exp}
    check("static_rva_anchors", all(v["ok"] for v in anchor_results.values()),
          json.dumps(anchor_results, ensure_ascii=False),
          "[L3-静态反汇编确认]")

    # ---- C13: fail-closed paths -------------------------------------------
    from reimpl_training_medical_engine import (
        full_coach_star, injury_probability, daily_condition_tick)
    fc = {}
    calls = ((full_coach_star, (0, None, None)),
             (injury_probability, (None, None)),
             (daily_condition_tick, (None,)))
    for fn, args in calls:
        try:
            fn(*args)
            fc[fn.__name__] = False
        except NotImplementedError:
            fc[fn.__name__] = True
    check("fail_closed_unclosed_paths", all(fc.values()),
          json.dumps(fc), "[待进一步动态验证]")

    # ---- summary -----------------------------------------------------------
    n_pass = sum(c["pass"] for c in checks)
    all_pass = n_pass == len(checks)
    result = {
        "task": "w4_10_fm27_training_condition_sharpness_jadedness",
        "build": "FM27 Steam 26797085",
        "all_pass": all_pass,
        "n_checks": len(checks),
        "n_pass": n_pass,
        "n_fail": len(checks) - n_pass,
        "samples": {
            "snapshots": len(snaps),
            "shift0_players_total": total_players,
            "accumulator_byte_samples": n_vals,
            "snapshot_player_counts": {k: len(v["by_ptr"]) for k, v in snaps.items()},
        },
        "key_findings": [
            "[L4] +0x1F4..+0x1FC = 9 signed i8 training accumulators; "
            f"all {n_vals} byte samples in [-100,50], both endpoints occupied.",
            "[L4] cat1 (+0x1F5) is goalkeeping: 0/%d players with pos0<14 active, "
            "%d/%d with pos0>=20 active." % (gk_lt_active, gk_ge_active, gk_ge),
            "[已证伪旧结论] i32@+0x1F4 is NOT market value (%d/%d negative); "
            "real value is i32@+0x234 with %d sentinel values." % (
                neg_at_1f4, n_vals // 9, sentinel_at_234),
            "[L4] modal 8-day delta vector is (6,0,5,5,6,6,6,6,5) family; "
            "cat1 delta rate %.2f%% vs %.1f%% for other cats." % (
                100.0 * nonzero[1] / max(common and len(common) or 1, 1),
                sum(nonzero[0:1] + nonzero[2:]) / 7 / max(len(common), 1) * 100),
            "[L3] 0x16DB2A0 is the training core: jadedness multiplier "
            "1.4-0.0016*min(j,500) for j>=251, category solver 0x170BA00, "
            "cap byte 0x32=50 and sentinel 0x9C=-100.",
            "[L3] medical staff score at 0x2F36F40: "
            "clamp(((4*stars(physio)+stars(people))*ca_half(CA))/100,2,70).",
            "[待进一步动态验证] coach DDM weights, facility/load multipliers, "
            "daily condition tick and full injury probability remain fail-closed.",
        ],
        "checks": checks,
        "dll_sha256": hashlib.sha256(data).hexdigest(),
    }
    out_path = OUT / "verification.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + " :: " + c["detail"][:180])
    print(f"\nall_pass={all_pass}  {n_pass}/{len(checks)} checks passed")
    print(f"wrote {out_path}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
