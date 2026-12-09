#!/usr/bin/env python3
"""Batch disassembly + struct-offset extraction for FM27 editor Action Handler
servers (read-only, static analysis of game_plugin.dll).

Method per T25 methodology:
  RTTI class -> CompleteObjectLocator -> vtable -> vfunc[7] (positional core
  candidate) -> direct `call` target(s) = candidate mutator/setter -> disassemble
  the mutator -> collect memory WRITE displacements on OBJECT-POINTER registers
  (general-purpose regs, not rsp/rbp/rip) = real struct field offsets.

Outputs (all read-only static artifacts):
  - editor_handlers_catalog.json  (enriched with field_offsets / mutators)
  - extracted_offsets_summary.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from t25_re_toolkit import PluginToolkit  # noqa: E402

from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402
from capstone import CS_AC_READ, CS_AC_WRITE, CS_OP_MEM, CS_OP_REG, CS_OP_IMM  # noqa: E402
from capstone.x86 import X86_REG_RIP  # noqa: E402

_REG_MD = Cs(CS_ARCH_X86, CS_MODE_64)  # register-name lookups only

OUT = Path(__file__).resolve().parent
CATALOG = OUT / "editor_handlers_catalog.json"
SUMMARY = OUT / "extracted_offsets_summary.json"

MAX_INSNS = 4000
DISP_MIN = 0x10
DISP_MAX = 0x2000
# Stack/frame registers whose displacements are NOT struct field offsets.
STACK_REGS = {"rsp", "rbp", "rip"}


def reg_name(reg_id):
    try:
        r = _REG_MD.reg_name(reg_id)
    except Exception:
        return str(reg_id)
    return r if r else str(reg_id)


def disasm_insns(tk, rva):
    fn = tk.find_func(rva)
    end_rva = fn[1] if (fn and fn[1] > rva) else rva + MAX_INSNS * 12
    sz = min(end_rva - rva, MAX_INSNS * 15, 0x40000)
    code = tk.read_rva(rva, sz)
    if not code:
        return [], fn
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    insns = []
    for ins in md.disasm(code, tk.image_base + rva):
        irva = ins.address - tk.image_base
        ops = []
        for op in ins.operands:
            e = {"type": op.type}
            if op.type == CS_OP_MEM:
                m = op.mem
                e.update({
                    "mem_base": m.base, "mem_index": m.index,
                    "mem_scale": m.scale, "mem_disp": m.disp,
                    "access": op.access,
                })
            elif op.type == CS_OP_REG:
                e["reg"] = op.reg
            elif op.type == CS_OP_IMM:
                e["imm"] = op.imm
            ops.append(e)
        insns.append({
            "addr": irva, "mnemonic": ins.mnemonic, "op_str": ins.op_str,
            "size": ins.size, "operands": ops,
        })
    return insns, fn


def direct_call_target(tk, ins):
    m = re.search(r"0x([0-9A-Fa-f]+)", ins["op_str"])
    if not m:
        return None
    return int(m.group(1), 16) - tk.image_base


def imm_compare(tk, ins):
    """Return immediate compared against edx/ecx (likely action type id)."""
    # look for 'cmp edx, imm' / 'cmp ecx, imm'
    regs = [op.get("reg") for op in ins["operands"] if op.get("type") == CS_OP_REG]
    imms = [op.get("imm") for op in ins["operands"] if op.get("type") == CS_OP_IMM]
    if ins["mnemonic"] == "cmp" and imms and any(reg_name(r).lower() in ("edx", "ecx") for r in regs if r is not None):
        return imms[0]
    return None


def annotate_rip(tk, rva):
    raw = tk.read_rva(rva, 64)
    if not raw:
        return ""
    nul = raw.find(b"\x00")
    if nul >= 4 and all(32 <= b < 127 for b in raw[:nul]):
        return f'str="{raw[:nul].decode("ascii")}"'
    u32 = int.from_bytes(raw[:4], "little") if len(raw) >= 4 else 0
    return f"u32=0x{u32:X}"


def collect_func(tk, rva):
    """Disassemble one function; return structured info (no recursion into calls)."""
    insns, fn = disasm_insns(tk, rva)
    writes, reads, rip_refs, calls, cmp_imm = [], [], [], [], None
    for ins in insns:
        if ins["mnemonic"] == "call":
            t = direct_call_target(tk, ins)
            if t is not None and tk.is_exec_rva(t):
                calls.append({"site": ins["addr"], "target": t})
        if cmp_imm is None:
            cmp_imm = imm_compare(tk, ins)
        for op in ins["operands"]:
            if op.get("type") != CS_OP_MEM:
                continue
            disp = op.get("mem_disp", 0)
            base = op.get("mem_base")
            access = op.get("access", 0)
            if base == X86_REG_RIP:
                tgt = (ins["addr"] + ins["size"] + disp) - tk.image_base
                rip_refs.append({
                    "insn_addr": ins["addr"], "op_str": ins["op_str"],
                    "disp": hex(disp), "rip_target": hex(tgt),
                    "annotation": annotate_rip(tk, tgt),
                })
                continue
            if base is None:
                continue
            base_name = reg_name(base).lower()
            if base_name in STACK_REGS or base_name == "":
                continue
            if DISP_MIN <= disp <= DISP_MAX:
                rec = {
                    "insn_addr": hex(ins["addr"]), "op_str": ins["op_str"],
                    "base_reg": reg_name(base),
                    "index_reg": reg_name(op.get("mem_index")) if op.get("mem_index") else None,
                    "disp": disp, "disp_hex": hex(disp),
                    "access": "WRITE" if (access & CS_AC_WRITE) else ("READ" if (access & CS_AC_READ) else "?"),
                }
                if access & CS_AC_WRITE:
                    writes.append(rec)
                elif access & CS_AC_READ:
                    reads.append(rec)
    return {
        "rva": hex(rva), "bounds": {"begin": hex(fn[0]), "end": hex(fn[1]), "size": hex(fn[1]-fn[0])} if fn else None,
        "insn_count": len(insns), "cmp_action_imm": cmp_imm,
        "writes": writes, "reads": reads, "rip_refs": rip_refs,
        "nested_call_targets": [hex(c["target"]) for c in calls],
    }


def normalize_name(mangled):
    name = mangled
    if name.startswith(".?AV"):
        name = name[4:]
    if name.endswith("@@"):
        name = name[:-2]
    return name.split("@")[0]


def main():
    tk = PluginToolkit()
    try:
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        classes = catalog.get("classes", [])
        print(f"Loaded {len(classes)} classes")

        mutator_cache = {}
        summary = {
            "total_classes": len(classes),
            "handlers_with_vfunc7": 0,
            "unique_mutators_disassembled": 0,
            "classes": [],
        }

        for cls in classes:
            cname = cls["class_name_mangled"]
            short = normalize_name(cname)
            crec = {
                "class": short, "class_mangled": cname, "category": cls.get("category"),
                "vtable_rvas": [v.get("vtable_rva") for v in cls.get("vtables", [])],
                "vfunc7_rvas": [], "action_type_imm": None,
                "mutator_candidates": [], "field_offsets": [],
                "field_offsets_note": "",
            }
            seen_offsets = set()
            any_v7 = False
            for vt in cls.get("vtables", []):
                funcs = vt.get("vfunc_rvas", [])
                if len(funcs) <= 7:
                    continue
                v7i = int(funcs[7], 16)
                any_v7 = True
                crec["vfunc7_rvas"].append(funcs[7])
                v7info = collect_func(tk, v7i)
                if crec["action_type_imm"] is None and v7info["cmp_action_imm"] is not None:
                    crec["action_type_imm"] = v7info["cmp_action_imm"]
                mut_targets = [int(t, 16) for t in v7info["nested_call_targets"]]
                for mt in mut_targets:
                    crec["mutator_candidates"].append(hex(mt))
                    if mt not in mutator_cache:
                        mutator_cache[mt] = collect_func(tk, mt)
                    minfo = mutator_cache[mt]
                    for w in minfo["writes"]:
                        key = (mt, w["disp"])
                        if key in seen_offsets:
                            continue
                        seen_offsets.add(key)
                        crec["field_offsets"].append({
                            "mutator_rva": hex(mt),
                            "insn_addr": w["insn_addr"],
                            "op_str": w["op_str"],
                            "base_reg": w["base_reg"],
                            "offset": w["disp_hex"],
                            "offset_val": w["disp"],
                            "access": w["access"],
                        })
            if any_v7:
                summary["handlers_with_vfunc7"] += 1
            # dedup mutator candidates
            crec["mutator_candidates"] = sorted(set(crec["mutator_candidates"]))
            # dedup field_offsets by offset
            dedup = {}
            for f in crec["field_offsets"]:
                dedup.setdefault(f["offset"], f)
            crec["field_offsets"] = list(dedup.values())
            crec["field_offsets_note"] = (
                "Object-pointer WRITE displacements inferred from vfunc[7] -> direct mutator "
                "disassembly (read-only static). Stack/RIP displacements excluded."
            )
            summary["classes"].append(crec)
        summary["unique_mutators_disassembled"] = len(mutator_cache)

        # enrich catalog in place
        for cls, crec in zip(classes, summary["classes"]):
            cls["field_offsets"] = crec["field_offsets"]
            cls["field_offsets_note"] = crec["field_offsets_note"]
            cls["mutator_candidates"] = crec["mutator_candidates"]
            cls["vfunc7_rvas"] = crec["vfunc7_rvas"]
            cls["action_type_imm"] = crec["action_type_imm"]
        CATALOG.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
        SUMMARY.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        tot = sum(len(c["field_offsets"]) for c in summary["classes"])
        print(f"handlers_with_vfunc7={summary['handlers_with_vfunc7']} "
              f"unique_mutators={summary['unique_mutators_disassembled']} "
              f"total_field_offsets={tot}")
        print(f"Wrote {CATALOG} and {SUMMARY}")
    finally:
        tk.close()


if __name__ == "__main__":
    main()
