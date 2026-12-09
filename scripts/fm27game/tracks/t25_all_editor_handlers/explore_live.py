#!/usr/bin/env python3
"""Exploratory read-only live probe of candidate struct offsets on fm.exe PID 2436."""
import json, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import t25_live_broker as broker

PID = 2436
# candidate (object_kind, offset_hex, label, handler)
CANDIDATES = [
    ("player", 0x10A, "freeze_flag", "PERSON_FREEZE_ATTRIBUTES"),
    ("player", 0xF8, "status_block_ptr", "REMOVE_BAN(known)"),
    ("player", 0x121, "morale?", "TEAM_CHANGE_ALL_MORALE"),
    ("player", 0x56e, "morale2?", "TEAM_CHANGE_ALL_MORALE"),
    ("player", 0xba, "morale3?", "TEAM_CHANGE_ALL_MORALE"),
    ("player", 0x112, "tactical_understanding?", "TEAM_MAXIMISE_TACTICAL_UNDERSTANDING"),
    ("player", 0x27, "byte?", "PLAYER_REMOVE_ALL_INJURIES"),
    ("player", 0x10, "bans?", "PLAYER_REMOVE_ALL_BANS"),
    ("player", 0x18, "unhappiness?", "PLAYER_REMOVE_ALL_UNHAPPINESS"),
    ("player", 0x100, "fam_ptr", "known"),
    ("player", 0x130, "team_ptr", "known"),
]

def main():
    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            base = mod.base
            print("module_base", hex(base), "profile", prof["name"])
            arr_rva = int(prof["arrays"]["players"])
            pair = mem.read_bytes(base + arr_rva, 16)
            beg, end = struct.unpack("<QQ", pair)
            total = (end - beg) // 8
            print("player array", hex(beg), hex(end), "count", total)
            n = min(total, 8)
            raw = mem.read_bytes(beg, n * 8)
            ptrs = struct.unpack(f"<{n}Q", raw)
            print(f"{'idx':<4} {'ptr':<18} " + " ".join(f"{hex(o):<10}={lbl}" for (_,o,_,lbl) in CANDIDATES))
            for i, p in enumerate(ptrs):
                if not broker.valid_ptr(p):
                    print(f"{i:<4} INVALID"); continue
                vals = []
                for (kind, off, _, lbl) in CANDIDATES:
                    if kind != "player":
                        vals.append("n/a"); continue
                    b = mem.read_bytes(p + off, 8)
                    if not b or len(b) < 8:
                        vals.append("?"); continue
                    q = struct.unpack("<Q", b)[0]
                    vals.append(f"0x{q:X}")
                print(f"{i:<4} {hex(p):<18} " + " ".join(f"{v:<10}={lbl}" for v,(_,_,_,lbl) in zip(vals, CANDIDATES)))
        finally:
            mem.close()

if __name__ == "__main__":
    main()
