#!/usr/bin/env python3
"""Wave 2 Pass B on already-running unemployed FM27 save:
  1. Advance 20 more days (~30 days total from T0=d210) -> snapshot T30 -> compute T0->T30 diff!
  2. Attach live INT3 software breakpoints on 7 core simulation functions during a 2-day advance!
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
from wave1_dynamic_collector import safe_read, valid_ptr  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave2_dynamic")
DONE_FILE = OUT_DIR / "PASSB_30DAY_BP_DONE.json"


def read_date(k: Kernel, gp_base: int) -> tuple[int, str]:
    dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
    return dt, f"{(dt >> 16) & 0xFFFF:04d}-d{dt & 0x1FF:03d}"


def main():
    t0 = time.time()
    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    k = Kernel.attach("fm.exe")
    pid = k.pid
    gp_base, gp_size = k.modules()["game_plugin.dll"]
    dt_start_raw, dt_start_str = read_date(k, gp_base)
    k.close()
    report["pid"] = pid
    report["gp_base"] = hex(gp_base)
    report["date_before_passb"] = dt_start_str

    # 1. Advance 20 more days (to ~T+30 from T0=d210)
    try:
        adv_out = subprocess.check_output(
            [sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py", "--pid", str(pid), "advance", "--days", "20", "--timeout", "45"],
            text=True, stderr=subprocess.STDOUT, timeout=65,
        )
        report["adv20_tail"] = adv_out[-600:]
    except Exception as e:
        report["adv20_err"] = str(e)

    # Snapshot T30
    k = Kernel.attach(pid=pid)
    dt30_raw, dt30_str = read_date(k, gp_base)
    k.close()
    report["date_t30"] = dt30_str

    snap30 = OUT_DIR / "clean_snap_t30"
    broker.capture_snapshot(snap30, pid=pid, max_players=15000, max_clubs=2000)

    # Diff T0 (clean_snap_t0) -> T30 (clean_snap_t30)
    snap0 = OUT_DIR / "clean_snap_t0"
    pmeta0 = json.loads((snap0 / "players_sample.json").read_text(encoding="utf-8"))
    raw0 = (snap0 / "players_sample.bin").read_bytes()
    pmeta30 = json.loads((snap30 / "players_sample.json").read_text(encoding="utf-8"))
    raw30 = (snap30 / "players_sample.bin").read_bytes()
    plist0 = pmeta0 if isinstance(pmeta0, list) else pmeta0.get("players", [])
    plist30 = pmeta30 if isinstance(pmeta30, list) else pmeta30.get("players", [])
    by_ptr30 = {r["ptr"]: r for r in plist30}

    # Check perturbed players at T30 too!
    pert_path = OUT_DIR / "perturbations_clean_results.json"
    if pert_path.exists():
        perts = json.loads(pert_path.read_text(encoding="utf-8"))
        for ent in perts:
            r30 = by_ptr30.get(ent["ptr"])
            if r30:
                b30 = raw30[r30["bin_offset"] : r30["bin_offset"] + 0x3C8]
                ca30, pa30 = struct.unpack_from("<Hh", b30, 0x264)
                v30 = struct.unpack_from("<i", b30, 0x1F4)[0]
                rc30, rh30, rw30 = struct.unpack_from("<hhh", b30, 0x25E)
                ent["after_t30"] = {
                    "ca": ca30, "pa": pa30, "val_0x1f4": v30,
                    "val_delta_from_t0": v30 - ent["before"]["val_0x1f4"],
                    "rep_cur": rc30, "rep_world": rw30,
                }
        (OUT_DIR / "perturbations_t30_results.json").write_text(json.dumps(perts, indent=2), encoding="utf-8")

    # Full T0->T30 summary for height, pos15, CA, valuation, attrs
    ca_ch, val_ch, pos_ch, h_ch, attr_ch = [], [], [], [], []
    matched = 0
    for r0 in plist0:
        if r0.get("shift", 0) != 0:
            continue
        r30 = by_ptr30.get(r0["ptr"])
        if not r30:
            continue
        matched += 1
        b0 = raw0[r0["bin_offset"] : r0["bin_offset"] + 0x3C8]
        b30 = raw30[r30["bin_offset"] : r30["bin_offset"] + 0x3C8]
        ca0, ca30 = struct.unpack_from("<H", b0, 0x264)[0], struct.unpack_from("<H", b30, 0x264)[0]
        pa0 = struct.unpack_from("<h", b0, 0x266)[0]
        if ca0 != ca30 and len(ca_ch) < 600:
            ca_ch.append({"uid": r0["uid"], "ca0": ca0, "ca30": ca30, "pa": pa0, "delta": ca30 - ca0})
        v0, v30 = struct.unpack_from("<i", b0, 0x1F4)[0], struct.unpack_from("<i", b30, 0x1F4)[0]
        if v0 != v30 and len(val_ch) < 600:
            val_ch.append({"uid": r0["uid"], "ca0": ca0, "ca30": ca30, "v0": v0, "v30": v30, "delta": v30 - v0})
        h0, h30 = struct.unpack_from("<H", b0, 0x22E)[0], struct.unpack_from("<H", b30, 0x22E)[0]
        if h0 != h30 and len(h_ch) < 300:
            h_ch.append({"uid": r0["uid"], "h0": h0, "h30": h30, "delta": h30 - h0, "ca0": ca0})
        if b0[0x150:0x15F] != b30[0x150:0x15F] and len(pos_ch) < 400:
            dp = [(i, b0[0x150 + i], b30[0x150 + i]) for i in range(15) if b0[0x150 + i] != b30[0x150 + i]]
            pos_ch.append({"uid": r0["uid"], "vers": b0[0x190], "ca0": ca0, "diffs": dp})
        if b0[0x15F:0x195] != b30[0x15F:0x195] and len(attr_ch) < 600:
            da = [(i, b0[0x15F + i], b30[0x15F + i]) for i in range(54) if b0[0x15F + i] != b30[0x15F + i]]
            attr_ch.append({"uid": r0["uid"], "ca0": ca0, "ca30": ca30, "pa": pa0, "diffs": da})

    t30_diff = {
        "date_t0": "2026-d210", "date_t30": dt30_str,
        "matched_shift0_players": matched,
        "counts": {"ca": len(ca_ch), "val": len(val_ch), "pos15": len(pos_ch), "height": len(h_ch), "attrs": len(attr_ch)},
        "ca_changed": ca_ch, "valuation_changed": val_ch, "pos15_changed": pos_ch,
        "height_changed": h_ch, "attrs_changed": attr_ch,
    }
    (OUT_DIR / "clean_30day_players_diff.json").write_text(json.dumps(t30_diff, indent=2), encoding="utf-8")
    report["t30_counts"] = t30_diff["counts"]

    # 2. LIVE INT3 SOFTWARE BREAKPOINTS during a 2-day advance (all T30 data already safely saved!)
    targets = {
        "valuation_0x1605D50": 0x1605D50,
        "injury_daily_0x2F1F1A0": 0x2F1F1A0,
        "consistency_0x2550CE0": 0x2550CE0,
        "match_xg_0x348B00": 0x348B00,
        "training_0x1450290": 0x1450290,
        "ca_entry_0x1762EE0": 0x1762EE0,
        "role_lookup_0xF38470": 0xF38470,
    }
    hits_by_fn = {n: [] for n in targets}
    k = Kernel.attach(pid=pid)
    bp_addrs = []
    try:
        def make_cb(name):
            def _cb(kern, tid, ctx):
                rec = {
                    "tid": tid,
                    "rcx": hex(ctx.Rcx), "rdx": hex(ctx.Rdx), "r8": hex(ctx.R8), "r9": hex(ctx.R9),
                }
                try:
                    ret_addr = struct.unpack("<Q", kern.read(ctx.Rsp, 8))[0]
                    rec["caller_rva"] = hex(ret_addr - gp_base) if gp_base <= ret_addr < gp_base + gp_size else hex(ret_addr)
                except Exception:
                    pass
                if valid_ptr(ctx.Rcx):
                    d = safe_read(kern, ctx.Rcx, 64)
                    if d:
                        vt = struct.unpack_from("<Q", d, 0)[0]
                        rec["rcx_vt_rva"] = hex(vt - gp_base) if gp_base <= vt < gp_base + gp_size else None
                        rec["rcx_64b"] = d.hex()
                hits_by_fn[name].append(rec)
                return len(hits_by_fn[name]) < 20
            return _cb

        for name, rva in targets.items():
            addr = gp_base + rva
            k.bp_sw(addr, on_hit=make_cb(name))
            bp_addrs.append(addr)

        def _kick():
            time.sleep(1.5)
            try:
                subprocess.run(
                    [sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py", "--pid", str(pid), "advance", "--days", "2", "--timeout", "16"],
                    capture_output=True, text=True, timeout=20,
                )
            except Exception:
                pass

        tk = threading.Thread(target=_kick, daemon=True)
        tk.start()
        evs = k.debug_loop(seconds=20.0)
        report["bp_total_events"] = len(evs)
        report["bp_hit_counts"] = {kk: len(vv) for kk, vv in hits_by_fn.items()}
        tk.join(timeout=5)
    except Exception as e:
        report["bp_err"] = str(e)
    finally:
        for addr in bp_addrs:
            try:
                k.bp_sw_remove(addr)
            except Exception:
                pass
        k.close()

    (OUT_DIR / "live_breakpoints_passb.json").write_text(json.dumps(hits_by_fn, indent=2), encoding="utf-8")
    report["elapsed_s"] = round(time.time() - t0, 2)
    DONE_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
