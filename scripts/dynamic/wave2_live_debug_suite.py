#!/usr/bin/env python3
"""Wave 2 Live Dynamic Debugging Suite for FM27 (build 26797085).

Runs inside Session 1 on desktop with full write/debug/advance authority:
  [E1] 14x54 = 756 native 0x017590D0 attribute sensitivity matrix (x64 trampoline)
  [E2] Live controlled memory write perturbation on 12 real players + T0 snapshot
  [E3] Live Session 1 day-advance (Space/Continue) + RIP hot-path profiling (Active vs Idle)
       + T_end full 12,815-player byte-by-byte & field-by-field diff!
  [E4] Live INT3 software breakpoint trace on key simulation functions during an extra tick!
"""
from __future__ import annotations

import json
import pathlib
import struct
import subprocess
import sys
import threading
import time
import traceback
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
import t25_live_broker as broker  # noqa: E402
from wave1_dynamic_collector import NativeOracle, raw_write, safe_read, valid_ptr  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave2_dynamic")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DONE_MARKER = OUT_DIR / "SUITE_DONE.json"


def read_date(k: Kernel, gp_base: int) -> tuple[int, str]:
    dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
    return dt, f"{(dt >> 16) & 0xFFFF:04d}-d{dt & 0x1FF:03d}"


def run_e1_native_14x54(k: Kernel, gp_base: int) -> dict:
    """756 direct native 0x017590D0 calls across all 14 active positions x 54 attributes."""
    pos_names = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR"]
    active_pos = [i for i in range(15) if i != 1]  # skip SW
    oracle = NativeOracle(k, page_size=0x400000)
    try:
        fn_ca = gp_base + 0x017590D0
        # 1. Baselines (base=50 and base=70, right_foot=100, left_foot=50)
        matrix = {}
        for base_val in (50, 70):
            oracle.reset_data()
            calls = []
            meta = []
            for p_idx in active_pos:
                pos15 = [1] * 15
                pos15[p_idx] = 20
                base_attrs = [base_val] * 54
                base_attrs[24] = 50
                base_attrs[25] = 100
                ptr_b = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(base_attrs) + b"\x00" * 16)
                calls.append((fn_ca, ptr_b, 150, p_idx, 0))
                meta.append((p_idx, -1))
                for a_idx in range(54):
                    attrs = list(base_attrs)
                    attrs[a_idx] = 90
                    ptr_a = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(attrs) + b"\x00" * 16)
                    calls.append((fn_ca, ptr_a, 150, p_idx, 0))
                    meta.append((p_idx, a_idx))
            res = oracle.run_batch(calls, timeout_ms=20000)
            by_pos = {}
            for (p_idx, a_idx), (rax, _) in zip(meta, res):
                pname = pos_names[p_idx]
                val = rax & 0xFFFF
                if a_idx == -1:
                    by_pos[pname] = {"pos_idx": p_idx, "base_rca": val, "deltas_to_90": [0] * 54, "rcas_at_90": [0] * 54}
                else:
                    by_pos[pname]["rcas_at_90"][a_idx] = val
                    by_pos[pname]["deltas_to_90"][a_idx] = val - by_pos[pname]["base_rca"]
            matrix[f"base_{base_val}_bump_90"] = by_pos
        (OUT_DIR / "native_14x54_ca_matrix.json").write_text(json.dumps(matrix, indent=2), encoding="utf-8")
        return {"ok": True, "calls_executed": 2 * len(active_pos) * 55}
    finally:
        oracle.close()


def sample_rips(k: Kernel, gp_base: int, gp_size: int, seconds: float, interval: float = 0.008) -> dict:
    """Fast RIP sampling over all threads in game_plugin.dll."""
    counts = Counter()
    total_samples = 0
    in_gp_samples = 0
    t_end = time.time() + seconds
    while time.time() < t_end:
        tids = k.threads()
        total_samples += 1
        for tid in tids:
            try:
                rip = k.rip(tid)
                if gp_base <= rip < gp_base + gp_size:
                    counts[rip - gp_base] += 1
                    in_gp_samples += 1
            except Exception:
                pass
        time.sleep(interval)
    top = [{"rva": hex(rva), "hits": cnt} for rva, cnt in counts.most_common(120)]
    return {"seconds": seconds, "sweeps": total_samples, "in_gp_hits": in_gp_samples, "unique_rvas": len(counts), "top": top}


