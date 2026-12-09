#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B-2 - disassemble the FM.GamePlugin managed -> native bridge.

Focus: FM_GamePlugin_IGamePlugin_* in FM.GamePlugin.AutogenBindings.cs and
GameInteropSubsystem.SendEvent / SendSicoreEvent.  We want the exact
instruction that leaves managed code (indirect call through an
`i_game_plugin` vtable / function-pointer slot) and the field offsets used.

Offline, read-only.  No attach, no breakpoints, no process writes.

  python scripts/t24b_bridge.py --selftest
  python scripts/t24b_bridge.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from bisect import bisect_left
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

NO = 0xFFFFFFFF


def _cs():
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    return md


class Ctx:
    def __init__(self):
        from il2cpp_v39 import MetadataV39, PEImage
        from usym_parser import USymParser

        self.md = MetadataV39(MDAT)
        self.names = self.md.methods()
        self.u = USymParser(USYM, method_names=self.names)
        self.pe = PEImage(ASM)
        self.blob = self.pe.data
        self.a = self.u.addresses
        self.own = self.md.method_owner()
        self.tn = {
            int(t["index"]): f"{t['namespace']}.{t['name']}".lstrip(".")
            for t in self.md.types()
        }
        self._c = {}

    def exact(self, rva):
        a = self.a
        i = bisect_left(a, rva)
        if i < len(a) and a[i] == rva:
            mi = self.u.method_indices[i]
            return (
                self.names[mi] if 0 <= mi < len(self.names) else "",
                self.tn.get(self.own.get(mi, -1), ""),
            )
        return "", ""

    def near(self, rva):
        a = self.a
        i = bisect_left(a, rva)
        if i == 0:
            return "", "", -1
        i -= 1
        mi = self.u.method_indices[i]
        return (
            self.names[mi] if 0 <= mi < len(self.names) else "",
            self.tn.get(self.own.get(mi, -1), ""),
            rva - a[i],
        )

    def read(self, rva, n):
        o = self.pe.rva_to_offset(rva)
        return (self.blob[o : o + n] if o is not None else None), o

    def qword_at_rva(self, rva):
        o = self.pe.rva_to_offset(rva)
        if o is None or o + 8 > len(self.blob):
            return None
        return int.from_bytes(self.blob[o : o + 8], "little")

    def entries_for_method(self, mi, limit=None):
        """Top-level entry RVAs recorded for a metadata method index."""
        out = []
        for i in range(len(self.a)):
            if self.u.method_indices[i] == mi and self.u.parents[i] == NO:
                out.append(self.a[i])
        see = set()
        uniq = []
        for r in out:
            if r in see:
                continue
            see.add(r)
            uniq.append(r)
        uniq.sort()
        return uniq[:limit] if limit else uniq


def disasm(ctx, entry, max_insn=200):
    data, off = ctx.read(entry, max_insn * 15)
    if data is None:
        return None
    md = _cs()
    insns = []
    for ins in md.disasm(data, entry):
        insns.append(ins)
        if len(insns) >= max_insn:
            break
        if ins.mnemonic in ("ret", "retn"):
            break
        if ins.mnemonic == "int3":
            break
    return insns


def examine(ctx, entry):
    insns = disasm(ctx, entry)
    if not insns:
        return {"rva": entry, "error": "no disasm"}
    sym, typ = ctx.exact(entry)
    calls, indirect, memops, ripdata = [], [], [], []
    for ins in insns:
        m, os_ = ins.mnemonic, ins.op_str
        if m == "call":
            o0 = ins.operands[0]
            if o0.type == 2:
                s2, t2 = ctx.exact(o0.imm)
                near = None if s2 else (lambda r: {"symbol": r[0], "type": r[1], "delta": r[2]})(ctx.near(o0.imm))
                calls.append({"rva": f"0x{o0.imm:X}", "symbol": s2, "type": t2,
                              "nearest": near, "text": f"{m} {os_}"})
            else:
                indirect.append({"insn": f"0x{ins.address:X}", "text": f"{m} {os_}"})
        for o in ins.operands:
            if o.type == 3:
                mem = o.mem
                base = ins.reg_name(mem.base) if mem.base else ""
                if base == "rip":
                    tgt = ins.address + ins.size + mem.disp
                    q = ctx.qword_at_rva(tgt)
                    ripdata.append({
                        "insn": f"0x{ins.address:X}",
                        "target_rva": f"0x{tgt:X}",
                        "qword": f"0x{q:016X}" if q is not None else None,
                        "symbol": ctx.exact(tgt)[0] or "",
                        "text": f"{m} {os_}",
                    })
                elif base:
                    memops.append({"insn": f"0x{ins.address:X}", "base": base,
                                   "disp": f"0x{mem.disp & 0xFFFFFFFFFFFFFFFF:X}",
                                   "text": f"{m} {os_}"})
    return {
        "rva": entry,
        "rva_hex": f"0x{entry:X}",
        "symbol": sym,
        "declaring_type": typ,
        "insn_count": len(insns),
        "calls": calls,
        "indirect_calls": indirect,
        "mem_ops": memops,
        "rip_data": ripdata,
        "disasm": [f"{i.address:08X}  {i.mnemonic}\t{i.op_str}" for i in insns],
    }


TARGETS = [
    (117644, "FM_GamePlugin_IGamePlugin_GetInstance"),
    (117645, "FM_GamePlugin_IGamePlugin_Initialise"),
    (117651, "FM_GamePlugin_IGamePlugin_SendEvent"),
    (117653, "FM_GamePlugin_IGamePlugin_SendSicoreEvent"),
    (117655, "FM_GamePlugin_IGamePlugin_OpenChannels"),
    (117657, "FM_GamePlugin_IGamePlugin_PerformChannelActions"),
    (117659, "FM_GamePlugin_IGamePlugin_UpdateChannelData"),
    (117307, "GameInteropSubsystem.SendEvent"),
    (117308, "GameInteropSubsystem.SendSicoreEvent"),
]


def run():
    ctx = Ctx()
    doc = {
        "method": (
            "capstone x86-64 over GameAssembly.dll; bridge methods located by metadata "
            "method_index of FM_GamePlugin_IGamePlugin_NativeWrapper / GameInteropSubsystem, "
            "entry RVAs from il2cpp.usym top-level records; rip-relative qwords resolved to "
            "file bytes to expose the native function-pointer slot."
        ),
        "methods": [],
    }
    for mi, label in TARGETS:
        ents = ctx.entries_for_method(mi)
        rec = {"method_index": mi, "label": label, "entries": [f"0x{e:X}" for e in ents],
               "analyses": []}
        for e in ents[:3]:
            rec["analyses"].append(examine(ctx, e))
        doc["methods"].append(rec)
        print(f"{label}: {len(ents)} entries", flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "bridge_disasm.json"
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {p} ({p.stat().st_size} bytes)")
    return doc


def cmd_selftest(args):
    ctx = Ctx()
    ents = ctx.entries_for_method(117651)
    print(f"  [ok] SendEvent entries: {[hex(e) for e in ents]}")
    if not ents:
        print("rc=1")
        return 1
    r = examine(ctx, ents[0])
    print(f"  [ok] insns={r['insn_count']} indirect={len(r['indirect_calls'])} "
          f"ripdata={len(r['rip_data'])}")
    print("rc=0")
    return 0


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
