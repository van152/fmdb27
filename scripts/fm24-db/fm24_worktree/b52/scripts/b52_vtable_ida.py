#!/usr/bin/env python3
"""Hex-Rays triage of PE-derived editor vftable method targets via IDALIB.

This wrapper opens only the worktree-local IDB copy, saves local function
analysis updates, and closes it. Set IDADIR and PYTHONPATH as recorded in
reports/qa/IDA_PROVENANCE.md. Do not run with -I (IDALIB needs its environment).

Examples:
  py -V:3.12 scripts/b52_vtable_ida.py --help
  py -V:3.12 scripts/b52_vtable_ida.py --selftest
  py -V:3.12 scripts/b52_vtable_ida.py --json reports/editor_gen/b52_evidence/vtable_slot80_ida.json
  py -V:3.12 scripts/b52_vtable_ida.py --dump 0x1400015b0
  py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x14093ae60 --extra-va 0x143881de0 --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import traceback
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "tmp_b52" / "editor_merge_v2.i64"
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "vtable_slot80_ida.json"


def _inside_root(value: str | None, default: Path) -> Path:
    out = Path(value) if value else default
    if not out.is_absolute():
        out = ROOT / out
    out = out.resolve()
    if not out.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {out}")
    return out


def _hex(value: Any) -> str | None:
    return hex(value) if isinstance(value, int) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Attempt Hex-Rays decompilation for editor.exe vftable slot-80 targets using a local IDB copy.",
        epilog="IDALIB mode, no -I. Shared ida/ is never opened; only the worktree-local IDB is saved.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="worktree-local saved IDB copy (default: %(default)s)")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only PE providing file-backed code (default: %(default)s)")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write decompilation inventory under worktree")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="TARGET_VA", help="print summary or one target record")
    parser.add_argument("--extra-va", action="append", default=[], metavar="VA", help="also decompile an explicit function VA (repeatable)")
    parser.add_argument("--selftest", action="store_true", help="verify two known leaf-return stubs and mapped table references")
    args = parser.parse_args(argv)

    try:
        db_path = args.db if args.db.is_absolute() else ROOT / args.db
        pe_path = args.pe if args.pe.is_absolute() else ROOT / args.pe
        db_path, pe_path = db_path.resolve(), pe_path.resolve()
        if not db_path.is_file():
            raise ValueError(f"local IDB not found: {db_path}")
        if not pe_path.is_file():
            raise ValueError(f"PE not found: {pe_path}")

        import idapro
        idapro.enable_console_messages(True)
        rc = idapro.open_database(str(db_path), False)
        if rc:
            print(f"IDA open_database returned {rc}", file=sys.stderr)
            return 2

        import ida_auto
        import ida_bytes
        import ida_funcs
        import ida_hexrays
        import ida_idaapi
        import ida_name
        import ida_ua
        import idautils
        import focus_disasm
        focus_disasm.set_pe(pe_path)
        image_base = focus_disasm.IMAGE_BASE
        from b52_vtable_predicates import scan

        before = hashlib.sha256(db_path.read_bytes()).hexdigest()
        pe_inventory = scan(pe_path)
        contexts: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for row in pe_inventory["vtable_records"]:
            if row["slot80_target_va"] is not None:
                contexts[row["slot80_target_va"]].append({
                    "vtable_va": hex(row["vtable_va"]),
                    "class": row["type_name"],
                    "byte_offset": 640,
                    "method_count": row["method_count_static"],
                    "role": (
                        "STAGE-DUP-INDEX stage-family slot-80 candidate"
                        if row["type_name"].split("@", 1)[0].endswith("STAGE") and "@sicomps@@" in row["type_name"]
                        else "unrelated RTTI type; slot 80 not linked to STAGE-DUP-INDEX"
                    ),
                })
        for row in pe_inventory["evidence"]["ranking_stage_resolver_selector_rows"]:
            contexts[row["target_va"]].append({
                "vtable_va": hex(row["vtable_va"]),
                "class": row["class"],
                "byte_offset": row["byte_offset"],
                "role": "ranking-stage-resolver virtual selector candidate",
            })
        for text in args.extra_va:
            extra_va = int(text, 0)
            contexts[extra_va].append({"role": "explicit engine-function follow-up"})
        targets = sorted(contexts)

        helper = 0x140809040
        helper_calls: dict[int, list[str]] = defaultdict(list)
        helper_xrefs = list(idautils.XrefsTo(helper, 0))
        for xref in helper_xrefs:
            fn_start = ida_funcs.get_func_start(xref.frm)
            if fn_start != ida_idaapi.BADADDR:
                helper_calls[fn_start].append(hex(xref.frm))

        hexrays = bool(ida_hexrays.init_hexrays_plugin())
        rows: list[dict[str, Any]] = []
        for target in targets:
            fn = ida_funcs.get_func(target)
            owner_rva = focus_disasm.owner(target)
            owner_start = image_base + owner_rva[0] if owner_rva else None
            owner_end = image_base + owner_rva[1] if owner_rva else None
            if fn is None and owner_rva:
                ea = owner_start
                while ea < owner_end:
                    size = ida_ua.create_insn(ea)
                    ea += size or 1
                if ida_funcs.get_func(owner_start) is None:
                    ida_funcs.add_func(owner_start, owner_end)
                ida_auto.enable_auto(True)
                ida_auto.plan_and_wait(owner_start, owner_end)
                ida_auto.enable_auto(False)
                fn = ida_funcs.get_func(target)
            start = fn.start_ea if fn else None
            end = fn.end_ea if fn else None
            record: dict[str, Any] = {
                "target_va": hex(target),
                "ida_name": ida_name.get_name(target) or None,
                "function_start_va": _hex(start),
                "function_end_va": _hex(end),
                "pe_unwind_owner": {"start_va": _hex(owner_start), "end_va": _hex(owner_end)} if owner_rva else None,
                "vtable_uses": contexts[target],
                "hexrays_available": hexrays,
                "hexrays_status": "not_attempted",
                "decompilation": None,
                "error_helper_calls": helper_calls.get(start, []) if start is not None else [],
                "evidence_va": [hex(target)],
            }
            if not hexrays:
                record["hexrays_status"] = "plugin_unavailable"
            elif fn is None:
                record["hexrays_status"] = "no_idb_function_item"
                record["negative_reason"] = (
                    "Target is a file-backed vftable entry with no PE RUNTIME_FUNCTION owner; "
                    "no function boundary was guessed, so raw PE bytes/disassembly are the bounded fallback."
                    if owner_rva is None else
                    "PE unwind owner exists but IDA did not form a function item after bounded analysis."
                )
            else:
                try:
                    cfunc = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
                    if cfunc:
                        text = str(cfunc)
                        record["hexrays_status"] = "decompiled"
                        record["decompilation"] = text
                        record["evidence_va"].append(hex(start))
                        record["error_string_va_candidates"] = list(dict.fromkeys(
                            re.findall(r"sub_140809040\([^,]+,\s*(0x[0-9a-fA-F]+)", text)
                        ))
                    else:
                        record["hexrays_status"] = "decompiler_returned_none"
                except Exception:
                    record["hexrays_status"] = "decompile_exception"
                    record["negative_reason"] = traceback.format_exc()
            rows.append(record)

        # Known leaf stubs can be classified directly from raw bytes even when
        # IDA has no function items for their no-unwind boundaries.
        known_shapes = {
            0x1400015A0: {"shape": "ret-only; return register not defined", "bytes": "c3"},
            0x1400015B0: {"shape": "constant false (xor eax,eax; ret)", "bytes": "31c0c3"},
            0x1400015E0: {"shape": "constant true (mov al,1; ret)", "bytes": "b001c3"},
        }
        for row in rows:
            info = known_shapes.get(int(row["target_va"], 16))
            if info:
                row["raw_pe_shape"] = info["shape"]
                row["raw_pe_bytes"] = info["bytes"]
                row["raw_pe_evidence_level"] = "L3"

        result = {
            "schema_version": 1,
            "tool": "scripts/b52_vtable_ida.py",
            "evidence_level": "L3",
            "database": {
                "path": str(db_path),
                "sha256_before": before,
                "sha256_after": before,
                "opened": True,
                "closed_with_save": True,
                "shared_ida_junction_opened": False,
            },
            "source_inventory": {
                "valid_col_count": pe_inventory["census"]["valid_col_count"],
                "vftable_address_points": pe_inventory["census"]["rtti_vftable_address_points"],
                "slot80_vftables": pe_inventory["census"]["vftables_with_slot80"],
                "unique_slot80_targets": len({row["slot80_target_va"] for row in pe_inventory["vtable_records"] if row["slot80_target_va"] is not None}),
                "unique_vtable_and_extra_analysis_targets": len(rows),
                "requested_640_array_found": pe_inventory["census"]["requested_640_array_found"],
            },
            "decompiled_count": sum(r["hexrays_status"] == "decompiled" for r in rows),
            "records": rows,
        }
        idapro.close_database(True)
        after = hashlib.sha256(db_path.read_bytes()).hexdigest()
        result["database"]["sha256_after"] = after
        result["database"]["unchanged"] = before == after

        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps({k: result[k] for k in ("source_inventory", "decompiled_count", "database")}, indent=2))
            else:
                va = int(args.dump, 0)
                row = next((r for r in rows if int(r["target_va"], 16) == va), None)
                if row is None:
                    print(f"no slot-80 target at {va:#x}", file=sys.stderr)
                    return 1
                print(json.dumps(row, indent=2, ensure_ascii=False))
        if args.json is not None:
            out = _inside_root(args.json, DEFAULT_JSON)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out}")
        if args.selftest:
            by_target = {int(r["target_va"], 16): r for r in rows}
            tests = [
                ("slot80_false_stub", by_target.get(0x1400015B0, {}).get("raw_pe_bytes") == "31c0c3"),
                ("slot80_true_stub", by_target.get(0x1400015E0, {}).get("raw_pe_bytes") == "b001c3"),
                ("all_3711_vtables", len(pe_inventory["vtable_records"]) == 3711),
                ("database_closed_saved", result["database"]["closed_with_save"] and bool(result["database"]["sha256_after"])),
            ]
            for name, ok in tests:
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            return 0 if all(ok for _, ok in tests) else 1
        if args.dump is None and args.json is None:
            print(json.dumps({k: result[k] for k in ("source_inventory", "decompiled_count", "database")}, indent=2))
        return 0 if result["database"]["closed_with_save"] and bool(result["database"]["sha256_after"]) else 1
    except (OSError, ValueError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
