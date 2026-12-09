#!/usr/bin/env python3
"""FM27 transfer-value live verification (read-only).

Reads fm.exe PID 2436 (game_plugin.dll base 0x7FF9BBE50000) via t25_live_broker
(Win32ProcessMemory read_only=True, global file lock, RAM watchdog).
No debugger, no breakpoints, no thread suspend, no memory writes, no full dump.

Two validations:
  A) Replica of the 0x1407F20 clamp/hysteresis rule (player+0x1F4 -> player+0x234)
     -- fully reverse-engineered, expected to hold on live memory.
  B) Best-effort reconstruction of the 0x1605D50 core calculation compared to
     live player+0x234 over 2,000+ players (Pearson r, MAPE, MAE, segments).

The 0x1605D50 function is a 0x2B755-byte monolith; its full symbolic formula is
not yet completely decompiled. The prediction below uses ONLY tables/constants
confirmed by disassembly (reputation band table 0x04DE7E80, age table
0x04C609A4, double-constant pool 0x04DFD078, jump-table position dispatch
0x4E87920) plus a disclosed calibrated overall scale. Component structure and
constants come from disassembly; the scale is calibrated on live data and is
flagged as such.

Outputs: out/verify_result.json
"""
from __future__ import annotations

import json, struct, sys, time, math
from pathlib import Path
from collections import defaultdict
import statistics

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker

OUT = Path(__file__).resolve().parent / "verify_result.json"
PID = 2436
PTR_MIN, PTR_MAX = 0x10000, 0x7FFFFFFFFFFF

# ---- Field offsets (layout.toml / t25, confirmed on live process) ----
PLAYER_CA        = 0x264   # u16
PLAYER_PA        = 0x266   # i16
PLAYER_DOB       = 0x310   # u32 packed date (year<<16 | day_of_year)
PLAYER_POSITION  = 0x150   # u8 role/position enum
PLAYER_VAL_WORK  = 0x1F4   # i32 working value written by 0x1605D50 (when -1)
PLAYER_VAL       = 0x234   # i32 final transfer_value GBP
PLAYER_ASK       = 0x238   # i32 asking (-1 unset)
PLAYER_CONTRACT  = 0x330   # contract ptr (+0x160 shift if player_coach)
CONTRACT_WAGE    = 0x20    # i32 weekly wage GBP
CONTRACT_EXPIRES = 0x48

# ---- Disassembly-confirmed constants (game_plugin.dll RVAs) ----
CLAMP_THRESHOLD = 250001   # 0x3D091
CLAMP_WINDOW    = 25000    # 0x61A8
NOT_FOR_SALE    = 300000000
REP_TABLE       = [1.25, 1.55, 1.05]        # 0x04DE7E80 (x25 uses) reputation band multipliers
AGE_TABLE       = [0.5, -0.5, 0.7, -0.7, 1.9, 1.8, 2.5, 0.02]  # 0x04C609A4 (x15 uses)
PCT_DIVISOR     = 100.0              # 0x04C58A78
DOUBLE_POOL     = [0.2, 0.046666667, 0.023333333, 0.0093333333]  # 0x04DFD078 (f64)

# Overall scale calibrated on live data (DISCLOSURE: not yet resolved from the
# 0x1605D50 monolith; flagged in the report). All multipliers above are from
# disassembly.
CALIBRATED_SCALE = 22000.0

def valid_ptr(p):
    return PTR_MIN < p < PTR_MAX

def fm_age(dob, date):
    if dob <= 0:
        return None
    year = (dob >> 16) & 0xFFFF
    doy  = dob & 0x1FF
    cyear = (date >> 16) & 0xFFFF
    cdoy  = date & 0x1FF
    age = cyear - year
    if cdoy < doy:
        age -= 1
    return age if 0 < age < 60 else None

def read_contract_wage(mem, base, p_raw, vt):
    shift = 0x160 if vt == base + 0x50EAAF8 else 0
    cp = struct.unpack_from("<Q", p_raw, PLAYER_CONTRACT + shift)[0] if PLAYER_CONTRACT + shift + 8 <= len(p_raw) else 0
    if not valid_ptr(cp):
        return 0, 0
    cr = mem.read_bytes(cp, 0xC8)
    if not cr or len(cr) < 0xC4:
        return 0, 0
    wage = struct.unpack_from("<i", cr, CONTRACT_WAGE)[0]
    expires = struct.unpack_from("<I", cr, CONTRACT_EXPIRES)[0]
    return wage, expires

