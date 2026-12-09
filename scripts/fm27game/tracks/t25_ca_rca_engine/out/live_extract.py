#!/usr/bin/env python3
"""T25 ground-truth CA/PA/attribute extractor for the running FM27 process (fm.exe).

STRICTLY READ-ONLY:
  * OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) only.
  * Never writes, never attaches a debugger, never suspends threads, never VirtualProtects.
  * Every read batch is wrapped in the shared broker file lock so only one process
    reads fm.exe at a time.
  * RAM watchdog aborts when free physical RAM drops below 6 GB.
  * Single ReadProcessMemory calls stay far below 16 MB (largest is the 263 KB
    player-pointer array; player objects are read one 0x520-byte window at a time).

Usage:
    python live_extract.py [--step 6] [--pid 0] [--no-global-scan]

Outputs (next to this script):
    live_players.json       list of player records
    live_extract_meta.json  counts, distributions, validation, anomalies
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import json
import os
import struct
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
FM27_ROOT = Path(r"<fm27game>")
OUT_DIR = FM27_ROOT / "tracks" / "t25_ca_rca_engine" / "out"
LOCK_PATH = FM27_ROOT / "runtime" / "live_t25" / ".broker.lock"

sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from backend.profile_loader import ProfileManager
from backend.win32_mem import Win32ProcessMemory, find_module, find_processes

MIN_FREE_RAM_GB = 6.0
MAX_SINGLE_READ = 16 * 1024 * 1024
OBJ_READ_SIZE = 0x520      # covers 0x2C8/0x2D8/0x2E0/0x310/0x330 (+0xF8 shift)
SCAN_POSATTR = 0x45        # 0x150..0x194 inclusive: 15 positions + 54 attributes

# ---------------------------------------------------------------------------
# Layout constants (profiles/fm27/layout.toml [player] / [player.attributes])
# ---------------------------------------------------------------------------
OFF_POSITIONS = 0x150          # 15 x u8, 1..20
OFF_ATTRS = 0x15F              # 54 x u8, raw 0..100
OFF_HEIGHT = 0x22E             # u16, centimetres
OFF_TEAM = 0x130               # pointer
OFF_MATCH_SHARPNESS = 0x258    # u16, 0..10000
OFF_CONDITION = 0x25C          # u16, 0..10000
OFF_HOME_REP = 0x25E           # u16
OFF_CUR_REP = 0x260            # u16
OFF_WORLD_REP = 0x262          # u16
OFF_CA = 0x264                 # u16, 1..200  (NOT shifted for player-coaches)
OFF_PA = 0x266                 # i16, 1..200  (NOT shifted for player-coaches)
OFF_MORALE = 0x26C             # u8, 1..20
OFF_UID = 0x294                # u32  (person block -> shifted +0xF8 for player-coaches)
OFF_FULL_NAME = 0x2C8          # FM string pointer (shifted)
OFF_FIRST_NAME = 0x2D8         # name-table entry pointer (shifted)
OFF_LAST_NAME = 0x2E0          # name-table entry pointer (shifted)
OFF_DOB = 0x310                # u32 FM date (shifted)
OFF_CONTRACT = 0x330           # contract pointer (shifted)
PERSON_BLOCK = 0x288           # layout.toml [player].person_block
PERSON_BLOCK_SHIFT = 0xF8      # player-coach person block shift

POSITION_NAMES = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR",
                  "AML", "AMC", "AMR", "ST", "WBL", "WBR"]

ATTR_NAMES = [
    "crossing", "dribbling", "finishing", "heading", "long_shots", "marking",
    "off_the_ball", "passing", "penalty_taking", "tackling", "vision", "handling",
    "aerial_reach", "command_of_area", "communication", "kicking", "throwing",
    "anticipation", "decisions", "one_on_ones", "positioning", "reflexes",
    "first_touch", "technique", "left_foot", "right_foot", "flair", "corners",
    "teamwork", "work_rate", "long_throws", "eccentricity", "rushing_out",
    "punching", "acceleration", "free_kicks", "strength", "stamina", "pace",
    "jumping_reach", "leadership", "dirtiness", "balance", "bravery",
    "consistency", "aggression", "agility", "important_matches",
    "injury_proneness", "versatility", "natural_fitness", "determination",
    "composure", "concentration",
]
assert len(ATTR_NAMES) == 54, len(ATTR_NAMES)
assert len(POSITION_NAMES) == 15

# Famous players used to validate the decode (matched by normalised name).
VALIDATION_SURNAMES = [
    "haaland", "mbappe", "kane", "messi", "ronaldo", "bellingham", "vinicius",
    "de bruyne", "van dijk", "alisson", "rodri", "musiala", "yildiz", "guler",
    "pedri", "saka", "saliba", "courtois", "neuer", "modric", "salah",
    "lewandowski", "osimhen", "lautaro", "bastoni", "hakimi", "davies",
    "valverde", "camavinga", "gvardiol", "olise", "bruno fernandes",
]
# UIDs the layout/profile documents as ground truth (fm-editor witnesses).
FAMOUS_UIDS = {
    7458500: "Lionel Messi",
    29179241: "Erling Haaland",
}
TOP_CA_SUPPLEMENT = 80


# ---------------------------------------------------------------------------
# Safety helpers (mirrored from scripts/t25_live_broker.py)
# ---------------------------------------------------------------------------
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


def check_ram_watchdog() -> float:
    avail = free_ram_gb()
    if avail < MIN_FREE_RAM_GB:
        raise RuntimeError(f"RAM watchdog tripped: only {avail:.2f} GB free (< {MIN_FREE_RAM_GB} GB)")
    return avail


class FileLock:
    """Same lock as scripts/t25_live_broker.py: guarantees a single reader at a time."""

    def __init__(self, path: Path, timeout: float = 180.0):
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


def safe_read(mem: Win32ProcessMemory, addr: int, size: int) -> Optional[bytes]:
    if size > MAX_SINGLE_READ:
        raise ValueError(f"Refusing single read of {size} bytes (> 16 MB)")
    return mem.read_bytes(addr, size)


# ---------------------------------------------------------------------------
# Decoding helpers
# ---------------------------------------------------------------------------
def decode_fm_date(u32_val: int) -> Optional[dt.date]:
    day_of_year = u32_val & 0x1FF
    year = (u32_val >> 16) & 0xFFFF
    if not (1901 <= year <= 2200 and 1 <= day_of_year <= 366):
        return None
    try:
        d = dt.date(year, 1, 1) + dt.timedelta(days=day_of_year - 1)
    except (ValueError, OverflowError):
        return None
    return d if d.year == year else None


def decode_fm_string(raw: Optional[bytes]) -> str:
    if not raw or len(raw) < 4:
        return ""
    length = struct.unpack_from("<I", raw, 0)[0]
    if not (1 <= length <= 256) or 4 + length > len(raw):
        return ""
    try:
        value = raw[4:4 + length].decode("utf-8").strip()
    except UnicodeDecodeError:
        return ""
    return value if value and not any(ord(c) < 32 for c in value) else ""


def normalise_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip()


def age_on(born: Optional[dt.date], today: Optional[dt.date]) -> Optional[int]:
    if not born or not today:
        return None
    a = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return a if 0 <= a <= 130 else None


def hist(values: List[int], lo: int, hi: int, bucket: int) -> Dict[str, int]:
    out: Dict[int, int] = {}
    for v in values:
        b = lo + ((v - lo) // bucket) * bucket
        if b > hi:
            b = hi
        out[b] = out.get(b, 0) + 1
    return {f"{b}-{min(b + bucket - 1, hi)}": out[b] for b in sorted(out)}


def stats(values: List[int]) -> Dict[str, Any]:
    if not values:
        return {"n": 0}
    s = sorted(values)
    n = len(s)
    return {
        "n": n,
        "min": s[0],
        "max": s[-1],
        "mean": round(sum(s) / n, 2),
        "median": s[n // 2],
        "p05": s[int(n * 0.05)],
        "p95": s[min(n - 1, int(n * 0.95))],
    }


def _counter_stats(c: Counter) -> Dict[str, Any]:
    """min/max/mean/median of a Counter of byte values without materialising it."""
    total = sum(c.values())
    if not total:
        return {"n": 0}
    keys = sorted(c.keys())
    mean = sum(k * v for k, v in c.items()) / total
    half = total / 2.0
    acc = 0
    median = keys[-1]
    for k in keys:
        acc += c[k]
        if acc >= half:
            median = k
            break
    return {
        "n": total,
        "min": keys[0],
        "max": keys[-1],
        "mean": round(mean, 2),
        "median": median,
        "distinct_values": keys,
        "count_gt_100": sum(v for k, v in c.items() if k > 100),
        "count_zero": c.get(0, 0),
        "value_histogram": {str(k): c[k] for k in keys},
    }


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------
def run(pid: int, step: int, global_scan: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    meta: Dict[str, Any] = {"generated": time.strftime("%Y-%m-%d %H:%M:%S")}

    avail = check_ram_watchdog()
    if not pid:
        procs = find_processes()
        if not procs:
            raise RuntimeError("fm.exe is not running")
        pid = procs[0].pid
    mod = find_module(pid, "game_plugin.dll")
    if not mod:
        raise RuntimeError(f"game_plugin.dll not found in PID {pid}")

    pm = ProfileManager(FMRTE_ROOT / "profiles")
    mem = Win32ProcessMemory(pid, read_only=True)
    try:
        soi, ts = mem.read_pe_identity(mod.base)
        prof = pm.match_build(soi, ts)
        if not prof:
            raise RuntimeError(f"Unknown build SoI=0x{soi:X} TS=0x{ts:X}")
        base = mod.base
        meta["pid"] = pid
        meta["profile"] = prof["name"]
        meta["module_base"] = hex(base)
        meta["size_of_image"] = hex(mod.size)
        meta["free_ram_gb_at_start"] = round(avail, 2)

        # ---- current in-game date -------------------------------------------------
        date_raw = struct.unpack("<I", safe_read(mem, base + int(prof["current_date"]), 4))[0]
        game_date = decode_fm_date(date_raw)
        meta["current_date_raw"] = hex(date_raw)
        meta["current_date"] = game_date.isoformat() if game_date else None

        # ---- player array ---------------------------------------------------------
        arr_rva = int(prof["arrays"]["players"])
        beg, end = struct.unpack("<QQ", safe_read(mem, base + arr_rva, 16))
        if not valid_ptr(beg) or end <= beg or (end - beg) % 8:
            raise RuntimeError(f"player array looks wrong: beg=0x{beg:X} end=0x{end:X}")
        count = (end - beg) // 8
        ptr_bytes = safe_read(mem, beg, count * 8)
        if ptr_bytes is None or len(ptr_bytes) != count * 8:
            raise RuntimeError("could not read the player pointer array in one piece")
        ptrs = struct.unpack(f"<{count}Q", ptr_bytes)
        meta["players_array"] = {"rva": hex(arr_rva), "beg": hex(beg), "end": hex(end), "count": count}
        del ptr_bytes

        pc_vtable = base + int(prof["class_vtables"]["player_coach"])

        string_cache: Dict[int, str] = {}
        name_entry_cache: Dict[int, str] = {}

        def read_string(ptr: int) -> str:
            if not valid_ptr(ptr):
                return ""
            if ptr in string_cache:
                return string_cache[ptr]
            val = decode_fm_string(safe_read(mem, ptr, 4 + 160))
            string_cache[ptr] = val
            return val

        def read_name_entry(entry_ptr: int) -> str:
            if not valid_ptr(entry_ptr):
                return ""
            if entry_ptr in name_entry_cache:
                return name_entry_cache[entry_ptr]
            raw = safe_read(mem, entry_ptr, 8)
            sp = struct.unpack("<Q", raw)[0] if raw and len(raw) == 8 else 0
            val = read_string(sp)
            name_entry_cache[entry_ptr] = val
            return val

        def decode_object(idx: int, p: int, supplement: Optional[str] = None) -> Optional[Dict[str, Any]]:
            raw = safe_read(mem, p, OBJ_READ_SIZE)
            if not raw or len(raw) < OBJ_READ_SIZE:
                return None
            vt = struct.unpack_from("<Q", raw, 0)[0]
            vt_rva = vt - base if base <= vt < base + mod.size else 0
            is_pc = (vt == pc_vtable)
            shift = PERSON_BLOCK_SHIFT if is_pc else 0

            uid = struct.unpack_from("<I", raw, OFF_UID + shift)[0]
            dob_raw = struct.unpack_from("<I", raw, OFF_DOB + shift)[0]
            born = decode_fm_date(dob_raw)
            attrs = list(raw[OFF_ATTRS:OFF_ATTRS + 54])
            positions = list(raw[OFF_POSITIONS:OFF_POSITIONS + 15])

            full_name = read_string(struct.unpack_from("<Q", raw, OFF_FULL_NAME + shift)[0])
            first = read_name_entry(struct.unpack_from("<Q", raw, OFF_FIRST_NAME + shift)[0])
            last = read_name_entry(struct.unpack_from("<Q", raw, OFF_LAST_NAME + shift)[0])
            display = full_name or f"{first} {last}".strip() or first or last

            rec = {
                "idx": idx,
                "ptr": hex(p),
                "uid": uid,
                "name": display,
                "full_name": full_name,
                "first_name": first,
                "last_name": last,
                "dob_raw": dob_raw,
                "birth_year": (dob_raw >> 16) & 0xFFFF,
                "birth_doy": dob_raw & 0x1FF,
                "dob": born.isoformat() if born else None,
                "age": age_on(born, game_date),
                "ca": struct.unpack_from("<H", raw, OFF_CA)[0],
                "pa": struct.unpack_from("<h", raw, OFF_PA)[0],
                "positions": positions,
                "attrs": attrs,
                "left_foot": attrs[24],
                "right_foot": attrs[25],
                "height": struct.unpack_from("<H", raw, OFF_HEIGHT)[0],
                "vt_rva": hex(vt_rva),
                "is_player_coach": is_pc,
                "person_shift": shift,
                "home_reputation": struct.unpack_from("<H", raw, OFF_HOME_REP)[0],
                "current_reputation": struct.unpack_from("<H", raw, OFF_CUR_REP)[0],
                "world_reputation": struct.unpack_from("<H", raw, OFF_WORLD_REP)[0],
                "morale": raw[OFF_MORALE],
                "condition": struct.unpack_from("<H", raw, OFF_CONDITION)[0],
                "match_sharpness": struct.unpack_from("<H", raw, OFF_MATCH_SHARPNESS)[0],
                "team_ptr": hex(struct.unpack_from("<Q", raw, OFF_TEAM)[0]),
            }
            lf, rf = attrs[24], attrs[25]
            rec["foot"] = "Left" if lf >= rf + 3 else ("Right" if rf >= lf + 3 else "Either")
            rec["weaker_foot"] = min(lf, rf)
            if supplement:
                rec["supplement"] = supplement
            return rec

        # ---- global scan: every player, cheap fixed-size reads ---------------------
        g_vt: Counter = Counter()
        g_ca: List[int] = []
        g_pa: List[int] = []
        g_pos: Counter = Counter()
        g_attr: Counter = Counter()
        g_attr_per: List[List[int]] = [[] for _ in ATTR_NAMES]
        g_sw: Counter = Counter()
        g_gk = 0
        g_bad_ptr = 0
        g_unreadable = 0
        famous_hits: List[int] = []
        uid_by_idx: Dict[int, int] = {}
        ca_by_idx: Dict[int, int] = {}

        if global_scan:
            for i in range(count):
                p = ptrs[i]
                if not valid_ptr(p):
                    g_bad_ptr += 1
                    continue
                b = safe_read(mem, p, 8)
                if not b or len(b) != 8:
                    g_unreadable += 1
                    continue
                vt = struct.unpack("<Q", b)[0]
                is_pc = (vt == pc_vtable)
                g_vt[hex(vt - base) if base <= vt < base + mod.size else hex(0)] += 1

                ub = safe_read(mem, p + OFF_UID + (PERSON_BLOCK_SHIFT if is_pc else 0), 4)
                if ub and len(ub) == 4:
                    u = struct.unpack("<I", ub)[0]
                    uid_by_idx[i] = u
                    if u in FAMOUS_UIDS:
                        famous_hits.append(i)

                pa_raw = safe_read(mem, p + OFF_POSITIONS, SCAN_POSATTR)
                if pa_raw and len(pa_raw) == SCAN_POSATTR:
                    pos = pa_raw[0:15]
                    at = pa_raw[15:15 + 54]
                    g_pos.update(pos)
                    g_attr.update(at)
                    for k, v in enumerate(at):
                        g_attr_per[k].append(v)
                    g_sw[pos[1]] += 1
                    if pos[0] >= 15:
                        g_gk += 1

                cb = safe_read(mem, p + OFF_CA, 4)
                if cb and len(cb) == 4:
                    ca, pa = struct.unpack("<Hh", cb)
                    g_ca.append(ca)
                    g_pa.append(pa)
                    ca_by_idx[i] = ca

            meta["global_scan"] = {
                "players_scanned": count,
                "invalid_pointers": g_bad_ptr,
                "unreadable_vtables": g_unreadable,
                "vtable_histogram": dict(g_vt.most_common()),
                "player_coach_total": g_vt.get(hex(int(prof["class_vtables"]["player_coach"])), 0),
                "ca": {**stats(g_ca), "hist_10": hist(g_ca, 0, 200, 10),
                       "gt_200": sum(1 for v in g_ca if v > 200),
                       "le_0": sum(1 for v in g_ca if v <= 0)},
                "pa": {**stats(g_pa), "hist_10": hist(g_pa, -200, 200, 10),
                       "negative_count": sum(1 for v in g_pa if v < 0),
                       "zero_count": sum(1 for v in g_pa if v == 0),
                       "gt_200": sum(1 for v in g_pa if v > 200),
                       "negative_values": {str(k): v for k, v in
                                           sorted(Counter(v for v in g_pa if v < 0).items())}},
                "attr_bytes": _counter_stats(g_attr),
                "attr_per_attribute": {name: stats(g_attr_per[k]) for k, name in enumerate(ATTR_NAMES)},
                "position_bytes": {
                    "distinct_values": sorted(g_pos.keys()),
                    "value_histogram": {str(k): v for k, v in sorted(g_pos.items())},
                    "count_gt_20": sum(c for v, c in g_pos.items() if v > 20),
                    "count_zero": g_pos.get(0, 0),
                    "total_bytes": sum(g_pos.values()),
                },
                "position_sw": {
                    "value_histogram": {str(k): v for k, v in sorted(g_sw.items())},
                    "nonzero_count": sum(c for v, c in g_sw.items() if v != 0),
                    "gt_1_count": sum(c for v, c in g_sw.items() if v > 1),
                    "max": max(g_sw.keys()) if g_sw else None,
                },
                "goalkeepers_gk_ge_15": g_gk,
            }
        # ---- even sample across the whole array -----------------------------------
        sampled_indices = list(range(0, count, step))
        meta["sampling"] = {"step": step, "indices": len(sampled_indices)}

        records: List[Dict[str, Any]] = []
        failures = 0
        seen: set[int] = set()
        for idx in sampled_indices:
            p = ptrs[idx]
            if not valid_ptr(p):
                failures += 1
                continue
            rec = decode_object(idx, p)
            if rec is None:
                failures += 1
                continue
            records.append(rec)
            seen.add(idx)

        # ---- supplement: globally top-CA players + documented famous UIDs ---------
        supplement_indices: List[Tuple[int, str]] = []
        if global_scan and ca_by_idx:
            top = sorted(ca_by_idx.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_CA_SUPPLEMENT]
            for i, ca in top:
                if i not in seen:
                    supplement_indices.append((i, f"global top CA ({ca})"))
                    seen.add(i)
        for i in famous_hits:
            if i not in seen:
                supplement_indices.append((i, f"documented UID {uid_by_idx.get(i)}"))
                seen.add(i)

        sup_records: List[Dict[str, Any]] = []
        for idx, reason in supplement_indices:
            p = ptrs[idx]
            if not valid_ptr(p):
                continue
            rec = decode_object(idx, p, supplement=reason)
            if rec is not None:
                sup_records.append(rec)

        meta["supplement"] = {
            "added": len(sup_records),
            "reasons": dict(Counter(r["supplement"] for r in sup_records).most_common(20)),
        }
        meta["read_failures"] = failures
        meta["famous_uid_hits"] = {
            str(uid_by_idx[i]): {"idx": i, "expected": FAMOUS_UIDS[uid_by_idx[i]]}
            for i in famous_hits if i in uid_by_idx
        }

        # ---- structural validation: contract.owner must point back at the person block
        # (layout.toml: [contract].owner = 0x08, [player].person_block = 0x288)
        struct_checks = []
        sample_for_struct = [r for r in records if r["is_player_coach"]][:12] + \
                            [r for r in records if not r["is_player_coach"]][:12]
        for r in sample_for_struct:
            p = int(r["ptr"], 16)
            shift = PERSON_BLOCK_SHIFT if r["is_player_coach"] else 0
            cb = safe_read(mem, p + OFF_CONTRACT + shift, 8)
            cptr = struct.unpack("<Q", cb)[0] if cb and len(cb) == 8 else 0
            owner = 0
            if valid_ptr(cptr):
                ob = safe_read(mem, cptr + 0x08, 8)
                owner = struct.unpack("<Q", ob)[0] if ob and len(ob) == 8 else 0
            struct_checks.append({
                "idx": r["idx"],
                "is_player_coach": r["is_player_coach"],
                "contract_ptr": hex(cptr),
                "owner_ptr": hex(owner),
                "expected_person_block": hex(p + 0x288 + shift),
                "owner_matches_person_block": owner == p + 0x288 + shift,
                "owner_matches_unshifted": owner == p + 0x288,
            })
        with_contract = [c for c in struct_checks if c["contract_ptr"] != "0x0"]
        meta["structure_validation"] = {
            "checks": struct_checks,
            "total_checked": len(struct_checks),
            "without_contract": len(struct_checks) - len(with_contract),
            "with_contract": len(with_contract),
            "match_shifted": sum(1 for c in with_contract if c["owner_matches_person_block"]),
            "match_unshifted": sum(1 for c in with_contract if c["owner_matches_unshifted"]),
            "pc_with_contract": sum(1 for c in with_contract if c["is_player_coach"]),
            "pc_match_shifted": sum(1 for c in with_contract
                                    if c["is_player_coach"] and c["owner_matches_person_block"]),
            "pc_match_unshifted": sum(1 for c in with_contract
                                      if c["is_player_coach"] and c["owner_matches_unshifted"]),
            "plain_with_contract": sum(1 for c in with_contract if not c["is_player_coach"]),
            "plain_match": sum(1 for c in with_contract
                               if not c["is_player_coach"] and c["owner_matches_person_block"]),
            "note": "contract.owner (contract+0x08) must equal player + 0x288 (+0xF8 for player-coaches); "
                    "records with a null contract pointer are excluded from the match rate",
        }
        return records + sup_records, meta
    finally:
        mem.close()


def build_meta(records: List[Dict[str, Any]], meta: Dict[str, Any], elapsed: float) -> Dict[str, Any]:
    anomalies: List[str] = []
    n = len(records)
    meta["rows"] = n
    meta["rows_even_sample"] = sum(1 for r in records if "supplement" not in r)
    meta["rows_supplement"] = sum(1 for r in records if "supplement" in r)
    meta["elapsed_s"] = round(elapsed, 1)

    cas = [r["ca"] for r in records]
    pas = [r["pa"] for r in records]
    attrs_flat = [v for r in records for v in r["attrs"]]
    pos_flat = [v for r in records for v in r["positions"]]

    meta["ca"] = {**stats(cas), "hist_10": hist(cas, 0, 200, 10),
                  "gt_200": sum(1 for v in cas if v > 200),
                  "zero_or_neg": sum(1 for v in cas if v <= 0)}
    meta["pa"] = {**stats(pas), "hist_10": hist(pas, -200, 200, 10),
                  "negative_count": sum(1 for v in pas if v < 0),
                  "zero_count": sum(1 for v in pas if v == 0),
                  "gt_200": sum(1 for v in pas if v > 200)}
    neg = Counter(v for v in pas if v < 0)
    meta["pa"]["negative_values"] = {str(k): v for k, v in sorted(neg.items())}
    if neg:
        negrecs = [r for r in records if r["pa"] < 0]
        meta["pa"]["negative_ca_stats"] = stats([r["ca"] for r in negrecs])
        meta["pa"]["negative_examples"] = [
            {"name": r["name"], "uid": r["uid"], "ca": r["ca"], "pa": r["pa"], "age": r["age"]}
            for r in negrecs[:15]
        ]
        anomalies.append(
            f"{len(negrecs)} sampled records have a NEGATIVE potential_ability "
            f"(values: {sorted(neg.keys())}); layout.toml says negatives encode a PA range"
        )
    else:
        meta["pa"]["negative_note"] = (
            "no negative potential_ability in this sample (or in the global scan if "
            "global_scan.pa.negative_count == 0); the range encoding is unused on this save"
        )

    meta["attr_bytes"] = {
        **stats(attrs_flat),
        "count_gt_100": sum(1 for v in attrs_flat if v > 100),
        "count_zero": sum(1 for v in attrs_flat if v == 0),
        "note": "raw 0..100; the game displays (raw + 2) // 5 -> 1..20",
    }
    meta["attr_per_attribute"] = {
        name: stats([r["attrs"][i] for r in records]) for i, name in enumerate(ATTR_NAMES)
    }

    meta["position_bytes"] = {
        **stats(pos_flat),
        "count_gt_20": sum(1 for v in pos_flat if v > 20),
        "count_zero": sum(1 for v in pos_flat if v == 0),
        "value_histogram": {str(k): v for k, v in sorted(Counter(pos_flat).items())},
    }
    sw = [r["positions"][1] for r in records]
    meta["position_sw"] = {
        "nonzero_count": sum(1 for v in sw if v != 0),
        "gt_1_count": sum(1 for v in sw if v > 1),
        "max": max(sw) if sw else None,
        "value_histogram": {str(k): v for k, v in sorted(Counter(sw).items())},
        "examples": [
            {"name": r["name"], "uid": r["uid"], "ca": r["ca"], "sw": r["positions"][1],
             "positions": r["positions"]}
            for r in sorted(records, key=lambda r: -r["positions"][1])[:10]
        ],
    }

    gk = [r for r in records if r["positions"][0] >= 15]
    meta["goalkeepers"] = {
        "count": len(gk),
        "pct": round(100.0 * len(gk) / n, 2) if n else 0,
        "ca_stats": stats([r["ca"] for r in gk]),
    }
    meta["outfielders"] = {"count": n - len(gk)}

    diffs = [r["left_foot"] - r["right_foot"] for r in records]
    weaker = [min(r["left_foot"], r["right_foot"]) for r in records]
    meta["footedness"] = {
        "left_ge_right_plus3": sum(1 for r in records if r["left_foot"] >= r["right_foot"] + 3),
        "right_ge_left_plus3": sum(1 for r in records if r["right_foot"] >= r["left_foot"] + 3),
        "within_3_raw": sum(1 for d in diffs if abs(d) <= 3),
        "within_10_raw": sum(1 for d in diffs if abs(d) <= 10),
        "weaker_foot_raw_ge_60": sum(1 for w in weaker if w >= 60),
        "weaker_foot_raw_ge_80": sum(1 for w in weaker if w >= 80),
        "foot_label_counts": dict(Counter(r["foot"] for r in records)),
        "left_foot_stats": stats([r["left_foot"] for r in records]),
        "right_foot_stats": stats([r["right_foot"] for r in records]),
        "left_minus_right_hist": hist(diffs, -100, 100, 20),
        "note": "fm27_reader.py calls a player 'Either' when neither foot exceeds the other by 3 raw points",
        "both_footed_examples_weaker_ge_80": [
            {"name": r["name"], "uid": r["uid"], "ca": r["ca"], "age": r["age"],
             "left_foot": r["left_foot"], "right_foot": r["right_foot"]}
            for r in sorted([r for r in records if r["weaker_foot"] >= 80],
                            key=lambda r: -r["weaker_foot"])[:20]
        ],
        "both_footed_examples_within_10": [
            {"name": r["name"], "uid": r["uid"], "ca": r["ca"], "age": r["age"],
             "left_foot": r["left_foot"], "right_foot": r["right_foot"]}
            for r in sorted([r for r in records if abs(r["left_foot"] - r["right_foot"]) <= 10],
                            key=lambda r: abs(r["left_foot"] - r["right_foot"]))[:20]
        ],
    }

    ages = [r["age"] for r in records if r["age"] is not None]
    meta["age"] = {**stats(ages), "hist_5": hist(ages, 0, 60, 5),
                   "null_age": sum(1 for r in records if r["age"] is None)}
    meta["birth_year"] = stats([r["birth_year"] for r in records])

    meta["classes"] = {
        "sampled_vtable_histogram": dict(Counter(r["vt_rva"] for r in records).most_common()),
        "player_coach_sampled": sum(1 for r in records if r["is_player_coach"]),
        "plain_sampled": sum(1 for r in records if not r["is_player_coach"]),
        "ca_by_class": {
            "player_coach": stats([r["ca"] for r in records if r["is_player_coach"]]),
            "plain": stats([r["ca"] for r in records if not r["is_player_coach"]]),
        },
        "pa_by_class": {
            "player_coach": stats([r["pa"] for r in records if r["is_player_coach"]]),
            "plain": stats([r["pa"] for r in records if not r["is_player_coach"]]),
        },
        "top_player_coach_by_ca": [
            {"name": r["name"], "uid": r["uid"], "ca": r["ca"], "pa": r["pa"], "age": r["age"],
             "positions": r["positions"]}
            for r in sorted([r for r in records if r["is_player_coach"]],
                            key=lambda r: -r["ca"])[:10]
        ],
    }

    meta["height"] = stats([r["height"] for r in records])
    meta["morale"] = stats([r["morale"] for r in records])
    meta["condition"] = stats([r["condition"] for r in records])
    meta["match_sharpness"] = stats([r["match_sharpness"] for r in records])
    meta["home_reputation"] = stats([r["home_reputation"] for r in records])
    meta["current_reputation"] = stats([r["current_reputation"] for r in records])
    meta["world_reputation"] = stats([r["world_reputation"] for r in records])

    # ---- validation -------------------------------------------------------------
    def brief(r: Dict[str, Any]) -> Dict[str, Any]:
        return {"name": r["name"], "uid": r["uid"], "idx": r["idx"], "ca": r["ca"], "pa": r["pa"],
                "age": r["age"], "height": r["height"], "positions": r["positions"],
                "left_foot": r["left_foot"], "right_foot": r["right_foot"],
                "is_player_coach": r["is_player_coach"],
                "supplement": r.get("supplement")}

    meta["validation_top_ca"] = [brief(r) for r in sorted(records, key=lambda r: (-r["ca"], r["idx"]))[:30]]
    meta["validation_top_gk"] = [
        {**brief(r), "reflexes": r["attrs"][21], "handling": r["attrs"][11],
         "one_on_ones": r["attrs"][19], "positioning": r["attrs"][20],
         "aerial_reach": r["attrs"][12], "command_of_area": r["attrs"][13]}
        for r in sorted(gk, key=lambda r: -r["ca"])[:15]
    ]
    meta["validation_top_st"] = [
        {**brief(r), "finishing": r["attrs"][2], "off_the_ball": r["attrs"][6],
         "anticipation": r["attrs"][17], "composure": r["attrs"][52],
         "first_touch": r["attrs"][22], "technique": r["attrs"][23]}
        for r in sorted([r for r in records if r["positions"][12] >= 18], key=lambda r: -r["ca"])[:15]
    ]

    known: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        nn = normalise_name(r["name"])
        for target in VALIDATION_SURNAMES:
            if nn == target or nn.endswith(" " + target) or (" " + target + " ") in nn:
                known.setdefault(target, []).append({**brief(r), "attrs": r["attrs"]})
    meta["validation_known_players"] = {k: v[:3] for k, v in sorted(known.items())}
    meta["validation_known_found"] = sorted(known.keys())
    meta["validation_known_missing"] = [t for t in VALIDATION_SURNAMES if t not in known]

    # ---- anomaly detection ------------------------------------------------------
    if meta["attr_bytes"]["count_gt_100"]:
        anomalies.append(f"{meta['attr_bytes']['count_gt_100']} attribute bytes exceed 100 -> attribute scale is not 0..100")
    if meta["position_bytes"]["count_gt_20"]:
        anomalies.append(f"{meta['position_bytes']['count_gt_20']} position bytes exceed 20 -> position scale is not 1..20")
    if meta["ca"]["gt_200"]:
        anomalies.append(f"{meta['ca']['gt_200']} CA values exceed 200")
    if meta["pa"]["gt_200"]:
        anomalies.append(f"{meta['pa']['gt_200']} PA values exceed 200")
    if meta["ca"]["zero_or_neg"]:
        anomalies.append(f"{meta['ca']['zero_or_neg']} CA values are <= 0")
    bad_uid = sum(1 for r in records if not r["uid"])
    if bad_uid:
        anomalies.append(f"{bad_uid} records decoded a UID of 0")
    bad_dob = sum(1 for r in records if r["dob"] is None)
    if bad_dob:
        anomalies.append(f"{bad_dob} records decoded an invalid date_of_birth")
    no_name = sum(1 for r in records if not r["name"])
    if no_name:
        anomalies.append(f"{no_name} records decoded no name at all")
    pc_bad = [r for r in records if r["is_player_coach"] and (r["uid"] == 0 or r["dob"] is None)]
    if pc_bad:
        anomalies.append(f"{len(pc_bad)} player-coach records have UID 0 / bad DOB -> the +0xF8 person-block shift is wrong")

    present = set(pos_flat)
    missing = [v for v in range(1, 21) if v not in present]
    meta["position_value_coverage"] = {"values_present": sorted(present), "values_1_20_missing": missing}
    if missing:
        anomalies.append(f"position ratings {missing} never occur in the sample")

    meta["anomalies"] = anomalies
    meta["decode_notes"] = [
        "current_ability (0x264) and potential_ability (0x266) are NOT shifted for player-coaches: "
        "verified by scanning 0x240..0x2A0 on 12 player-coach records, where 0x264/0x266 is the only "
        "plausible (ca <= pa, both 1..200) pair and the +0xF8 read yields garbage (PA 7424, 16384...).",
        "positions (0x150) and the 54 attribute bytes (0x15F..0x194) are NOT shifted for player-coaches: "
        "verified against Jari Litmanen (AMC 20), Roque Santa Cruz (ST 20), Teina Savage (DL 18 / WBL 20).",
        "uid (0x294), date_of_birth (0x310) and the name pointers (0x2C8/0x2D8/0x2E0) ARE shifted by "
        "+0xF8 for player-coaches (vtable RVA 0x50EAAF8). This CONTRADICTS the task brief, which said "
        "they are not shifted; the shift is required or every player-coach decodes UID 0 / DOB 0 / no name.",
        "height (0x22E), team (0x130), reputations (0x25E/0x260/0x262), morale (0x26C), condition (0x25C) "
        "and match_sharpness (0x258) are NOT shifted.",
    ]
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description="T25 read-only live CA/PA dataset extractor")
    ap.add_argument("--pid", type=int, default=0)
    ap.add_argument("--step", type=int, default=6,
                    help="sample every Nth player of the global array (default 6 -> ~5,480 rows)")
    ap.add_argument("--no-global-scan", action="store_true",
                    help="skip the full 32,881-player scan (distributions then come from the sample only)")
    args = ap.parse_args()

    t0 = time.time()
    with FileLock(LOCK_PATH):
        records, meta = run(args.pid, args.step, not args.no_global_scan)
    meta = build_meta(records, meta, time.time() - t0)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "live_players.json").write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "live_extract_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"rows={meta['rows']} (even={meta['rows_even_sample']} supplement={meta['rows_supplement']}) "
          f"failures={meta['read_failures']} elapsed={meta['elapsed_s']}s")
    print(f"CA  {meta['ca']['min']}..{meta['ca']['max']} mean={meta['ca']['mean']} "
          f"gt200={meta['ca']['gt_200']} le0={meta['ca']['zero_or_neg']}")
    print(f"PA  {meta['pa']['min']}..{meta['pa']['max']} negatives={meta['pa']['negative_count']} "
          f"gt200={meta['pa']['gt_200']}")
    print(f"attr bytes {meta['attr_bytes']['min']}..{meta['attr_bytes']['max']} "
          f"gt100={meta['attr_bytes']['count_gt_100']}")
    print(f"positions {meta['position_bytes']['min']}..{meta['position_bytes']['max']} "
          f"gt20={meta['position_bytes']['count_gt_20']} SW>1={meta['position_sw']['gt_1_count']}")
    print(f"GK={meta['goalkeepers']['count']} outfield={meta['outfielders']['count']} "
          f"L={meta['footedness']['left_ge_right_plus3']} R={meta['footedness']['right_ge_left_plus3']} "
          f"within3={meta['footedness']['within_3_raw']}")
    print(f"age {meta['age'].get('min')}..{meta['age'].get('max')}")
    print("anomalies:", meta["anomalies"] or "none")
    print("known players found:", meta["validation_known_found"])
    print("known players missing:", meta["validation_known_missing"])
    print("famous uid hits:", meta.get("famous_uid_hits"))


if __name__ == "__main__":
    main()
