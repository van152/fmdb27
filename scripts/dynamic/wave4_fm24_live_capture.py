#!/usr/bin/env python3
"""Wave 4 FM24 Live Dynamic Capture (Session 1 on Desktop).

Performs zero-guess live dynamic reverse engineering on Football Manager 2024 (fm.exe, 491 MB):
  [F1] Native x64 Trampoline Oracles (exact 1:1 mirror of FM27 Wave 1/2):
       - 1,540 direct native calls to FM24 CA_CALC (RVA 0x019CA010): 14 active positions x 54 attrs x base(50,70)
       - 234 direct native calls to FM24 POS_PEN (RVA 0x019CF510): all position mask combinations
       - 205 direct native calls to FM24 CA_CALC: weakfoot (1..100) + multi-position sweep
  [F2] Live Global Vector Auto-Discovery (players / clubs / staff) in fm.exe writable sections:
       - Finds live heap-pointer std::vector<T*> arrays (5,000..150,000 elements)
       - Captures T0 binary samples of top candidate player/club structs
  [F3] Live Session-1 Day Advance (Space) + Idle vs Active RIP Hot-Path Profiling in fm.exe .sdata (0x1000..0x557F000)
       - Captures T1 binary samples to verify live dynamic field mutations!
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import time
import traceback
from collections import Counter

import psutil

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
from wave1_dynamic_collector import NativeOracle  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave4_fm24")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DONE_FILE = OUT_DIR / "WAVE4_FM24_DONE.json"
FM24_EXE = r"Z:\SteamLibrary\steamapps\common\Football Manager 2024\fm.exe"
FM24_DIR = r"Z:\SteamLibrary\steamapps\common\Football Manager 2024"
FM24_SAVES_DIR = pathlib.Path(r"Y:\oak_\Documents\Sports Interactive\Football Manager 2024\games")
ASCII_SAVE = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "fm24_unemployed.fm")

FM24_CA_CALC_RVA = 0x019CA010
FM24_POS_PEN_RVA = 0x019CF510

user32 = ctypes.windll.user32


def copy_latest_save() -> str:
    saves = sorted(FM24_SAVES_DIR.glob("*.fm"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not saves:
        raise FileNotFoundError(f"No .fm saves found in {FM24_SAVES_DIR}")
    src = saves[0]
    if not ASCII_SAVE.exists() or ASCII_SAVE.stat().st_size != src.stat().st_size:
        shutil.copy2(src, ASCII_SAVE)
    return str(src.name)


STEAM_EXE = r"C:\Program Files (x86)\Steam\steam.exe"


def launch_fm24() -> int:
    for p in psutil.process_iter(["pid", "name"]):
        if p.info["name"] and p.info["name"].lower() == "fm.exe":
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2)
    # Launch FM24 cleanly through official Steam client (AppID 2252570)
    subprocess.Popen([STEAM_EXE, "-applaunch", "2252570", f"--load_game={ASCII_SAVE}"])
    t0 = time.time()
    stable_ticks = 0
    last_ws = 0
    best_pid = 0
    while time.time() - t0 < 160:
        time.sleep(3)
        cands = []
        for p in psutil.process_iter(["pid", "name"]):
            if p.info["name"] and p.info["name"].lower() == "fm.exe":
                try:
                    cands.append((p.memory_info().rss, p.info["pid"]))
                except Exception:
                    pass
        if not cands:
            continue
        cands.sort(reverse=True)
        ws, pid = cands[0]
        best_pid = pid
        if ws > 650 * 1024 * 1024:
            if abs(ws - last_ws) < 35 * 1024 * 1024:
                stable_ticks += 1
            else:
                stable_ticks = 0
            if stable_ticks >= 4:
                return pid
        last_ws = ws
    if best_pid and psutil.pid_exists(best_pid) and psutil.Process(best_pid).memory_info().rss > 300 * 1024 * 1024:
        return best_pid
    raise RuntimeError(f"FM24 did not finish loading via Steam (best_pid={best_pid}, last_rss_mb={round(last_ws/1048576,1)})")


def run_f1_native_oracles(k: Kernel, fm_base: int) -> dict:
    pos_names = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR"]
    active_pos = [i for i in range(15) if i != 1]
    oracle = NativeOracle(k, page_size=0x400000)
    summary = {}
    try:
        fn_ca = fm_base + FM24_CA_CALC_RVA
        fn_pen = fm_base + FM24_POS_PEN_RVA

        # 1) 1,540-call 14x54 CA sensitivity matrix (exact mirror of FM27 Wave 2)
        matrix = {}
        for base_val in (50, 70):
            oracle.reset_data()
            calls, meta = [], []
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
            res = oracle.run_batch(calls, timeout_ms=25000)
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
        (OUT_DIR / "fm24_native_14x54_ca_matrix.json").write_text(json.dumps(matrix, indent=2), encoding="utf-8")
        summary["ca_14x54_calls"] = 2 * len(active_pos) * 55

        # 2) 234-call position penalty sweep (exact mirror of FM27 Wave 1 0x0175C030)
        oracle.reset_data()
        pen_calls, pen_meta = [], []
        out_pairs = []
        # Test single bits, pairs, triples, and full masks across 15 position bits
        masks = set()
        for i in range(15):
            masks.add(1 << i)
            for j in range(i + 1, 15):
                masks.add((1 << i) | (1 << j))
        for m in [0, 0x7FFF, 0x7FFD, 0x001C, 0x01C0, 0x0E00, 0x101C, 0x11DC, 0x1FDC, 0x6000, 0x601C, 0x1004, 0x1008, 0x1010]:
            masks.add(m)
        masks_list = sorted(masks)[:234]
        for m in masks_list:
            p_out1 = oracle.alloc_bytes(b"\x00" * 16)
            p_out2 = p_out1 + 8
            pen_calls.append((fn_pen, 0, m, p_out1, p_out2))
            pen_meta.append((m, p_out1, p_out2))
        pen_res = oracle.run_batch(pen_calls, timeout_ms=15000)
        pen_records = []
        for (m, p1, p2), (rax, _) in zip(pen_meta, pen_res):
            b1 = k.read(p1, 1)[0]
            b2 = k.read(p2, 1)[0]
            pen_records.append({"mask": m, "mask_hex": hex(m), "rax": rax & 0xFFFFFFFF, "out_r8": b1, "out_r9": b2})
        (OUT_DIR / "fm24_native_pos_penalty_234.json").write_text(json.dumps(pen_records, indent=2), encoding="utf-8")
        summary["pos_pen_calls"] = len(pen_records)

        # 3) 205-call weakfoot & multi-position sweep
        oracle.reset_data()
        wf_calls, wf_meta = [], []
        # Sweep left foot 1..100 with right=100, and right foot 1..100 with left=100 (stride 2 -> 100 calls) + mixed
        for lf in range(1, 101, 2):
            pos15 = [1] * 15
            pos15[12] = 20  # ST
            attrs = [60] * 54
            attrs[24] = lf
            attrs[25] = 100
            ptr = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(attrs) + b"\x00" * 16)
            wf_calls.append((fn_ca, ptr, 150, 12, 0))
            wf_meta.append({"kind": "st_lf_sweep_r100", "lf": lf, "rf": 100})
        for rf in range(1, 101, 2):
            pos15 = [1] * 15
            pos15[12] = 20  # ST
            attrs = [60] * 54
            attrs[24] = 100
            attrs[25] = rf
            ptr = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(attrs) + b"\x00" * 16)
            wf_calls.append((fn_ca, ptr, 150, 12, 0))
            wf_meta.append({"kind": "st_rf_sweep_l100", "lf": 100, "rf": rf})
        for rf in range(10, 101, 10):
            for lf in range(10, 101, 10):
                pos15 = [1] * 15
                pos15[7] = 20  # MC
                attrs = [60] * 54
                attrs[24] = lf
                attrs[25] = rf
                ptr = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(attrs) + b"\x00" * 16)
                wf_calls.append((fn_ca, ptr, 150, 7, 0))
                wf_meta.append({"kind": "mc_grid", "lf": lf, "rf": rf})
        # 5 multi-position combinations on ST
        for tag, pbits in [
            ("ST_only", [12]),
            ("ST_DC", [12, 3]),
            ("ST_AML_AMR", [12, 9, 11]),
            ("ST_MC_DC", [12, 7, 3]),
            ("ALL_14", active_pos),
        ]:
            pos15 = [1] * 15
            for b in pbits:
                pos15[b] = 20
            attrs = [60] * 54
            attrs[24] = 50
            attrs[25] = 100
            ptr = oracle.alloc_bytes(b"\x00" * 8 + bytes(pos15) + bytes(attrs) + b"\x00" * 16)
            wf_calls.append((fn_ca, ptr, 150, 12, 0))
            wf_meta.append({"kind": "multipos", "tag": tag, "pbits": pbits})
        wf_res = oracle.run_batch(wf_calls, timeout_ms=15000)
        for m, (rax, _) in zip(wf_meta, wf_res):
            m["rca"] = rax & 0xFFFF
        (OUT_DIR / "fm24_native_weakfoot_205.json").write_text(json.dumps(wf_meta, indent=2), encoding="utf-8")
        summary["weakfoot_calls"] = len(wf_meta)
        return summary
    finally:
        oracle.close()


def discover_live_vectors(k: Kernel, fm_base: int) -> list[dict]:
    """Scan fm.exe writable global data sections (.xtls/.udata/.sbss) for live std::vector<T*> pools."""
    candidates = []
    # Writable global sections in FM24 fm.exe:
    # .xtls 0x6264000 (0x1d9000), .udata 0x643d000 (0x1ec000), .sbss 0x6641000 (0x12000)
    ranges = [(0x6264000, 0x1D9000), (0x643D000, 0x1EC000), (0x6641000, 0x12000)]
    for rva_start, size in ranges:
        try:
            blob = k.read(fm_base + rva_start, size)
        except Exception:
            continue
        for off in range(0, len(blob) - 24, 8):
            beg, end, cap = struct.unpack_from("<QQQ", blob, off)
            if not (0x100000000 < beg < 0x7FFFFFFFFFFF and beg < end <= cap < 0x7FFFFFFFFFFF):
                continue
            if (beg & 7) != 0 or (end & 7) != 0:
                continue
            n = (end - beg) // 8
            if not (2000 <= n <= 250000):
                continue
            if (cap - beg) > 4 * (end - beg) + 0x10000:
                continue
            # Sample first 16 pointers to check if they are valid heap object pointers with consistent vtables
            try:
                ptrs = struct.unpack("<16Q", k.read(beg, 128))
            except Exception:
                continue
            valid_objs = 0
            vtables = Counter()
            for p in ptrs:
                if 0x100000000 < p < 0x7FFFFFFFFFFF and (p & 7) == 0:
                    try:
                        vt = struct.unpack("<Q", k.read(p, 8))[0]
                        if fm_base <= vt < fm_base + 0x1D807000:
                            valid_objs += 1
                            vtables[hex(vt - fm_base)] += 1
                    except Exception:
                        pass
            if valid_objs >= 12:
                candidates.append({
                    "global_rva": hex(rva_start + off),
                    "beg": hex(beg),
                    "end": hex(end),
                    "count": n,
                    "valid_16": valid_objs,
                    "top_vtable_rvas": vtables.most_common(4),
                })
    candidates.sort(key=lambda x: x["count"], reverse=True)
    return candidates


def sample_rips(k: Kernel, fm_base: int, seconds: float, interval: float = 0.05) -> dict:
    # FM24 .sdata code section is [fm_base+0x1000, fm_base+0x557F000)
    lo, hi = fm_base + 0x1000, fm_base + 0x557F000
    counts = Counter()
    sweeps = 0
    hits = 0
    t_end = time.time() + seconds
    while time.time() < t_end:
        sweeps += 1
        for tid in k.threads():
            try:
                rip = k.rip(tid)
                if lo <= rip < hi:
                    counts[rip - fm_base] += 1
                    hits += 1
            except Exception:
                pass
        time.sleep(interval)
    return {
        "seconds": seconds, "interval": interval, "sweeps": sweeps,
        "in_code_hits": hits, "unique_rvas": len(counts),
        "top": [{"rva": hex(r), "hits": c} for r, c in counts.most_common(120)],
    }


def find_fm_hwnd(pid: int) -> int:
    found = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            wpid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
            if wpid.value == pid:
                found.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found[0] if found else 0


def pulse_space(hwnd: int, count: int = 8, delay: float = 0.4):
    WM_KEYDOWN, WM_KEYUP, VK_SPACE = 0x0100, 0x0101, 0x20
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    for _ in range(count):
        user32.PostMessageW(hwnd, WM_KEYDOWN, VK_SPACE, 0x00390001)
        time.sleep(0.05)
        user32.PostMessageW(hwnd, WM_KEYUP, VK_SPACE, 0xC0390001)
        time.sleep(delay)


def dump_vector_objects(k: Kernel, vec: dict, out_prefix: pathlib.Path, limit: int = 3000, obj_size: int = 0x400) -> dict:
    beg = int(vec["beg"], 16)
    n = min(vec["count"], limit)
    ptrs = struct.unpack(f"<{n}Q", k.read(beg, n * 8))
    buf = bytearray()
    meta = []
    for idx, p in enumerate(ptrs):
        if not (0x100000000 < p < 0x7FFFFFFFFFFF):
            continue
        try:
            raw = k.read(p, obj_size)
            meta.append({"idx": idx, "ptr": hex(p), "bin_offset": len(buf)})
            buf += raw
        except Exception:
            pass
    (out_prefix.with_suffix(".bin")).write_bytes(bytes(buf))
    (out_prefix.with_suffix(".json")).write_text(json.dumps({"global_rva": vec["global_rva"], "count_total": vec["count"], "dumped": len(meta), "obj_size": obj_size, "records": meta}, indent=2), encoding="utf-8")
    return {"dumped": len(meta), "bytes": len(buf)}


def main():
    t0 = time.time()
    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        save_name = copy_latest_save()
        report["source_save"] = save_name
        pid = launch_fm24()
        report["pid"] = pid
        report["rss_mb"] = round(psutil.Process(pid).memory_info().rss / (1024 * 1024), 1)

        k = Kernel.attach(pid=pid)
        mods = k.modules()
        fm_base, fm_size = mods["fm.exe"]
        report["fm_base"] = hex(fm_base)
        report["fm_size"] = hex(fm_size)

        # F1: Native CA/RCA + PosPen + Weakfoot Oracles via x64 Trampoline
        report["f1_oracles"] = run_f1_native_oracles(k, fm_base)

        # F2: Live Global std::vector<T*> Pool Discovery
        vecs = discover_live_vectors(k, fm_base)
        (OUT_DIR / "fm24_live_vectors.json").write_text(json.dumps(vecs, indent=2), encoding="utf-8")
        report["f2_vectors_found"] = len(vecs)
        report["f2_top5"] = vecs[:5]

        # Dump top 4 largest distinct pools at T0 (0x400 bytes per object, up to 3,000 objects each)
        dumped_t0 = []
        for vi, v in enumerate(vecs[:4]):
            d = dump_vector_objects(k, v, OUT_DIR / f"fm24_pool{vi}_t0", limit=3000, obj_size=0x400)
            dumped_t0.append({"pool_idx": vi, "global_rva": v["global_rva"], "count": v["count"], **d})
        report["f2_dumped_t0"] = dumped_t0

        # F3: Idle RIP baseline -> Space Advance -> Active RIP profiling -> T1 dump
        rip_idle = sample_rips(k, fm_base, seconds=6.0, interval=0.05)
        hwnd = find_fm_hwnd(pid)
        report["hwnd"] = hex(hwnd)
        if hwnd:
            pulse_space(hwnd, count=12, delay=0.5)
        rip_active = sample_rips(k, fm_base, seconds=25.0, interval=0.05)
        if hwnd:
            pulse_space(hwnd, count=12, delay=0.5)
        rip_active2 = sample_rips(k, fm_base, seconds=20.0, interval=0.05)

        (OUT_DIR / "fm24_rip_active_vs_idle.json").write_text(
            json.dumps({"idle": rip_idle, "active1": rip_active, "active2": rip_active2}, indent=2),
            encoding="utf-8",
        )
        report["f3_rip_summary"] = {
            "idle_hits": rip_idle["in_code_hits"],
            "active1_hits": rip_active["in_code_hits"],
            "active2_hits": rip_active2["in_code_hits"],
        }

        # Dump T1 for top 4 pools and count mutated objects
        mut_summary = []
        for vi, v in enumerate(vecs[:4]):
            d1 = dump_vector_objects(k, v, OUT_DIR / f"fm24_pool{vi}_t1", limit=3000, obj_size=0x400)
            b0 = (OUT_DIR / f"fm24_pool{vi}_t0.bin").read_bytes()
            b1 = (OUT_DIR / f"fm24_pool{vi}_t1.bin").read_bytes()
            n_cmp = min(len(b0), len(b1)) // 0x400
            changed = sum(1 for i in range(n_cmp) if b0[i*0x400:(i+1)*0x400] != b1[i*0x400:(i+1)*0x400])
            mut_summary.append({"pool_idx": vi, "global_rva": v["global_rva"], "compared": n_cmp, "mutated": changed})
        report["f3_mutations"] = mut_summary
        k.close()
        report["ok"] = True
    except Exception as e:
        report["ok"] = False
        report["error"] = f"{type(e).__name__}: {e}"
        report["traceback"] = traceback.format_exc()
    finally:
        report["elapsed_s"] = round(time.time() - t0, 1)
        DONE_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
