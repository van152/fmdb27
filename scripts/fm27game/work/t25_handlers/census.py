#!/usr/bin/env python3
"""T25 full census of FM27 official in-game editor / action UI handlers.

Phase 1: RTTI enumeration -> vtable -> vfunc[7] gate stub -> real execute impl.
Phase 2: per-impl structural analysis (call targets, global refs, field offsets, string refs).

Read-only static analysis of game_plugin.dll. No live process touched here.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit  # noqa: E402

import capstone  # noqa: E402

OUT = Path(r"<fm27game>/work/t25_handlers")
OUT.mkdir(parents=True, exist_ok=True)

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True

TELEMETRY = 0x041805F0


def demangle_class(mangled: str) -> str:
    s = mangled
    if s.startswith(".?AV"):
        s = s[4:]
    elif s.startswith(".?AU"):
        s = s[4:]
    s = s.split("@@")[0]
    # nested template: ?$NAME@ARGS
    return s


def ns_of(mangled: str) -> str:
    parts = mangled.split("@")
    # last non-empty before game_plugin
    parts = [p for p in parts if p]
    return "/".join(reversed(parts[1:-2])) if len(parts) > 2 else ""


class Analyzer:
    def __init__(self, tk: PluginToolkit):
        self.tk = tk
        self._func_cache = {}

    def insns(self, rva: int, max_insns: int = 4000):
        if rva in self._func_cache:
            return self._func_cache[rva]
        fn = self.tk.find_func(rva)
        if fn is None:
            self._func_cache[rva] = ([], None)
            return [], None
        beg, end = fn
        size = end - beg
        if size <= 0 or size > 0x40000:
            self._func_cache[rva] = ([], fn)
            return [], fn
        code = self.tk.read_rva(beg, size)
        out = list(md.disasm(code, self.tk.image_base + beg))
        self._func_cache[rva] = (out, fn)
        return out, fn

    def calls_of(self, rva: int):
        out, fn = self.insns(rva)
        res = []
        for ins in out:
            if ins.mnemonic == "call" and ins.op_str.startswith("0x"):
                try:
                    t = int(ins.op_str, 16) - self.tk.image_base
                except ValueError:
                    continue
                res.append((ins.address - self.tk.image_base, t))
        return res

    def globals_of(self, rva: int):
        out, fn = self.insns(rva)
        res = []
        for ins in out:
            if "rip" not in ins.op_str:
                continue
            m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
            if not m:
                continue
            sign = 1 if m.group(1) == "+" else -1
            disp = int(m.group(2), 16) * sign
            trva = (ins.address + ins.size + disp) - self.tk.image_base
            res.append({"insn_rva": hex(ins.address - self.tk.image_base), "target_rva": trva,
                        "text": f"{ins.mnemonic} {ins.op_str}",
                        "ann": self.tk.annotate_rip(trva)})
        return res

    def struct_offsets(self, rva: int):
        """Collect displacement accesses on registers (field offsets) with instruction context."""
        out, fn = self.insns(rva)
        res = []
        for ins in out:
            for op in ins.operands:
                if op.type != capstone.x86.X86_OP_MEM:
                    continue
                mem = op.mem
                if mem.base == capstone.x86.X86_REG_RIP or mem.base == 0:
                    continue
                if mem.disp == 0:
                    continue
                base = ins.reg_name(mem.base) if mem.base else "?"
                idx = ins.reg_name(mem.index) if mem.index else ""
                sz = {1: "u8", 2: "u16", 4: "u32", 8: "u64"}.get(op.size, f"s{op.size}")
                res.append({
                    "insn_rva": hex(ins.address - self.tk.image_base),
                    "base": base,
                    "index": idx,
                    "disp": mem.disp,
                    "size": op.size,
                    "kind": sz,
                    "access": "w" if ins.operands[0].type == capstone.x86.X86_OP_MEM and ins.operands[0].mem.disp == mem.disp and ins.operands[0].mem.base == mem.base else "r",
                    "text": f"{ins.mnemonic} {ins.op_str}",
                })
        return res


def look_like_ctor_of_action(mangled_names):
    pass


def main():
    tk = PluginToolkit()
    an = Analyzer(tk)
    names = tk.get_all_rtti()
    print(f"RTTI total: {len(names)}")

    pat = re.compile(r"(UI_HANDLER|EDITOR|_ACTION@|_ACTION_UI|ACTION@game_plugin)", re.I)
    cand = [n for n in names if pat.search(n)]
    print(f"candidates: {len(cand)}")

    catalog = []
    unresolved = []
    for i, n in enumerate(cand):
        td, vts = tk.resolve_vtable(n, 32)
        rec = {
            "mangled": n,
            "class": demangle_class(n),
            "namespace": ns_of(n),
            "td_rva": td,
            "vtables": vts,
        }
        if not vts:
            unresolved.append(rec)
        else:
            v = vts[0]
            vf = v["vfuncs"]
            rec["vtable_rva"] = v["vt_rva"]
            rec["vfunc_count"] = len(vf)
            rec["execute_gate"] = vf[7] if len(vf) > 7 else None
            catalog.append(rec)
        if (i + 1) % 100 == 0:
            print(f"  resolved {i+1}/{len(cand)}", flush=True)

    print(f"resolved {len(catalog)} / unresolved {len(unresolved)}")

    # Phase 2: resolve gate stubs -> action id + real impl
    for rec in catalog:
        gate = rec.get("execute_gate")
        if not gate:
            continue
        g = int(gate, 16)
        cmps = []
        calls = an.calls_of(g)
        out, fn = an.insns(g)
        for ins in out:
            if ins.mnemonic == "cmp" and "0x" in ins.op_str:
                cmps.append(ins.op_str)
        rec["gate_cmps"] = cmps[:4]
        rec["gate_calls"] = [{"site": hex(s), "target": hex(t)} for s, t in calls]
        impls = [t for s, t in calls if t not in (0x00001080, 0x04997CF0)]
        rec["impl"] = hex(impls[0]) if impls else None
        # action id from cmp edx, imm
        aid = None
        for ins in out:
            if ins.mnemonic == "cmp" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_REG:
                if ins.reg_name(ins.operands[0].reg) in ("edx", "rdx", "dx", "dl") and ins.operands[1].type == capstone.x86.X86_OP_IMM:
                    aid = ins.operands[1].imm
                    break
        rec["action_id"] = aid

    (OUT / "catalog_phase1.json").write_text(json.dumps({"resolved": catalog, "unresolved": unresolved}, indent=2), encoding="utf-8")
    print("wrote catalog_phase1.json")

    # impl -> handler classes map
    by_impl = {}
    for rec in catalog:
        im = rec.get("impl")
        if im:
            by_impl.setdefault(im, []).append(rec["class"])
    print(f"distinct impls: {len(by_impl)}")

    # Phase 3: analyze each impl
    impls = {}
    for im, classes in sorted(by_impl.items(), key=lambda kv: -len(kv[1])):
        rva = int(im, 16)
        fn = tk.find_func(rva)
        calls = an.calls_of(rva)
        gl = an.globals_of(rva)
        offs = an.struct_offsets(rva)
        # dedupe offsets
        seen = {}
        for o in offs:
            k = (o["base"], o["disp"], o["size"])
            if k in seen:
                continue
            seen[k] = o
        telemetry = any(t == TELEMETRY for s, t in calls)
        impls[im] = {
            "rva": im,
            "size": hex(fn[1] - fn[0]) if fn else None,
            "handlers": classes,
            "n_handlers": len(classes),
            "calls_telemetry": telemetry,
            "callees": sorted({hex(t) for s, t in calls}),
            "globals": gl[:80],
            "fields": list(seen.values())[:200],
        }
    (OUT / "impls_phase2.json").write_text(json.dumps(impls, indent=2), encoding="utf-8")
    print("wrote impls_phase2.json")
    print(f"impls calling telemetry: {sum(1 for v in impls.values() if v['calls_telemetry'])}")
    tk.close()


if __name__ == "__main__":
    main()
