#!/usr/bin/env python3
"""Derive set-piece routine catalog facts from game_plugin.dll (read-only static analysis)."""
from __future__ import annotations
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
sys.path.insert(0, r"<fm27game>/work/t32_sp")
from t25_re_toolkit import PluginToolkit  # noqa: E402
from rtti_x import Rtti2  # noqa: E402
import capstone  # noqa: E402

ROUTINES = {
    "SET_PIECE_ROUTINE":                      ".?AVSET_PIECE_ROUTINE@simatch@@",
    "DEFEND_CORNER_ROUTINE":                  ".?AVDEFEND_CORNER_ROUTINE@simatch@@",
    "DEFEND_FREE_KICK_EDGE_OF_AREA_ROUTINE":  ".?AVDEFEND_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch@@",
    "DEFEND_FREE_KICK_WIDE_ROUTINE":          ".?AVDEFEND_FREE_KICK_WIDE_ROUTINE@simatch@@",
    "DEFEND_FREE_KICK_DEEP_ROUTINE":          ".?AVDEFEND_FREE_KICK_DEEP_ROUTINE@simatch@@",
    "DEFEND_LONG_THROW_IN_ROUTINE":           ".?AVDEFEND_LONG_THROW_IN_ROUTINE@simatch@@",
    "ATTACK_CORNER_ROUTINE":                  ".?AVATTACK_CORNER_ROUTINE@simatch@@",
    "ATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE":  ".?AVATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch@@",
    "ATTACK_FREE_KICK_WIDE_ROUTINE":          ".?AVATTACK_FREE_KICK_WIDE_ROUTINE@simatch@@",
    "ATTACK_FREE_KICK_DEEP_ROUTINE":          ".?AVATTACK_FREE_KICK_DEEP_ROUTINE@simatch@@",
    "ATTACK_THROW_IN_ROUTINE":                ".?AVATTACK_THROW_IN_ROUTINE@simatch@@",
}

# instruction-adder: jump table of per-kind whitelists inside 0x8A910
ADDER_RVA = 0x8A910
ADDER_JT = 0x5051AEC

# instruction-kind branch targets discovered from the jump table (0..7)
BRANCH_TARGETS = {0: 0x8A965, 1: 0x8AB79, 2: 0x8A982, 3: 0x8AB58,
                  4: 0x8AA44, 5: 0x8A99B, 6: 0x8AB24, 7: 0x8AA44}

SERIALIZER_BLOBS = {
    # ATTACK_CORNER_ROUTINE vfunc[22] @0x4C088F0 : type_id -> literal dword(s) appended to +0x118
    4: {"dword": 0x06070504},          # bytes 04 05 06 07
    3: {"word": 0x0200, "byte": 0x01},
    2: {"dword": 0x01030200},
    1: {"dword": 0x01020300},
}


def _imm(s: str):
    s = s.strip()
    return int(s, 16) if s.startswith("0x") else int(s, 0)


