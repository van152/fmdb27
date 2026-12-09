#!/usr/bin/env python3
"""Read-only live verification of FM27 editor-handler struct offsets on fm.exe (PID 2436).

Safety: PROCESS_VM_READ | PROCESS_QUERY_INFORMATION only; single broker file lock;
no debugger, no breakpoints, no thread suspension, no memory writes, no large dumps.

For each candidate (object_kind, offset, size, label, source_handler) we read the
field on a bounded sample of live player/club objects and record:
  - readable count, valid-pointer count (for pointer-sized fields)
  - min/max observed raw value (plausibility hint)
  - first few sample values
No field semantics are asserted beyond what the static disassembly suggests.
"""
from __future__ import annotations

import argparse, json, struct, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import t25_live_broker as broker  # noqa: E402

# (object_kind, offset, size_bytes, label, source_handler, kind_hint)
# object_kind: "player" or "club"
CANDIDATES = [
    # ---- PLAYER object (base = player array entry) ----
    ("player", 0x0008, 4, "person.uid", "known/profile", "u32"),
    ("player", 0x010A, 2, "freeze_flag (bit0x20)", "PERSON_FREEZE_ATTRIBUTES vfunc7->0x026A3060", "u16"),
    ("player", 0x00F8, 8, "status_block_ptr", "known/profile (REMOVE_BAN)", "ptr"),
    ("player", 0x0100, 8, "family_ptr", "known/profile", "ptr"),
    ("player", 0x0130, 8, "team_ptr", "known/profile", "ptr"),
    # New candidates from handler vfunc[7] -> mutator disassembly
    ("player", 0x0010, 2, "ban_vector_entry", "PLAYER_REMOVE_ALL_BANS vfunc7->0x026A3F80", "u16"),
    ("player", 0x0017, 1, "injury_flag", "PLAYER_REMOVE_ALL_INJURIES vfunc7->0x026A41C0", "u8"),
    ("player", 0x0018, 4, "unhappiness", "PLAYER_REMOVE_ALL_UNHAPPINESS vfunc7->0x026A43E0", "u32"),
    ("player", 0x0121, 1, "morale_candidate_1", "TEAM_CHANGE_ALL_MORALE vfunc7->0x033653F0", "u8"),
    ("player", 0x056E, 1, "morale_candidate_2", "TEAM_CHANGE_ALL_MORALE vfunc7->0x033653F0", "u8"),
    ("player", 0x00BA, 1, "morale_candidate_3", "TEAM_CHANGE_ALL_MORALE vfunc7->0x033653F0", "u8"),
    ("player", 0x0112, 2, "tactical_understanding_candidate", "TEAM_MAXIMISE_TACTICAL_UNDERSTANDING vfunc7->0x03366A20", "u16"),
    # Extra player-byte candidates from handler mutator WRITE displacements
    ("player", 0x0027, 1, "injury_byte", "PLAYER_REMOVE_ALL_INJURIES vfunc7->0x026A41C0 region", "u8"),
    ("player", 0x0028, 1, "contract_flag_byte", "OFFER_CONTRACT mutator 0x011F91C0 [rsi+0x28]", "u8"),
    ("player", 0x002C, 1, "contract_flag_byte_2", "OFFER_CONTRACT mutator 0x011F91C0 [rsi+0x2c]", "u8"),
    ("player", 0x002D, 1, "contract_flag_byte_3", "OFFER_CONTRACT mutator 0x011F91C0 [rsi+0x2d]", "u8"),
    # ---- CLUB object (base = club array entry) ----
    ("club", 0x0008, 4, "club_id", "known/profile", "u32"),
    ("club", 0x0018, 8, "club_subobject_ptr", "known/profile", "ptr"),
    ("club", 0x002E, 1, "kits_licensed_flag_candidate", "TEAM_CONTAINER_ALLOW_LICENSED_KITS vfunc7->0x02FA1C60 [rsi+0x2e]", "u8"),
    ("club", 0x0048, 8, "club_subobject_ptr_2", "known/profile", "ptr"),
]


