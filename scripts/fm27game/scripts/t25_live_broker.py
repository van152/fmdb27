#!/usr/bin/env python3
"""T25 Single-Channel Safe Live Broker for FM27 (fm.exe).

Strict safety guarantees:
- Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
- Never attaches a debugger, never sets breakpoints, never suspends threads, never writes memory.
- Global file lock ensures concurrency=1 across all subagents (prevents handle races / freezes).
- System RAM watchdog aborts if free physical RAM < 6 GB.
"""
from __future__ import annotations

import argparse
import ctypes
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

from backend.profile_loader import ProfileManager
from backend.win32_mem import Win32ProcessMemory, find_module, find_processes

LOCK_PATH = FM27_ROOT / "runtime" / "live_t25" / ".broker.lock"
POOLS_JSON = FMRTE_ROOT / "research" / "pools_transfer" / "fm27_object_pools.json"
MIN_FREE_RAM_GB = 6.0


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


def check_ram_watchdog():
    avail = free_ram_gb()
    if avail < MIN_FREE_RAM_GB:
        raise RuntimeError(f"RAM watchdog tripped: only {avail:.2f} GB free (< {MIN_FREE_RAM_GB} GB)")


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
                # Clear stale lock older than 60s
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


def decode_fm_date(u32_val: int) -> str:
    day_of_year = (u32_val & 0x1FF)
    year = (u32_val >> 16) & 0xFFFF
    return f"{year:04d}-d{day_of_year:03d}"


def connect_fm(pid: int = 0):
    check_ram_watchdog()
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
    soi, ts = mem.read_pe_identity(mod.base)
    prof = pm.match_build(soi, ts)
    if not prof:
        mem.close()
        raise RuntimeError(f"Unknown build SoI=0x{soi:X} TS=0x{ts:X}")
    return pid, mod, prof, mem


