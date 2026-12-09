#!/usr/bin/env python3
"""Read-only IDA trace for db_change opcode/lsop dispatch in editor.exe."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDA_HOME = Path(r"<ida-root> Professional 9.4")
os.environ["IDADIR"] = str(IDA_HOME)
sys.path.insert(0, str(IDA_HOME / "idalib" / "python"))

import idapro
import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_ua
import idautils
import idc

DB = ROOT / "ida" / "editor_merge_v2.i64"
OUT = ROOT / "reports" / "editor_gen" / "lsop_evidence"
TARGETS = {
    0x1418D64AE: "Old stadium snapshot mismatch",
    0x14190E157: "Invalid change type",
    0x141919356: "unique id should not already be stored",
}
FOURCCS = {
    "ADDR": (int.from_bytes(b"ADDR", "big"), int.from_bytes(b"ADDR", "little")),
    "COPY": (int.from_bytes(b"COPY", "big"), int.from_bytes(b"COPY", "little")),
    "DELE": (int.from_bytes(b"DELE", "big"), int.from_bytes(b"DELE", "little")),
    "lsop": (int.from_bytes(b"lsop", "big"), int.from_bytes(b"lsop", "little")),
}


def func_owner(ea: int):
    fn = ida_funcs.get_func(ea)
    if not fn:
        return None
    return {"start": hex(fn.start_ea), "end": hex(fn.end_ea), "name": ida_funcs.get_func_name(fn.start_ea)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    idapro.enable_console_messages(True)
    rc = idapro.open_database(str(DB), False)
    if rc:
        raise RuntimeError(f"open_database failed: {rc}")
    ida_auto.auto_wait()
    result = {"database": str(DB), "strings": [], "windows": [], "fourcc_immediate_hits": [],
              "lsop_immediate_hits": []}
    for address, text in TARGETS.items():
        refs = []
        for x in idautils.XrefsTo(address):
            refs.append({"from": hex(x.frm), "function": func_owner(x.frm),
                         "disasm": idc.generate_disasm_line(x.frm, 0) or ""})
        result["strings"].append({"va": hex(address), "text": text, "refs": refs})
    for target in (0x1414EB608, 0x1414EB5F0, 0x1414E90B0, 0x1414EC1D0,
                   0x141430FBF, 0x140FE2A5B, 0x140FE2ABE, 0x140FE2B50, 0x140FE2E45):
        radius = 0x40
        lo = max(0x140000000, target - radius)
        hi = target + (0x500 if target == 0x1414EB608 else radius)
        lines = []
        for ea in idautils.Heads(lo, hi):
            if ida_bytes.is_code(ida_bytes.get_flags(ea)):
                lines.append({"va": hex(ea), "disasm": idc.generate_disasm_line(ea, 0) or ""})
        result["windows"].append({"start": hex(lo), "end": hex(hi), "lines": lines})
    opcode_values = {v for op in ("ADDR", "COPY", "DELE") for v in FOURCCS[op]}
    lsop_value = FOURCCS["lsop"][0]
    immediate_values = set(opcode_values) | {lsop_value, 0x1FF, 0x76C, 0x76C0001}
    for fva in idautils.Functions():
        fn = ida_funcs.get_func(fva)
        if not fn:
            continue
        hits = []
        lsop_hits = []
        for ea in idautils.FuncItems(fva):
            insn = ida_ua.insn_t()
            if not ida_ua.decode_insn(insn, ea):
                continue
            for i, op in enumerate(insn.ops):
                if op.type == ida_ua.o_void:
                    break
                if op.type == ida_ua.o_imm and int(op.value) in immediate_values:
                    hit = {"va": hex(ea), "operand": i, "value": hex(int(op.value)),
                           "disasm": idc.generate_disasm_line(ea, 0) or ""}
                    hits.append(hit)
                    if int(op.value) == lsop_value:
                        lsop_hits.append(hit)
        opcode_hits = [hit for hit in hits if int(hit["value"], 16) in opcode_values]
        if opcode_hits:
            result["fourcc_immediate_hits"].append({"function": func_owner(fva), "hits": opcode_hits})
        if lsop_hits:
            result["lsop_immediate_hits"].append({"function": func_owner(fva), "hits": lsop_hits})
    (OUT / "ida_opcode_trace.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for row in result["strings"]:
        print(hex(int(row["va"], 16)), row["text"][:180], "refs", json.dumps(row["refs"], ensure_ascii=False))
    print("immediate-hit functions", len(result["fourcc_immediate_hits"]), "output", OUT / "ida_opcode_trace.json")
    idapro.close_database(False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