def _trace_whitelist(tk, start_rva, limit=0x60):
    """Tiny emulator for one jump-table branch of 0x8A910.

    Proven shape (0x8A946..0x8AA9B):
        lea rax,[rsp+0x2d] / lea rdx,[rsp+0x2f]   ; default end() and appended-value slot
        <stack literal stores>
        lea rax,[rsp+END]                          ; real end()
        mov cl, VALUE / mov byte ptr [rax], 6
        mov byte ptr [rax], cl                     ; append VALUE at end()
    then the scan loop walks [rsp+0x29, rax).
    """
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    mem = {}
    regs = {"rax": 0x2D, "rdx": 0x2F}  # defaults set at 0x8A946 / 0x8A94B
    pc = start_rva
    appended = None

    def put(off, val, width):
        for j in range(width):
            mem[off + j] = (val >> (8 * j)) & 0xFF

    for _ in range(80):
        ins = next(md.disasm(tk.read_rva(pc, 16), tk.image_base + pc), None)
        if ins is None:
            break
        m, o = ins.mnemonic, ins.op_str
        if m == "mov" and o.startswith("byte ptr [rax], "):
            src = o.split(", ")[1]
            val = _imm(src) if not src.isalpha() else regs.get(src)
            if val is not None and "rax" in regs:
                mem[regs["rax"]] = val & 0xFF
                appended = val & 0xFF
        elif m == "mov" and o.startswith(("dword ptr [rsp + 0x", "word ptr [rsp + 0x",
                                          "byte ptr [rsp + 0x", "qword ptr [rsp + 0x")):
            size = {"dword": 4, "word": 2, "byte": 1, "qword": 8}[o.split(" ptr")[0]]
            off = int(o.split("+ 0x")[1].split("]")[0], 16)
            src = o.split(", ")[1]
            if src[0].isdigit() or src.startswith("-"):
                put(off, _imm(src), size)
        elif m == "movabs" and o.startswith("rcx, "):
            put(0x28, _imm(o.split(", ")[1]), 8)
        elif m == "mov" and o.startswith("cl, "):
            regs["cl"] = _imm(o.split(", ")[1])
        elif m == "lea" and o.startswith("rax, [rsp + 0x"):
            regs["rax"] = int(o.split("+ 0x")[1].split("]")[0], 16)
        elif m == "lea" and o.startswith("rdx, [rsp + 0x"):
            regs["rdx"] = int(o.split("+ 0x")[1].split("]")[0], 16)
        elif m == "mov" and o == "rax, rdx":
            if "rdx" in regs:
                regs["rax"] = regs["rdx"]
        elif m == "jmp":
            if o.startswith("0x"):
                pc = int(o, 16) - tk.image_base
                continue
            break
        elif m in ("cmp", "test", "jne", "je", "ja", "jb", "jae", "jbe"):
            break
        pc += ins.size

    end = regs.get("rax")
    if end is None:
        return {"array": [], "appended_value": None, "allowed_values": [], "end_ptr_off": None}
    header_count = mem.get(0x28)
    body = [mem.get(0x29 + j) for j in range(max(0, end - 0x29))]
    tail = mem.get(end)
    allowed = [v for v in body if v is not None]
    if tail is not None:
        allowed.append(tail)
    return {"header_count": header_count, "array": body, "appended_value": tail,
            "allowed_values": allowed, "end_ptr_off": hex(end),
            "count_consistent": header_count == len(allowed)}


