#!/usr/bin/env python3
"""Batch-triage RTTI vtable methods whose IDA function owner references the generic error helper.

The intersection is only a candidate census: sub_140809040 is also used by UI,
field-editing, parsing, and other non-validator code. A match is not promoted to
a predicate without matching shape/XREF evidence.

IDALIB mode: do not use -I. Only the worktree-local IDB is opened and saved.

Examples:
  py -V:3.12 scripts/b52_vtable_error_helper_batch.py --help
  py -V:3.12 scripts/b52_vtable_error_helper_batch.py --batch-index 0 --selftest --json
  py -V:3.12 scripts/b52_vtable_error_helper_batch.py --batch-index 1 --batch-size 50 --selftest --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "tmp_b52" / "editor_merge_v2.i64"
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_OUTPUT_DIR = ROOT / "reports" / "editor_gen" / "b52_evidence"
DEFAULT_SEED_MAP = ROOT / "reports" / "editor_gen" / "validator_rule_map.json"
EXPECTED_PE_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
ERROR_HELPER = 0x140809040
EXPECTED_VTABLE_COUNT = 3711
EXPECTED_METHOD_ENTRY_COUNT = 62087
EXPECTED_UNIQUE_METHOD_TARGET_COUNT = 11760
EXPECTED_HELPER_OWNER_COUNT = 991
EXPECTED_INTERSECTION_FUNCTION_COUNT = 125
EXPECTED_INTERSECTION_ENTRY_COUNT = 627


def _safe_input(raw: str | None, default: Path) -> Path:
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    # Keep the lexical worktree path so read-only junction inputs remain valid.
    path = Path(os.path.abspath(path))
    if not path.is_relative_to(ROOT):
        raise ValueError(f"input must be named inside worktree: {path}")
    return path


def _safe_output(raw: str | None, default: Path) -> Path:
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {path}")
    return path


def _string_at_va(pe: Any, raw: bytes, va: int) -> str | None:
    try:
        off = pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)
    except Exception:
        return None
    value = raw[off:off + 512].split(b"\0", 1)[0]
    if not value:
        return None
    return value.decode("latin1", "replace")


def _build_inventory(pe_path: Path, db_path: Path, batch_index: int, batch_size: int) -> dict[str, Any]:
    import pefile

    raw = pe_path.read_bytes()
    pe_hash = hashlib.sha256(raw).hexdigest()
    if pe_hash != EXPECTED_PE_SHA256:
        raise ValueError(f"unexpected editor.exe SHA-256: {pe_hash}")
    pe = pefile.PE(data=raw, fast_load=True)
    base = int(pe.OPTIONAL_HEADER.ImageBase)
    sections = [(int(sec.VirtualAddress), int(sec.PointerToRawData), int(sec.SizeOfRawData),
                 max(int(sec.Misc_VirtualSize), int(sec.SizeOfRawData))) for sec in pe.sections]

    def file_offset(va: int) -> int:
        rva = va - base
        for start_rva, raw_start, raw_size, virtual_size in sections:
            if start_rva <= rva < start_rva + virtual_size and rva - start_rva < raw_size:
                return raw_start + rva - start_rva
        raise ValueError(f"vtable cell is not file-backed: {va:#x}")

    # Import IDA only after validating the PE hash and input paths.
    import idapro
    idapro.enable_console_messages(False)
    rc = idapro.open_database(str(db_path), False)
    if rc:
        raise RuntimeError(f"IDA open_database returned {rc}")
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    try:
        import ida_auto
        import ida_funcs
        import ida_hexrays
        import ida_idaapi
        import ida_name
        import idautils
        import focus_disasm
        sys.path.insert(0, str(ROOT / "scripts"))
        from b52_vtable_predicates import scan

        focus_disasm.set_pe(pe_path)
        inventory = scan(pe_path)
        helper_owners: set[int] = set()
        for xref in idautils.XrefsTo(ERROR_HELPER, 0):
            owner = ida_funcs.get_func_start(xref.frm)
            if owner != ida_idaapi.BADADDR:
                helper_owners.add(owner)

        target_owner: dict[int, int | None] = {}
        method_entries: list[dict[str, Any]] = []
        type_counts: Counter[str] = Counter()
        target_occurrences: Counter[int] = Counter()
        method_count = 0
        for table in inventory["vtable_records"]:
            table_va = int(table["vtable_va"])
            for slot in range(int(table["method_count_static"])):
                target = struct.unpack_from("<Q", raw, file_offset(table_va + slot * 8))[0]
                method_count += 1
                target_occurrences[target] += 1
                if target not in target_owner:
                    owner = ida_funcs.get_func_start(target)
                    target_owner[target] = None if owner == ida_idaapi.BADADDR else owner
                owner = target_owner[target]
                if owner not in helper_owners:
                    continue
                type_name = table["type_name"]
                type_counts[type_name] += 1
                method_entries.append({
                    "vtable_va": hex(table_va),
                    "type_name": type_name,
                    "slot": slot,
                    "target_va": hex(target),
                    "ida_function_start_va": hex(owner),
                })

        by_function: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for row in method_entries:
            by_function[int(row["ida_function_start_va"], 16)].append(row)
        functions = sorted(by_function)
        batch_start = batch_index * batch_size
        batch_functions = functions[batch_start:batch_start + batch_size]
        if batch_start >= len(functions):
            raise ValueError(f"batch index {batch_index} starts after {len(functions)} candidate functions")
        if not ida_hexrays.init_hexrays_plugin():
            raise RuntimeError("Hex-Rays plugin unavailable")

        seed_map = json.loads(DEFAULT_SEED_MAP.read_text(encoding="utf-8"))
        seed_va_owners: dict[str, set[int]] = defaultdict(set)
        for candidate in seed_map["static_candidates"]:
            number = candidate["candidate_number"]
            for va in candidate.get("evidence_va_literals", []):
                if isinstance(va, str) and va.lower().startswith("0x"):
                    seed_va_owners[va.lower()].add(number)

        rows = []
        for batch_ordinal, function_va in enumerate(batch_functions, start=batch_start):
            fn = ida_funcs.get_func(function_va)
            status, text = "no_ida_function_item", None
            if fn is not None:
                try:
                    cfunc = ida_hexrays.decompile(function_va, flags=ida_hexrays.DECOMP_NO_WAIT)
                    if cfunc:
                        text, status = str(cfunc), "decompiled"
                    else:
                        status = "decompiler_returned_none"
                except Exception as exc:
                    status, text = "decompile_exception", repr(exc)
            string_vas = list(dict.fromkeys(re.findall(
                r"sub_140809040\([^,]+,\s*(0x[0-9a-fA-F]+)", text or ""
            )))
            matches = []
            for string_va in string_vas:
                candidates = sorted(seed_va_owners.get(string_va.lower(), set()))
                if candidates:
                    matches.append({
                        "error_string_va": string_va,
                        "static_candidate_numbers": candidates,
                        "string_text": _string_at_va(pe, raw, int(string_va, 16)),
                    })
            rows.append({
                "ordinal": batch_ordinal,
                "function_va": hex(function_va),
                "ida_name": ida_name.get_name(function_va) or None,
                "vtable_occurrence_count": len(by_function[function_va]),
                "vtable_occurrences": by_function[function_va],
                "error_helper_owner": True,
                "hexrays_status": status,
                "error_string_va_candidates": [
                    {"va": va, "text": _string_at_va(pe, raw, int(va, 16))} for va in string_vas
                ],
                "static_candidate_string_matches": matches,
                "predicate_identity_established": False,
                "decompilation": text,
            })

        result = {
            "schema_version": 1,
            "tool": "scripts/b52_vtable_error_helper_batch.py",
            "evidence_level": "L3",
            "pe_sha256": pe_hash,
            "batch": {"index": batch_index, "size": batch_size, "start_ordinal": batch_start,
                      "function_count": len(rows), "total_intersection_functions": len(functions)},
            "candidate_census": {
                "rtti_vtable_count": len(inventory["vtable_records"]),
                "vtable_method_entry_count": method_count,
                "unique_vtable_method_target_count": len(target_occurrences),
                "error_helper_va": hex(ERROR_HELPER),
                "unique_error_helper_owner_function_count": len(helper_owners),
                "unique_vtable_method_function_owners_in_helper_set": len(functions),
                "vtable_method_occurrence_count_with_helper_owner": len(method_entries),
                "type_names_with_helper_owner_entries": len(type_counts),
                "top_type_names_by_occurrence": [
                    {"type_name": name, "entry_count": count} for name, count in type_counts.most_common(20)
                ],
                "top_helper_owner_functions_by_vtable_occurrence": [
                    {"function_va": hex(fn), "occurrence_count": len(by_function[fn])}
                    for fn in sorted(by_function, key=lambda value: (-len(by_function[value]), value))[:20]
                ],
            },
            "interpretation_boundary": (
                "This is an error-helper-owner/vtable-method intersection, not a recovered 640-predicate set. "
                "Repeated implementations occur across many UI/panel vtables; helper use alone is not predicate identity. "
                "Exact seed-string matches are evidence links, not a completeness claim."
            ),
            "function_batch": rows,
            "database": {"path": str(db_path), "sha256_before": before, "sha256_after": before,
                         "opened": True, "closed_with_save": True},
        }
    finally:
        idapro.close_database(True)
    after = hashlib.sha256(db_path.read_bytes()).hexdigest()
    result["database"]["sha256_after"] = after
    result["database"]["unchanged"] = before == after
    return result


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    census = data["candidate_census"]
    batch = data["batch"]
    return [
        ("expected_pe_hash", data["pe_sha256"] == EXPECTED_PE_SHA256),
        ("rtti_vtable_method_census", census["rtti_vtable_count"] == EXPECTED_VTABLE_COUNT and census["vtable_method_entry_count"] == EXPECTED_METHOD_ENTRY_COUNT and census["unique_vtable_method_target_count"] == EXPECTED_UNIQUE_METHOD_TARGET_COUNT),
        ("error_helper_owner_intersection", census["unique_error_helper_owner_function_count"] == EXPECTED_HELPER_OWNER_COUNT and census["unique_vtable_method_function_owners_in_helper_set"] == EXPECTED_INTERSECTION_FUNCTION_COUNT and census["vtable_method_occurrence_count_with_helper_owner"] == EXPECTED_INTERSECTION_ENTRY_COUNT),
        ("batch_partition", batch["function_count"] == min(batch["size"], batch["total_intersection_functions"] - batch["start_ordinal"]) and all(batch["start_ordinal"] <= row["ordinal"] < batch["start_ordinal"] + batch["function_count"] for row in data["function_batch"])),
        ("all_candidate_functions_decompiled", all(row["hexrays_status"] == "decompiled" and row["error_helper_owner"] for row in data["function_batch"])),
        ("exact_seed_string_matches_only", all(match["static_candidate_numbers"] for row in data["function_batch"] for match in row["static_candidate_string_matches"])),
        ("candidate_not_promoted", all(not row["predicate_identity_established"] for row in data["function_batch"]) and "not a recovered 640-predicate set" in data["interpretation_boundary"]),
        ("database_closed_saved", data["database"]["closed_with_save"] and bool(data["database"]["sha256_after"])),
        ("l4_zero", data["evidence_level"] == "L3"),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Batch-decompile RTTI vtable methods whose IDA owner xrefs the generic error helper.",
                                     epilog="Candidate intersection only; helper use is not validator identity. IDALIB mode, no -I; local IDB only; L4=0.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="worktree-local saved IDB copy")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe PE")
    parser.add_argument("--batch-index", type=int, required=True, help="zero-based batch index")
    parser.add_argument("--batch-size", type=int, default=50, help="unique helper-owner functions per batch (default: 50)")
    parser.add_argument("--json", nargs="?", const="", metavar="PATH", help="write JSON under worktree; default is batch-indexed evidence path")
    parser.add_argument("--dump", action="store_true", help="print result summary and function records")
    parser.add_argument("--selftest", action="store_true", help="check PE/vtable/error-owner counts, batch, and L3 boundary")
    args = parser.parse_args(argv)
    if args.batch_index < 0 or args.batch_size <= 0:
        parser.error("batch-index must be >=0 and batch-size must be >0")
    try:
        db_path = _safe_input(str(args.db), DEFAULT_DB)
        pe_path = _safe_input(str(args.pe), DEFAULT_PE)
        if not db_path.is_file() or not pe_path.is_file():
            raise ValueError("IDB or PE input does not exist")
        data = _build_inventory(pe_path, db_path, args.batch_index, args.batch_size)
        if args.dump:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        if args.json is not None:
            default = DEFAULT_OUTPUT_DIR / f"vtable_error_helper_batch_{args.batch_index:04d}.json"
            output = _safe_output(args.json or str(default), default)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"wrote {output}")
        if args.selftest:
            tests = selftest(data)
            for name, passed in tests:
                print(f"{'PASS' if passed else 'FAIL'} {name}")
            return 0 if all(passed for _, passed in tests) else 1
        if not args.dump and args.json is None:
            print(json.dumps({"batch": data["batch"], "candidate_census": data["candidate_census"]}, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
