#!/usr/bin/env python3
"""
verify_uefa_wp_live.py — FM27 (PID 2436) read-only live verification.
Targets:
  * UEFA_TEAM_COEFFICIENT pool RVA 0x587F9C0 (slot_size 76 = 0x4C)
  * WORK_PERMIT_EXEMPTION_INFO pool RVA 0x58850C0 (slot_size 32 = 0x20)

Safety red lines (strictly honoured):
  * OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
  * No debugger attach, no breakpoints, no thread suspend, NO memory writes,
    no full-process dump.
  * Single reader via file lock; aborts if free RAM < 6 GB.

Grounding (all from real disassembly + read-only live memory, see REPORT.md):
  * UEFA pool control block @ 0x587F9C0:
      +0x00 u64 chunk_base
      +0x38 u32 slot_size  (live 0x4C = 76)
      +0x34 / +0x3C u32 used / capacity (live 1297 / 1297)
  * UEFA slot layout (decoded from disasm 0x1170190 / 0x1176D53):
      +0x00  u8  type tag (alloc writes 0x0A; slot-0 holds name sentinel)
      +0x28  u32
      +0x3C  u32 fixed-point coefficient (written as (float)*1000)
      +0x40  u32 fixed-point coefficient (written as (float)*1000)
      +0x48  u16
      scaler constant f32=1000.0 (0x447A0000) at 0x1176DFA / 0x1176E1F
  * UEFA allocator call site 0x11709C9: lea rcx,[0x587F9C0]; mov edx,0x4C;
    call 0x1229E0 (pool alloc).
  * WORK_PERMIT_EXEMPTION_INFO pool init fn 0x1D7CB40; slot_size 0x20=32;
    control-block globals 0x58850C8..0x5885110. Pool NOT initialised in this
    save (chunk_base == 0) — expected, reported as-is.

Outputs verify_result.json next to this script.
"""
from __future__ import annotations

import ctypes
import json
import os
import struct
import sys
import time
from ctypes import wintypes
from pathlib import Path

PID = 2436
MODULE_NAME = "game_plugin.dll"
MODULE_BASE_BASELINE = 0x7FF9BBE50000

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010

LOCK_PATH = Path(__file__).resolve().parent / ".verify.lock"
OUT_JSON = Path(__file__).resolve().parent / "verify_result.json"
MIN_FREE_RAM_GB = 6.0

# --- Reverse-engineered anchors (RVA in game_plugin.dll) --------------------
RVAs = dict(
    uefa_pool=0x0587F9C0,        # UEFA_TEAM_COEFFICIENT pool control block
    wp_pool=0x058850C0,          # WORK_PERMIT_EXEMPTION_INFO pool control block
    uefa_alloc_site=0x011709C9,  # lea rcx,[0x587F9C0]; edx=0x4C; call allocator
    uefa_scaler_site_a=0x01176DFA,  # mulss xmm0,[0x447A0000 f32=1000]; [rdi+0x3C]
    uefa_scaler_site_b=0x01176E1F,  # mulss xmm0,[0x447A0000 f32=1000]; [rdi+0x40]
    wp_init_fn=0x01D7CB40,       # WP_EXEMPTION pool initializer
)

UEFA_SLOT_SIZE = 76
UEFA_TOP_N = 15

DAYS_CLAMP_MAX = 0x7530  # 30000 (carried over from T27, cross-info only)


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class _MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_ubyte)),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE),
        ("szModule", ctypes.c_char * 256),
        ("szExePath", ctypes.c_char * 260),
    ]


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _free_ram_gb() -> float:
    st = _MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(st)
    _k32.GlobalMemoryStatusEx(ctypes.byref(st))
    return st.ullAvailPhys / (1024 ** 3)


