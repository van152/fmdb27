#!/usr/bin/env python3
"""Wave 5 Single-Channel Live Capture on Desktop (Session 1).

Stage 1 (FM24):
  - Launch FM24 with fm24_unemployed.fm
  - Dump raw attribute weight table around fm_base + 0x6427F68 (4,096 bytes)
  - Run properly-aligned RCX+0 1,540-call 14x54 CA matrix on 0x019CA010
  - Discover live object pools at T0, gently advance via Space for ~75s, dump T_adv

Stage 2 (FM27):
  - Close FM24, launch FM27 with test_unemployed.fm
  - Capture snap_t0
  - Install lock-free inline detour on 0x166E970 (true valuation engine, 19B prologue, 2048 slots)
  - Advance 14 days (2026-d210 -> 2026-d224)
  - Uninstall detour, collect up to 2,048 live calls + full 0x3C8 bytes for up to 256 unique RCX players
  - Capture snap_t14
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

import psutil

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
from wave1_dynamic_collector import NativeOracle  # noqa: E402
import t25_live_broker as broker  # noqa: E402
import os

OUT_ROOT = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave5_live")
OUT_FM24 = OUT_ROOT / "fm24"
OUT_FM27 = OUT_ROOT / "fm27"
OUT_FM24.mkdir(parents=True, exist_ok=True)
OUT_FM27.mkdir(parents=True, exist_ok=True)
DONE_FILE = OUT_ROOT / "WAVE5_LIVE_DONE.json"

STEAM_EXE = r"C:\Program Files (x86)\Steam\steam.exe"
FM24_SAVES_DIR = pathlib.Path(r"Y:\oak_\Documents\Sports Interactive\Football Manager 2024\games")
FM24_ASCII_SAVE = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "fm24_unemployed.fm")
FM27_SAVE = os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "test_unemployed.fm"

FM24_CA_CALC_RVA = 0x019CA010
FM24_WEIGHT_TABLE_RVA = 0x06427F68
FM27_VAL_ENGINE_RVA = 0x0166E970

k32 = ctypes.windll.kernel32
user32 = ctypes.windll.user32

k32.VirtualAllocEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
k32.VirtualAllocEx.restype = ctypes.c_void_p
k32.VirtualFreeEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
k32.VirtualFreeEx.restype = wt.BOOL
k32.VirtualProtectEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, ctypes.POINTER(wt.DWORD)]
k32.VirtualProtectEx.restype = wt.BOOL
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.restype = wt.BOOL
k32.OpenThread.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenThread.restype = wt.HANDLE
k32.SuspendThread.argtypes = [wt.HANDLE]
k32.SuspendThread.restype = wt.DWORD
k32.ResumeThread.argtypes = [wt.HANDLE]
k32.ResumeThread.restype = wt.DWORD
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.CloseHandle.restype = wt.BOOL
k32.FlushInstructionCache.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
k32.FlushInstructionCache.restype = wt.BOOL

MEM_COMMIT_RESERVE = 0x3000
MEM_RELEASE = 0x8000
PAGE_EXECUTE_READWRITE = 0x40
THREAD_SUSPEND_RESUME = 0x0002

MAX_SLOTS = 2048
SLOT_SIZE = 64


def kill_all_fm():
    for p in psutil.process_iter(["pid", "name"]):
        if p.info["name"] and p.info["name"].lower() == "fm.exe":
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2.5)


def write_raw(hproc, addr: int, data: bytes):
    written = ctypes.c_size_t(0)
    ok = k32.WriteProcessMemory(hproc, ctypes.c_void_p(addr), data, len(data), ctypes.byref(written))
    if not ok or written.value != len(data):
        raise OSError(f"WriteProcessMemory failed at {hex(addr)} err={ctypes.get_last_error()}")


def launch_fm24() -> int:
    if not FM24_ASCII_SAVE.exists():
        saves = sorted(FM24_SAVES_DIR.glob("*.fm"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not saves:
            raise FileNotFoundError(f"No .fm saves in {FM24_SAVES_DIR}")
        shutil.copy2(saves[0], FM24_ASCII_SAVE)
    kill_all_fm()
    subprocess.Popen([STEAM_EXE, "-applaunch", "2252570", f"--load_game={FM24_ASCII_SAVE}"])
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
    raise RuntimeError(f"FM24 load timeout (best_pid={best_pid}, rss_mb={round(last_ws/1048576,1)})")


def discover_fm24_vectors(k: Kernel, fm_base: int) -> list[dict]:
    """Scan .xtls/.udata/.sbss for std::vector<T*> with 3,000..150,000 live heap pointers."""
    cands = []
    # Known writable data ranges in fm.exe
    for sec_rva, sec_sz in [(0x6264000, 0x1D9000), (0x643D000, 0x1EC000), (0x6641000, 0x12000)]:
        try:
            blob = k.read(fm_base + sec_rva, sec_sz)
        except Exception:
            continue
        for off in range(0, len(blob) - 24, 8):
            beg, end, cap = struct.unpack_from("<QQQ", blob, off)
            if not (0x10000000 < beg < 0x7FFFFFFFFFFF and beg < end <= cap):
                continue
            n = (end - beg) // 8
            if not (3000 <= n <= 150000) or (end - beg) % 8 != 0:
                continue
            if (cap - beg) > 300000 * 8:
                continue
            try:
                sample = struct.unpack("<8Q", k.read(beg, 64))
                if sum(1 for x in sample if 0x10000000 < x < 0x7FFFFFFFFFFF and (x & 7) == 0) >= 6:
                    cands.append({"rva": hex(sec_rva + off), "beg": beg, "end": end, "count": n})
            except Exception:
                pass
    cands.sort(key=lambda x: x["count"], reverse=True)
    # Deduplicate by beg
    seen, uniq = set(), []
    for c in cands:
        if c["beg"] not in seen:
            seen.add(c["beg"])
            uniq.append(c)
    return uniq[:5]


def dump_fm24_pools(k: Kernel, vecs: list[dict], tag: str):
    for idx, v in enumerate(vecs[:3]):
        n_samp = min(v["count"], 3000)
        ptrs = struct.unpack(f"<{n_samp}Q", k.read(v["beg"], n_samp * 8))
        buf = bytearray()
        meta = []
        for p in ptrs:
            if 0x10000000 < p < 0x7FFFFFFFFFFF:
                try:
                    raw = k.read(p, 1024)
                    buf += raw
                    meta.append({"ptr": hex(p), "off": len(buf) - 1024})
                except Exception:
                    pass
        (OUT_FM24 / f"fm24_pool{idx}_{tag}.bin").write_bytes(bytes(buf))
        (OUT_FM24 / f"fm24_pool{idx}_{tag}.json").write_text(
            json.dumps({"vec": v, "captured": len(meta), "stride": 1024, "entries": meta[:200]}, indent=2),
            encoding="utf-8",
        )


def press_space_gentle(pid: int, duration_s: float = 70.0):
    """Focus FM24 window and gently tap Space every 1.2s to advance multiple days without SuspendThread."""
    hwnds = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def enum_cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            lpdw = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(lpdw))
            if lpdw.value == pid:
                hwnds.append(hwnd)
        return True

    user32.EnumWindows(enum_cb, 0)
    if hwnds:
        user32.SetForegroundWindow(hwnds[0])
        time.sleep(0.5)
    t0 = time.time()
    taps = 0
    while time.time() - t0 < duration_s:
        if not psutil.pid_exists(pid):
            break
        user32.keybd_event(0x20, 0, 0, 0)
        time.sleep(0.06)
        user32.keybd_event(0x20, 0, 2, 0)
        taps += 1
        time.sleep(1.15)
    return taps


def run_stage1_fm24() -> dict:
    res = {}
    pid = launch_fm24()
    res["pid"] = pid
    k = Kernel.attach(pid=pid)
    try:
        fm_base, fm_size = k.modules()["fm.exe"]
        res["fm_base"] = hex(fm_base)

        # 1) Dump raw weight table at 0x6427F68 (4,096 bytes)
        wt_bytes = k.read(fm_base + FM24_WEIGHT_TABLE_RVA, 4096)
        (OUT_FM24 / "fm24_ca_weight_table_0x6427F68.bin").write_bytes(wt_bytes)
        res["weight_table_nonzero"] = sum(1 for b in wt_bytes[:1024] if b != 0)
        res["weight_table_first64"] = wt_bytes[:64].hex()

        # 2) Properly aligned RCX+0 1,540-call 14x54 CA matrix
        pos_names = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR"]
        active_pos = [i for i in range(15) if i != 1]
        oracle = NativeOracle(k, page_size=0x400000)
        try:
            fn_ca = fm_base + FM24_CA_CALC_RVA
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
                    # FM24 reads pos15+attrs54 directly from RCX+0 (NO 8-byte prefix!)
                    ptr_b = oracle.alloc_bytes(bytes(pos15) + bytes(base_attrs) + b"\x00" * 16)
                    calls.append((fn_ca, ptr_b, 150, p_idx, 0))
                    meta.append((p_idx, -1))
                    for a_idx in range(54):
                        attrs = list(base_attrs)
                        attrs[a_idx] = 90
                        ptr_a = oracle.alloc_bytes(bytes(pos15) + bytes(attrs) + b"\x00" * 16)
                        calls.append((fn_ca, ptr_a, 150, p_idx, 0))
                        meta.append((p_idx, a_idx))
                out = oracle.run_batch(calls, timeout_ms=25000)
                by_pos = {}
                for (p_idx, a_idx), (rax, _) in zip(meta, out):
                    pname = pos_names[p_idx]
                    val = rax & 0xFFFF
                    if a_idx == -1:
                        by_pos[pname] = {"pos_idx": p_idx, "base_rca": val, "deltas_to_90": [0] * 54, "rcas_at_90": [0] * 54}
                    else:
                        by_pos[pname]["rcas_at_90"][a_idx] = val
                        by_pos[pname]["deltas_to_90"][a_idx] = val - by_pos[pname]["base_rca"]
                matrix[f"base_{base_val}_bump_90"] = by_pos
            (OUT_FM24 / "fm24_native_14x54_ca_matrix_aligned.json").write_text(json.dumps(matrix, indent=2), encoding="utf-8")
            res["aligned_ca_calls"] = 2 * len(active_pos) * 55
            res["sample_st_base50"] = matrix["base_50_bump_90"]["ST"]["base_rca"]
        finally:
            oracle.close()

        # 3) Live vectors T0 -> gentle 75s Space advance -> T_adv
        vecs = discover_fm24_vectors(k, fm_base)
        res["vectors_found"] = [{"rva": v["rva"], "count": v["count"]} for v in vecs]
        dump_fm24_pools(k, vecs, "t0")
    finally:
        k.close()

    res["space_taps"] = press_space_gentle(pid, duration_s=75.0)
    time.sleep(3)
    if psutil.pid_exists(pid):
        k = Kernel.attach(pid=pid)
        try:
            fm_base, _ = k.modules()["fm.exe"]
            vecs2 = discover_fm24_vectors(k, fm_base)
            dump_fm24_pools(k, vecs2, "t_adv")
            res["t_adv_captured"] = True
        finally:
            k.close()
    else:
        res["t_adv_captured"] = False
    return res


def build_detour_stub(count_addr: int, ring_base: int, stolen_bytes: bytes, resume_addr: int) -> bytes:
    p1 = bytearray([
        0x9C, 0x50, 0x41, 0x52, 0x41, 0x53,
        0x49, 0xBA,
    ]) + struct.pack("<Q", count_addr)
    p1 += bytes([
        0xB8, 0x01, 0x00, 0x00, 0x00,
        0xF0, 0x41, 0x0F, 0xC1, 0x02,
        0x3D,
    ]) + struct.pack("<I", MAX_SLOTS)

    body = bytearray()
    body += bytes([0xC1, 0xE0, 0x06, 0x49, 0xBB]) + struct.pack("<Q", ring_base)
    body += bytes([
        0x49, 0x01, 0xC3,
        0x49, 0x89, 0x0B,
        0x49, 0x89, 0x53, 0x08,
        0x4D, 0x89, 0x43, 0x10,
        0x4D, 0x89, 0x4B, 0x18,
        0x48, 0x8B, 0x44, 0x24, 0x20,
        0x49, 0x89, 0x43, 0x20,
        0x48, 0x8B, 0x44, 0x24, 0x48,
        0x49, 0x89, 0x43, 0x28,
        0x31, 0xC0,
        0x48, 0x81, 0xF9, 0x00, 0x00, 0x01, 0x00,
        0x72, 0x03,
        0x48, 0x8B, 0x01,
        0x49, 0x89, 0x43, 0x30,
        0x48, 0x8D, 0x44, 0x24, 0x20,
        0x49, 0x89, 0x43, 0x38,
    ])
    assert len(body) < 120
    stub = bytes(p1) + bytes([0x73, len(body)]) + bytes(body)
    stub += bytes([0x41, 0x5B, 0x41, 0x5A, 0x58, 0x9D])
    stub += stolen_bytes
    stub += bytes([0xFF, 0x25, 0x00, 0x00, 0x00, 0x00]) + struct.pack("<Q", resume_addr)
    return stub


def read_fm27_date(k: Kernel, gp_base: int) -> tuple[int, int, int, str]:
    dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
    yr = (dt >> 16) & 0xFFFF
    day = dt & 0x1FF
    return dt, yr, day, f"{yr:04d}-d{day:03d}"


def launch_fm27() -> int:
    kill_all_fm()
    proc = subprocess.Popen(
        [os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27" + "/" + "fm.exe", f"--load_game={FM27_SAVE}"],
        cwd=os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27",
    )
    pid = proc.pid
    t0 = time.time()
    while time.time() - t0 < 120:
        time.sleep(2)
        try:
            k = Kernel.attach(pid=pid)
            mods = k.modules()
            if "game_plugin.dll" in mods:
                gp_base, _ = mods["game_plugin.dll"]
                _, yr, _, _ = read_fm27_date(k, gp_base)
                pbeg, pend = struct.unpack("<QQ", k.read(gp_base + 0x587B8B8, 16))
                pcount = (pend - pbeg) // 8 if pend >= pbeg and pbeg > 0x10000 else 0
                k.close()
                if yr >= 2025 and pcount >= 10000:
                    time.sleep(4)
                    return pid
            else:
                k.close()
        except Exception:
            pass
    raise RuntimeError("FM27 load timeout")


def run_stage2_fm27() -> dict:
    res = {}
    pid = launch_fm27()
    res["pid"] = pid
    k = Kernel.attach(pid=pid)
    gp_base, _ = k.modules()["game_plugin.dll"]
    _, yr0, day0, dstr0 = read_fm27_date(k, gp_base)
    res["gp_base"] = hex(gp_base)
    res["t0_date"] = dstr0
    k.close()

    # T0 snapshot
    broker.capture_snapshot(OUT_FM27 / "snap_t0", pid=pid, max_players=25000, max_clubs=5000)

    # Install lock-free inline detour on 0x166E970 (19B exact prologue, zero RIP-relative)
    k = Kernel.attach(pid=pid)
    hproc = k.h
    alloc_size = 0x28000  # 160 KB (2048 * 64 = 128 KB + headers)
    mem = k32.VirtualAllocEx(hproc, None, alloc_size, MEM_COMMIT_RESERVE, PAGE_EXECUTE_READWRITE)
    if not mem:
        raise OSError("VirtualAllocEx failed")
    write_raw(hproc, mem, b"\x00" * alloc_size)

    target = gp_base + FM27_VAL_ENGINE_RVA
    stolen_len = 19
    orig_bytes = k.read(target, stolen_len)
    stub_addr = mem + 0x100
    count_addr = mem + 0x1000
    ring_base = mem + 0x2000
    stub = build_detour_stub(count_addr, ring_base, orig_bytes, target + stolen_len)
    write_raw(hproc, stub_addr, stub)

    patch = bytes([0xFF, 0x25, 0x00, 0x00, 0x00, 0x00]) + struct.pack("<Q", stub_addr) + b"\x90" * (stolen_len - 14)
    old_prot = wt.DWORD(0)
    k32.VirtualProtectEx(hproc, ctypes.c_void_p(target), stolen_len, PAGE_EXECUTE_READWRITE, ctypes.byref(old_prot))

    def _suspend_all(kern):
        hs = []
        for tid in kern.threads():
            ht = k32.OpenThread(THREAD_SUSPEND_RESUME, False, tid)
            if ht:
                if k32.SuspendThread(ht) != 0xFFFFFFFF:
                    hs.append(ht)
                else:
                    k32.CloseHandle(ht)
        return hs

    def _resume_all(hs):
        for ht in hs:
            k32.ResumeThread(ht)
            k32.CloseHandle(ht)

    hs = _suspend_all(k)
    try:
        write_raw(hproc, target, patch)
        k32.FlushInstructionCache(hproc, ctypes.c_void_p(target), stolen_len)
    finally:
        _resume_all(hs)
    k.close()

    # Advance 14 days cleanly
    try:
        out = subprocess.check_output(
            [
                sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py",
                "--pid", str(pid), "advance", "--days", "14", "--timeout", "130",
            ],
            text=True, stderr=subprocess.STDOUT, timeout=145,
        )
        res["adv_14_ok"] = True
        res["adv_14_tail"] = out[-300:]
    except Exception as e:
        res["adv_14_ok"] = False
        res["adv_14_err"] = str(e)[:300]

    # Uninstall detour & collect ring buffer
    k = Kernel.attach(pid=pid)
    hproc = k.h
    hs = _suspend_all(k)
    try:
        write_raw(hproc, target, orig_bytes)
        k32.FlushInstructionCache(hproc, ctypes.c_void_p(target), stolen_len)
    finally:
        _resume_all(hs)
    tmp = wt.DWORD(0)
    k32.VirtualProtectEx(hproc, ctypes.c_void_p(target), stolen_len, old_prot.value, ctypes.byref(tmp))
    time.sleep(0.15)

    total_hits = struct.unpack("<I", k.read(count_addr, 4))[0]
    n = min(total_hits, MAX_SLOTS)
    raw = k.read(ring_base, n * SLOT_SIZE) if n > 0 else b""
    events = []
    unique_rcx_bytes = bytearray()
    unique_rcx_index = {}
    for i in range(n):
        rcx, rdx, r8, r9, caller, s5, deref0, rsp = struct.unpack_from("<8Q", raw, i * SLOT_SIZE)
        caller_rva = caller - gp_base if gp_base <= caller < gp_base + 0x20000000 else None
        deref0_rva = deref0 - gp_base if gp_base <= deref0 < gp_base + 0x20000000 else None
        events.append({
            "rcx": hex(rcx), "rdx": hex(rdx), "r8": hex(r8), "r9": hex(r9),
            "caller_rva": hex(caller_rva) if caller_rva is not None else hex(caller),
            "stack_arg5": hex(s5),
            "rcx_vtable_rva": hex(deref0_rva) if deref0_rva is not None else hex(deref0),
        })
        if rcx > 0x10000000 and hex(rcx) not in unique_rcx_index and len(unique_rcx_index) < 512:
            try:
                obj = k.read(rcx, 0x3C8)
                off = len(unique_rcx_bytes)
                unique_rcx_bytes += obj
                unique_rcx_index[hex(rcx)] = {
                    "bin_off": off,
                    "val_234": struct.unpack_from("<i", obj, 0x234)[0],
                    "ca_264": struct.unpack_from("<h", obj, 0x264)[0],
                    "pa_266": struct.unpack_from("<h", obj, 0x266)[0],
                    "rep_25e": list(struct.unpack_from("<3H", obj, 0x25E)),
                }
            except Exception:
                pass

    _, yr1, day1, dstr1 = read_fm27_date(k, gp_base)
    res["t14_date"] = dstr1
    res["val_0x166e970_total_hits"] = total_hits
    res["val_0x166e970_captured"] = n
    res["val_0x166e970_unique_rcx"] = len(unique_rcx_index)

    time.sleep(0.2)
    k32.VirtualFreeEx(hproc, ctypes.c_void_p(mem), 0, MEM_RELEASE)
    k.close()

    (OUT_FM27 / "val_0x166e970_hook_events.json").write_text(
        json.dumps({"rva": hex(FM27_VAL_ENGINE_RVA), "total_hits": total_hits, "captured": n, "events": events, "unique_rcx_index": unique_rcx_index}, indent=2),
        encoding="utf-8",
    )
    (OUT_FM27 / "val_0x166e970_unique_rcx_0x3c8.bin").write_bytes(bytes(unique_rcx_bytes))

    # T14 snapshot
    broker.capture_snapshot(OUT_FM27 / "snap_t14", pid=pid, max_players=25000, max_clubs=5000)
    return res


def main():
    t0 = time.time()
    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        report["stage1_fm24"] = run_stage1_fm24()
    except Exception as e:
        report["stage1_fm24_err"] = f"{type(e).__name__}: {e}"
        report["stage1_tb"] = traceback.format_exc()

    try:
        report["stage2_fm27"] = run_stage2_fm27()
    except Exception as e:
        report["stage2_fm27_err"] = f"{type(e).__name__}: {e}"
        report["stage2_tb"] = traceback.format_exc()

    report["elapsed_s"] = round(time.time() - t0, 1)
    DONE_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
