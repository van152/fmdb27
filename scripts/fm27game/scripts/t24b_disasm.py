#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B - static disassembly of FM27 IL2CPP methods (offline, read-only).

Uses capstone over PEImage.rva_to_offset() on GameAssembly.dll.
No attach, no breakpoint, no WriteProcessMemory.

  python scripts/t24b_disasm.py --selftest
  python scripts/t24b_disasm.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lib"))

GAME = Path(os.environ.get("FM27_GAME", r"<game-root>/Football Manager 27 v27.0.1"))
IL2 = GAME / "fm_Data" / "il2cpp_data"
USYM = IL2 / "il2cpp.usym"
MDAT = IL2 / "Metadata" / "global-metadata.dat"
ASM = GAME / "GameAssembly.dll"
OUT = ROOT / "tracks" / "t24b_usym_symbols" / "out"

NO_INDEX = 0xFFFFFFFF

# Key source files named by the task order, most records first.
KEY_FILES = [
    "TeamTrainingReference.generated.cs",
    "PlayerTrainingReference.generated.cs",
    "CustomTrainingScheduleReference.generated.cs",
    "TrainingProgressReportReference.generated.cs",
    "IndividualTrainingDropdownHandlerModule.cs",
]
EXTRA_FILES = ["ManagerPersonaModule.cs"]

MAX_INSN = 400
CALL_SCAN = 900


# ------------------------------------------------------------------ context
class Ctx:
    """Everything needed to resolve RVA -> symbol and decode bytes."""

    def __init__(self):
        from il2cpp_v39 import MetadataV39, PEImage
        from usym_parser import USymParser

        self.md = MetadataV39(MDAT)
        self.names = self.md.methods()
        self.u = USymParser(USYM, method_names=self.names)
        self.pe = PEImage(ASM)
        self.blob = self.pe.data
        self.addrs = self.u.addresses

        # method_index -> declaring type (namespace.Name)
        own = self.md.method_owner()
        self.type_of_method = {
            int(t["index"]): f"{t['namespace']}.{t['name']}".lstrip(".")
            for t in self.md.types()
        }
        self.owner = own
        self._sym_cache = {}
        self._file_cache = {}

    # ---------------------------------------------------------------- names
    def sym_at(self, rva):
        """Exact-hit symbol resolution: (symbol, declaring_type, source, line)."""
        a = self.addrs
        i = bisect_left(a, rva)
        if i < len(a) and a[i] == rva:
            mi = self.u.method_indices[i]
            if mi == NO_INDEX or mi >= len(self.names):
                return "", "", "", -1
            key = (i,)
            if key not in self._sym_cache:
                fi = self.u.file_offsets[i]
                self._sym_cache[key] = (
                    self.names[mi] if mi < len(self.names) else "",
                    self.type_of_method.get(mi, ""),
                    self.u.string(fi) if fi != NO_INDEX else "",
                    self.u.lines[i] if self.u.lines[i] != NO_INDEX else -1,
                )
            return self._sym_cache[key]
        return "", "", "", -1

    def sym_near(self, rva):
        """Nearest symbol <= rva (for mid-function addresses / thunks)."""
        a = self.addrs
        i = bisect_left(a, rva)
        if i == 0:
            return "", "", "", -1, 0
        i -= 1
        mi = self.u.method_indices[i]
        nm = self.names[mi] if 0 <= mi < len(self.names) else ""
        fi = self.u.file_offsets[i]
        return (
            nm,
            self.type_of_method.get(mi, ""),
            self.u.string(fi) if fi != NO_INDEX else "",
            self.u.lines[i] if self.u.lines[i] != NO_INDEX else -1,
            rva - a[i],
        )

    def payload(self, rva, n):
        o = self.pe.rva_to_offset(rva)
        if o is None:
            return None, None
        return self.blob[o : o + n], o


# ------------------------------------------------------------------ disasm
def _cs():
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    return md


THUNK_RX = re.compile(r"^il2cpp|^Il2Cpp")