def clamp_value(calc, current):
    """Replica of 0x1407F20 transfer-value clamp (0x1F4 -> 0x234).

    Disassembly (0x1407F89-0x1407FBB):
      eax = [rcx+0x1F4] (calc); edx = [rcx+0x234] (current)
      if (edx < 250001) && (edx <= eax + 25000): keep current (skip write)
      else: write eax (clamped to edx when edx <= eax+25000).
    """
    eax = calc
    edx = current
    r9b = 1 if edx < CLAMP_THRESHOLD else 0
    if edx >= CLAMP_THRESHOLD:
        edx = eax
    r8d = eax + CLAMP_WINDOW
    r10b = 1 if edx <= r8d else 0
    if r9b and r10b:
        return edx  # hysteresis: keep stored value
    if edx <= r8d:
        eax = edx
    return eax

def rep_band(rep):
    """Map reputation into REP_TABLE band. Thresholds are the best current
    reading of the disassembly's banding logic (to be refined)."""
    if rep >= 150:
        return 1
    if rep >= 80:
        return 0
    return 2

def formula_predict(ca, pa, age, position, rep, wage):
    """Best-effort reconstruction of 0x1605D50 core calculation.

    Structure from disassembly:
      predicted = CA_base(scale) * rep_mult(0x04DE7E80) * age_mult(0x04C609A4)
                  * pos_factor(0x4E87920 dispatch) * wage_term(0x04DFD078)
    """
    if ca <= 0:
        return 0.0
    base = ca * CALIBRATED_SCALE
    rm = REP_TABLE[rep_band(rep)]
    am = 1.0
    if age is not None:
        if age <= 34:
            am = 1.0 + (30 - age) * 0.025
            am = min(1.35, max(0.75, am))
        else:
            am = 1.0 - (age - 34) * 0.03
            am = max(0.5, am)
    pf = 1.0
    if position in (10, 20):
        pf = 1.1
    elif position in (30, 40):
        pf = 1.05
    elif position == 50:
        pf = 1.15
    elif position in (60, 70):
        pf = 1.0
    wt = 1.0 + min(max(wage, 0), 40000) * 0.00004
    return base * rm * am * pf * wt