def run_e2_e3_perturb_and_advance(k: Kernel, gp_base: int, gp_size: int) -> dict:
    """Snapshot T0 -> apply controlled live memory perturbations -> advance days in Session 1
    while sampling RIP -> Snapshot T_end -> compute exact byte & field diff across all 12,815 players!"""
    snap_t0 = OUT_DIR / "snap_t0"
    broker.capture_snapshot(snap_t0, pid=k.pid, max_players=15000, max_clubs=2000)
    dt0_raw, dt0_str = read_date(k, gp_base)

    # 1. Idle RIP baseline (6 seconds)
    rip_idle = sample_rips(k, gp_base, gp_size, seconds=6.0, interval=0.01)

    # 2. Controlled live memory perturbations on 12 clean players (shift==0, 60<=CA<=130)
    pmeta0 = json.loads((snap_t0 / "players_sample.json").read_text(encoding="utf-8"))
    raw0 = (snap_t0 / "players_sample.bin").read_bytes()
    plist0 = pmeta0 if isinstance(pmeta0, list) else pmeta0.get("players", [])

    candidates = []
    for rec in plist0:
        if rec.get("shift", 0) != 0:
            continue
        off = rec["bin_offset"]
        blob = raw0[off : off + 0x3C8]
        ca, pa = struct.unpack_from("<Hh", blob, 0x264)
        val_i32 = struct.unpack_from("<i", blob, 0x1F4)[0]
        if 70 <= ca <= 135 and 100 <= pa <= 180 and 10000 <= val_i32 <= 100_000_000:
            candidates.append((rec, blob, ca, pa, val_i32))
        if len(candidates) >= 12:
            break

    perturb_log = []
    for idx, (rec, blob, ca, pa, val_i32) in enumerate(candidates):
        ptr = int(rec["ptr"], 16) if isinstance(rec["ptr"], str) else int(rec["ptr"])
        entry = {
            "group": ["CA_REP_BOOST", "PA_VERS_BOOST", "FOOT_POS_BOOST", "MENTAL_BOOST"][idx // 3],
            "uid": rec["uid"],
            "ptr": hex(ptr),
            "before": {
                "ca": ca, "pa": pa, "val_0x1f4": val_i32,
                "rep_cur": struct.unpack_from("<h", blob, 0x25E)[0],
                "rep_world": struct.unpack_from("<h", blob, 0x262)[0],
                "left_foot": blob[0x15F + 24], "right_foot": blob[0x15F + 25],
                "versatility": blob[0x190], "consistency": blob[0x18B],
            },
            "writes": [],
        }
        if idx < 3:
            # Group 0: +40 CA & +2500 rep_cur/home/world
            new_ca = min(199, ca + 40)
            k.write(ptr + 0x264, struct.pack("<H", new_ca), note=f"w2_ca_{rec['uid']}")
            rep_cur = min(9900, max(1000, entry["before"]["rep_cur"] + 2500))
            rep_world = min(9900, max(1000, entry["before"]["rep_world"] + 2500))
            k.write(ptr + 0x25E, struct.pack("<hhh", rep_cur, rep_cur, rep_world), note=f"w2_rep_{rec['uid']}")
            entry["writes"].append({"ca": new_ca, "rep_cur": rep_cur, "rep_world": rep_world})
        elif idx < 6:
            # Group 1: PA -> 200, Versatility -> 100
            k.write(ptr + 0x266, struct.pack("<h", 200), note=f"w2_pa_{rec['uid']}")
            k.write(ptr + 0x190, bytes([100]), note=f"w2_vers_{rec['uid']}")
            entry["writes"].append({"pa": 200, "versatility": 100})
        elif idx < 9:
            # Group 2: Left & Right Foot -> 100, ST pos -> 20
            k.write(ptr + 0x15F + 24, bytes([100, 100]), note=f"w2_feet_{rec['uid']}")
            k.write(ptr + 0x150 + 12, bytes([20]), note=f"w2_st20_{rec['uid']}")
            entry["writes"].append({"left_foot": 100, "right_foot": 100, "pos_st": 20})
        else:
            # Group 3: Consistency -> 100, ImpMatches -> 100
            k.write(ptr + 0x18B, bytes([100]), note=f"w2_cons_{rec['uid']}")
            k.write(ptr + 0x18E, bytes([100]), note=f"w2_imp_{rec['uid']}")
            entry["writes"].append({"consistency": 100, "imp_matches": 100})
        perturb_log.append(entry)

    # 3. Advance game days in Session 1 via t38_desktop.py while sampling RIP!
    rip_active_box = {}

    def _rip_worker():
        rip_active_box["data"] = sample_rips(k, gp_base, gp_size, seconds=22.0, interval=0.008)

    t_rip = threading.Thread(target=_rip_worker, daemon=True)
    t_rip.start()

    adv_out = ""
    try:
        adv_out = subprocess.check_output(
            [
                sys.executable,
                os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py",
                "--pid", str(k.pid),
                "advance", "--days", "7", "--timeout", "35",
            ],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=50,
        )
    except Exception as e:
        adv_out = f"advance_exc: {e}\n{getattr(e, 'output', '')}"

    t_rip.join(timeout=30)
    rip_active = rip_active_box.get("data", {})

    # Compute Active vs Idle RIP diff
    idle_map = {x["rva"]: x["hits"] for x in rip_idle.get("top", [])}
    active_diff = []
    for item in rip_active.get("top", []):
        rva = item["rva"]
        ah = item["hits"]
        ih = idle_map.get(rva, 0)
        # Scale idle hits to active duration
        scaled_idle = ih * (rip_active.get("seconds", 22.0) / max(1.0, rip_idle.get("seconds", 6.0)))
        if ah > scaled_idle + 2:
            active_diff.append({"rva": rva, "active_hits": ah, "idle_hits": ih, "excess_hits": round(ah - scaled_idle, 1)})
    (OUT_DIR / "rip_active_vs_idle_diff.json").write_text(
        json.dumps({"idle": rip_idle, "active": rip_active, "active_only_hot_rvas": active_diff[:80]}, indent=2),
        encoding="utf-8",
    )

    # 4. Snapshot T_end & compute full 12,815-player byte-by-byte diff!
    dt1_raw, dt1_str = read_date(k, gp_base)
    snap_t1 = OUT_DIR / "snap_t1"
    broker.capture_snapshot(snap_t1, pid=k.pid, max_players=15000, max_clubs=2000)

    pmeta1 = json.loads((snap_t1 / "players_sample.json").read_text(encoding="utf-8"))
    raw1 = (snap_t1 / "players_sample.bin").read_bytes()
    plist1 = pmeta1 if isinstance(pmeta1, list) else pmeta1.get("players", [])
    by_ptr1 = {rec["ptr"]: rec for rec in plist1}

    # Check perturbed players' after-state
    for entry in perturb_log:
        rec1 = by_ptr1.get(entry["ptr"])
        if rec1:
            b1 = raw1[rec1["bin_offset"] : rec1["bin_offset"] + 0x3C8]
            ca1, pa1 = struct.unpack_from("<Hh", b1, 0x264)
            val1 = struct.unpack_from("<i", b1, 0x1F4)[0]
            entry["after"] = {
                "ca": ca1, "pa": pa1, "val_0x1f4": val1,
                "val_delta": val1 - entry["before"]["val_0x1f4"],
                "rep_cur": struct.unpack_from("<h", b1, 0x25E)[0],
                "rep_world": struct.unpack_from("<h", b1, 0x262)[0],
            }
    (OUT_DIR / "perturbations_results.json").write_text(json.dumps(perturb_log, indent=2), encoding="utf-8")

    # Byte-level diff histogram across ALL matched shift==0 players!
    offset_change_counts = Counter()
    offset_samples = {}
    field_deltas = {
        "ca_changed": [], "valuation_changed": [], "attrs_changed": [],
        "pos15_changed": [], "height_changed": [], "rep_changed": [],
    }
    matched_count = 0
    mutated_players = 0
    perturbed_ptrs = {e["ptr"] for e in perturb_log}

    for rec0 in plist0:
        if rec0.get("shift", 0) != 0 or rec0["ptr"] in perturbed_ptrs:
            continue
        rec1 = by_ptr1.get(rec0["ptr"])
        if not rec1:
            continue
        matched_count += 1
        b0 = raw0[rec0["bin_offset"] : rec0["bin_offset"] + 0x3C8]
        b1 = raw1[rec1["bin_offset"] : rec1["bin_offset"] + 0x3C8]
        if b0 == b1:
            continue
        mutated_players += 1
        for off in range(0x3C8):
            if b0[off] != b1[off]:
                offset_change_counts[off] += 1
                if off not in offset_samples:
                    offset_samples[off] = []
                if len(offset_samples[off]) < 5:
                    offset_samples[off].append({"uid": rec0["uid"], "old": b0[off], "new": b1[off]})

        ca0, ca1 = struct.unpack_from("<H", b0, 0x264)[0], struct.unpack_from("<H", b1, 0x264)[0]
        if ca0 != ca1 and len(field_deltas["ca_changed"]) < 200:
            field_deltas["ca_changed"].append({"uid": rec0["uid"], "old": ca0, "new": ca1, "delta": ca1 - ca0})
        v0, v1 = struct.unpack_from("<i", b0, 0x1F4)[0], struct.unpack_from("<i", b1, 0x1F4)[0]
        if v0 != v1 and len(field_deltas["valuation_changed"]) < 200:
            field_deltas["valuation_changed"].append({"uid": rec0["uid"], "ca": ca1, "old": v0, "new": v1, "delta": v1 - v0})
        h0, h1 = struct.unpack_from("<H", b0, 0x22E)[0], struct.unpack_from("<H", b1, 0x22E)[0]
        if h0 != h1 and len(field_deltas["height_changed"]) < 100:
            field_deltas["height_changed"].append({"uid": rec0["uid"], "old": h0, "new": h1})
        if b0[0x150:0x15F] != b1[0x150:0x15F] and len(field_deltas["pos15_changed"]) < 100:
            diffs_p = [(i, b0[0x150 + i], b1[0x150 + i]) for i in range(15) if b0[0x150 + i] != b1[0x150 + i]]
            field_deltas["pos15_changed"].append({"uid": rec0["uid"], "diffs": diffs_p})
        if b0[0x15F:0x195] != b1[0x15F:0x195] and len(field_deltas["attrs_changed"]) < 200:
            diffs_a = [(i, b0[0x15F + i], b1[0x15F + i]) for i in range(54) if b0[0x15F + i] != b1[0x15F + i]]
            field_deltas["attrs_changed"].append({"uid": rec0["uid"], "ca0": ca0, "ca1": ca1, "diffs": diffs_a})

    diff_summary = {
        "date_t0": dt0_str,
        "date_t1": dt1_str,
        "days_advanced": (dt1_raw & 0x1FF) - (dt0_raw & 0x1FF),
        "advance_stdout": adv_out[-1500:],
        "matched_unperturbed_shift0_players": matched_count,
        "mutated_players": mutated_players,
        "top_mutated_offsets": [
            {"offset": hex(off), "players_changed": cnt, "samples": offset_samples.get(off, [])}
            for off, cnt in offset_change_counts.most_common(100)
        ],
        "field_deltas": field_deltas,
        "field_delta_counts": {kk: len(vv) for kk, vv in field_deltas.items()},
    }
    (OUT_DIR / "players_byte_diff_t0_t1.json").write_text(json.dumps(diff_summary, indent=2), encoding="utf-8")
    return {
        "date_t0": dt0_str,
        "date_t1": dt1_str,
        "days_advanced": diff_summary["days_advanced"],
        "mutated_players": mutated_players,
        "active_only_hot_rvas": len(active_diff),
        "field_delta_counts": diff_summary["field_delta_counts"],
    }


def run_e4_breakpoint_trace(k: Kernel, gp_base: int, gp_size: int) -> dict:
    """Attach INT3 software breakpoints to key logic functions during a live 1-day advance!"""
    targets = {
        "valuation_0x1605D50": 0x1605D50,
        "injury_daily_0x2F1F1A0": 0x2F1F1A0,
        "consistency_0x2550CE0": 0x2550CE0,
        "match_xg_0x348B00": 0x348B00,
        "training_0x1450290": 0x1450290,
        "ca_entry_0x1762EE0": 0x1762EE0,
        "role_lookup_0xF38470": 0xF38470,
    }
    hits_by_fn = {name: [] for name in targets}

    def make_cb(name, rva):
        def _cb(kern, tid, ctx):
            rec = {
                "tid": tid,
                "rcx": hex(ctx.Rcx), "rdx": hex(ctx.Rdx), "r8": hex(ctx.R8), "r9": hex(ctx.R9),
                "rsp": hex(ctx.Rsp),
            }
            # Read caller return address at [rsp]
            try:
                ret_addr = struct.unpack("<Q", kern.read(ctx.Rsp, 8))[0]
                if gp_base <= ret_addr < gp_base + gp_size:
                    rec["caller_rva"] = hex(ret_addr - gp_base)
                else:
                    rec["caller_abs"] = hex(ret_addr)
            except Exception:
                pass
            # Deref rcx first 64 bytes if valid pointer
            if valid_ptr(ctx.Rcx):
                d = safe_read(kern, ctx.Rcx, 64)
                if d:
                    vt = struct.unpack_from("<Q", d, 0)[0]
                    rec["rcx_vt_rva"] = hex(vt - gp_base) if gp_base <= vt < gp_base + gp_size else None
                    rec["rcx_64b"] = d.hex()
            hits_by_fn[name].append(rec)
            # Keep breakpoint active up to 15 hits per function, then remove
            return len(hits_by_fn[name]) < 15
        return _cb

    bp_addrs = []
    for name, rva in targets.items():
        addr = gp_base + rva
        try:
            k.bp_sw(addr, on_hit=make_cb(name, rva))
            bp_addrs.append(addr)
        except Exception as e:
            hits_by_fn[name].append({"bp_err": str(e)})

    # Trigger a 1-day advance in background thread while debugger loop runs for 18s
    def _kick_day():
        time.sleep(1.5)
        try:
            subprocess.run(
                [sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py", "--pid", str(k.pid), "advance", "--days", "1", "--timeout", "12"],
                capture_output=True, text=True, timeout=16,
            )
        except Exception:
            pass

    t_adv = threading.Thread(target=_kick_day, daemon=True)
    t_adv.start()
    events = []
    try:
        events = k.debug_loop(seconds=18.0)
    except Exception as e:
        hits_by_fn["_debug_loop_err"] = [str(e)]
    finally:
        for addr in bp_addrs:
            try:
                k.bp_sw_remove(addr)
            except Exception:
                pass
    t_adv.join(timeout=5)
    out = {
        "total_debug_events": len(events),
        "hit_counts": {k_: len(v_) for k_, v_ in hits_by_fn.items()},
        "hits": hits_by_fn,
    }
    (OUT_DIR / "breakpoint_traces_live.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return {"total_events": len(events), "hit_counts": out["hit_counts"]}


def main():
    t0 = time.time()
    result = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "stages": {}}
    k = Kernel.attach("fm.exe")
    try:
        gp_base, gp_size = k.modules()["game_plugin.dll"]
        result["pid"] = k.pid
        result["gp_base"] = hex(gp_base)

        try:
            result["stages"]["E1_native_14x54"] = run_e1_native_14x54(k, gp_base)
        except Exception as e:
            result["stages"]["E1_native_14x54"] = {"ok": False, "err": str(e), "tb": traceback.format_exc()}

        try:
            result["stages"]["E2_E3_perturb_advance_rip"] = run_e2_e3_perturb_and_advance(k, gp_base, gp_size)
        except Exception as e:
            result["stages"]["E2_E3_perturb_advance_rip"] = {"ok": False, "err": str(e), "tb": traceback.format_exc()}

        try:
            result["stages"]["E4_sw_breakpoints"] = run_e4_breakpoint_trace(k, gp_base, gp_size)
        except Exception as e:
            result["stages"]["E4_sw_breakpoints"] = {"ok": False, "err": str(e), "tb": traceback.format_exc()}
    finally:
        k.close()

    result["elapsed_s"] = round(time.time() - t0, 2)
    DONE_MARKER.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