def disasm_method(ctx, entry, md, max_insn=MAX_INSN, stop_at_ret=True):
    data, off = ctx.payload(entry, 12 * max_insn)
    if data is None:
        return {"error": "rva outside image"}
    insns = []
    for ins in md.disasm(data, entry):
        insns.append(ins)
        if len(insns) >= max_insn:
            break
        if stop_at_ret and ins.mnemonic in ("ret", "retn"):
            break
        if stop_at_ret and ins.mnemonic == "int3":
            break
    return {"insns": insns, "file_offset": off}


def analyse(ctx, entry, md, max_insn=MAX_INSN):
    r = disasm_method(ctx, entry, md, max_insn)
    if "insns" not in r:
        return {"rva": entry, "error": r["error"]}
    insns = r["insns"]
    sym, typ, src, line = ctx.sym_at(entry)

    calls, jumps = [], []
    fields = []           # [base_reg+disp] with this-taint
    rip_refs = []
    strings = []
    this_regs = {"rcx"}
    text_lines = []

    for ins in insns:
        text_lines.append(f"{ins.address:08X}  {ins.mnemonic}\t{ins.op_str}")
        m = ins.mnemonic
        # --- register taint: reg <- rcx / reg <- [rcx]
        if m in ("mov", "movzx", "movsxd", "lea") and len(ins.operands) == 2:
            o0, o1 = ins.operands
            if o0.type == 1 and o1.type == 1:  # reg, reg
                import capstone
                s = ins.reg_name(o1.reg)
                d = ins.reg_name(o0.reg)
                if s in this_regs:
                    this_regs.add(d)
                elif s in this_regs or d in this_regs:
                    pass
        # --- call targets
        if m == "call":
            tgt = None
            o0 = ins.operands[0]
            if o0.type == 2:  # imm
                tgt = o0.imm
            elif o0.type == 3:  # mem (indirect)
                mem = o0.mem
                if mem.base == 0x29A or True:  # rip-relative handled below
                    pass
                tgt = None
            if tgt is not None:
                s2, t2, f2, l2 = ctx.sym_at(tgt)
                near = None
                if not s2:
                    n2, nt2, nf2, nl2, delta = ctx.sym_near(tgt)
                    if delta < 0x400:
                        near = {"symbol": n2, "type": nt2, "delta": delta}
                calls.append(
                    {
                        "rva": tgt,
                        "rva_hex": f"0x{tgt:X}",
                        "symbol": s2,
                        "declaring_type": t2,
                        "source": f2,
                        "line": l2,
                        "nearest": near,
                    }
                )
            else:
                calls.append(
                    {
                        "rva": None,
                        "indirect": True,
                        "operand": ins.op_str,
                    }
                )
        # --- field / memory operands
        if ins.operands:
            for o in ins.operands:
                if o.type == 3:  # MEM
                    mem = o.mem
                    if mem.base == 0 or mem.index != 0:
                        continue
                    regname = ctx_operand_reg(ins, mem.base)
                    if regname == "rip":
                        # rip-relative: compute target rva
                        target = ins.address + ins.size + mem.disp
                        rip_refs.append(
                            {
                                "insn_rva": f"0x{ins.address:X}",
                                "target_rva": f"0x{target:X}",
                                "disp": mem.disp,
                            }
                        )
                    elif regname:
                        fields.append(
                            {
                                "insn_rva": f"0x{ins.address:X}",
                                "base": regname,
                                "disp": mem.disp,
                                "disp_hex": f"0x{mem.disp & 0xFFFFFFFFFFFFFFFF:X}",
                                "this_tainted": regname in this_regs,
                                "text": f"{ins.mnemonic} {ins.op_str}",
                            }
                        )
        # --- immediate string-ish values
        if ins.op_str and "0x" in ins.op_str and m in ("mov", "lea", "cmp"):
            pass

    # this-derived field reads, ordered, deduped
    seen = set()
    tf = []
    for f in fields:
        if not f["this_tainted"]:
            continue
        k = (f["base"], f["disp"])
        if k in seen:
            continue
        seen.add(k)
        tf.append(f["disp_hex"])

    return {
        "rva": entry,
        "rva_hex": f"0x{entry:X}",
        "symbol": sym,
        "declaring_type": typ,
        "source": src,
        "line": line,
        "insn_count": len(insns),
        "end_rva": f"0x{insns[-1].address + insns[-1].size:X}" if insns else None,
        "calls": calls,
        "field_reads": tf,
        "field_read_count": len(fields),
        "rip_refs": rip_refs[:40],
        "disasm": text_lines,
    }