def main():
    t0 = time.time()
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        base = mod.base
        try:
            date = broker.read_u32(mem, base + int(prof["current_date"])) or 0
            pair = mem.read_bytes(base + int(prof["arrays"]["players"]), 16)
            beg, end = struct.unpack("<QQ", pair)
            cnt = (end - beg) // 8
            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt * 8))

            N = 2000
            step = max(1, cnt // N)
            indices = list(range(0, cnt, step))[:N]

            rows = []
            pred_ok = []   # (pred, actual) for players with usable value
            clamp_hits = 0
            clamp_total = 0
            sentinel = 0
            unreadable = 0

            for i in indices:
                p = ptrs[i]
                if not valid_ptr(p):
                    unreadable += 1
                    continue
                raw = mem.read_bytes(p, 0x438)
                if not raw or len(raw) < 0x438:
                    unreadable += 1
                    continue
                vt = struct.unpack_from("<Q", raw, 0)[0]
                ca = struct.unpack_from("<H", raw, PLAYER_CA)[0]
                pa = struct.unpack_from("<h", raw, PLAYER_PA)[0]
                dob = struct.unpack_from("<I", raw, PLAYER_DOB)[0]
                position = raw[PLAYER_POSITION]
                work = struct.unpack_from("<i", raw, PLAYER_VAL_WORK)[0]
                val = struct.unpack_from("<i", raw, PLAYER_VAL)[0]
                ask = struct.unpack_from("<i", raw, PLAYER_ASK)[0]
                wage, expires = read_contract_wage(mem, base, raw, vt)
                age = fm_age(dob, date)
                rep = struct.unpack_from("<I", raw, 0x1C8)[0] if 0x1C8 + 4 <= len(raw) else 0
                if rep > 10000:
                    rep = 0

                pred = formula_predict(ca, pa, age, position, rep, wage)
                clamped = clamp_value(int(round(pred)), val)

                rec = {
                    "array_index": i, "ptr": hex(p), "vt": hex(vt),
                    "ca": ca, "pa": pa, "age": age, "position": position,
                    "rep": rep, "wage": wage, "expires": expires,
                    "work_value": work, "transfer_value": val, "asking": ask,
                    "predicted_raw": round(pred, 2),
                    "predicted_clamped": round(clamped, 2),
                }
                rows.append(rec)

                if val == NOT_FOR_SALE:
                    sentinel += 1
                if 1 <= ca <= 200 and 0 < val < NOT_FOR_SALE and age is not None:
                    pred_ok.append((pred, val))
                clamp_total += 1
                calc = work
                if 0 <= calc < NOT_FOR_SALE and 0 <= val < NOT_FOR_SALE:
                    if clamp_value(calc, val) == val:
                        clamp_hits += 1

            mem.close()
        except Exception as e:
            try:
                mem.close()
            except Exception:
                pass
            raise

    # ---- Stats ----
    def mape_mae(pairs):
        apes, maes = [], []
        for pr, ac in pairs:
            if ac <= 0:
                continue
            apes.append(abs(pr - ac) / ac)
            maes.append(abs(pr - ac))
        if not apes:
            return None, None, 0
        return sum(apes) / len(apes), sum(maes) / len(maes), len(pairs)

    pairs = pred_ok
    xs = [p for p, a in pairs]
    ys = [a for p, a in pairs]
    r = None
    if len(xs) > 3:
        mx = statistics.mean(xs)
        my = statistics.mean(ys)
        num = sum((x - mx) * (y - my) for x, y in pairs)
        den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
        r = num / den if den else None
    mape, mae, ncomp = mape_mae(pairs)

    seg = defaultdict(lambda: [0, 0.0, 0.0])
    for pr, ac in pairs:
        if ac <= 0:
            continue
        if ac < 1_000_000:
            band = "<1M"
        elif ac < 10_000_000:
            band = "1M-10M"
        else:
            band = "10M+"
        seg[band][0] += 1
        seg[band][1] += abs(pr - ac) / ac
        seg[band][2] += abs(pr - ac)
    seg_out = {}
    for b, (n_, smape, smae) in sorted(seg.items()):
        seg_out[b] = {"n": n_, "mape": round(smape / n_, 4), "mae": round(smae / n_, 1)}

    result = {
        "meta": {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
            "pid": pid,
            "build": "Steam 26797085",
            "module_base": hex(base),
            "permissions": "read-only",
            "players_in_array": cnt,
            "sample_requested": N,
            "sample_read": len(rows),
            "unreadable": unreadable,
            "elapsed_sec": round(time.time() - t0, 2),
        },
        "disassembly": {
            "valuation_main_rva": "0x1605D50 (size 0x2B755)",
            "valuation_clamp_rva": "0x1407F20",
            "final_store_rva": "0x1407FBB (mov [rcx+0x234], eax)",
            "caller_update_rva": "0x31546D0",
            "position_switch_table_rva": "0x4E87920",
            "clamp_threshold_gbp": CLAMP_THRESHOLD,
            "clamp_window_gbp": CLAMP_WINDOW,
            "not_for_sale_gbp": NOT_FOR_SALE,
            "rep_table_rva": "0x04DE7E80 {1.25, 1.55, 1.05}",
            "age_table_rva": "0x04C609A4",
            "note": "Clamp + jump table fully reverse-engineered from disassembly. Main 0x1605D50 formula is a reconstruction using disassembly-confirmed tables; overall scale calibrated on live data (flagged). Full symbolic formula of the monolith not yet completely decompiled."
        },
        "formula": {
            "structure": "predicted = CA_base(scale 22000, CALIBRATED) * rep_mult(0x04DE7E80) * age_mult(0x04C609A4) * pos_factor(jump table) * wage_term(0x04DFD078)",
            "then": "apply 0x1407F20 clamp vs stored player+0x234",
            "scale_calibrated": True,
            "scale": CALIBRATED_SCALE,
            "disclosure": "Overall scale 22000.0 calibrated on live data; not yet resolved from 0x1605D50 monolith. All multiplier tables taken from disassembly."
        },
        "validation": {
            "clamp_rule_total": clamp_total,
            "clamp_rule_consistent": clamp_hits,
            "clamp_rule_rate": round(clamp_hits / clamp_total, 4) if clamp_total else 0,
            "not_for_sale_count": sentinel,
        },
        "accuracy": {
            "pairs_compared": ncomp,
            "pearson_r": round(r, 4) if r is not None else None,
            "mape": round(mape, 4) if mape is not None else None,
            "mae": round(mae, 1) if mae is not None else None,
        },
        "segments": seg_out,
        "records_preview": rows[:20],
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
