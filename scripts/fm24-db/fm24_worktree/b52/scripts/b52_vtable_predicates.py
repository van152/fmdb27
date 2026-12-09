#!/usr/bin/env python3
"""Static RTTI/vftable inventory for editor.exe (L3; no process launch).

Scans PE RTTI Complete Object Locator records and the vftable address points
that reference them. The +640 predicate is vtable slot 80. This tool does not
infer missing tables or invent an expected count of 640.

Examples:
  py -V:3.12 -I scripts/b52_vtable_predicates.py --help
  py -V:3.12 -I scripts/b52_vtable_predicates.py --selftest
  py -V:3.12 -I scripts/b52_vtable_predicates.py --dump 0x141868cc8
  py -V:3.12 -I scripts/b52_vtable_predicates.py --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "vtable_predicates.json"
EXPECTED_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
SLOT80 = 80
SLOT80_OFFSET = SLOT80 * 8
RANKING_VIRTUAL_OFFSETS = (312, 616, 624, 632, 656, 784, 808, 1064)


class StaticPE:
    def __init__(self, path: Path):
        import pefile

        self.path = path
        self.data = path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.sections: list[dict[str, Any]] = []
        for section in self.pe.sections:
            name = section.Name.rstrip(bytes([0])).decode("latin1")
            self.sections.append({
                "name": name,
                "start": self.base + int(section.VirtualAddress),
                "virtual_end": self.base + int(section.VirtualAddress + max(section.Misc_VirtualSize, section.SizeOfRawData)),
                "raw": int(section.PointerToRawData),
                "raw_size": int(section.SizeOfRawData),
                "characteristics": int(section.Characteristics),
            })
        self.executable = [
            (s["start"], s["start"] + s["raw_size"], s["name"])
            for s in self.sections if s["characteristics"] & 0x20000000 and s["raw_size"]
        ]

    def file_offset(self, va: int) -> int | None:
        for section in self.sections:
            raw_end = section["start"] + section["raw_size"]
            if section["start"] <= va < raw_end:
                return section["raw"] + va - section["start"]
        return None

    def bytes_at(self, va: int, size: int) -> bytes:
        offset = self.file_offset(va)
        if offset is None or offset + size > len(self.data):
            return b""
        return self.data[offset:offset + size]

    def qword(self, va: int) -> int | None:
        raw = self.bytes_at(va, 8)
        return struct.unpack("<Q", raw)[0] if len(raw) == 8 else None

    def executable_section(self, va: int) -> str | None:
        return next((name for start, end, name in self.executable if start <= va < end), None)

    def find_cols(self) -> list[dict[str, Any]]:
        """Find x64 MSVC COLs by signature/self-RVA/type-descriptor consistency."""
        cols: list[dict[str, Any]] = []
        for section in self.sections:
            raw = section["raw"]
            size = section["raw_size"]
            blob = self.data[raw:raw + size]
            for off in range(0, len(blob) - 23, 4):
                signature, object_offset, cd_offset, td_rva, chd_rva, self_rva = struct.unpack_from("<6I", blob, off)
                if signature != 1:
                    continue
                col_va = section["start"] + off
                if self_rva != col_va - self.base:
                    continue
                td_va = self.base + td_rva
                chd_va = self.base + chd_rva
                name_data = self.bytes_at(td_va + 16, 160)
                if not name_data.startswith((b".?AV", b".?AU")):
                    continue
                if self.file_offset(chd_va) is None:
                    continue
                type_name = name_data.split(bytes([0]), 1)[0].decode("ascii", "replace")
                cols.append({
                    "col_va": col_va,
                    "col_file_offset": raw + off,
                    "type_descriptor_va": td_va,
                    "type_descriptor_file_offset": self.file_offset(td_va),
                    "type_name": type_name,
                    "object_offset": object_offset,
                    "cd_offset": cd_offset,
                    "class_hierarchy_va": chd_va,
                })
        return cols

    def find_vtables(self, cols: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_col = {row["col_va"]: row for row in cols}
        refs: list[tuple[int, dict[str, Any]]] = []
        for section in self.sections:
            raw = section["raw"]
            size = section["raw_size"]
            blob = self.data[raw:raw + size]
            for off in range(0, len(blob) - 7, 8):
                col = by_col.get(struct.unpack_from("<Q", blob, off)[0])
                if col is not None:
                    refs.append((section["start"] + off + 8, col))

        tables: list[dict[str, Any]] = []
        seen: set[tuple[int, int]] = set()
        for start, col in refs:
            key = (start, col["col_va"])
            if key in seen:
                continue
            seen.add(key)
            targets: list[int] = []
            for index in range(2048):
                target = self.qword(start + index * 8)
                if target is None or self.executable_section(target) is None:
                    break
                targets.append(target)
            if not targets:
                continue
            record: dict[str, Any] = {
                "vtable_va": start,
                "vtable_file_offset": self.file_offset(start),
                "col_va": col["col_va"],
                "col_file_offset": col["col_file_offset"],
                "type_descriptor_va": col["type_descriptor_va"],
                "type_name": col["type_name"],
                "subobject_offset": col["object_offset"],
                "cd_offset": col["cd_offset"],
                "method_count_static": len(targets),
                "slot80_va": start + SLOT80_OFFSET,
                "slot80_target_va": targets[SLOT80] if len(targets) > SLOT80 else None,
                "slot80_status": "present" if len(targets) > SLOT80 else "out_of_range",
                "slot80_target_section": self.executable_section(targets[SLOT80]) if len(targets) > SLOT80 else None,
                "ranking_virtual_methods": {
                    str(byte_offset): {
                        "slot": byte_offset // 8,
                        "entry_va": start + byte_offset,
                        "target_va": targets[byte_offset // 8],
                    }
                    for byte_offset in RANKING_VIRTUAL_OFFSETS
                    if len(targets) > byte_offset // 8
                },
            }
            if len(targets) > SLOT80:
                record["slot80_shape"] = self._constant_stub_shape(targets[SLOT80])
            tables.append(record)
        tables.sort(key=lambda row: (row["vtable_va"], row["col_va"]))
        return tables

    def find_untyped_code_pointer_runs(self, typed_tables: list[dict[str, Any]], minimum: int = 81) -> list[dict[str, Any]]:
        """Find long executable-address runs in data-bearing PE sections without a COL-backed start."""
        typed_starts = {row["vtable_va"] for row in typed_tables}
        found: list[dict[str, Any]] = []
        for section in self.sections:
            if section["name"] not in {".debug", ".reloc"}:
                continue
            raw = section["raw"]
            blob = self.data[raw:raw + section["raw_size"]]
            run: list[int] = []
            run_start: int | None = None
            for off in range(0, len(blob) - 7, 8):
                target = struct.unpack_from("<Q", blob, off)[0]
                if self.executable_section(target) is not None:
                    if run_start is None:
                        run_start = section["start"] + off
                    run.append(target)
                else:
                    if len(run) >= minimum and run_start not in typed_starts:
                        counts = Counter(run)
                        found.append({
                            "start_va": run_start,
                            "end_va_exclusive": run_start + len(run) * 8,
                            "pointer_count": len(run),
                            "unique_target_count": len(counts),
                            "preceding_qword": self.qword(run_start - 8),
                            "has_rtti_col": False,
                            "entries": [
                                {
                                    "index": index,
                                    "entry_va": hex(run_start + index * 8),
                                    "target_va": hex(target),
                                    "target_section": self.executable_section(target),
                                    "target_occurrence_count": counts[target],
                                    "status": "untyped_pointer_no_proven_validator_semantics",
                                    "negative_reason": "No RTTI Complete Object Locator/type association or mapped 59+9 predicate identity is known; target semantics remain unclassified."
                                }
                                for index, target in enumerate(run)
                            ],
                        })
                    run, run_start = [], None
            if len(run) >= minimum and run_start not in typed_starts:
                counts = Counter(run)
                found.append({
                    "start_va": run_start,
                    "end_va_exclusive": run_start + len(run) * 8,
                    "pointer_count": len(run),
                    "unique_target_count": len(counts),
                    "preceding_qword": self.qword(run_start - 8),
                    "has_rtti_col": False,
                    "entries": [
                        {
                            "index": index,
                            "entry_va": hex(run_start + index * 8),
                            "target_va": hex(target),
                            "target_section": self.executable_section(target),
                            "target_occurrence_count": counts[target],
                            "status": "untyped_pointer_no_proven_validator_semantics",
                            "negative_reason": "No RTTI Complete Object Locator/type association or mapped 59+9 predicate identity is known; target semantics remain unclassified."
                        }
                        for index, target in enumerate(run)
                    ],
                })
        return found

    def _constant_stub_shape(self, va: int) -> str | None:
        # These three leaf stubs are directly confirmed from editor.exe bytes.
        known = {
            0x1400015A0: "ret_only_no_defined_predicate_value",
            0x1400015B0: "return_false (xor eax,eax; ret)",
            0x1400015E0: "return_true (mov al,1; ret)",
        }
        return known.get(va)


def scan(path: Path) -> dict[str, Any]:
    pe = StaticPE(path)
    cols = pe.find_cols()
    tables = pe.find_vtables(cols)
    untyped_runs = pe.find_untyped_code_pointer_runs(tables)
    for run in untyped_runs:
        if run["start_va"] == 0x141943E40:
            run["observed_context"] = {
                "range_begin_va": "0x141943e38",
                "range_end_va_exclusive": "0x141945610",
                "caller_function_va": "0x1447e7910",
                "indirect_initializer_helper_va": "0x141758bc0",
                "context_evidence": "sub_1447E7910 uses a one-time state guard and passes [0x141943E38,0x141945610) to sub_141758BC0; IDA resolves sub_141758BC0 as an indirect memory thunk through .debug slot 0x1419488d0, so callback purpose remains unknown.",
                "validator_link": "not recovered",
            }
        elif run["start_va"] == 0x1421A8900:
            run["observed_context"] = {
                "candidate_interpretation": "untyped .reloc executable-address run; vtable/validator role not established",
                "previous_interior_candidate_va": "0x1421a8960",
                "slot80_target_va": "0x1423ef1c0",
                "validator_link": "not recovered",
            }
        elif run["start_va"] == 0x1429550F0:
            run["observed_context"] = {
                "candidate_interpretation": "untyped .reloc executable-address run; vtable/validator role not established",
                "previous_interior_candidate_va": "0x142955140",
                "slot80_target_va": "0x142767270",
                "validator_link": "not recovered",
            }
    slot_tables = [row for row in tables if row["slot80_status"] == "present"]
    slot_targets = Counter(row["slot80_target_va"] for row in slot_tables)
    stage_tables = [
        row for row in tables
        if row["slot80_status"] == "present"
        and row["type_name"].startswith(".?AV")
        and row["type_name"].split("@", 1)[0].endswith("STAGE")
        and "@sicomps@@" in row["type_name"]
    ]
    stage_selector_rows = []
    predicate_status_counts: Counter[str] = Counter()
    for row in tables:
        if not row["type_name"].startswith(".?AV") or "@sicomps@@" not in row["type_name"]:
            continue
        class_name = row["type_name"].split("@", 1)[0]
        if not class_name.endswith("STAGE"):
            continue
        for byte_offset, method in row["ranking_virtual_methods"].items():
            stage_selector_rows.append({
                "class": row["type_name"],
                "vtable_va": row["vtable_va"],
                "byte_offset": int(byte_offset),
                "slot": method["slot"],
                "entry_va": method["entry_va"],
                "target_va": method["target_va"],
                "role": "selector_candidate; exact XML leaf binding not established",
            })

    for row in tables:
        if row["slot80_status"] != "present":
            verdict = "not_applicable_slot_out_of_range"
            rationale = "This RTTI vftable has fewer than 81 recovered executable entries; byte offset +640 is outside the recovered table."
        elif row in stage_tables and row["slot80_target_va"] == 0x1400015E0:
            verdict = "shape_identified_virtual_stage_returns_true"
            rationale = "The stage-family RTTI name is VIRTUAL_*_STAGE and slot 80 points to the L3 constant-true stub."
        elif row in stage_tables and row["slot80_target_va"] == 0x1400015B0:
            verdict = "shape_identified_nonvirtual_stage_returns_false"
            rationale = "The stage-family RTTI name is non-VIRTUAL stage and slot 80 points to the L3 constant-false stub."
        elif row in stage_tables:
            verdict = "stage_slot80_target_unclassified"
            rationale = "A stage-family vtable has slot 80, but its target shape has not been established."
        else:
            verdict = "unrelated_type_slot80_not_linked_to_stage_predicate"
            rationale = "Slot 80 exists in this RTTI vftable, but no static evidence links this unrelated class/type to sub_140981550's stage-object call."
        row["slot80_verdict"] = verdict
        row["slot80_rationale"] = rationale
        row["slot80_evidence_va"] = [hex(row["vtable_va"]), hex(row["slot80_va"])]
        if row["slot80_target_va"] is not None:
            row["slot80_evidence_va"].append(hex(row["slot80_target_va"]))
        predicate_status_counts[verdict] += 1

    return {
        "schema_version": 1,
        "tool": "scripts/b52_vtable_predicates.py",
        "evidence_level": "L3",
        "input": {
            "path": str(path.resolve()),
            "sha256": pe.sha256,
            "image_base": hex(pe.base),
            "sections": [
                {"name": s["name"], "va_start": hex(s["start"]), "va_end": hex(s["virtual_end"]),
                 "raw_size": s["raw_size"], "characteristics": hex(s["characteristics"])}
                for s in pe.sections
            ],
        },
        "census": {
            "valid_col_count": len(cols),
            "rtti_vftable_address_points": len(tables),
            "vftables_with_slot80": len(slot_tables),
            "unique_slot80_targets": len(slot_targets),
            "slot80_target_counts": {hex(k): v for k, v in sorted(slot_targets.items())},
            "stage_class_vftables_with_slot80": len(stage_tables),
            "stage_class_slot80_true_count": sum(row["slot80_target_va"] == 0x1400015E0 for row in stage_tables),
            "stage_class_slot80_false_count": sum(row["slot80_target_va"] == 0x1400015B0 for row in stage_tables),
            "slot80_record_verdict_counts": dict(predicate_status_counts),
            "stage_class_selector_method_rows": len(stage_selector_rows),
            "stage_resolver_selector_entry_count_all_rtti": sum(len(row["ranking_virtual_methods"]) for row in tables),
            "requested_640_array_found": False,
            "requested_item_count_from_task": 640,
            "untyped_long_code_pointer_run_count": len(untyped_runs),
            "untyped_code_pointer_entry_count": sum(run["pointer_count"] for run in untyped_runs),
            "negative_reason": (
                "No confirmed 640-entry validator predicate table was identified. Four untyped executable-address "
                "runs are recorded entry-by-entry: .debug runs of 96 and 762 pointers, and .reloc runs of 1605 and "
                "1650 pointers. The .reloc runs have no RTTI COL/type association; candidate vtable/validator role "
                "remains unproven. No array is promoted to a predicate table. The complete RTTI inventory is 3711 "
                "vftable address points; 122 expose slot 80, only 12 are stage-family classes. Do not fabricate the "
                "requested 640-item set."
            ),
        },
        "evidence": {
            "untyped_code_pointer_run_candidates": untyped_runs,
            "validator_xref_alignments": [
                {
                    "static_candidate_number": 49,
                    "rule_id": "STAGE-NAME-MISS",
                    "function_va": "0x140ab5390",
                    "vtable_va": "0x141868cc8",
                    "class": ".?AVCUP_STAGE@sicomps@@",
                    "virtual_method_byte_offset": 312,
                    "error_string_va": "0x14190cb7e",
                    "error_string": "stage name should be set here",
                    "string_code_ref_va": "0x140ab5a06",
                    "error_helper_call_va": "0x140ab5a18",
                    "mapping_status": "exact_static_error_string_xref_to_vtable_method",
                    "evidence_level": "L3",
                    "boundary": "This maps the diagnostic implementation to candidate #49; it does not recover the rule-group XML leaf to runtime-object serializer offset."
                },
                {
                    "static_candidate_number": 48,
                    "rule_id": "STAGE-ACH-NO-STAGE",
                    "function_va": "0x14093d3e0",
                    "error_string_va": "0x1418e14ba",
                    "error_string": "stage achievement type ranking level with no stage set",
                    "string_code_ref_va": "0x14093e3ad",
                    "error_helper_call_va": "0x14093e3be",
                    "mapping_status": "exact_static_error_string_xref",
                    "evidence_level": "L3",
                    "boundary": "The branch is a ranking/stage runtime check; it does not expose an rlvi XML leaf offset or DB property FourCC."
                },
                {
                    "static_candidate_number": None,
                    "rule_id": "REQ-RANKING-STAGE-RESOLVE",
                    "function_va": "0x14093d3e0",
                    "error_string_va": "0x1418f86af",
                    "error_string": "Competition is using wrong stage for ranking level info",
                    "string_code_ref_va": "0x14093e132",
                    "error_helper_call_va": "0x14093e143",
                    "mapping_status": "new_exact_l3_diagnostic_candidate_not_in_59_seed_rows",
                    "evidence_level": "L3",
                    "boundary": "Directly corroborates ranking-level/stage mismatch; not promoted to an existing static candidate because it was not part of the 59-row seed inventory."
                }
            ],
            "stage_duplicate_index": {
                "rule_id": "STAGE-DUP-INDEX",
                "callsite_function_va": "0x140981550",
                "vtable_byte_offset": 640,
                "slot": 80,
                "error_string_va": "0x1418d9bcc",
                "stage_class_vftables": [row for row in stage_tables],
                "interpretation": (
                    "The vtable slot returns false for the enumerated concrete/non-virtual stage tables and "
                    "true for VIRTUAL_CUP_STAGE, VIRTUAL_LEAGUE_STAGE, and VIRTUAL_GROUP_STAGE. "
                    "Thus duplicate index rejection is gated by this virtual-stage predicate; it is not an "
                    "unconditional uniqueness invariant."
                ),
                "limitations": "RTTI class spelling and constant-return method shape are L3 static evidence; no L4 behavior claim.",
            },
            "ranking_stage_resolver_virtual_offsets": list(RANKING_VIRTUAL_OFFSETS),
            "ranking_stage_resolver_selector_rows": stage_selector_rows,
        },
        "vtable_records": tables,
    }


def selftest(result: dict[str, Any]) -> list[tuple[str, bool, str]]:
    tables = result["vtable_records"]
    by_address = {row["vtable_va"]: row for row in tables}
    tests = [
        ("input_sha256", result["input"]["sha256"] == EXPECTED_SHA256, result["input"]["sha256"]),
        ("rtti_col_count", result["census"]["valid_col_count"] == 3711, str(result["census"]["valid_col_count"])),
        ("rtti_vftable_count", result["census"]["rtti_vftable_address_points"] == 3711, str(result["census"]["rtti_vftable_address_points"])),
        ("slot80_count", result["census"]["vftables_with_slot80"] == 122, str(result["census"]["vftables_with_slot80"])),
        ("untyped_762_run", any(run["start_va"] == 0x141943E40 and run["pointer_count"] == 762 and run["unique_target_count"] == 589 for run in result["evidence"]["untyped_code_pointer_run_candidates"]), str(result["census"]["untyped_long_code_pointer_run_count"])),
        ("two_reloc_pointer_runs", all(any(run["start_va"] == va and run["pointer_count"] == count and run["unique_target_count"] == count for run in result["evidence"]["untyped_code_pointer_run_candidates"]) for va, count in ((0x1421A8900, 1605), (0x1429550F0, 1650))), str(result["census"]["untyped_long_code_pointer_run_count"])),
        ("all_untyped_entries_negative", result["census"]["untyped_code_pointer_entry_count"] == 4113 and all(entry.get("negative_reason") for run in result["evidence"]["untyped_code_pointer_run_candidates"] for entry in run["entries"]), str(result["census"]["untyped_code_pointer_entry_count"])),
        ("stage_slot80_false_count", result["census"]["stage_class_slot80_false_count"] == 9, str(result["census"]["stage_class_slot80_false_count"])),
        ("stage_slot80_true_count", result["census"]["stage_class_slot80_true_count"] == 3, str(result["census"]["stage_class_slot80_true_count"])),
        ("cup_stage_false", by_address.get(0x141868CC8, {}).get("slot80_target_va") == 0x1400015B0, str(by_address.get(0x141868CC8, {}).get("slot80_target_va"))),
        ("virtual_cup_stage_true", by_address.get(0x1418645A8, {}).get("slot80_target_va") == 0x1400015E0, str(by_address.get(0x1418645A8, {}).get("slot80_target_va"))),
        ("virtual_league_stage_true", by_address.get(0x141864978, {}).get("slot80_target_va") == 0x1400015E0, str(by_address.get(0x141864978, {}).get("slot80_target_va"))),
        ("virtual_group_stage_true", by_address.get(0x141864E18, {}).get("slot80_target_va") == 0x1400015E0, str(by_address.get(0x141864E18, {}).get("slot80_target_va"))),
    ]
    return tests


def _workspace_path(value: str | None, default: Path) -> Path:
    path = Path(value) if value else default
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inventory editor.exe RTTI vftables and map virtual method at byte offset +640 (slot 80).",
        epilog="Static L3 only. No game/editor launch. A missing 640-entry source is reported, never padded with guesses.")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe PE (default: %(default)s)")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="VFTABLE_VA",
                        help="print census, or dump one vtable by VA")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH",
                        help="write complete vtable inventory JSON under worktree (default: %(default)s)")
    parser.add_argument("--selftest", action="store_true", help="check PE hash, COL census, and stage slot-80 cases")
    args = parser.parse_args(argv)
    try:
        pe_path = args.pe if args.pe.is_absolute() else ROOT / args.pe
        pe_path = pe_path.resolve()
        if not pe_path.is_file():
            raise ValueError(f"PE not found: {pe_path}")
        result = scan(pe_path)
        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps(result["census"], indent=2, ensure_ascii=False))
            else:
                va = int(args.dump, 0)
                row = next((item for item in result["vtable_records"] if item["vtable_va"] == va), None)
                if row is None:
                    print(f"no RTTI-associated vftable at {va:#x}", file=sys.stderr)
                    return 1
                print(json.dumps(row, indent=2, ensure_ascii=False))
        if args.json is not None:
            out_path = _workspace_path(args.json, DEFAULT_JSON)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out_path}")
        if args.selftest:
            all_ok = True
            for name, ok, detail in selftest(result):
                print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")
                all_ok &= ok
            return 0 if all_ok else 1
        if args.dump is None and args.json is None:
            print(json.dumps(result["census"], indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, ImportError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
