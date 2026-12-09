#!/usr/bin/env python3
"""Read-only probe 2: settle the CA/PA shift for player-coaches, and locate famous players by UID."""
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

from backend.profile_loader import ProfileManager
from backend.win32_mem import Win32ProcessMemory, find_module, find_processes

sys.path.insert(0, str(FM27_ROOT / "scripts"))
from importlib import import_module
_probe = import_module("t25_probe_decode")
FileLock = _probe.FileLock
free_ram_gb = _probe.free_ram_gb
valid_ptr = _probe.valid_ptr
decode_fm_string = _probe.decode_fm_string

LOCK_PATH = _probe.LOCK_PATH


def main():
    with FileLock(LOCK_PATH):
        if free_ram_gb() < 6.0:
            raise RuntimeError("RAM watchdog")
        pid = find_processes()[0].pid
        mod = find_module(pid, "game_plugin.dll")
        pm = ProfileManager(FMRTE_ROOT / "profiles")
        mem = Win32ProcessMemory(pid, read_only=True)
        try:
            soi, ts = mem.read_pe_identity(mod.base)
            prof = pm.match_build(soi, ts)
            base = mod.base
            pc_vt = base + int(prof["class_vtables"]["player_coach"])
            arr = base + int(prof["arrays"]["players"])
            beg, end = struct.unpack("<QQ", mem.read_bytes(arr, 16))
            cnt = (end - beg) // 8
            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt * 8))
            print(f"count={cnt}")

            def is_pc(p):
                b = mem.read_bytes(p, 8)
                return bool(b) and struct.unpack("<Q", b)[0] == pc_vt

            # --- A: CA/PA shift probe on 12 player-coaches ---
            pcs = []
            for i in range(0, cnt, 3):
                p = ptrs[i]
                if valid_ptr(p) and is_pc(p):
                    pcs.append((i, p))
                    if len(pcs) >= 12:
                        break
            print("=== player-coach CA/PA candidates ===")
            for i, p in pcs:
                raw = mem.read_bytes(p, 0x520)
                sh = 0xF8
                uid = struct.unpack_from("<I", raw, 0x294 + sh)[0]
                dob = struct.unpack_from("<I", raw, 0x310 + sh)[0]
                full = struct.unpack_from("<Q", raw, 0x2C8 + sh)[0]
                nm = decode_fm_string(mem.read_bytes(full, 4 + 128)) if valid_ptr(full) else ""
                ca0 = struct.unpack_from("<H", raw, 0x264)[0]
                pa0 = struct.unpack_from("<h", raw, 0x266)[0]
                ca1 = struct.unpack_from("<H", raw, 0x264 + sh)[0]
                pa1 = struct.unpack_from("<h", raw, 0x266 + sh)[0]
                # scan region for plausible (ca,pa) pairs
                cands = []
                for off in range(0x240, 0x2A0, 2):
                    c = struct.unpack_from("<H", raw, off)[0]
                    q = struct.unpack_from("<h", raw, off + 2)[0]
                    if 1 <= c <= 200 and 1 <= q <= 200 and c <= q:
                        cands.append((hex(off), c, q))
                print(f"idx={i} uid={uid} born={(dob>>16)&0xFFFF} name={nm!r}")
                print(f"   unshifted CA={ca0} PA={pa0} | shifted(+0xF8) CA={ca1} PA={pa1}")
                print(f"   plausible pairs in 0x240..0x2A0: {cands[:8]}")
                print(f"   bytes 0x260..0x270: {raw[0x260:0x270].hex()}")
                print(f"   bytes 0x350..0x370: {raw[0x350:0x370].hex()}")

            # --- B: famous players by UID ---
            targets = {7458500: "Messi", 29179241: "Haaland"}
            print("=== famous UID scan ===")
            found = {}
            for i in range(cnt):
                p = ptrs[i]
                if not valid_ptr(p):
                    continue
                sh = 0xF8 if is_pc(p) else 0
                b = mem.read_bytes(p + 0x294 + sh, 4)
                if not b:
                    continue
                u = struct.unpack("<I", b)[0]
                if u in targets:
                    found[i] = (p, u, sh)
            for i, (p, u, sh) in found.items():
                raw = mem.read_bytes(p, 0x520)
                full = struct.unpack_from("<Q", raw, 0x2C8 + sh)[0]
                nm = decode_fm_string(mem.read_bytes(full, 4 + 128)) if valid_ptr(full) else ""
                fnp = struct.unpack_from("<Q", raw, 0x2D8 + sh)[0]
                lnp = struct.unpack_from("<Q", raw, 0x2E0 + sh)[0]
                first = last = ""
                if valid_ptr(fnp):
                    sp = struct.unpack("<Q", mem.read_bytes(fnp, 8))[0]
                    first = decode_fm_string(mem.read_bytes(sp, 4 + 128)) if valid_ptr(sp) else ""
                if valid_ptr(lnp):
                    sp = struct.unpack("<Q", mem.read_bytes(lnp, 8))[0]
                    last = decode_fm_string(mem.read_bytes(sp, 4 + 128)) if valid_ptr(sp) else ""
                dob = struct.unpack_from("<I", raw, 0x310 + sh)[0]
                print(json.dumps({
                    "idx": i, "ptr": hex(p), "uid": u, "expected": targets[u],
                    "full_name": nm, "first": first, "last": last,
                    "ca": struct.unpack_from("<H", raw, 0x264)[0],
                    "pa": struct.unpack_from("<h", raw, 0x266)[0],
                    "positions": list(raw[0x150:0x15F]),
                    "attrs": list(raw[0x15F:0x195]),
                    "height": struct.unpack_from("<H", raw, 0x22E)[0],
                    "dob_year": (dob >> 16) & 0xFFFF, "dob_doy": dob & 0x1FF,
                    "is_pc": sh != 0,
                }, ensure_ascii=False))
            if not found:
                print("NO famous UIDs found")
        finally:
            mem.close()


if __name__ == "__main__":
    main()