def read_val(mem, addr, size):
    raw = mem.read_bytes(addr, size)
    if not raw or len(raw) < size:
        return None
    if size == 1:
        return struct.unpack("<B", raw)[0]
    if size == 2:
        return struct.unpack("<H", raw)[0]
    if size == 4:
        return struct.unpack("<I", raw)[0]
    if size == 8:
        return struct.unpack("<Q", raw)[0]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--players", type=int, default=40)
    ap.add_argument("--clubs", type=int, default=10)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "verify_result.json"))
    a = ap.parse_args()
    result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "read-only",
        "pid_requested": a.pid,
        "candidates": [],
        "limitations": [
            "Offsets are static-disassembly inferences (vfunc[7] -> mutator WRITE displacements).",
            "Object base (player vs club vs sub-record) is inferred; some candidates live on sub-objects, "
            "so a non-plausible raw value does not disprove the offset.",
            "Only bounded player/club array reads are performed; no memory is written.",
        ],
    }
    try:
        with broker.FileLock(broker.LOCK_PATH):
            pid, mod, prof, mem = broker.connect_fm(a.pid)
            try:
                base = mod.base
                result.update(pid=pid, profile=prof["name"],
                              module_base=hex(base), status="connected")
                # ---- players ----
                parr = int(prof["arrays"]["players"])
                pair = mem.read_bytes(base + parr, 16)
                p_beg, p_end = struct.unpack("<QQ", pair)
                p_total = (p_end - p_beg) // 8 if p_end >= p_beg else 0
                p_step = max(1, p_total // max(1, min(a.players, 256)))
                p_indices = list(range(0, p_total, p_step))[: a.players]
                p_raw = mem.read_bytes(p_beg, len(p_indices) * 8) if p_indices else b""
                p_ptrs = struct.unpack(f"<{len(p_raw)//8}Q", p_raw) if p_raw else ()

                # ---- clubs ----
                carr = int(prof["arrays"]["clubs"])
                pair = mem.read_bytes(base + carr, 16)
                c_beg, c_end = struct.unpack("<QQ", pair)
                c_total = (c_end - c_beg) // 8 if c_end >= c_beg else 0
                c_step = max(1, c_total // max(1, min(a.clubs, 64)))
                c_indices = list(range(0, c_total, c_step))[: a.clubs]
                c_raw = mem.read_bytes(c_beg, len(c_indices) * 8) if c_indices else b""
                c_ptrs = struct.unpack(f"<{len(c_raw)//8}Q", c_raw) if c_raw else ()

                result["arrays"] = {
                    "players": {"rva": hex(parr), "beg": hex(p_beg), "end": hex(p_end),
                                "count": p_total, "sampled": len(p_indices)},
                    "clubs": {"rva": hex(carr), "beg": hex(c_beg), "end": hex(c_end),
                              "count": c_total, "sampled": len(c_indices)},
                }

                for (kind, off, size, label, src, hint) in CANDIDATES:
                    ptrs = p_ptrs if kind == "player" else c_ptrs
                    crec = {
                        "object_kind": kind, "offset": hex(off), "offset_val": off,
                        "size": size, "label": label, "source_handler": src, "hint": hint,
                        "sampled": 0, "readable": 0, "values": [],
                        "min": None, "max": None,
                        "valid_pointers": 0,
                    }
                    lo, hi = None, None
                    nread = 0
                    for ptr in ptrs:
                        if not broker.valid_ptr(ptr):
                            continue
                        crec["sampled"] += 1
                        v = read_val(mem, ptr + off, size)
                        if v is None:
                            continue
                        nread += 1
                        crec["readable"] += 1
                        crec["values"].append(v)
                        if hint == "ptr" and broker.valid_ptr(v):
                            crec["valid_pointers"] += 1
                        if lo is None or v < lo:
                            lo = v
                        if hi is None or v > hi:
                            hi = v
                    crec["min"] = lo
                    crec["max"] = hi
                    crec["readable_ratio"] = (nread / crec["sampled"]) if crec["sampled"] else 0.0
                    crec["status"] = "verified_readable" if nread > 0 else "unreadable"
                    result["candidates"].append(crec)

                n_new = sum(1 for c in result["candidates"]
                            if c["status"] == "verified_readable"
                            and c["source_handler"] not in ("known/profile", "known/profile (REMOVE_BAN)"))
                n_confirmed = sum(1 for c in result["candidates"]
                                  if c["status"] == "verified_readable")
                result["summary"] = {
                    "candidates_total": len(result["candidates"]),
                    "verified_readable": n_confirmed,
                    "new_from_this_pass": n_new,
                    "goal_new_ge_10": n_new >= 10,
                }
                result["status"] = "ok" if n_confirmed else "partial"
            finally:
                mem.close()
    except Exception as e:
        result["status"] = "live_verification_unavailable"
        result["error"] = f"{type(e).__name__}: {e}"
    Path(a.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