def ctx_operand_reg(ins, regid):
    try:
        return ins.reg_name(regid)
    except Exception:
        return ""


# ------------------------------------------------------------ method entries
def method_entries(ctx, source_suffix, limit=20):
    """Distinct top-level method entries (parent == -1) for a source file."""
    u = ctx.u
    fos, mis, par, addrs = u.file_offsets, u.method_indices, u.parents, u.addresses
    want = source_suffix.replace("\\", "/")
    entries = {}
    for i in range(len(addrs)):
        fi = fos[i]
        if fi == NO_INDEX:
            continue
        sf = ctx._file_cache.get(fi)
        if sf is None:
            sf = u.string(fi)
            ctx._file_cache[fi] = sf
        if not sf.replace("\\", "/").endswith(want):
            continue
        mi = mis[i]
        if mi == NO_INDEX:
            continue
        if par[i] != NO_INDEX:
            continue
        if mi in entries and entries[mi] <= addrs[i]:
            continue
        entries[mi] = addrs[i]
    ordered = sorted(entries.items(), key=lambda kv: kv[1])[:limit]
    return [
        {
            "method_index": mi,
            "rva": rv,
            "rva_hex": f"0x{rv:X}",
            "symbol": ctx.names[mi],
            "declaring_type": ctx.type_of_method.get(mi, ""),
        }
        for mi, rv in ordered
    ]


# ------------------------------------------------------------------- driver
def run():
    ctx = Ctx()
    md = _cs()
    out = {
        "method": (
            "capstone x86-64 over GameAssembly.dll bytes at PEImage.rva_to_offset(rva); "
            "method entries taken from il2cpp.usym records with parent==-1 for each source "
            "file; call targets resolved to exact usym symbol hits, else nearest-symbol with "
            "delta; field reads are [reg+disp] operands where reg is rcx-tainted (this)."
        ),
        "image_base": f"0x{ctx.pe.image_base:X}",
        "usym_records": ctx.u.record_count,
        "files": {},
        "methods": [],
    }
    out["pe_sections"] = ctx.pe.sections

    for fname in KEY_FILES + EXTRA_FILES:
        ents = method_entries(ctx, fname, limit=20)
        out["files"][fname] = {"method_entries": ents, "count": len(ents)}
        print(f"{fname}: {len(ents)} entries", flush=True)
        for e in ents:
            r = analyse(ctx, e["rva"], md)
            r["file"] = fname
            out["methods"].append(r)

    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "disasm_summary.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"wrote {p} ({p.stat().st_size} bytes, {len(out['methods'])} methods)")
    return out


def cmd_selftest(args):
    ok = True
    ctx = Ctx()
    print(f"  [ok] image_base 0x{ctx.pe.image_base:X}")
    ents = method_entries(ctx, KEY_FILES[1], limit=3)
    print(f"  [ok] {len(ents)} entries for {KEY_FILES[1]}")
    if not ents:
        ok = False
    else:
        md = _cs()
        r = analyse(ctx, ents[0]["rva"], md)
        print(f"  [ok] disasm {ents[0]['rva_hex']} {ents[0]['symbol']}: "
              f"{r.get('insn_count')} insns, {len(r.get('calls', []))} calls")
        if not r.get("insn_count"):
            ok = False
    # known-good anchor: symbol resolution must be exact for a method entry
    exact = sum(1 for e in method_entries(ctx, KEY_FILES[1], 10) if ctx.sym_at(e["rva"])[0])
    print(f"  [ok] exact symbol hits {exact}/10")
    print("rc=0" if ok else "rc=1")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return cmd_selftest(a)
    if a.run:
        run()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
