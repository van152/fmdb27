"""Decompile editor.exe functions that reference hidden test-rule strings.

Opens the existing ida/editor.i64 (built for editor.exe; .reloc code already
mapped), decompiles the functions containing the supplied VAs and writes the
pseudo-code into reports/editor_gen/validation_v4/decomp/. Never launches the
game; output stays in the workspace.

Usage (Git Bash):
  IDADIR='/c/Program Files/IDA Professional 9.4' \
  PYTHONPATH='/c/Program Files/IDA Professional 9.4/idalib/python' \
  python -u scripts/ida_editor_rules.py 0x140f98d48 0x1414eb6c3 ...
"""
import json
import sys
import traceback
from pathlib import Path

import idapro

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "ida" / "editor.i64"
OUT = ROOT / "reports" / "editor_gen" / "validation_v4" / "decomp"
OUT.mkdir(parents=True, exist_ok=True)

print("Opening", DB, flush=True)
idapro.enable_console_messages(True)
rc = idapro.open_database(str(DB), False)
if rc:
    raise SystemExit(f"could not open {DB}: {rc}")

import ida_auto
import ida_funcs
import ida_hexrays
import ida_ua
import idautils

hexrays_ok = ida_hexrays.init_hexrays_plugin()
print("Hex-Rays available", hexrays_ok, flush=True)

vas = [int(v, 16) for v in sys.argv[1:]]
results = {}
for va in vas:
    try:
        func = ida_funcs.get_func(va)
        if func is None:
            # create instructions backwards/forwards and try to form a function
            start = va
            for _ in range(0x400):
                if ida_ua.create_insn(start):
                    break
                start -= 1
            ida_auto.enable_auto(True)
            ida_auto.plan_and_wait(start, va + 0x200)
            ida_auto.enable_auto(False)
            func = ida_funcs.get_func(start)
            if func is None:
                ida_funcs.add_func(start, None)
                func = ida_funcs.get_func(start)
        if func is None:
            results[f"{va:x}"] = {"error": "no function"}
            continue
        start = func.start_ea
        end = func.end_ea
        text = None
        if hexrays_ok:
            try:
                cfunc = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
                text = str(cfunc) if cfunc else None
            except Exception:
                text = traceback.format_exc()
        xrefs = [hex(x.frm) for x in idautils.XrefsTo(start, 0)][:40]
        out = OUT / f"function_{start:x}.c"
        if text:
            out.write_text(text, encoding="utf-8")
        results[f"{va:x}"] = {
            "function_start": hex(start),
            "function_end": hex(end),
            "decompiled": bool(text and not text.startswith("Traceback")),
            "output": str(out.relative_to(ROOT)) if text else None,
            "callers_sample": xrefs,
        }
        print(f"{va:#x} -> func {start:#x}-{end:#x} decompiled={bool(text)}", flush=True)
    except Exception:
        results[f"{va:x}"] = {"error": traceback.format_exc()}
        print("ERROR", hex(va), traceback.format_exc(), flush=True)

idapro.close_database(True)
(OUT / "decomp_index.json").write_text(json.dumps(results, indent=1), encoding="utf8")
print("Saved index", flush=True)
