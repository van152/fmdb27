#!/usr/bin/env python3
"""Exploratory read-only probe of CLUB objects on fm.exe PID 2436."""
import json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import t25_live_broker as broker

PID = 2436

def main():
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            base = mod.base
            arr_rva = int(prof["arrays"]["clubs"])
            pair = mem.read_bytes(base + arr_rva, 16)
            beg, end = struct.unpack("<QQ", pair)
            total = (end - beg) // 8 if end >= beg else 0
            print("club array", hex(beg), hex(end), "count", total)
            n = min(total, 6)
            raw = mem.read_bytes(beg, n * 8)
            ptrs = struct.unpack(f"<{n}Q", raw)
            for i, p in enumerate(ptrs):
                if not broker.valid_ptr(p):
                    print(f"{i} INVALID"); continue
                rc = mem.read_bytes(p, 0x200)
                if not rc: 
                    print(f"{i} unreadable"); continue
                vt = struct.unpack_from("<Q", rc, 0)[0]
                print(f"=== club {i} ptr={hex(p)} vt=0x{vt:X} vt_rva=0x{vt-base:X} ===")
                # print first 0x80 bytes as qwords and look for small ints / pointers
                for off in range(0, 0x80, 8):
                    q = struct.unpack_from("<Q", rc, off)[0]
                    if q:
                        print(f"  +{off:03x}: 0x{q:016X}")
        finally:
            mem.close()

if __name__ == "__main__":
    main()
