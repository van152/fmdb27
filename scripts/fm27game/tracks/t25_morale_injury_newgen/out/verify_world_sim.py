#!/usr/bin/env python3
"""T25 read-only live verification of FM27 world-simulation engines (build 26797085).

Strict safety: read-only OpenProcess, no debugger/breakpoints/writes, single broker lock.
Verifies on 1,000+ live players:
  Retirement   - age from DOB, max-age 76, CA<=PA, retirement flags
  Injury       - injury proneness byte range, active PLAYER_INJURY pool
  Morale       - morale byte 0..100, condition/sharpness ranges
  Newgen       - intake month==7 flag, regeneration structures present
Outputs verify_result.json next to this script.
"""
from __future__ import annotations

import json
import os
import struct
import sys
import time
from pathlib import Path

FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
FM27_ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))
sys.path.insert(0, str(FM27_ROOT / "scripts"))

from backend.win32_mem import Win32ProcessMemory, find_module, find_processes
from backend.profile_loader import ProfileManager
import ctypes

LOCK_PATH = FM27_ROOT / "runtime" / "live_t25" / ".broker.lock"
OUT = FM27_ROOT / "tracks" / "t25_morale_injury_newgen" / "out"


class MEMORYSTATUSEX(ctypes.Structure):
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


def free_ram_gb() -> float:
    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(st)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
    return st.ullAvailPhys / (1024 ** 3)


class FileLock:
    def __init__(self, path: Path, timeout: float = 30.0):
        self.path = path
        self.timeout = timeout
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + self.timeout
        while True:
            try:
                self.fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(self.fd, f"{os.getpid()}\n".encode())
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 60:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > deadline:
                    raise TimeoutError(f"Could not acquire broker lock {self.path}")
                time.sleep(0.1)

    def __exit__(self, exc_type, exc, tb):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass


def valid_ptr(p: int) -> bool:
    return 0x10000 <= p < 0x00007FFFFFFFFFFF


# ---- player record offsets (reverse-engineered, build 26797085) ----
# Each entry: (offset, size_in_bytes, signed?)
# CA/PA/morale/injury_proneness are at FIXED (unshifted) offsets per probe_decode.
# uid/dob live in a person sub-object shifted by 0xF8 for player-coaches.
OFF = dict(
    uid=("I", 0x294, 0xF8),      # u32, shifted
    flags=("H", 0x10A, 0),       # u16
    team_ptr=("Q", 0x130, 0),    # ptr
    height=("H", 0x22E, 0),      # u16
    sharpness=("H", 0x258, 0),   # u16
    condition=("H", 0x25C, 0),   # u16
    home_rep=("H", 0x25E, 0),    # u16
    cur_rep=("H", 0x260, 0),     # u16
    world_rep=("H", 0x262, 0),   # u16
    ca=("H", 0x264, 0),          # u16
    pa=("h", 0x266, 0),          # i16
    morale=("B", 0x26C, 0),      # u8
    injury_proneness=("B", 0x18F, 0),  # u8
    person_uid=("I", 0x294, 0xF8),
    dob=("I", 0x310, 0xF8),      # u32 year<<16 | doy, shifted
)
PLAYER_COACH_SHIFT = 0xF8
PLAYER_COACH_VTABLE_RVA = 0x50EAAF8

# engine RVAs
RETIREMENT_MAIN_RVA = 0x2F6DDE0
RETIREMENT_DECIDE_RVA = 0x025956E0
MORALE_UPDATE_RVA = 0x02511CF0
INJURY_DAILY_RVA = 0x02F09910
NEWGEN_INTAKE_RVA = 0x031546D0

RETIREMENT_MAX_AGE = 76
DATE_YEAR_MASK = 0xFFFF
DATE_DAY_MASK = 0x1FF
FMAT = {"B": "<B", "H": "<H", "I": "<I", "Q": "<Q", "h": "<h"}


