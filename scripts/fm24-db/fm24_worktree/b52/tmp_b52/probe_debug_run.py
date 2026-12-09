from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

import idapro
import ida_bytes
import ida_funcs
import ida_hexrays
import idautils
import pefile
import struct

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "tmp_b52" / "editor_merge_v2.i64"
START = 0x1417D6DD0
COUNT = 96
OUT = ROOT / "tmp_b52" / "debug96_probe.json"


def main() -> None:
    rc = idapro.open_database(str(DB), False)
    if rc != 0:
        raise RuntimeError(f"failed to open {DB}: rc={rc}")
    try:
        ida_hexrays.init_hexrays_plugin()
        pe_path = ROOT / "input" / "editor.exe"
        pe = pefile.PE(str(pe_path), fast_load=True)
        raw = pe_path.read_bytes()
        raw_offset = pe.get_offset_from_rva(START - pe.OPTIONAL_HEADER.ImageBase)
        targets = [struct.unpack_from("<Q", raw, raw_offset + i * 8)[0] for i in range(COUNT)]
        unique = sorted(set(targets))
        functions = []
        for target in unique:
            fn = ida_funcs.get_func(target)
            refs = [{"from": hex(x.frm), "type": x.type} for x in idautils.XrefsTo(target, 0)]
            rec = {"target_va": hex(target), "ida_owner_start": hex(fn.start_ea) if fn else None,
                   "ida_owner_end": hex(fn.end_ea) if fn else None, "exact_function_start": bool(fn and fn.start_ea == target),
                   "xrefs_to_target": refs}
            if fn and fn.start_ea == target:
                try:
                    cf = ida_hexrays.decompile(target)
                    rec["hexrays_status"] = "decompiled" if cf else "decompiler_returned_none"
                    rec["decompilation"] = str(cf) if cf else None
                    rec["error_helper_call"] = bool(cf and "sub_140809040" in str(cf))
                except Exception as exc:
                    rec["hexrays_status"] = "decompiler_error"
                    rec["error"] = repr(exc)
            else:
                rec["hexrays_status"] = "no_exact_ida_function_start"
            functions.append(rec)
        selected_cells = [START - 8, START, START + 8, START + 80 * 8, START + (COUNT - 1) * 8, START + COUNT * 8]
        cell_refs = {}
        for ea in selected_cells:
            cell_refs[hex(ea)] = [{"from": hex(x.frm), "type": x.type} for x in idautils.XrefsTo(ea, 0)]
        result = {
            "start_va": hex(START), "end_va_exclusive": hex(START + COUNT * 8), "pointer_count": COUNT,
            "unique_target_count": len(unique), "unique_target_occurrences": dict(Counter(hex(x) for x in targets)),
            "cell_values": [{"index": i, "entry_va": hex(START + i * 8), "target_va": hex(t)} for i, t in enumerate(targets)],
            "selected_cell_xrefs": cell_refs, "functions": functions,
            "census": {"exact_function_starts": sum(bool(r["exact_function_start"]) for r in functions),
                       "decompiled": sum(r["hexrays_status"] == "decompiled" for r in functions),
                       "error_helper_calls": sum(r.get("error_helper_call", False) for r in functions),
                       "functions_with_xrefs": sum(bool(r["xrefs_to_target"]) for r in functions)},
        }
        OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result["census"], indent=2))
        print("selected_cell_xrefs", json.dumps(cell_refs, indent=2))
        print("functions", [(r["target_va"], r["ida_owner_start"], r["exact_function_start"], r["hexrays_status"], len(r["xrefs_to_target"])) for r in functions])
        print("wrote", OUT)
    finally:
        idapro.close_database(True)


if __name__ == "__main__":
    main()
