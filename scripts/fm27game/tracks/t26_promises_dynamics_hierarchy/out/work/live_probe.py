#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-06 只读实机探针：Dynamics 单例 / 池 / 槽样本。"""
import sys, json, struct, statistics
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr  # noqa: E402

SINGLETONS = {
    "MORALE_MANAGER": (0x587C6D8, 0x4F6CBB8),
    "PLAYER_BUYIN_MANAGER": (0x587C550, 0x506BD18),
    "DYNAMICS_PIVOTAL_MOMENTS_MANAGER": (0x586FB80, 0x504B148),
    "INTERACTION_MANAGER": (0x586BE58, 0x4E6D2F0),
}
POOLS = {
    "PLAYER_HAPPINESS": 0x5881D68,
    "INTERACTION_PROMISE": 0x586C8C0,
    "PLAYER_CONFIDENCE": 0x58871D0,
    "INTERACTION_COMMENT": 0x586C868,
}

def u64(mem, a):
    b = mem.read_bytes(a, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else 0

def u32(mem, a):
    b = mem.read_bytes(a, 4)
    return struct.unpack("<I", b)[0] if b and len(b) == 4 else 0

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        out = {"pid": pid, "base": hex(base), "size": hex(mod.size), "profile": prof["name"]}
        out["date_raw"] = hex(u32(mem, base + int(prof["current_date"])))
        sg = {}
        for name, (g, vt) in SINGLETONS.items():
            ptr = u64(mem, base + g)
            v = u64(mem, ptr) if valid_ptr(ptr) else 0
            v_rva = v - base if base <= v < base + mod.size else None
            sg[name] = {"global_rva": hex(g), "ptr": hex(ptr), "vt_rva": hex(v) if v_rva is None else hex(v_rva),
                        "expect": hex(vt), "pass": v_rva == vt}
        out["singletons"] = sg
        ps = {}
        for name, g in POOLS.items():
            a = base + g
            name_ptr = u64(mem, a)
            flags = u64(mem, a + 8)
            ch_beg, ch_end, ch_cap = u64(mem, a + 0x10), u64(mem, a + 0x18), u64(mem, a + 0x20)
            first_free = u64(mem, a + 0x28)
            free_cnt, used_cnt, slot_sz, chunk_slots, first_slots = struct.unpack("<IIIII", mem.read_bytes(a + 0x30, 20))
            chunks = (ch_end - ch_beg) // 8 if ch_end >= ch_beg else 0
            ps[name] = {"rva": hex(g), "name_ptr": hex(name_ptr), "flags": hex(flags),
                        "chunks": chunks, "used": used_cnt, "free": free_cnt, "slot": slot_sz,
                        "chunk_slots": chunk_slots, "first_chunk_slots": first_slots,
                        "first_free": hex(first_free)}
        out["pools"] = ps
        # sample first chunk slots of PLAYER_HAPPINESS
        a = base + POOLS["PLAYER_HAPPINESS"]
        ch_beg = u64(mem, a + 0x10)
        ch0 = u64(mem, ch_beg)
        n = struct.unpack("<I", mem.read_bytes(a + 0x40, 4))[0]
        n = min(n, 64)
        raw = mem.read_bytes(ch0, n * 28)
        samples = []
        for i in range(n):
            s = raw[i*28:(i+1)*28]
            if len(s) < 28: break
            q0, id1, id2, q10 = struct.unpack_from("<QiiQ", s, 0)
            reason, src = struct.unpack_from("<HH", s, 0x14)
            lvl, flag19, flag1a, flag1b = struct.unpack_from("<BBBB", s, 0x18)
            if q0 in (0, 0x76C0001076C0001):
                samples.append({"i": i, "magic": hex(q0), "id1": id1, "id2": id2, "reason": reason,
                                "src": hex(src), "lvl": lvl, "f19": flag19, "f1a": flag1a, "f1b": hex(flag1b)})
        out["happiness_samples"] = samples[:30]
        out["happiness_lvl_hist"] = {str(k): sum(1 for x in samples if x["lvl"] == k) for k in sorted(set(x["lvl"] for x in samples))}
        out["happiness_reason_hist"] = {str(k): sum(1 for x in samples if x["reason"] == k) for k in sorted(set(x["reason"] for x in samples))}
        print(json.dumps(out, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
