#!/usr/bin/env python3
"""Read-only probe: verify the player record decode (offsets, player-coach shift) on a small sample."""
from __future__ import annotations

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


class FileLock:
    def __init__(self, path: Path, timeout: float = 60.0):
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


def decode_fm_string(raw: bytes | None) -> str:
    if not raw or len(raw) < 4:
        return ""
    length = struct.unpack_from("<I", raw, 0)[0]
    if not (1 <= length <= 256) or 4 + length > len(raw):
        return ""
    try:
        v = raw[4:4 + length].decode("utf-8").strip()
    except UnicodeDecodeError:
        return ""
    return v if v and not any(ord(c) < 32 for c in v) else ""


ATTR_ORDER = [
    ("crossing", 0x15F), ("dribbling", 0x160), ("finishing", 0x161), ("heading", 0x162),
    ("long_shots", 0x163), ("marking", 0x164), ("off_the_ball", 0x165), ("passing", 0x166),
    ("penalty_taking", 0x167), ("tackling", 0x168), ("vision", 0x169), ("handling", 0x16A),
    ("aerial_reach", 0x16B), ("command_of_area", 0x16C), ("communication", 0x16D),
    ("kicking", 0x16E), ("throwing", 0x16F), ("anticipation", 0x170), ("decisions", 0x171),
    ("one_on_ones", 0x172), ("positioning", 0x173), ("reflexes", 0x174), ("first_touch", 0x175),
    ("technique", 0x176), ("left_foot", 0x177), ("right_foot", 0x178), ("flair", 0x179),
    ("corners", 0x17A), ("teamwork", 0x17B), ("work_rate", 0x17C), ("long_throws", 0x17D),
    ("eccentricity", 0x17E), ("rushing_out", 0x17F), ("punching", 0x180), ("acceleration", 0x181),
    ("free_kicks", 0x182), ("strength", 0x183), ("stamina", 0x184), ("pace", 0x185),
    ("jumping_reach", 0x186), ("leadership", 0x187), ("dirtiness", 0x188), ("balance", 0x189),
    ("bravery", 0x18A), ("consistency", 0x18B), ("aggression", 0x18C), ("agility", 0x18D),
    ("important_matches", 0x18E), ("injury_proneness", 0x18F), ("versatility", 0x190),
    ("natural_fitness", 0x191), ("determination", 0x192), ("composure", 0x193),
    ("concentration", 0x194),
]

POS_NAMES = ["GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR"]