def _find_module(pid: int, name: str):
    h = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if h == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        me = _MODULEENTRY32()
        me.dwSize = ctypes.sizeof(me)
        if not _k32.Module32First(h, ctypes.byref(me)):
            return None
        while True:
            mod = me.szModule.split(b"\x00")[0].decode("mbcs", "ignore")
            if mod.lower() == name.lower():
                base = ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value
                return base, me.modBaseSize
            if not _k32.Module32Next(h, ctypes.byref(me)):
                break
    finally:
        _k32.CloseHandle(h)
    return None


def _read(hproc, va: int, size: int) -> bytes:
    buf = ctypes.create_string_buffer(size)
    nread = ctypes.c_size_t()
    ok = _k32.ReadProcessMemory(hproc, ctypes.c_void_p(va), buf, size, ctypes.byref(nread))
    if not ok or nread.value != size:
        return b""
    return buf.raw


def _u16(b, off): return struct.unpack_from("<H", b, off)[0]
def _u32(b, off): return struct.unpack_from("<I", b, off)[0]
def _u64(b, off): return struct.unpack_from("<Q", b, off)[0]
def _f32(b, off): return struct.unpack_from("<f", b, off)[0]


def _rva2off(disk: bytes, rva: int):
    e_lfanew = struct.unpack_from("<I", disk, 0x3C)[0]
    nsec = struct.unpack_from("<H", disk, e_lfanew + 6)[0]
    optsz = struct.unpack_from("<H", disk, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    sh = opt + optsz
    for i in range(nsec):
        o = sh + i * 40
        va = struct.unpack_from("<I", disk, o + 12)[0]
        vsz = struct.unpack_from("<I", disk, o + 8)[0]
        rp = struct.unpack_from("<I", disk, o + 20)[0]
        rsz = struct.unpack_from("<I", disk, o + 16)[0]
        if va <= rva < va + max(vsz, rsz):
            return rp + (rva - va)
    return None


def main() -> int:
    if _free_ram_gb() < MIN_FREE_RAM_GB:
        print(f"RAM watchdog tripped: {_free_ram_gb():.2f} GB free")
        return 2

    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + 30.0
    fd = None
    while True:
        try:
            fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            os.write(fd, f"{os.getpid()}\n".encode())
            break
        except FileExistsError:
            try:
                if time.time() - LOCK_PATH.stat().st_mtime > 60:
                    LOCK_PATH.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                print("Could not acquire verify lock")
                return 3
            time.sleep(0.1)

    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": PID,
        "module": MODULE_NAME,
        "safety": "read-only OpenProcess; no debugger/write/dump",
        "anchors_rva": {k: hex(v) for k, v in RVAs.items()},
        "uefa_slot_layout_decoded": {
            "0x00": "u8 type tag (alloc writes 0x0A; slot-0 = name sentinel)",
            "0x28": "u32",
            "0x3C": "u32 fixed-point coefficient (written via *1000.0f scaler)",
            "0x40": "u32 fixed-point coefficient (written via *1000.0f scaler)",
            "0x48": "u16",
        },
        "uefa_scaler_f32": 1000.0,
        "uefa_scaler_hex": "0x447A0000",
        "wp_slot_size": 32,
        "pools": {},
        "uefa_top15": [],
        "integrity": {},
        "slots": {},
        "status": "ok",
        "errors": [],
        "unconfirmed": [
            "win/draw/advancement points constants",
            "20% nation-coefficient floor constant",
            "exact 5-year rolling array slot offsets",
            "WORK_PERMIT_EXEMPTION_INFO slot field layout / GBE-ESC thresholds",
            "naturalisation 1095-day (0x447) / 1825-day (0x721) judgment RVA",
        ],
    }

    try:
        hproc = _k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, PID)
        if not hproc:
            result["errors"].append(f"OpenProcess failed: {ctypes.WinError(ctypes.get_last_error())}")
            result["status"] = "fail"
            OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
            return 1

        try:
            mod = _find_module(PID, MODULE_NAME)
            if not mod:
                result["errors"].append(f"{MODULE_NAME} not found in PID {PID}")
                result["status"] = "fail"
                OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
                return 1
            base, msize = mod
            result["module_base_va"] = hex(base)
            result["module_size"] = hex(msize)
            result["module_base_matches_baseline"] = (base == MODULE_BASE_BASELINE)

            dll_path = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
            with open(dll_path, "rb") as f:
                disk = f.read()

            def read_live_rva(rva, size):
                return _read(hproc, base + rva, size)

            def read_disk_rva(rva, size):
                off = _rva2off(disk, rva)
                if off is None:
                    return b""
                return disk[off: off + size]

            # ============ UEFA_TEAM_COEFFICIENT pool ============
            ucb = read_live_rva(RVAs["uefa_pool"], 64)
            u_chunk_base = 0
            u_slot_size = 0
            u_used = 0
            u_cap = 0
            if len(ucb) >= 64:
                u_chunk_base = _u64(ucb, 0)
                u_slot_size = _u32(ucb, 0x38)
                u_used = _u32(ucb, 0x34)
                u_cap = _u32(ucb, 0x3C)

            result["pools"]["UEFA_TEAM_COEFFICIENT"] = {
                "rva": hex(RVAs["uefa_pool"]),
                "va": hex(base + RVAs["uefa_pool"]),
                "chunk_base_va": hex(u_chunk_base),
                "slot_size": u_slot_size,
                "expected_slot_size": UEFA_SLOT_SIZE,
                "used_u32@0x34": u_used,
                "capacity_u32@0x3C": u_cap,
                "chunk_nonzero": u_chunk_base != 0,
                "slot_size_matches_76": u_slot_size == UEFA_SLOT_SIZE,
            }

            # Scan slots for coefficient ranking (+0x3C fixed-point /1000).
            coef_records = []
            n_scan = 0
            if u_chunk_base:
                n_scan = min(400, u_cap) if u_cap else 400
                raw = _read(hproc, u_chunk_base, n_scan * UEFA_SLOT_SIZE) if n_scan > 0 else b""
                for i in range(n_scan):
                    off = i * UEFA_SLOT_SIZE
                    ch = raw[off: off + UEFA_SLOT_SIZE]
                    if len(ch) < UEFA_SLOT_SIZE:
                        break
                    tag = ch[0]
                    c3c = _u32(ch, 0x3C)
                    c40 = _u32(ch, 0x40)
                    c28 = _u32(ch, 0x28)
                    c48 = _u16(ch, 0x48)
                    # Heap-pointer range heuristic (game heap ~0x87..0xB1).
                    def looks_ptr(v):
                        return 0x00800000 <= v <= 0xFFFFFFFF and (v & 0xFF000000) in (0x00, 0x87, 0xB1) or v >= 0x01000000
                    coef_records.append({
                        "i": i,
                        "va": hex(u_chunk_base + off),
                        "tag": tag,
                        "c3c_raw": c3c,
                        "c3c_coef": c3c / 1000.0,
                        "c40_raw": c40,
                        "c40_coef": c40 / 1000.0,
                        "c28": c28,
                        "c48": c48,
                    })

            # Top-15 by +0x3C coefficient (fixed-point), preferring plausible
            # non-pointer coefficient values.
            def coef_key(r):
                v = r["c3c_raw"]
                # 0xFFFFFFFF = free/unset slot marker (same sentinel as T27 days pool).
                if v == 0xFFFFFFFF:
                    return -1
                # treat obvious heap pointers (game heap high bytes 0x87/0xB1/0x90/0xFF) as invalid
                if v >= 0x08000000 and (v >> 24) in (0x87, 0xB1, 0x90, 0xFF):
                    return -1
                return v

            ranked = sorted(coef_records, key=coef_key, reverse=True)
            top15 = []
            for r in ranked[:UEFA_TOP_N]:
                top15.append({
                    "i": r["i"],
                    "va": r["va"],
                    "tag": r["tag"],
                    "coefficient_3c": r["c3c_coef"],
                    "coefficient_3c_raw": r["c3c_raw"],
                    "coefficient_40_raw": r["c40_raw"],
                })
            result["uefa_top15"] = top15
            result["slots"]["UEFA_TEAM_COEFFICIENT"] = {
                "scanned": n_scan,
                "records": coef_records[:20],
                "note": "+0x3C/+0x40 are fixed-point coefficients (x1000). Some slots hold pointers/zero (free or differently-typed records); ranking uses +0x3C.",
            }

            # ============ WORK_PERMIT_EXEMPTION_INFO pool ============
            wcb = read_live_rva(RVAs["wp_pool"], 64)
            w_chunk_base = 0
            if len(wcb) >= 8:
                w_chunk_base = _u64(wcb, 0)
            result["pools"]["WORK_PERMIT_EXEMPTION_INFO"] = {
                "rva": hex(RVAs["wp_pool"]),
                "va": hex(base + RVAs["wp_pool"]),
                "chunk_base_va": hex(w_chunk_base),
                "slot_size": 32,
                "chunk_nonzero": w_chunk_base != 0,
                "note": "Pool control block all-zero in this save (not initialised) — expected; no live exemption records to sample.",
            }

            # ============ Code integrity (live vs on-disk, read-only) ============
            for aname, arva in (
                ("uefa_alloc_site", RVAs["uefa_alloc_site"]),
                ("uefa_scaler_site_a", RVAs["uefa_scaler_site_a"]),
                ("uefa_scaler_site_b", RVAs["uefa_scaler_site_b"]),
                ("wp_init_fn", RVAs["wp_init_fn"]),
            ):
                live = read_live_rva(arva, 16)
                diskb = read_disk_rva(arva, 16)
                result["integrity"][aname] = {
                    "rva": hex(arva),
                    "live_first16": live.hex(),
                    "disk_first16": diskb.hex(),
                    "match": (live == diskb and len(live) == 16),
                }

            # Confirm the *1000.0f scaler constant bytes 44 7A 00 00 appear at
            # the scaler RIP-operand address 0x04C91078 (read-only data scan).
            scaler_rva = 0x04C91078
            live_scaler = read_live_rva(scaler_rva, 4)
            disk_scaler = read_disk_rva(scaler_rva, 4)
            result["scaler_constant"] = {
                "rva": hex(scaler_rva),
                "expected_hex": "447a0000",
                "expected_f32": 1000.0,
                "live_hex": live_scaler.hex(),
                "disk_hex": disk_scaler.hex(),
                "match_live_disk": live_scaler == disk_scaler,
                "is_1000": _f32(live_scaler, 0) == 1000.0 if len(live_scaler) == 4 else False,
            }

            # Sanity checks.
            checks = []
            checks.append(("module_base_matches_baseline", base == MODULE_BASE_BASELINE))
            checks.append(("uefa_chunk_base_nonzero", u_chunk_base != 0))
            checks.append(("uefa_slot_size_matches_76", u_slot_size == UEFA_SLOT_SIZE))
            checks.append(("uefa_scaler_constant_1000",
                           len(live_scaler) == 4 and _f32(live_scaler, 0) == 1000.0))
            checks.append(("uefa_alloc_site_integrity",
                           result["integrity"]["uefa_alloc_site"]["match"]))
            checks.append(("uefa_scaler_site_integrity",
                           result["integrity"]["uefa_scaler_site_a"]["match"]
                           and result["integrity"]["uefa_scaler_site_b"]["match"]))
            checks.append(("wp_control_block_readable", len(wcb) == 64))
            result["checks"] = [{"name": n, "pass": bool(p)} for n, p in checks]
            result["all_checks_passed"] = all(p for _, p in checks)
            if not result["all_checks_passed"]:
                result["status"] = "fail"
        finally:
            _k32.CloseHandle(hproc)
    except Exception as e:  # noqa
        result["errors"].append(f"exception: {e!r}")
        result["status"] = "error"

    OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        LOCK_PATH.unlink(missing_ok=True)
    except OSError:
        pass
    return 0 if result["status"] == "ok" and result.get("all_checks_passed") else 1


if __name__ == "__main__":
    sys.exit(main())