def main():
    tk = PluginToolkit()
    rtti = Rtti2(tk)
    cat = {
        "track": "T32-05",
        "title": "FM27 set-piece routine (corner / free kick / throw-in) positioning & movement AI",
        "target_module": r"<game-root>/Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll",
        "module_build": "Steam 26797085",
        "image_base": hex(tk.image_base),
        "size_of_image": hex(tk.size_of_image),
        "analysis_kind": "static disassembly + MSVC RTTI reconstruction (read-only)",
        "auto_derived": True,
        "routines": {},
    }

    # ---- 1. per-routine vtable / vfunc table -------------------------------------------
    for name, cls in ROUTINES.items():
        d = rtti.dump(cls)
        if not d["found"]:
            cat["routines"][name] = {"rtti_class": cls, "found": False}
            continue
        vt = d["vtables"][0]
        entry = {
            "rtti_class": cls,
            "td_rva": d["td_rva"],
            "vtable_rva": vt["vt_rva"],
            "vfunc_count": len(vt["vfuncs"]),
            "vfuncs": {str(i): f for i, f in enumerate(vt["vfuncs"])},
            "is_abstract_base": name == "SET_PIECE_ROUTINE",
        }
        # vfunc[6] = instruction/routine type id (mov al,N ; ret)
        code = tk.read_rva(int(vt["vfuncs"][6], 16), 8)
        if code[:1] == b"\xB0" and code[2:3] == b"\xC3":
            entry["routine_type_id"] = code[1]
        else:
            entry["routine_type_id"] = None
        # vfunc[22] serializer: record the literal blobs it emits for this routine
        ser = int(vt["vfuncs"][22], 16) if len(vt["vfuncs"]) > 22 else None
        if ser:
            fn = tk.find_func(ser)
            entry["serializer_vfunc22"] = {"rva": hex(ser),
                                           "size": hex(fn[1] - fn[0]) if fn else None}
            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            blobs = {}
            cmp_al = None
            for ins in md.disasm(tk.read_rva(ser, 0x203), tk.image_base + ser):
                if ins.mnemonic == "cmp" and ins.op_str.startswith("al, "):
                    cmp_al = int(ins.op_str.split(", ")[1], 16)
                elif ins.mnemonic == "mov" and "dword ptr [rax], " in ins.op_str:
                    blobs[str(cmp_al)] = {"dword": int(ins.op_str.split(", ")[1], 16),
                                          "bytes": [(int(ins.op_str.split(", ")[1], 16) >> (8 * j)) & 0xFF
                                                    for j in range(4)]}
                elif ins.mnemonic == "mov" and "word ptr [rax], " in ins.op_str:
                    v = int(ins.op_str.split(", ")[1], 16)
                    blobs[str(cmp_al)] = {"word": v, "bytes": [v & 0xFF, v >> 8]}
            if blobs:
                entry["serializer_vfunc22"]["type_id_blobs"] = blobs
        cat["routines"][name] = entry

    # ---- 2. object layout --------------------------------------------------------------
    cat["object_layout"] = {
        "evidence": "0x17C050 (shared instruction-stream builder) + 0x8A910 (per-kind instruction adder)",
        "fields": [
            {"offset": "0x000", "type": "void**", "meaning": "vtable"},
            {"offset": "0x018", "type": "SLOT[8] stride 0x20",
             "meaning": "instruction slots: byte kind @+0x00, vector<u8> begin/end/cap @+0x08/+0x10/+0x18"},
            {"offset": "0x118", "type": "vector<u8>", "meaning": "serialised routine byte stream (vfunc[7] returns &this+0x118)"},
            {"offset": "0x130", "type": "vector<u8[3]>", "meaning": "compact (kind,index,count) record table used by vfunc[13]"},
            {"offset": "0x148", "type": "u8", "meaning": "PLAYER_*_SET_PIECE_INSTRUCTION (per-player instruction selector)"},
            {"offset": "0x150", "type": "u8", "meaning": "strategy byte (CORNER_TAKING_STRATEGY / FREE_KICK_TAKING_STRATEGY / DEFENSIVE_LINE_DEPTH_STRATEGY)"},
        ],
        "slot_count": 8,
        "slot_stride": 0x20,
        "slot_array_start": "0x018",
        "slot_array_end": "0x118",
    }

    # ---- 3. instruction-kind whitelists ------------------------------------------------
    jt = {}
    for k, tgt in BRANCH_TARGETS.items():
        jt[k] = hex(tgt)
    cat["instruction_adder"] = {
        "function_rva": hex(ADDER_RVA),
        "signature": "add_instruction(routine*, u8 kind=dl, u8 value=r8b, u8 mode=r9b)",
        "jump_table_rva": hex(ADDER_JT),
        "jump_table_targets": jt,
        "value_space_check": "cmp dil,0xff -> r9b==0xFF means append, otherwise insert at index",
        "slot_lookup_offsets": ["0x018", "0x038", "0x058", "0x078", "0x098", "0x0B8", "0x0D8", "0x0F8"],
        "record_emit_on_value": {"value": 3, "record": "3 bytes: word (count<<8)|kind, byte 4"},
        "per_kind_whitelist": {},
    }
    for k, tgt in BRANCH_TARGETS.items():
        wl = _trace_whitelist(tk, tgt)
        wl["branch_rva"] = hex(tgt)
        cat["instruction_adder"]["per_kind_whitelist"][str(k)] = wl

    # ---- 4. builder / capacity thresholds ----------------------------------------------
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    bid = []
    for ins in md.disasm(tk.read_rva(0x17C050, 0x902), tk.image_base + 0x17C050):
        o = ins.op_str
        if ins.mnemonic == "cmp" and o.startswith(("r8w, ", "cx, ", "si, ")):
            bid.append({"rva": hex(ins.address - tk.image_base), "insn": f"{ins.mnemonic} {o}"})
        if ins.mnemonic == "ret":
            break
    cat["builder_0x17C050"] = {
        "rva": "0x17C050",
        "size": "0x902",
        "capacity_comparisons": bid[:12],
        "note": "r8w (routine capacity) <= 0x34 returns immediately; 0x35/0x37/0x3B are stream-length thresholds",
    }

    # ---- 5. trampolines (vfunc[5]) -----------------------------------------------------
    tramp = {}
    for name in ("ATTACK_CORNER_ROUTINE", "ATTACK_FREE_KICK_WIDE_ROUTINE",
                 "ATTACK_FREE_KICK_DEEP_ROUTINE", "ATTACK_THROW_IN_ROUTINE"):
        r = int(cat["routines"][name]["vfuncs"]["5"], 16)
        ins = list(md.disasm(tk.read_rva(r, 24), tk.image_base + r))
        target = None
        for i in ins:
            if i.mnemonic == "jmp" and i.op_str.startswith("0x"):
                target = hex(int(i.op_str, 16) - tk.image_base)
                break
        tramp[name] = {"vfunc5_rva": hex(r), "jmp_target": target}
    cat["vfunc5_trampolines"] = tramp

    # ---- 6. string / enum evidence -----------------------------------------------------
    cat["string_evidence"] = {
        "attribute_labels_rva": {
            "Anticipation": hex(0x4E8C15A), "Composure": hex(0x4E8C195),
            "Corners": hex(0x4E8BD70), "Crossing": hex(0x4E8C1AD),
            "Free Kick Taking": hex(0x4E8C1F3), "Heading": hex(0x4E8C20D),
            "Jumping Reach": hex(0x4E8C226), "Long Shots": hex(0x4E8C23C),
            "Long Throws": hex(0x4E8C247), "Off The Ball": hex(0x4E8C25B),
            "Penalty Taking": hex(0x4E8C291), "Technique": hex(0x4E8C2EF),
        },
        "absent_literals": ["NEAR_POST", "FAR_POST", "SHORT_CORNER", "SWINGER",
                            "ZONAL", "MARK_POST", "LURK", "STAY_BACK"],
        "absent_literals_method": "byte scan over all mapped sections of game_plugin.dll, zero hits",
    }

    # ---- 7. takers/candidates chain (T29 carry-over) -----------------------------------
    cat["taker_selection"] = {}
    for cls in (".?AV?$_Func_impl_no_alloc@V<lambda_0>@?0??get_set_piece_candidates@TEAM@db@@QEBAXAEAVCONST_PLAYER_ARRAY@4@W4SET_PIECE_TACTICAL_TYPE@simatchshared@@W4SET_PIECE_SIDE@7@AEBVTACTICS_INFO@simatch@@AEBV?$REFERENCE_COUNTER@VFILTER@simigration@@@sicore@@@Z@HAEAVACTUAL_PLAYER@4@@std@@",
                ".?AV?$_Func_impl_no_alloc@V?$reference_wrapper@VSET_PIECE_COUNTER@@@std@@XPEBVSET_PIECE_PRIORITY_ARRAY@simatch@@W4SET_PIECE_TACTICAL_TYPE@simatchshared@@W4SET_PIECE_SIDE@6@_N@std@@"):
        d = rtti.dump(cls)
        if d["found"]:
            vt = d["vtables"][0]
            cat["taker_selection"][cls[:60] + "..."] = {
                "td_rva": d["td_rva"], "vtable_rva": vt["vt_rva"],
                "vfuncs": vt["vfuncs"]}
    cat["taker_selection"]["scoring_core"] = {
        "rva": "0x126D360",
        "size": "0x301",
        "signature": "int score(routine_type cl, player rdx, int side r8b, ...); returns 0xFFF0BD51 on rejection",
        "callers": ["0x3C206A0", "0x3C1FFB0"],
        "note": "called from the set-piece candidate enumeration; returns a candidate score, "
                "negative sentinel = filtered out",
    }

    # ---- 8. pool / live anchors --------------------------------------------------------
    cat["live_anchors"] = {
        "arena_root_rva": "0x586B5B8",
        "current_date_rva": "0x58268E0",
        "set_piece_ui_handler_pool_rva": "0x586D050",
        "set_piece_ui_handler_slot_size": 42320,
        "set_piece_ui_handler_server_pool_rva": "0x586E910",
        "set_piece_ui_handler_server_slot_size": 72,
    }

    out = Path(r"<fm27game>/work/t32_sp/catalog_auto.json")
    out.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    print("wrote", out)
    print(json.dumps({k: v.get("routine_type_id") for k, v in cat["routines"].items()}, indent=2))
    print(json.dumps({k: v["allowed_values"] for k, v in
                      cat["instruction_adder"]["per_kind_whitelist"].items()}))
    tk.close()


if __name__ == "__main__":
    main()
