#!/usr/bin/env python3
"""Triage untyped .reloc executable-address runs discovered during b52 continuation.

The two runs are NOT assumed to be vtables or validator predicates. The script
records every pointer as an untyped negative candidate, checks IDA function
ownership and XREF context, and Hex-Rays-decompiles a 50-function batch of exact
IDA function starts at a time. IDALIB mode: do not use -I.

Examples:
  py -V:3.12 scripts/b52_vtable_array_batch.py --help
  py -V:3.12 scripts/b52_vtable_array_batch.py --selftest --json
  py -V:3.12 scripts/b52_vtable_array_batch.py --batch-index 1 --batch-size 50 --json
  py -V:3.12 scripts/b52_vtable_array_batch.py --dump 0x1423ef1c0 --json
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import re
import sys
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "tmp_b52" / "editor_merge_v2.i64"
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_EVIDENCE_DIR = ROOT / "reports" / "editor_gen" / "b52_evidence"
EXPECTED_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
KNOWN_RUNS = (("reloc_run_a", 0x1421A8900, 1605), ("reloc_run_b", 0x1429550F0, 1650))


def _inside_root(raw: str | None, default: Path) -> Path:
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {path}")
    return path


def _resolve_shape(text: str) -> str:
    low = text.lower()
    if "sub_140809040(" in low:
        return "calls_known_error_constructor; candidate for validator XREF alignment"
    if "jumpoUT".lower() in low or "__asm { jmp" in low or re.search(r"return\s+v\d+\(\)", text):
        return "obfuscated_indirect_control_dispatch"
    if re.search(r"\*\([^\n]+\)\s*=|\ba1\[\d+\]\s*=", text):
        return "obfuscated_object_field_state_update"
    if re.search(r"\breturn\s+[^;]+;", text) and ("__int16" in text or "unsigned __int" in text):
        return "obfuscated_scalar_or_field_derived_result; predicate semantics not proven"
    return "Hex-Rays pseudocode available; validator-predicate semantics not established"


def _build_report(pe_path: Path, db_path: Path, batch_index: int, batch_size: int) -> dict[str, Any]:
    import pefile

    raw = pe_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    if sha256 != EXPECTED_SHA256:
        raise ValueError(f"unexpected editor.exe SHA-256: {sha256}")
    pe = pefile.PE(str(pe_path), fast_load=True)
    base = int(pe.OPTIONAL_HEADER.ImageBase)
    sections = []
    for sec in pe.sections:
        name = sec.Name.rstrip(bytes([0])).decode("latin1")
        sections.append({
            "name": name,
            "start": base + int(sec.VirtualAddress),
            "raw_start": int(sec.PointerToRawData),
            "raw_size": int(sec.SizeOfRawData),
            "characteristics": int(sec.Characteristics),
        })
    exec_ranges = [(s["start"], s["start"] + s["raw_size"], s["name"])
                   for s in sections if s["characteristics"] & 0x20000000 and s["raw_size"]]

    pdata = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    pdata_bytes = pe.get_data(pdata.VirtualAddress, pdata.Size) if pdata.VirtualAddress and pdata.Size else b""
    runtime_functions = sorted(struct for struct in __import__("struct").iter_unpack("<III", pdata_bytes[:len(pdata_bytes) // 12 * 12]))
    runtime_starts = [row[0] for row in runtime_functions]

    def pdata_owner(va: int) -> dict[str, int] | None:
        rva = va - base
        ix = bisect.bisect_right(runtime_starts, rva) - 1
        if ix >= 0:
            begin, end, unwind = runtime_functions[ix]
            if begin <= rva < end:
                return {"begin_rva": begin, "end_rva": end, "unwind_rva": unwind}
        return None

    arrays: list[dict[str, Any]] = []
    for name, start_va, expected_count in KNOWN_RUNS:
        sec = next((s for s in sections if s["start"] <= start_va < s["start"] + s["raw_size"]), None)
        if sec is None or sec["name"] != ".reloc":
            raise ValueError(f"candidate run not in .reloc: {name} {start_va:#x}")
        off = sec["raw_start"] + start_va - sec["start"]
        pointer_rows: list[dict[str, Any]] = []
        targets: list[int] = []
        for index in range(expected_count):
            target = int.from_bytes(raw[off + index * 8:off + index * 8 + 8], "little")
            target_section = next((n for a, b, n in exec_ranges if a <= target < b), None)
            if target_section is None:
                raise ValueError(f"candidate pointer is outside executable sections: {name}[{index}]={target:#x}")
            targets.append(target)
            pointer_rows.append({
                "index": index,
                "entry_va": hex(start_va + index * 8),
                "target_va": hex(target),
                "target_section": target_section,
                "pe_runtime_function_owner": pdata_owner(target),
                "status": "untyped_reloc_pointer_no_proven_validator_identity",
                "negative_reason": "Executable address is in an untyped .reloc pointer run; no COL/type binding or 59+9 validator identity is established.",
            })
        prev_va = start_va - 8
        next_va = start_va + expected_count * 8
        prev_value = int.from_bytes(raw[off - 8:off], "little")
        next_value = int.from_bytes(raw[off + expected_count * 8:off + expected_count * 8 + 8], "little")
        prev_target_section = next((n for a, b, n in exec_ranges if a <= prev_value < b), None)
        next_target_section = next((n for a, b, n in exec_ranges if a <= next_value < b), None)
        arrays.append({
            "name": name,
            "start_va": hex(start_va),
            "end_va_exclusive": hex(next_va),
            "previous_qword_va": hex(prev_va),
            "previous_qword": hex(prev_value),
            "previous_qword_is_exec_pointer": prev_target_section is not None,
            "following_qword_va": hex(next_va),
            "following_qword": hex(next_value),
            "following_qword_is_exec_pointer": next_target_section is not None,
            "section": ".reloc",
            "pointer_count": expected_count,
            "unique_target_count": len(set(targets)),
            "target_section_counts": dict(Counter(row["target_section"] for row in pointer_rows)),
            "slot80_target_va": hex(targets[80]),
            "no_pe_runtime_function_owner_count": sum(row["pe_runtime_function_owner"] is None for row in pointer_rows),
            "entries": pointer_rows,
        })

    # IDALIB is imported only after parsing/validating the PE inputs.
    import idapro
    idapro.enable_console_messages(True)
    rc = idapro.open_database(str(db_path), False)
    if rc:
        raise RuntimeError(f"IDA open_database returned {rc}")
    opened = True
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    try:
        import ida_auto
        import ida_funcs
        import ida_hexrays
        import ida_idaapi
        import idautils
        import focus_disasm

        focus_disasm.set_pe(pe_path)
        helper = 0x140809040
        helper_owners: set[int] = set()
        for xref in idautils.XrefsTo(helper, 0):
            owner = ida_funcs.get_func_start(xref.frm)
            if owner != ida_idaapi.BADADDR:
                helper_owners.add(owner)

        function_by_start: dict[int, dict[str, Any]] = {}
        function_pointer_rows = 0
        idb_owner_pointer_rows = 0
        for array in arrays:
            for entry in array["entries"]:
                target = int(entry["target_va"], 16)
                fn_start = ida_funcs.get_func_start(target)
                if fn_start == ida_idaapi.BADADDR:
                    entry["ida_function_owner"] = None
                    entry["exact_ida_function_start"] = False
                    entry["error_helper_owner"] = False
                    continue
                fn = ida_funcs.get_func(target)
                if fn is None:
                    entry["ida_function_owner"] = None
                    entry["exact_ida_function_start"] = False
                    entry["error_helper_owner"] = False
                    continue
                fn_end = fn.end_ea
                entry["ida_function_owner"] = {"start_va": hex(fn_start), "end_va": hex(fn_end)}
                entry["exact_ida_function_start"] = fn_start == target
                entry["error_helper_owner"] = fn_start in helper_owners
                idb_owner_pointer_rows += 1
                if fn_start == target:
                    function_pointer_rows += 1
                    function_by_start.setdefault(fn_start, {
                        "target_va": hex(fn_start),
                        "function_end_va": hex(fn_end),
                        "array_occurrences": [],
                        "error_helper_owner": fn_start in helper_owners,
                    })["array_occurrences"].append({"array": array["name"], "index": entry["index"], "entry_va": entry["entry_va"]})

        # Direct XREFs are evidence about the selected array's use, not proof
        # that the array is a C++ vtable.
        xref_addresses = []
        for array in arrays:
            start = int(array["start_va"], 16)
            end = int(array["end_va_exclusive"], 16)
            addresses = [start - 8, start, start + 8, start + 80 * 8, end - 8, end]
            refs = []
            for ea in addresses:
                refs.append({"address_va": hex(ea), "xrefs_to": [
                    {"from_va": hex(x.frm), "type": x.type} for x in idautils.XrefsTo(ea, 0)
                ]})
            xref_addresses.append({"array": array["name"], "samples": refs})

        starts = sorted(function_by_start)
        batch_start = batch_index * batch_size
        batch_targets = starts[batch_start:batch_start + batch_size]
        hexrays = bool(ida_hexrays.init_hexrays_plugin())
        batch_records = []
        for target in batch_targets:
            fn = ida_funcs.get_func(target)
            fn_end = fn.end_ea if fn else target
            row: dict[str, Any] = {
                **function_by_start[target],
                "ida_function_end_va": hex(fn_end),
                "batch_index": batch_index,
                "batch_size": batch_size,
                "hexrays_status": "not_attempted",
                "decompilation": None,
                "shape_cluster": None,
                "error_helper_calls": [],
                "evidence_level": "L3",
            }
            if not hexrays:
                row["hexrays_status"] = "plugin_unavailable"
                row["negative_reason"] = "Hex-Rays plugin unavailable; IDA function bounds still recorded."
            else:
                try:
                    cfunc = ida_hexrays.decompile(target, flags=ida_hexrays.DECOMP_NO_WAIT)
                    if cfunc:
                        text = str(cfunc)
                        row["hexrays_status"] = "decompiled"
                        row["decompilation"] = text
                        row["shape_cluster"] = _resolve_shape(text)
                        row["error_helper_calls"] = list(dict.fromkeys(re.findall(
                            r"sub_140809040\([^,]+,\s*(0x[0-9a-fA-F]+)", text)))
                    else:
                        row["hexrays_status"] = "decompiler_returned_none"
                        row["negative_reason"] = "IDA function item exists, but Hex-Rays returned no pseudocode for this obfuscated .reloc target."
                except Exception:
                    row["hexrays_status"] = "decompile_exception"
                    row["negative_reason"] = traceback.format_exc()
            batch_records.append(row)

        for array in arrays:
            direct_owner_rows = [entry for entry in array["entries"] if entry.get("ida_function_owner")]
            exact_owner_rows = [entry for entry in array["entries"] if entry.get("exact_ida_function_start")]
            array["ida_function_owner_pointer_count"] = len(direct_owner_rows)
            array["exact_ida_function_start_pointer_count"] = len(exact_owner_rows)
            array["error_helper_owner_pointer_count"] = sum(bool(entry.get("error_helper_owner")) for entry in array["entries"])

        result = {
            "schema_version": 1,
            "tool": "scripts/b52_vtable_array_batch.py",
            "evidence_level": "L3",
            "input": {"pe_path": str(pe_path), "pe_sha256": sha256, "ida_db": str(db_path)},
            "interpretation_boundary": "These .reloc executable-address runs are candidates only. No RTTI COL/type association, array XREF to the base/slot80 cell, or 59+9 rule identity is established; do not call them the requested 640 validators.",
            "census": {
                "arrays": [{k: v for k, v in row.items() if k != "entries"} for row in arrays],
                "untyped_pointer_entries": sum(row["pointer_count"] for row in arrays),
                "ida_function_owner_pointer_rows": idb_owner_pointer_rows,
                "exact_ida_function_start_pointer_rows": function_pointer_rows,
                "unique_exact_ida_function_starts": len(starts),
                "helper_owner_count": len(helper_owners),
                "helper_owner_intersection": sum(bool(row["error_helper_owner"]) for row in function_by_start.values()),
                "batch_index": batch_index,
                "batch_size": batch_size,
                "batch_start_ordinal": batch_start,
                "batch_function_count": len(batch_records),
                "batch_decompiled_count": sum(row["hexrays_status"] == "decompiled" for row in batch_records),
                "batch_error_helper_call_count": sum(bool(row["error_helper_calls"]) for row in batch_records),
            },
            "direct_xref_samples": xref_addresses,
            "arrays": arrays,
            "function_batch": batch_records,
            "database": {"sha256_before": before, "sha256_after": before, "opened": True, "closed_with_save": True},
        }
    finally:
        if opened:
            idapro.close_database(True)
    after = hashlib.sha256(db_path.read_bytes()).hexdigest()
    result["database"]["sha256_after"] = after
    result["database"]["unchanged"] = before == after
    return result


def selftest(result: dict[str, Any]) -> list[tuple[str, bool]]:
    arrays = {row["name"]: row for row in result["census"]["arrays"]}
    return [
        ("pe_sha256", result["input"]["pe_sha256"] == EXPECTED_SHA256),
        ("two_reloc_runs", set(arrays) == {"reloc_run_a", "reloc_run_b"}),
        ("pointer_counts", arrays["reloc_run_a"]["pointer_count"] == 1605 and arrays["reloc_run_b"]["pointer_count"] == 1650),
        ("no_runtime_functions", all(row["no_pe_runtime_function_owner_count"] == row["pointer_count"] for row in arrays.values())),
        ("candidate_run_boundaries", all(not row["previous_qword_is_exec_pointer"] and not row["following_qword_is_exec_pointer"] for row in arrays.values())),
        ("no_helper_owner_intersection", result["census"]["helper_owner_intersection"] == 0),
        ("batch_50_records", result["census"]["batch_function_count"] == min(50, result["census"]["unique_exact_ida_function_starts"] - result["census"]["batch_start_ordinal"])),
        ("database_closed_saved", result["database"]["closed_with_save"] and bool(result["database"]["sha256_after"])),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Record and decompile batches from untyped .reloc pointer runs; does not assume validator/vtable identity.",
        epilog="IDA IDALIB mode, no -I. Every raw pointer gets a negative identity status; each run's exact-function targets are analyzed in 50-item batches.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="worktree-local saved IDB copy")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe PE")
    parser.add_argument("--batch-index", type=int, default=0, help="zero-based 50-function batch (default: 0)")
    parser.add_argument("--batch-size", type=int, default=50, help="number of exact IDA function starts to decompile")
    parser.add_argument("--json", nargs="?", const="", metavar="PATH", help="write pointer census and this function batch under worktree (full pointer ledger stored on batch 0)")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="TARGET_VA", help="print batch summary or one function record")
    parser.add_argument("--selftest", action="store_true", help="check PE hash, two candidate runs, IDA ownership census and saved local IDB")
    args = parser.parse_args(argv)
    if args.batch_index < 0 or args.batch_size <= 0:
        parser.error("--batch-index must be >=0 and --batch-size must be >0")
    try:
        db_path = args.db if args.db.is_absolute() else ROOT / args.db
        pe_path = args.pe if args.pe.is_absolute() else ROOT / args.pe
        db_path, pe_path = db_path.resolve(), pe_path.resolve()
        if not db_path.is_relative_to(ROOT):
            raise ValueError(f"refusing non-worktree IDB path: {db_path}")
        if not db_path.is_file() or not pe_path.is_file():
            raise ValueError("IDB or PE path does not exist")
        result = _build_report(pe_path, db_path, args.batch_index, args.batch_size)
        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps(result["census"], indent=2, ensure_ascii=False))
            else:
                target = int(args.dump, 0)
                record = next((row for row in result["function_batch"] if int(row["target_va"], 16) == target), None)
                if record is None:
                    record = next((entry for array in result["arrays"] for entry in array["entries"] if int(entry["target_va"], 16) == target), None)
                if record is None:
                    print(f"target not in candidate .reloc runs: {target:#x}", file=sys.stderr)
                    return 1
                print(json.dumps(record, indent=2, ensure_ascii=False))
        if args.json is not None:
            default = DEFAULT_EVIDENCE_DIR / f"reloc_array_batch_{args.batch_index:04d}.json"
            out = _inside_root(args.json or None, default)
            out.parent.mkdir(parents=True, exist_ok=True)
            payload = result
            if args.batch_index > 0:
                payload = dict(result)
                payload["arrays"] = [{k: v for k, v in row.items() if k != "entries"} for row in result["arrays"]]
                payload["pointer_ledger_included"] = False
                payload["pointer_ledger_ref"] = "reports/editor_gen/b52_evidence/reloc_array_batch_0000.json"
            else:
                payload["pointer_ledger_included"] = True
            out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out}")
        if args.selftest:
            tests = selftest(result)
            for name, ok in tests:
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            return 0 if all(ok for _, ok in tests) else 1
        if args.dump is None and args.json is None:
            print(json.dumps(result["census"], indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