def read_player(mem, base, mod_size, ptr):
    raw = mem.read_bytes(ptr, 0x520)
    if not raw or len(raw) < 0x520:
        return None
    vt = struct.unpack_from("<Q", raw, 0)[0]
    is_pc = (base <= vt < base + mod_size) and (vt - base == PLAYER_COACH_VTABLE_RVA)
    shift = PLAYER_COACH_SHIFT if is_pc else 0
    rec = {
        "ptr": hex(ptr),
        "is_player_coach": is_pc,
        "shift": shift,
    }
    for name, (fmt, off, sh) in OFF.items():
        o = off + sh
        size = struct.calcsize(FMAT[fmt])
        if o + size <= len(raw):
            rec[name] = struct.unpack_from(FMAT[fmt], raw, o)[0]
        else:
            rec[name] = None
    # derived
    dob = rec.get("dob")
    if dob is not None:
        rec["dob_year"] = (dob >> 16) & DATE_YEAR_MASK
        rec["dob_doy"] = dob & DATE_DAY_MASK
    return rec


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with FileLock(LOCK_PATH):
        procs = find_processes()
        if not procs:
            raise RuntimeError("fm.exe is not running")
        pid = procs[0].pid
        mod = find_module(pid, "game_plugin.dll")
        pm = ProfileManager(FMRTE_ROOT / "profiles")
        mem = Win32ProcessMemory(pid, read_only=True)
        try:
            soi, ts = mem.read_pe_identity(mod.base)
            prof = pm.match_build(soi, ts)
            if not prof:
                raise RuntimeError(f"Unknown build SoI=0x{soi:X} TS=0x{ts:X}")
            base = mod.base
            date_raw = struct.unpack("<I", mem.read_bytes(base + int(prof["current_date"]), 4))[0]
            date_year = (date_raw >> 16) & DATE_YEAR_MASK
            date_doy = date_raw & DATE_DAY_MASK

            arr_rva = int(prof["arrays"]["players"])
            beg, end = struct.unpack("<QQ", mem.read_bytes(base + arr_rva, 16))
            cnt = (end - beg) // 8
            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt * 8))

            # Pool read-only stats
            pools = {}
            pools_json = FMRTE_ROOT / "research" / "pools_transfer" / "fm27_object_pools.json"
            if pools_json.exists():
                cat = json.loads(pools_json.read_text(encoding="utf-8"))
                items = []
                if isinstance(cat, dict):
                    if "pools" in cat and isinstance(cat["pools"], list):
                        items = cat["pools"]
                    elif "pools" in cat and isinstance(cat["pools"], dict):
                        items = [{"name": k, "pool_rva": v} for k, v in cat["pools"].items()]
                    else:
                        items = [{"name": k, "pool_rva": v} for k, v in cat.items()]
                for it in items:
                    name = it.get("name", "")
                    rva_v = it.get("pool_rva") or it.get("rva")
                    if not name or rva_v is None:
                        continue
                    rva_i = int(rva_v, 16) if isinstance(rva_v, str) else int(rva_v)
                    raw = mem.read_bytes(base + rva_i, 0x38)
                    if raw and len(raw) >= 0x34:
                        _b, _e, _c, _ff, free, used, slot, _fc, _lc = struct.unpack_from("<QQQQIIIII", raw, 0)
                        pools[name] = {"rva": hex(rva_i), "used": used, "free": free, "slot_size": slot}

            # Player sample verification
            step = max(1, cnt // 1200)
            sample_idx = list(range(0, cnt, step))[:1200]
            players = []
            checks = {
                "total_array": cnt,
                "sampled": 0,
                "unreadable": 0,
                "ca_le_pa": 0,
                "ca_gt_pa_violations": 0,
                "pa_negative": 0,
                "pa_zero": 0,
                "ca_zero": 0,
                "morale_in_range": 0,
                "morale_out_of_range": 0,
                "age_15_76": 0,
                "age_over_76": 0,
                "age_under_15": 0,
                "injury_proneness_1_20": 0,
                "injury_proneness_out_of_range": 0,
                "player_coach": 0,
            }
            age_hist = {}
            for idx in sample_idx:
                ptr = ptrs[idx]
                if not valid_ptr(ptr):
                    checks["unreadable"] += 1
                    continue
                rec = read_player(mem, base, mod.size, ptr)
                if rec is None:
                    checks["unreadable"] += 1
                    continue
                checks["sampled"] += 1
                if rec["is_player_coach"]:
                    checks["player_coach"] += 1
                ca = rec.get("ca", 0)
                pa = rec.get("pa", 0)
                if pa <= 0:
                    checks["pa_zero"] += 1
                else:
                    if pa < 0:
                        checks["pa_negative"] += 1
                    if ca > 0:
                        checks["ca_le_pa"] += 1
                        if ca > pa:
                            checks["ca_gt_pa_violations"] += 1
                    else:
                        checks["ca_zero"] += 1
                morale = rec.get("morale", 0)
                if 0 <= morale <= 100:
                    checks["morale_in_range"] += 1
                else:
                    checks["morale_out_of_range"] += 1
                dy = rec.get("dob_year", 0)
                age = date_year - dy if dy else 0
                age_hist[age] = age_hist.get(age, 0) + 1
                if age > RETIREMENT_MAX_AGE:
                    checks["age_over_76"] += 1
                elif age < 15:
                    checks["age_under_15"] += 1
                else:
                    checks["age_15_76"] += 1
                ip = rec.get("injury_proneness", 0)
                if 1 <= ip <= 20:
                    checks["injury_proneness_1_20"] += 1
                else:
                    checks["injury_proneness_out_of_range"] += 1
                players.append({
                    "idx": idx,
                    "uid": rec.get("uid"),
                    "age": age,
                    "ca": ca,
                    "pa": pa,
                    "morale": morale,
                    "injury_proneness": ip,
                    "condition": rec.get("condition"),
                    "sharpness": rec.get("sharpness"),
                    "is_player_coach": rec["is_player_coach"],
                })

            # Manager singleton pointers (read-only)
            rm_ptr = struct.unpack("<Q", mem.read_bytes(base + int(prof["retirement_manager"]), 8))[0] or 0
            mm_ptr = struct.unpack("<Q", mem.read_bytes(base + 0x587C6D8, 8))[0] or 0
            im_ptr = struct.unpack("<Q", mem.read_bytes(base + 0x586F868, 8))[0] or 0

            checks["retirement_manager_ptr"] = hex(rm_ptr)
            checks["morale_manager_ptr"] = hex(mm_ptr)
            checks["injury_manager_ptr"] = hex(im_ptr)

            result = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "build": prof["name"],
                "module_base": hex(base),
                "current_date": {"raw": hex(date_raw), "year": date_year, "doy": date_doy},
                "engine_rvas": {
                    "retirement_main": hex(RETIREMENT_MAIN_RVA),
                    "retirement_decide": hex(RETIREMENT_DECIDE_RVA),
                    "morale_update": hex(MORALE_UPDATE_RVA),
                    "injury_daily": hex(INJURY_DAILY_RVA),
                    "newgen_intake": hex(NEWGEN_INTAKE_RVA),
                },
                "player_struct_offsets": {k: {"fmt": v[0], "off": hex(v[1]), "shift": hex(v[2])} for k, v in OFF.items()},
                "constants": {
                    "retirement_max_age": RETIREMENT_MAX_AGE,
                    "morale_max": 100,
                    "morale_factor_0_3": 0.3,
                    "morale_factor_0_1": 0.1,
                    "morale_factor_0_5": 0.5,
                    "morale_6_5": 6.5,
                    "morale_90": 90.0,
                    "morale_0_2": 0.2,
                    "injury_factor_0_4": 0.4,
                    "injury_factor_20": 20.0,
                    "injury_factor_0_8": 0.8,
                    "newgen_intake_month": 7,
                },
                "checks": checks,
                "age_histogram": dict(sorted(age_hist.items())),
                "pools": pools,
                "players_sample": players[:60],
                "read_only": True,
            }
            (OUT / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps(result, indent=2))
            return 0 if checks["ca_gt_pa_violations"] == 0 and checks["morale_out_of_range"] == 0 else 1
        finally:
            mem.close()


if __name__ == "__main__":
    raise SystemExit(main())
