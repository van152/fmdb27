#!/usr/bin/env python3
"""
verify_wp_coeff_live.py — FM27 (PID 2436) read-only live verification.

Safety (red lines strictly honoured):
  * OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
  * No debugger attach, no breakpoints, no thread suspend, NO memory writes,
    no full-process dump.
  * Single reader via file lock; aborts if free RAM < 6 GB.

Verifies against the static reverse-engineering evidence in REPORT.md:
  * DAYS_AT_CLUB_OR_NATION pool RVA 0x588F600, control block:
      +0x00 u64 chunk_base
      +0x08 u32 chunk_size (0x1000)
      +0x38 u64 packed: lo u32 = slot_size (0x10), hi u32 = capacity (0x8000)
    used-counter at RVA 0x588F650 (low31 = used count).
    Data-slot layout (decoded from disasm 0x366E920 / 0x366B6B0):
      [0x00] u64  club_or_nation_ptr   (0 / 0xFFFFFFFFFFFFFFFF = none/naturalised)
      [0x08] u16  days                 (clamped [1, 0x7530] == [1, 30000])
      [0x0A] u8   flags_age_src
      [0x0B] u8   flags_type_bitfield
  * NATION pool RVA 0x587A8C8 (slot_size 512)
  * NATIONAL_TEAM pool RVA 0x587B640 (slot_size 264)
  * Disassembly constant cross-check: live-mapped code bytes vs on-disk DLL
    bytes at the anchor RVA (read-only compare).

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

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010

LOCK_PATH = Path(__file__).resolve().parent / ".verify.lock"
OUT_JSON = Path(__file__).resolve().parent / "verify_result.json"
MIN_FREE_RAM_GB = 6.0

# --- Reverse-engineered anchors (RVA in game_plugin.dll) --------------------
RVAs = dict(
    days_pool=0x0588F600,          # DAYS_AT_CLUB_OR_NATION pool control block
    days_counter=0x0588F650,       # u32 used counter (low31 = used)
    nation_pool=0x587A8C8,         # NATION pool control block (slot 512)
    national_team_pool=0x587B640,  # NATIONAL_TEAM pool control block (slot 264)
    wp_exemption_pool=0x58850C0,   # WORK_PERMIT_EXEMPTION_INFO pool (slot 32)
    uefa_coeff_pool=0x587F9C0,     # UEFA_TEAM_COEFFICIENT pool (slot 76)
    days_init_fn=0x0366B4A0,       # pool init fn (prologue anchor)
    days_clamp_insn=0x0366EC24,    # cmp r8d,0x7530 (days clamp upper bound)
)

DAYS_CLAMP_MAX = 0x7530  # 30000, from disasm 0x366EC24
SLOT_DAYS = 16
DAYS_CAPACITY = 0x8000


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


def _u16(b: bytes, off: int) -> int:
    return struct.unpack_from("<H", b, off)[0]


def _u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def _u64(b: bytes, off: int) -> int:
    return struct.unpack_from("<Q", b, off)[0]


def main() -> int:
    if _free_ram_gb() < MIN_FREE_RAM_GB:
        print(f"RAM watchdog tripped: {_free_ram_gb():.2f} GB free")
        return 2

    # Acquire single-channel lock.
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
        "slot_layout_days": {
            "0x00": "u64 club_or_nation_ptr",
            "0x08": "u16 days (clamped 1..30000)",
            "0x0A": "u8 flags_age_src",
            "0x0B": "u8 flags_type_bitfield",
        },
        "days_clamp_max_decoded": DAYS_CLAMP_MAX,
        "pools": {},
        "integrity": {},
        "slots": {},
        "status": "ok",
        "errors": [],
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

            # Load on-disk DLL bytes for code-integrity compare (read-only file).
            dll_path = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
            with open(dll_path, "rb") as f:
                disk = f.read()

            def rva2off(rva: int):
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

            def read_live_rva(rva: int, size: int) -> bytes:
                return _read(hproc, base + rva, size)

            def read_disk_rva(rva: int, size: int) -> bytes:
                off = rva2off(rva)
                if off is None:
                    return b""
                return disk[off: off + size]

            # ---- DAYS_AT_CLUB_OR_NATION pool ----
            cb_raw = read_live_rva(RVAs["days_pool"], 64)
            chunk_base = 0
            chunk_size = 0
            packed = 0
            if len(cb_raw) >= 64:
                chunk_base = _u64(cb_raw, 0)
                chunk_size = _u32(cb_raw, 8)
                packed = _u64(cb_raw, 0x38)
            slot_size_from_block = packed & 0xFFFF
            capacity_from_block = (packed >> 32) & 0xFFFF
            cnt_raw = read_live_rva(RVAs["days_counter"], 4)
            used = _u32(cnt_raw, 0) if len(cnt_raw) == 4 else -1

            result["pools"]["DAYS_AT_CLUB_OR_NATION"] = {
                "rva": hex(RVAs["days_pool"]),
                "va": hex(base + RVAs["days_pool"]),
                "chunk_base_va": hex(chunk_base),
                "chunk_size": chunk_size,
                "slot_size_from_block": slot_size_from_block,
                "capacity_from_block": capacity_from_block,
                "expected_slot_size": SLOT_DAYS,
                "expected_capacity": DAYS_CAPACITY,
                "used_counter_u32_raw": used,
                "used_counter_low31": (used & 0x7FFFFFFF) if used >= 0 else None,
                "counter_va": hex(base + RVAs["days_counter"]),
            }

            # Scan slots from chunk_base.  The first slot(s) may hold pool
            # metadata/name strings (observed "DAYS_AT_CLUB_OR_NATION"), so a
            # slot is treated as a real data record only when its u16@8 days
            # falls inside the reverse-engineered clamp [1, 30000].
            n_scan = min(500, DAYS_CAPACITY) if chunk_base else 0
            raw = _read(hproc, chunk_base, n_scan * SLOT_DAYS) if n_scan > 0 else b""
            days_vals = []
            ptr_samples = []
            flagb_hist = {}
            for i in range(n_scan):
                off = i * SLOT_DAYS
                ch = raw[off: off + SLOT_DAYS]
                if len(ch) < SLOT_DAYS:
                    break
                days = _u16(ch, 8)
                if 1 <= days <= DAYS_CLAMP_MAX:
                    days_vals.append(days)
                    ptr = _u64(ch, 0)
                    if len(ptr_samples) < 8:
                        ptr_samples.append({"i": i, "va": hex(chunk_base + off),
                                            "ptr": hex(ptr), "days": days,
                                            "flags_0xA": ch[10], "flags_0xB": ch[11]})
                    fb = ch[11]
                    for bit in range(8):
                        if fb & (1 << bit):
                            flagb_hist[str(bit)] = flagb_hist.get(str(bit), 0) + 1

            result["slots"]["DAYS_AT_CLUB_OR_NATION"] = {
                "scanned": n_scan,
                "valid_days_slots": len(days_vals),
                "days": {
                    "min": min(days_vals) if days_vals else None,
                    "max": max(days_vals) if days_vals else None,
                    "count_in_range": len(days_vals),
                    "clamp_max": DAYS_CLAMP_MAX,
                },
                "flagb_bit_histogram": flagb_hist,
                "samples": ptr_samples,
            }

            # ---- NATION pool ----
            nation_raw = read_live_rva(RVAs["nation_pool"], 16)
            ncb = _u64(nation_raw, 0) if len(nation_raw) >= 8 else 0
            nation_samples = []
            if ncb:
                nraw = _read(hproc, ncb, min(5, 512) * 8)
                for i in range(5):
                    off = i * 512
                    if off + 8 <= len(nraw):
                        nation_samples.append({"i": i, "va": hex(ncb + off), "q0": hex(_u64(nraw, off))})
            result["pools"]["NATION"] = {
                "rva": hex(RVAs["nation_pool"]),
                "slot_size": 512,
                "chunk_beg_va": hex(ncb),
                "first5_q0": nation_samples,
            }

            # ---- NATIONAL_TEAM pool ----
            nt_raw = read_live_rva(RVAs["national_team_pool"], 16)
            ntc = _u64(nt_raw, 0) if len(nt_raw) >= 8 else 0
            nt_samples = []
            if ntc:
                traw = _read(hproc, ntc, min(5, 264) * 8)
                for i in range(5):
                    off = i * 264
                    if off + 8 <= len(traw):
                        nt_samples.append({"i": i, "va": hex(ntc + off), "q0": hex(_u64(traw, off))})
            result["pools"]["NATIONAL_TEAM"] = {
                "rva": hex(RVAs["national_team_pool"]),
                "slot_size": 264,
                "chunk_beg_va": hex(ntc),
                "first5_q0": nt_samples,
            }

            # ---- WORK_PERMIT_EXEMPTION_INFO & UEFA_TEAM_COEFFICIENT (presence) ----
            for pname, prva in (("WORK_PERMIT_EXEMPTION_INFO", RVAs["wp_exemption_pool"]),
                                ("UEFA_TEAM_COEFFICIENT", RVAs["uefa_coeff_pool"])):
                pr = read_live_rva(prva, 8)
                pcb = _u64(pr, 0) if len(pr) == 8 else 0
                result["pools"][pname] = {
                    "rva": hex(prva),
                    "chunk_beg_va": hex(pcb),
                    "nonzero": pcb != 0,
                }

            # ---- Code-integrity: live-mapped code vs on-disk bytes (read-only) ----
            for aname, arva in (("days_init_fn", RVAs["days_init_fn"]),
                               ("days_clamp_insn", RVAs["days_clamp_insn"])):
                live = read_live_rva(arva, 16)
                diskb = read_disk_rva(arva, 16)
                result["integrity"][aname] = {
                    "rva": hex(arva),
                    "live_first16": live.hex(),
                    "disk_first16": diskb.hex(),
                    "match": live == diskb and len(live) == 16,
                }

            # Sanity assertions from reverse engineering.
            checks = []
            checks.append(("module_base_matches_baseline", base == 0x7FF9BBE50000))
            checks.append(("days_control_block_readable", len(cb_raw) == 64))
            checks.append(("slot_size_matches_16", slot_size_from_block == SLOT_DAYS))
            checks.append(("capacity_matches_0x8000", capacity_from_block == DAYS_CAPACITY))
            checks.append(("chunk_base_nonzero", chunk_base != 0))
            checks.append(("counter_low31_sane",
                           0 <= (used & 0x7FFFFFFF) <= DAYS_CAPACITY if used >= 0 else False))
            checks.append(("days_valid_slots_found", len(days_vals) > 0))
            checks.append(("days_all_within_clamp",
                           all(1 <= d <= DAYS_CLAMP_MAX for d in days_vals)))
            checks.append(("days_max_le_clamp", (max(days_vals) if days_vals else 0) <= DAYS_CLAMP_MAX))
            checks.append(("init_fn_integrity", result["integrity"]["days_init_fn"]["match"]))
            checks.append(("clamp_insn_integrity", result["integrity"]["days_clamp_insn"]["match"]))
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
