#!/usr/bin/env python3
"""Clean Session-1 7-Day Real Simulation Diff + Controlled Live Perturbation for FM27.

Step 1: Ensure fm.exe is running with FM27-DIAG-CLEAN-NO-FMF-0409.fm loaded (>10k players).
Step 2: Capture clean T0 full snapshot (12,815 players + 5,000 clubs + staff).
Step 3: Apply clean in-bounds live memory perturbations on 8 control players.
Step 4: Advance 7 real in-game days cleanly via t38_desktop.py (NO SuspendThread interference!).
Step 5: Capture T_end full snapshot + compute exact byte-by-byte & field-by-field diff across all players.
Step 6: Advance 3 more days with gentle 50ms RIP sampling (NO writes) for clean hot-path distribution.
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

import psutil

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
import t25_live_broker as broker  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave2_dynamic")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DONE_FILE = OUT_DIR / "CLEAN_7DAY_DONE.json"
SAVE_PATH = os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "test_unemployed.fm"


def ensure_fm_loaded() -> int:
    # Kill any stale fm.exe first to guarantee clean T0 = 2026-d099
    for p in psutil.process_iter(["pid", "name"]):
        if p.info["name"] and p.info["name"].lower() == "fm.exe":
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2)
    proc = subprocess.Popen(
        [os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27" + "/" + "fm.exe", f"--load_game={SAVE_PATH}"],
        cwd=os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27",
    )
    pid = proc.pid
    t0 = time.time()
    while time.time() - t0 < 90:
        time.sleep(2)
        try:
            k = Kernel.attach(pid=pid)
            mods = k.modules()
            if "game_plugin.dll" in mods:
                gp_base, _ = mods["game_plugin.dll"]
                dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
                pbeg, pend = struct.unpack("<QQ", k.read(gp_base + 0x587B8B8, 16))
                pcount = (pend - pbeg) // 8 if pend >= pbeg and pbeg > 0x10000 else 0
                k.close()
                if ((dt >> 16) & 0xFFFF) >= 2025 and pcount >= 10000:
                    time.sleep(3)
                    return pid
            else:
                k.close()
        except Exception:
            pass
    raise RuntimeError("Timed out waiting for FM27 save to load")


def read_date(k: Kernel, gp_base: int) -> tuple[int, str]:
    dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
    return dt, f"{(dt >> 16) & 0xFFFF:04d}-d{dt & 0x1FF:03d}"


def gentle_rip_sample(pid: int, gp_base: int, gp_size: int, seconds: float = 15.0, interval: float = 0.05) -> dict:
    k = Kernel.attach(pid=pid)
    counts = Counter()
    sweeps = 0
    hits = 0
    t_end = time.time() + seconds
    try:
        while time.time() < t_end:
            sweeps += 1
            for tid in k.threads():
                try:
                    rip = k.rip(tid)
                    if gp_base <= rip < gp_base + gp_size:
                        counts[rip - gp_base] += 1
                        hits += 1
                except Exception:
                    pass
            time.sleep(interval)
    finally:
        k.close()
    return {
        "seconds": seconds, "interval": interval, "sweeps": sweeps,
        "in_gp_hits": hits, "unique_rvas": len(counts),
        "top": [{"rva": hex(r), "hits": c} for r, c in counts.most_common(120)],
    }


def main():
    t0 = time.time()
    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        pid = ensure_fm_loaded()
        report["pid"] = pid
        k = Kernel.attach(pid=pid)
        gp_base, gp_size = k.modules()["game_plugin.dll"]
        report["gp_base"] = hex(gp_base)
        dt0_raw, dt0_str = read_date(k, gp_base)
        report["date_t0"] = dt0_str

        # Snapshot T0
        snap0 = OUT_DIR / "clean_snap_t0"
        broker.capture_snapshot(snap0, pid=pid, max_players=15000, max_clubs=2000)

        # Controlled in-bounds live perturbations on 8 players (shift==0)
        pmeta0 = json.loads((snap0 / "players_sample.json").read_text(encoding="utf-8"))
        raw0 = (snap0 / "players_sample.bin").read_bytes()
        plist0 = pmeta0 if isinstance(pmeta0, list) else pmeta0.get("players", [])

        cands = []
        for rec in plist0:
            if rec.get("shift", 0) != 0:
                continue
            b = raw0[rec["bin_offset"] : rec["bin_offset"] + 0x3C8]
            ca, pa = struct.unpack_from("<Hh", b, 0x264)
            v = struct.unpack_from("<i", b, 0x1F4)[0]
            if 75 <= ca <= 130 and 100 <= pa <= 175 and 5000 <= v <= 80_000_000:
                cands.append((rec, b, ca, pa, v))
            if len(cands) >= 8:
                break

        perturbs = []
        for idx, (rec, b, ca, pa, v) in enumerate(cands):
            ptr = int(rec["ptr"], 16) if isinstance(rec["ptr"], str) else int(rec["ptr"])
            rc, rh, rw = struct.unpack_from("<hhh", b, 0x25E)
            ent = {
                "group": ["CA_REP_BOOST", "PA_VERS_BOOST", "FOOT_POS_BOOST", "CONSISTENCY_BOOST"][idx // 2],
                "uid": rec["uid"], "ptr": hex(ptr),
                "before": {"ca": ca, "pa": pa, "val_0x1f4": v, "rep_cur": rc, "rep_home": rh, "rep_world": rw},
                "writes": {},
            }
            if idx < 2:
                new_ca = min(195, ca + 35)
                new_rc = min(9500, max(1000, rc + 2000))
                new_rw = min(9500, max(1000, rw + 2000))
                k.write(ptr + 0x264, struct.pack("<H", new_ca), note="c7_ca")
                k.write(ptr + 0x25E, struct.pack("<hhh", new_rc, new_rc, new_rw), note="c7_rep")
                ent["writes"] = {"ca": new_ca, "rep_cur": new_rc, "rep_world": new_rw}
            elif idx < 4:
                k.write(ptr + 0x266, struct.pack("<h", 200), note="c7_pa")
                k.write(ptr + 0x190, bytes([100]), note="c7_vers")
                ent["writes"] = {"pa": 200, "versatility": 100}
            elif idx < 6:
                k.write(ptr + 0x15F + 24, bytes([100, 100]), note="c7_feet")
                ent["writes"] = {"left_foot": 100, "right_foot": 100}
            else:
                k.write(ptr + 0x18B, bytes([100]), note="c7_cons")
                k.write(ptr + 0x18E, bytes([100]), note="c7_imp")
                ent["writes"] = {"consistency": 100, "imp_matches": 100}
            perturbs.append(ent)
        k.close()

        # Advance 7 days cleanly via t38_desktop.py (NO SuspendThread during advance!)
        adv_out = ""
        try:
            adv_out = subprocess.check_output(
                [
                    sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py",
                    "--pid", str(pid), "advance", "--days", "7", "--timeout", "45",
                ],
                text=True, stderr=subprocess.STDOUT, timeout=65,
            )
        except Exception as e:
            adv_out = f"advance_exc: {e}\n{getattr(e, 'output', '')}"
        report["advance_stdout"] = adv_out[-1500:]

        # Snapshot T_end
        k = Kernel.attach(pid=pid)
        dt1_raw, dt1_str = read_date(k, gp_base)
        k.close()
        report["date_t1"] = dt1_str
        report["days_advanced"] = (dt1_raw & 0x1FF) - (dt0_raw & 0x1FF)

        snap1 = OUT_DIR / "clean_snap_t1"
        broker.capture_snapshot(snap1, pid=pid, max_players=15000, max_clubs=2000)

        pmeta1 = json.loads((snap1 / "players_sample.json").read_text(encoding="utf-8"))
        raw1 = (snap1 / "players_sample.bin").read_bytes()
        plist1 = pmeta1 if isinstance(pmeta1, list) else pmeta1.get("players", [])
        by_ptr1 = {rec["ptr"]: rec for rec in plist1}

        for ent in perturbs:
            r1 = by_ptr1.get(ent["ptr"])
            if r1:
                b1 = raw1[r1["bin_offset"] : r1["bin_offset"] + 0x3C8]
                ca1, pa1 = struct.unpack_from("<Hh", b1, 0x264)
                v1 = struct.unpack_from("<i", b1, 0x1F4)[0]
                rc1, rh1, rw1 = struct.unpack_from("<hhh", b1, 0x25E)
                ent["after"] = {
                    "ca": ca1, "pa": pa1, "val_0x1f4": v1, "val_delta": v1 - ent["before"]["val_0x1f4"],
                    "rep_cur": rc1, "rep_world": rw1,
                }
        (OUT_DIR / "perturbations_clean_results.json").write_text(json.dumps(perturbs, indent=2), encoding="utf-8")

        # Full 12,815-player byte & field diff
        offset_counts = Counter()
        offset_samples = {}
        field_deltas = {
            "ca_changed": [], "valuation_changed": [], "attrs_changed": [],
            "pos15_changed": [], "height_changed": [], "rep_changed": [],
        }
        matched = 0
        mutated = 0
        p_ptrs = {e["ptr"] for e in perturbs}

        for r0 in plist0:
            if r0.get("shift", 0) != 0 or r0["ptr"] in p_ptrs:
                continue
            r1 = by_ptr1.get(r0["ptr"])
            if not r1:
                continue
            matched += 1
            b0 = raw0[r0["bin_offset"] : r0["bin_offset"] + 0x3C8]
            b1 = raw1[r1["bin_offset"] : r1["bin_offset"] + 0x3C8]
            if b0 == b1:
                continue
            mutated += 1
            for off in range(0x3C8):
                if b0[off] != b1[off]:
                    offset_counts[off] += 1
                    if off not in offset_samples:
                        offset_samples[off] = []
                    if len(offset_samples[off]) < 6:
                        offset_samples[off].append({"uid": r0["uid"], "old": b0[off], "new": b1[off]})
            ca0, ca1 = struct.unpack_from("<H", b0, 0x264)[0], struct.unpack_from("<H", b1, 0x264)[0]
            if ca0 != ca1 and len(field_deltas["ca_changed"]) < 300:
                field_deltas["ca_changed"].append({"uid": r0["uid"], "old": ca0, "new": ca1, "delta": ca1 - ca0})
            v0, v1 = struct.unpack_from("<i", b0, 0x1F4)[0], struct.unpack_from("<i", b1, 0x1F4)[0]
            if v0 != v1 and len(field_deltas["valuation_changed"]) < 300:
                field_deltas["valuation_changed"].append({"uid": r0["uid"], "ca0": ca0, "ca1": ca1, "old": v0, "new": v1, "delta": v1 - v0})
            h0, h1 = struct.unpack_from("<H", b0, 0x22E)[0], struct.unpack_from("<H", b1, 0x22E)[0]
            if h0 != h1 and len(field_deltas["height_changed"]) < 100:
                field_deltas["height_changed"].append({"uid": r0["uid"], "old": h0, "new": h1})
            if b0[0x150:0x15F] != b1[0x150:0x15F] and len(field_deltas["pos15_changed"]) < 200:
                dp = [(i, b0[0x150 + i], b1[0x150 + i]) for i in range(15) if b0[0x150 + i] != b1[0x150 + i]]
                field_deltas["pos15_changed"].append({"uid": r0["uid"], "diffs": dp})
            if b0[0x15F:0x195] != b1[0x15F:0x195] and len(field_deltas["attrs_changed"]) < 300:
                da = [(i, b0[0x15F + i], b1[0x15F + i]) for i in range(54) if b0[0x15F + i] != b1[0x15F + i]]
                field_deltas["attrs_changed"].append({"uid": r0["uid"], "ca0": ca0, "ca1": ca1, "diffs": da})
            rc0, rc1 = struct.unpack_from("<h", b0, 0x25E)[0], struct.unpack_from("<h", b1, 0x25E)[0]
            if rc0 != rc1 and len(field_deltas["rep_changed"]) < 200:
                field_deltas["rep_changed"].append({"uid": r0["uid"], "old": rc0, "new": rc1, "delta": rc1 - rc0})

        diff_out = {
            "date_t0": dt0_str, "date_t1": dt1_str, "days_advanced": report["days_advanced"],
            "matched_unperturbed_shift0_players": matched, "mutated_players": mutated,
            "top_mutated_offsets": [
                {"offset": hex(off), "players_changed": cnt, "samples": offset_samples.get(off, [])}
                for off, cnt in offset_counts.most_common(120)
            ],
            "field_delta_counts": {kk: len(vv) for kk, vv in field_deltas.items()},
            "field_deltas": field_deltas,
        }
        (OUT_DIR / "clean_7day_players_diff.json").write_text(json.dumps(diff_out, indent=2), encoding="utf-8")
        report["matched_players"] = matched
        report["mutated_players"] = mutated
        report["field_delta_counts"] = diff_out["field_delta_counts"]

        # Step 6: Gentle 50ms RIP sampling during 3 more days advance
        rip_box = {}
        t_r = threading.Thread(target=lambda: rip_box.setdefault("data", gentle_rip_sample(pid, gp_base, gp_size, 15.0, 0.05)), daemon=True)
        t_r.start()
        try:
            subprocess.run(
                [sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py", "--pid", str(pid), "advance", "--days", "3", "--timeout", "18"],
                capture_output=True, text=True, timeout=22,
            )
        except Exception:
            pass
        t_r.join(timeout=20)
        (OUT_DIR / "rip_gentle_active.json").write_text(json.dumps(rip_box.get("data", {}), indent=2), encoding="utf-8")
        report["gentle_rip_hits"] = rip_box.get("data", {}).get("in_gp_hits", 0)
        report["ok"] = True
    except Exception as e:
        report["ok"] = False
        report["err"] = str(e)
        report["tb"] = traceback.format_exc()

    report["elapsed_s"] = round(time.time() - t0, 2)
    DONE_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