def read_u64(mem: Win32ProcessMemory, addr: int) -> int | None:
    b = mem.read_bytes(addr, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None


def read_u32(mem: Win32ProcessMemory, addr: int) -> int | None:
    b = mem.read_bytes(addr, 4)
    return struct.unpack("<I", b)[0] if b and len(b) == 4 else None


def capture_snapshot(out_dir: Path, pid: int = 0, max_players: int = 500, max_clubs: int = 100):
    out_dir.mkdir(parents=True, exist_ok=True)
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(pid)
        try:
            base = mod.base
            date_raw = read_u32(mem, base + int(prof["current_date"])) or 0
            meta = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "profile": prof["name"],
                "module_base": hex(base),
                "size_of_image": hex(mod.size),
                "free_ram_gb": round(free_ram_gb(), 2),
                "current_date_raw": date_raw,
                "current_date_hex": hex(date_raw),
                "current_date_str": decode_fm_date(date_raw),
                "singletons": {},
            }

            # 1. Core global singletons
            for sname in ("game_ui", "tactics_manager", "training_manager", "retirement_manager"):
                rva = int(prof[sname])
                ptr = read_u64(mem, base + rva) or 0
                vt_rva = None
                if valid_ptr(ptr):
                    vt = read_u64(mem, ptr) or 0
                    if base <= vt < base + mod.size:
                        vt_rva = hex(vt - base)
                    raw_obj = mem.read_bytes(ptr, 0x2000) or b""
                    (out_dir / f"singleton_{sname}.bin").write_bytes(raw_obj)
                meta["singletons"][sname] = {
                    "global_rva": hex(rva),
                    "ptr": hex(ptr),
                    "vtable_rva": vt_rva,
                }

            # 2. All 537 named object pools live stats
            pools_live = {}
            if POOLS_JSON.exists():
                pools_cat = json.loads(POOLS_JSON.read_text(encoding="utf-8"))
                # Support both list and dict schemas
                items = []
                if isinstance(pools_cat, dict):
                    if "pools" in pools_cat and isinstance(pools_cat["pools"], list):
                        items = pools_cat["pools"]
                    elif "pools" in pools_cat and isinstance(pools_cat["pools"], dict):
                        items = [{"name": k, **(v if isinstance(v, dict) else {"rva": v})} for k, v in pools_cat["pools"].items()]
                    else:
                        items = [{"name": k, **(v if isinstance(v, dict) else {"rva": v})} for k, v in pools_cat.items()]
                elif isinstance(pools_cat, list):
                    items = pools_cat

                for item in items:
                    pname = item.get("name", "")
                    rva_v = item.get("rva") or item.get("pool_rva") or item.get("global_rva")
                    if not pname or rva_v is None:
                        continue
                    rva_i = int(rva_v, 16) if isinstance(rva_v, str) else int(rva_v)
                    raw = mem.read_bytes(base + rva_i, 0x38)
                    if not raw or len(raw) < 0x34:
                        continue
                    ch_beg, ch_end, ch_cap, first_free, free_cnt, used_cnt, slot_sz, first_ch, later_ch = struct.unpack_from(
                        "<QQQQIIIII", raw, 0
                    )
                    n_chunks = (ch_end - ch_beg) // 8 if ch_end >= ch_beg and (ch_end - ch_beg) % 8 == 0 else -1
                    pools_live[pname] = {
                        "rva": hex(rva_i),
                        "used": used_cnt,
                        "free": free_cnt,
                        "slot_size": slot_sz,
                        "chunks": n_chunks,
                        "chunks_beg": hex(ch_beg),
                        "first_free": hex(first_free),
                    }
            (out_dir / "pools_live.json").write_text(json.dumps(pools_live, indent=2), encoding="utf-8")
            meta["pools_total_read"] = len(pools_live)
            meta["pools_nonzero_used"] = sum(1 for v in pools_live.values() if v["used"] > 0)

            # 3. Entity arrays counts & sampled raw dumps
            arrays_info = {}
            for aname in ("players", "clubs", "staff"):
                rva = int(prof["arrays"][aname])
                pair = mem.read_bytes(base + rva, 16)
                if pair and len(pair) == 16:
                    beg, end = struct.unpack("<QQ", pair)
                    cnt = (end - beg) // 8 if end >= beg else 0
                    arrays_info[aname] = {"rva": hex(rva), "beg": hex(beg), "end": hex(end), "count": cnt}
            meta["arrays"] = arrays_info

            # Sample diverse players (evenly spaced across full array)
            p_info = arrays_info.get("players", {})
            p_cnt = p_info.get("count", 0)
            p_beg = int(p_info["beg"], 16) if p_cnt else 0
            player_records = []
            if p_cnt > 0:
                all_ptrs_raw = mem.read_bytes(p_beg, p_cnt * 8)
                all_ptrs = struct.unpack(f"<{p_cnt}Q", all_ptrs_raw)
                step = max(1, p_cnt // max_players)
                sampled_indices = list(range(0, p_cnt, step))[:max_players]
                bin_chunks = bytearray()
                for idx in sampled_indices:
                    ptr = all_ptrs[idx]
                    if not valid_ptr(ptr):
                        continue
                    raw_p = mem.read_bytes(ptr, 0x4C0)
                    if not raw_p or len(raw_p) < 0x400:
                        continue
                    vt = struct.unpack_from("<Q", raw_p, 0)[0]
                    vt_rva = vt - base if base <= vt < base + mod.size else 0
                    # Check player_coach shift (0x160 if player_coach else 0)
                    shift = 0x160 if vt_rva == int(prof["class_vtables"]["player_coach"]) else 0
                    uid = struct.unpack_from("<I", raw_p, 0x08)[0]
                    flags_10a = struct.unpack_from("<H", raw_p, 0x10A)[0]
                    team_ptr = struct.unpack_from("<Q", raw_p, 0x130)[0]
                    status_ptr = struct.unpack_from("<Q", raw_p, 0xF8)[0]
                    fam_ptr = struct.unpack_from("<Q", raw_p, 0x100)[0]
                    contract_ptr = struct.unpack_from("<Q", raw_p, 0x330 + shift)[0] if 0x338 + shift <= len(raw_p) else 0
                    loan_ptr = struct.unpack_from("<Q", raw_p, 0x338 + shift)[0] if 0x340 + shift <= len(raw_p) else 0

                    rec = {
                        "idx": idx,
                        "ptr": hex(ptr),
                        "bin_offset": len(bin_chunks),
                        "bin_size": len(raw_p),
                        "vt_rva": hex(vt_rva),
                        "shift": shift,
                        "uid": uid,
                        "flags_10a": hex(flags_10a),
                        "team_ptr": hex(team_ptr) if valid_ptr(team_ptr) else None,
                        "status_ptr": hex(status_ptr) if valid_ptr(status_ptr) else None,
                        "fam_ptr": hex(fam_ptr) if valid_ptr(fam_ptr) else None,
                        "contract_ptr": hex(contract_ptr) if valid_ptr(contract_ptr) else None,
                        "loan_ptr": hex(loan_ptr) if valid_ptr(loan_ptr) else None,
                    }
                    bin_chunks.extend(raw_p)
                    # Also grab first 0xC8 bytes of contract if valid
                    if valid_ptr(contract_ptr):
                        c_raw = mem.read_bytes(contract_ptr, 0xC8)
                        if c_raw:
                            rec["contract_bin_offset"] = len(bin_chunks)
                            rec["contract_bin_size"] = len(c_raw)
                            bin_chunks.extend(c_raw)
                    player_records.append(rec)

                (out_dir / "players_sample.bin").write_bytes(bytes(bin_chunks))
                (out_dir / "players_sample.json").write_text(json.dumps(player_records, indent=2), encoding="utf-8")
                meta["players_sampled"] = len(player_records)

            # Sample clubs
            c_info = arrays_info.get("clubs", {})
            c_cnt = c_info.get("count", 0)
            c_beg = int(c_info["beg"], 16) if c_cnt else 0
            club_records = []
            if c_cnt > 0:
                all_cptrs = struct.unpack(f"<{c_cnt}Q", mem.read_bytes(c_beg, c_cnt * 8))
                step = max(1, c_cnt // max_clubs)
                c_bin = bytearray()
                for idx in list(range(0, c_cnt, step))[:max_clubs]:
                    ptr = all_cptrs[idx]
                    if not valid_ptr(ptr):
                        continue
                    raw_c = mem.read_bytes(ptr, 0x600)
                    if not raw_c:
                        continue
                    vt = struct.unpack_from("<Q", raw_c, 0)[0]
                    vt_rva = vt - base if base <= vt < base + mod.size else 0
                    club_records.append({
                        "idx": idx,
                        "ptr": hex(ptr),
                        "vt_rva": hex(vt_rva),
                        "bin_offset": len(c_bin),
                        "bin_size": len(raw_c),
                    })
                    c_bin.extend(raw_c)
                (out_dir / "clubs_sample.bin").write_bytes(bytes(c_bin))
                (out_dir / "clubs_sample.json").write_text(json.dumps(club_records, indent=2), encoding="utf-8")
                meta["clubs_sampled"] = len(club_records)

            (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
            print(json.dumps(meta, indent=2))
        finally:
            mem.close()


def read_live_bytes(addr: int, size: int, is_rva: bool = False, pid: int = 0) -> dict:
    if size > 16 * 1024 * 1024:
        raise ValueError("Refusing single read > 16 MB for safety")
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(pid)
        try:
            va = mod.base + addr if is_rva else addr
            raw = mem.read_bytes(va, size)
            if raw is None:
                return {"error": f"unreadable VA 0x{va:X}", "module_base": hex(mod.base)}
            return {
                "pid": pid,
                "module_base": hex(mod.base),
                "va": hex(va),
                "size": len(raw),
                "hex": raw.hex(),
            }
        finally:
            mem.close()


def main():
    ap = argparse.ArgumentParser(description="T25 Safe Single-Channel Live Broker for FM27")
    ap.add_argument("--pid", type=int, default=0)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snapshot")
    p_snap.add_argument("--out", required=True)
    p_snap.add_argument("--players", type=int, default=500)
    p_snap.add_argument("--clubs", type=int, default=100)

    p_rva = sub.add_parser("read-rva")
    p_rva.add_argument("rva")
    p_rva.add_argument("size", type=int)

    p_va = sub.add_parser("read-va")
    p_va.add_argument("va")
    p_va.add_argument("size", type=int)

    p_vt = sub.add_parser("probe-vtable")
    p_vt.add_argument("va")

    p_watch = sub.add_parser("watch")
    p_watch.add_argument("--out", required=True)
    p_watch.add_argument("--interval", type=float, default=3.0)

    args = ap.parse_args()
    if args.cmd == "snapshot":
        capture_snapshot(Path(args.out), pid=args.pid, max_players=args.players, max_clubs=args.clubs)
    elif args.cmd == "read-rva":
        print(json.dumps(read_live_bytes(int(args.rva, 0), args.size, is_rva=True, pid=args.pid)))
    elif args.cmd == "read-va":
        print(json.dumps(read_live_bytes(int(args.va, 0), args.size, is_rva=False, pid=args.pid)))
    elif args.cmd == "probe-vtable":
        va = int(args.va, 0)
        res = read_live_bytes(va, 8, is_rva=False, pid=args.pid)
        if "hex" in res:
            q = struct.unpack("<Q", bytes.fromhex(res["hex"]))[0]
            base = int(res["module_base"], 16)
            res["vtable_va"] = hex(q)
            res["vtable_rva"] = hex(q - base) if q >= base else None
        print(json.dumps(res))
    elif args.cmd == "watch":
        out_root = Path(args.out)
        out_root.mkdir(parents=True, exist_ok=True)
        last_date = None
        print(f"[watch] Watching fm.exe current_date every {args.interval}s -> {out_root}", flush=True)
        while True:
            try:
                res = read_live_bytes(0x58268E0, 4, is_rva=True, pid=args.pid)
                if "hex" in res:
                    d = struct.unpack("<I", bytes.fromhex(res["hex"]))[0]
                    if d != last_date:
                        tag = decode_fm_date(d)
                        print(f"[watch] Date changed {last_date} -> {d} ({tag}), capturing...", flush=True)
                        capture_snapshot(out_root / f"day_{tag}_{int(time.time())}", pid=args.pid, max_players=300, max_clubs=50)
                        last_date = d
            except Exception as e:
                print(f"[watch] warning: {e}", flush=True)
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