def main():
    n_sample = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    step = int(sys.argv[2]) if len(sys.argv) > 2 else 2500

    with FileLock(LOCK_PATH):
        avail = free_ram_gb()
        if avail < MIN_FREE_RAM_GB:
            raise RuntimeError(f"RAM watchdog: {avail:.2f} GB free")
        procs = find_processes()
        if not procs:
            raise RuntimeError("fm.exe not running")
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
            print(f"pid={pid} base=0x{base:X} size=0x{mod.size:X} prof={prof['name']} freeRAM={avail:.2f}GB")

            cur_raw = struct.unpack("<I", mem.read_bytes(base + int(prof["current_date"]), 4))[0]
            print(f"current_date raw=0x{cur_raw:08X} year={(cur_raw>>16)&0xFFFF} doy={cur_raw&0x1FF}")

            arr_rva = int(prof["arrays"]["players"])
            pair = mem.read_bytes(base + arr_rva, 16)
            beg, end = struct.unpack("<QQ", pair)
            cnt = (end - beg) // 8
            print(f"players array beg=0x{beg:X} end=0x{end:X} count={cnt}")

            ptrs_raw = mem.read_bytes(beg, cnt * 8)
            ptrs = struct.unpack(f"<{cnt}Q", ptrs_raw)

            pc_vt = base + int(prof["class_vtables"]["player_coach"])
            print(f"player_coach vtable VA = 0x{pc_vt:X}")

            # scan vtables for all (8-byte reads, cheap) to count player-coaches
            vt_counts = {}
            pc_indices = []
            for i in range(cnt):
                p = ptrs[i]
                if not valid_ptr(p):
                    continue
                b = mem.read_bytes(p, 8)
                if not b:
                    continue
                vt = struct.unpack("<Q", b)[0]
                rva = vt - base if base <= vt < base + mod.size else 0
                vt_counts[rva] = vt_counts.get(rva, 0) + 1
                if vt == pc_vt:
                    pc_indices.append(i)
            print(f"vtable RVA histogram ({len(vt_counts)} distinct):")
            for rva, c in sorted(vt_counts.items(), key=lambda kv: -kv[1])[:15]:
                print(f"   rva=0x{rva:X}  count={c}")
            print(f"player-coach count = {len(pc_indices)}; first few indices {pc_indices[:10]}")

            def describe(idx, ptr, raw, label):
                vt = struct.unpack_from("<Q", raw, 0)[0]
                vt_rva = vt - base if base <= vt < base + mod.size else 0
                out = {"idx": idx, "ptr": hex(ptr), "vt_rva": hex(vt_rva), "label": label}
                for sh in (0, 0xF8):
                    uid = struct.unpack_from("<I", raw, 0x294 + sh)[0]
                    dob = struct.unpack_from("<I", raw, 0x310 + sh)[0]
                    full = struct.unpack_from("<Q", raw, 0x2C8 + sh)[0]
                    fn = struct.unpack_from("<Q", raw, 0x2D8 + sh)[0]
                    ln = struct.unpack_from("<Q", raw, 0x2E0 + sh)[0]
                    nm = ""
                    if valid_ptr(full):
                        nm = decode_fm_string(mem.read_bytes(full, 4 + 128))
                    first = last = ""
                    if valid_ptr(fn):
                        sp = struct.unpack("<Q", mem.read_bytes(fn, 8))[0]
                        first = decode_fm_string(mem.read_bytes(sp, 4 + 128)) if valid_ptr(sp) else ""
                    if valid_ptr(ln):
                        sp = struct.unpack("<Q", mem.read_bytes(ln, 8))[0]
                        last = decode_fm_string(mem.read_bytes(sp, 4 + 128)) if valid_ptr(sp) else ""
                    out[f"shift_{sh:X}"] = {
                        "uid": uid, "dob_raw": hex(dob),
                        "dob_year": (dob >> 16) & 0xFFFF, "dob_doy": dob & 0x1FF,
                        "full_name": nm, "first": first, "last": last,
                    }
                out["ca_u16_264"] = struct.unpack_from("<H", raw, 0x264)[0]
                out["pa_i16_266"] = struct.unpack_from("<h", raw, 0x266)[0]
                out["positions"] = list(raw[0x150:0x15F])
                out["attrs"] = list(raw[0x15F:0x195])
                out["height_22E"] = struct.unpack_from("<H", raw, 0x22E)[0]
                out["cond_25C"] = struct.unpack_from("<H", raw, 0x25C)[0]
                out["sharp_258"] = struct.unpack_from("<H", raw, 0x258)[0]
                out["home_rep"] = struct.unpack_from("<H", raw, 0x25E)[0]
                out["cur_rep"] = struct.unpack_from("<H", raw, 0x260)[0]
                out["world_rep"] = struct.unpack_from("<H", raw, 0x262)[0]
                out["morale_26C"] = raw[0x26C]
                out["team_130"] = hex(struct.unpack_from("<Q", raw, 0x130)[0])
                out["uid_08"] = struct.unpack_from("<I", raw, 0x08)[0]
                out["flags_10A"] = hex(struct.unpack_from("<H", raw, 0x10A)[0])
                return out

            results = []
            indices = list(range(0, cnt, step))[:n_sample]
            # add a few player-coaches explicitly
            indices += pc_indices[:4]
            for idx in indices:
                p = ptrs[idx]
                if not valid_ptr(p):
                    continue
                raw = mem.read_bytes(p, 0x520)
                if not raw or len(raw) < 0x520:
                    continue
                results.append(describe(idx, p, raw, "pc" if idx in set(pc_indices) else "plain"))

            outp = FM27_ROOT / "tracks" / "t25_ca_rca_engine" / "out" / "probe_decode.json"
            outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(json.dumps(results, indent=2), encoding="utf-8")
            for r in results:
                print(json.dumps(r, ensure_ascii=False))
        finally:
            mem.close()


if __name__ == "__main__":
    main()
