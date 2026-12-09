#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-06 独立实机只读验证（FM27 Steam 26797085 / fm.exe PID 2436）。

安全红线：仅 OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION)；无调试器、
无断点、无挂起、无写入、无全进程 dump。经 t25_live_broker 文件锁串行化。

用法：python verify_dynamics_live.py [--pid 2436] [--out verify_result.json]
"""
from __future__ import annotations
import argparse
import collections
import json
import re
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent.parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr  # noqa: E402

import capstone  # noqa: E402

SINGLETONS = {
    "MORALE_MANAGER": (0x587C6D8, 0x4F6CBB8),
    "PLAYER_BUYIN_MANAGER": (0x587C550, 0x506BD18),
    "DYNAMICS_PIVOTAL_MOMENTS_MANAGER": (0x586FB80, 0x504B148),
    "INTERACTION_MANAGER": (0x586BE58, 0x4E6D2F0),
}
POOLS = {"PLAYER_HAPPINESS": (0x5881D68, "PLAYER_HAPPINESS", 28),
         "INTERACTION_PROMISE": (0x586C8C0, "INTERACTION_PROMISE", 96)}
RULE_VTABLES = {
    "PLAYER_IS_TEAM_LEADER_IN_SQUAD": 0x4E7A288,
    "PLAYER_IS_INFLUENTIAL_MEMBER_OF_SQUAD": 0x4E7A308,
    "PLAYER_IS_UNINFLUENTIAL_MEMBER_OF_SQUAD": 0x4E7A388,
    "PLAYER_SOCIAL_GROUP_IS_INFLUENTIAL": 0x4E7A408,
    "PLAYER_IS_INFLUENTIAL_MEMBER_OF_SOCIAL_GROUP": 0x4E7A488,
    "PLAYER_IN_MAIN_SOCIAL_GROUP": 0x4E7A508,
}
SOCIAL_ICONS = {0x4E57C66: "core", 0x4E57C86: "2a", 0x4E57CA4: "2",
                0x4E57CC1: "2b", 0x4E57CDF: "other"}
FIELD_STRINGS = {
    0x4F241AB: "managerial_support", 0x4F24185: "supporter_confidence",
    0x4E3C1A1: "club_morale", 0x4E84318: "promise_id", 0x4E6D7D0: "promise_condition_id",
    0x4F97B05: "broken_promises", 0x4F97B15: "new_promises", 0x4F97B22: "promise_time_frame",
    0x4F97B35: "promise_condition", 0x4F97B47: "happiness_reason", 0x4F97B58: "happiness_category",
    0x4F6CBE8: "actual_playing_time", 0x4F6CBFC: "proposed_playing_time",
    0x4F6CC12: "expected_playing_time", 0x4F6CC28: "playing_time",
    0x4F6CC35: "new_playing_time", 0x4F6CDF4: "requested_playing_time",
}
FLOATS = {0x4DE54C8: 360.0, 0x4C58C08: 10.0, 0x4E216B0: -10.0, 0x4C58A78: 100.0,
          0x4C594D0: 0.75, 0x4C5ECE4: 3.0, 0x4C5ECEC: 5.0, 0x4C609A4: 0.5}
CODE_SIGNATURES = {
    0x25C9F46: bytes.fromhex("b21e6641b85004"),
    0x25C9F8A: bytes.fromhex("b21e6641b85004"),
    0x25CA043: bytes.fromhex("b20c6641b84c04"),
    0x25C9F62: bytes.fromhex("6689481480481b0c"),
    0x1AF628A: bytes.fromhex("410fb6c63c02b9010000000f43c880f906b8060000000f4cc1"),
    0x3E221C9: bytes.fromhex("4180bfb000000001"),
    0x3E21FBD: bytes.fromhex("3d96000000"),
}
TOKEN_TABLES = {0x50ECB88: [0x6C, 0x50, 0x6D, 0x51, 0x6F, 0x70, 0x69],
                0x50ECB96: [0x69, 0x72, 0x73, 0x71, 0x6C, 0x6D, 0x6F, 0x70]}
REASON_SAMPLES = {0: "none", 1: "play in preferred position promise and role not offered",
                  4: "squad number promise not offered", 5: "captain promise not offered",
                  15: "stepping stone promise not offered", 51: "promised to strengthen squad in own position",
                  60: "lower initial agreed playing time", 64: "unrealistic trains well agreed playing time pathway target",
                  73: "unwanted keep clean sheets agreed playing time pathway target"}


def u64(mem, addr):
    b = mem.read_bytes(addr, 8)
    return struct.unpack("<Q", b)[0] if b and len(b) == 8 else 0


def u32(mem, addr):
    b = mem.read_bytes(addr, 4)
    return struct.unpack("<I", b)[0] if b and len(b) == 4 else 0


def cstr(mem, addr, limit=120):
    b = mem.read_bytes(addr, limit) or b""
    z = b.find(b"\0")
    return b[:z] if z >= 0 else b""


def pool_header(mem, base, rva):
    a = base + rva
    name_ptr = u64(mem, a)
    ch_beg, ch_end = u64(mem, a + 0x10), u64(mem, a + 0x18)
    free_cnt, used_cnt, slot_sz, chunk_slots, first_slots = struct.unpack(
        "<IIIII", mem.read_bytes(a + 0x30, 20))
    return {"name_ptr": name_ptr, "chunks_beg": ch_beg, "chunks_end": ch_end,
            "free": free_cnt, "used": used_cnt, "slot": slot_sz,
            "chunk_slots": chunk_slots, "first_chunk_slots": first_slots}


def decode_reason_string(mem, base, idx):
    """从跳转表 0x51D8AC0 的第 idx 项取 case 地址，反汇编前几条指令里的 lea rip 目标字符串。"""
    tab = base + 0x51D8AC0
    rel = struct.unpack("<i", mem.read_bytes(tab + idx * 4, 4))[0]
    target_rva = 0x51D8AC0 + rel
    code = mem.read_bytes(base + target_rva, 48)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for ins in md.disasm(code, base + target_rva):
        if "rip" in ins.op_str and ins.mnemonic in ("lea", "mov"):
            m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
            if m:
                sign = 1 if m.group(1) == "+" else -1
                trva = ins.address + ins.size + sign * int(m.group(2), 16) - base
                s = cstr(mem, base + trva, 160)
                if len(s) >= 4 and all(32 <= c < 127 for c in s):
                    return target_rva, s.decode("ascii")
        if ins.mnemonic == "jmp":
            break
    return target_rva, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    args = ap.parse_args()

    checks = []
    def chk(name, passed, detail):
        checks.append({"name": name, "pass": bool(passed), "detail": detail})

    t0 = time.time()
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        base = mod.base
        result = {"track": "T26-06", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                  "pid": pid, "module_base": hex(base), "size_of_image": hex(mod.size),
                  "profile": prof["name"],
                  "safety": "read-only Win32ProcessMemory; no debugger/breakpoint/suspend/write/full-dump"}
        try:
            # 1. build identity
            peoff = u32(mem, base + 0x3C)
            ident = mem.read_bytes(base + peoff, 6)
            ts = u32(mem, base + peoff + 8)
            chk("module_build_identity", ident[:4] == b"PE\0\0" and ts == 0x6AFF57A2 and mod.size >= 0x1849A000,
                {"pid": pid, "base": hex(base), "pe_sig": ident[:4].hex(), "timestamp": hex(ts),
                 "size": hex(mod.size)})

            # 2. singletons
            sg = {}
            for name, (g, vt) in SINGLETONS.items():
                ptr = u64(mem, base + g)
                v = u64(mem, ptr) if valid_ptr(ptr) else 0
                vt_rva = v - base if base <= v < base + mod.size else None
                sg[name] = {"global_rva": hex(g), "ptr": hex(ptr),
                            "vt_rva": hex(vt_rva) if vt_rva is not None else None,
                            "expect": hex(vt), "pass": vt_rva == vt}
            chk("global_singletons_4of4", all(x["pass"] for x in sg.values()), sg)

            # 3/4. pools
            pools = {}
            for name, (g, expected_name, expected_slot) in POOLS.items():
                h = pool_header(mem, base, g)
                nm = cstr(mem, h["name_ptr"], 40).decode("latin1") if valid_ptr(h["name_ptr"]) else ""
                h["name"] = nm
                h["expect_name"] = expected_name
                h["expect_slot"] = expected_slot
                h["pass"] = nm == expected_name and h["slot"] == expected_slot and h["used"] > 0
                pools[name] = h
            chk("dynamics_pools_header", all(x["pass"] for x in pools.values()), pools)

            # 5/6. PLAYER_HAPPINESS slots
            hp = pools["PLAYER_HAPPINESS"]
            ch0 = u64(mem, hp["chunks_beg"])
            n = min(hp["first_chunk_slots"], 512)
            raw = mem.read_bytes(ch0, n * 28) or b""
            slots = []
            for i in range(n):
                s = raw[i*28:(i+1)*28]
                if len(s) < 28:
                    break
                d0, d1 = struct.unpack_from("<II", s, 0)
                id1, id2 = struct.unpack_from("<ii", s, 8)
                reason, src = struct.unpack_from("<HH", s, 0x14)
                lvl, f19, f1a, f1b = struct.unpack_from("<BBBB", s, 0x18)
                slots.append({"i": i, "d0": d0, "d1": d1, "id1": id1, "id2": id2,
                              "reason": reason, "src": hex(src), "level": lvl,
                              "f19": f19, "f1a": f1a, "f1b": f1b})
            levels = [s["level"] for s in slots]
            active = [x for x in levels if x != 0xFF]   # 0xFF = 未分级哨兵（本存档中均出现在 reason=0x4A 记录）
            chk("player_happiness_level_clamp", len(active) > 100 and all(1 <= x <= 6 for x in active),
                {"count": len(slots), "active_count": len(active),
                 "sentinel_FF_count": len(levels) - len(active),
                 "sentinel_reasons": dict(sorted(collections.Counter(
                     s["reason"] for s in slots if s["level"] == 0xFF).items())),
                 "min": min(active) if active else None,
                 "max": max(active) if active else None,
                 "hist": dict(sorted(collections.Counter(active).items())),
                 "first_chunk": hex(ch0)})
            dates = [x for s in slots for x in (s["d0"], s["d1"]) if x != 0x76C0001]
            good_dates = all(((d >> 16) & 0xFFFF) >= 2000 and ((d >> 16) & 0xFFFF) <= 2040
                             and (d & 0x1FF) <= 366 for d in dates)
            chk("player_happiness_date_fields", bool(dates) and good_dates,
                {"n": len(dates), "sample": [hex(x) for x in dates[:6]],
                 "sentinel_0x76C0001_count": sum(1 for s in slots for x in (s["d0"], s["d1"]) if x == 0x76C0001)})
            chk("player_happiness_field_variety",
                len({s["src"] for s in slots}) > 3 and len({s["f19"] for s in slots}) > 1,
                {"src_hist": dict(sorted(collections.Counter(s["src"] for s in slots).items())),
                 "f19_hist": dict(sorted(collections.Counter(s["f19"] for s in slots).items())),
                 "reason_hist": dict(sorted(collections.Counter(s["reason"] for s in slots).items()))})

            # 7. promise jump table
            tab = base + 0x51D8AC0
            targets = [0x51D8AC0 + struct.unpack("<i", mem.read_bytes(tab + 4*i, 4))[0] for i in range(75)]
            chk("promise_reason_jump_table_75",
                len(targets) == 75 and all(0x4186590 <= t < 0x4186A32 for t in targets),
                {"rva": "0x51D8AC0", "count": len(targets), "first": hex(targets[0]),
                 "last": hex(targets[-1])})

            # 8. sampled reason strings from jump table
            reasons = {}
            for idx, expected in REASON_SAMPLES.items():
                trva, text = decode_reason_string(mem, base, idx)
                reasons[idx] = {"case_rva": hex(trva), "text": text, "expect": expected, "pass": text == expected}
            chk("promise_reason_strings", all(v["pass"] for v in reasons.values()), reasons)

            # 9. float constants
            fl = {}
            for rva, expected in FLOATS.items():
                v = struct.unpack("<f", mem.read_bytes(base + rva, 4))[0]
                fl[hex(rva)] = {"value": v, "expect": expected, "pass": abs(v - expected) < 1e-4}
            chk("static_float_constants", all(v["pass"] for v in fl.values()), fl)

            # 10. social group icons
            soc = {}
            for rva, exp in SOCIAL_ICONS.items():
                s = cstr(mem, base + rva, 60).decode("latin1")
                soc[hex(rva)] = {"value": s, "expect": exp, "pass": s.endswith(exp)}
            chk("social_group_icons", all(v["pass"] for v in soc.values()), soc)

            # 11. field-name strings
            fld = {}
            for rva, exp in FIELD_STRINGS.items():
                s = cstr(mem, base + rva, 60).decode("latin1")
                fld[exp] = {"rva": hex(rva), "value": s, "pass": s == exp}
            chk("dynamics_field_strings", all(v["pass"] for v in fld.values()), fld)

            # 12. RTTI/vtable chain for rule classes
            vt = {}
            for name, vr in RULE_VTABLES.items():
                col_va = u64(mem, base + vr - 8)
                col_rva = col_va - base if base <= col_va < base + mod.size else 0
                td = u32(mem, base + col_rva + 12) if col_rva else 0
                mangled = cstr(mem, base + td + 16, 100).decode("latin1") if td else ""
                vt[name] = {"vtable_rva": hex(vr), "td_rva": hex(td), "rtti": mangled,
                            "pass": name in mangled}
            chk("rule_class_rtti_vtables", all(v["pass"] for v in vt.values()), vt)

            # 13. code byte signatures
            sig = {}
            for rva, exp in CODE_SIGNATURES.items():
                got = mem.read_bytes(base + rva, len(exp)) or b""
                sig[hex(rva)] = {"got": got.hex(), "expect": exp.hex(), "pass": got == exp}
            chk("code_signature_constants", all(v["pass"] for v in sig.values()), sig)

            # 14. level token tables
            tok = {}
            for rva, exp in TOKEN_TABLES.items():
                got = list(struct.unpack("<%dH" % len(exp), mem.read_bytes(base + rva, len(exp)*2)))
                tok[hex(rva)] = {"got": [hex(x) for x in got], "expect": [hex(x) for x in exp], "pass": got == exp}
            chk("level_token_tables", all(v["pass"] for v in tok.values()), tok)

            # 15. promise pool slot header pattern
            pp = pools["INTERACTION_PROMISE"]
            pch0 = u64(mem, pp["chunks_beg"])
            praw = mem.read_bytes(pch0, 32 * 96) or b""
            head_types = [struct.unpack_from("<I", praw, i*96)[0] for i in range(32)]
            chk("promise_slot_type_field", len(head_types) >= 16 and set(head_types) <= {2, 3, 4},
                {"chunk0": hex(pch0), "u32_at_0_hist": dict(collections.Counter(head_types)),
                 "sample_slot0": praw[:48].hex()})

            result["elapsed_sec"] = round(time.time() - t0, 3)
            result["checks"] = checks
            result["all_pass"] = all(c["pass"] for c in checks)
            result["summary"] = {"total": len(checks), "passed": sum(1 for c in checks if c["pass"])}
        finally:
            mem.close()

    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"all_pass": result["all_pass"], "summary": result["summary"],
                      "checks": [{"name": c["name"], "pass": c["pass"]} for c in checks]},
                     ensure_ascii=False, indent=2))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
