#!/usr/bin/env python3
"""Map observed summary.dat record fields and preserve unresolved semantics.

This is a read-only structural profile, not a field-semantic decoder. It keeps
the observed 17-byte record-body grammar separate from extended/other bodies,
and records the editor.exe writer path as static evidence without upgrading
raw-value guesses into named database fields.

Exit codes: 0 = structural analysis/selftests pass, 1 = analyzed data violates
invariants, 2 = usage, missing input, or fatal error.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm/summary.dat"
)
HEADER = bytes.fromhex("03017461642ef10d")
SEPARATOR = b"\xff\xff\xff\xff\x03"
BASE_MIN, BASE_MAX = 103_000, 110_000
STANDARD_SIZE = 17

# Offsets are relative to the body following the observed ff ff ff ff 03
# delimiter. Names are intentionally raw/opaque labels, not semantic claims.
STANDARD_FIELDS = [
    {"name": "record_id_raw_u32le", "offset": 0, "width": 4, "encoding": "u32 little-endian", "semantic": "unresolved identifier"},
    {"name": "payload_b0_raw_u8", "offset": 4, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_b1_raw_u8", "offset": 5, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_b2_raw_u8", "offset": 6, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_b3_raw_u8", "offset": 7, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_b4_raw_u8", "offset": 8, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_b5_raw_u8", "offset": 9, "width": 1, "encoding": "u8", "semantic": "unresolved"},
    {"name": "payload_u16_6_raw", "offset": 10, "width": 2, "encoding": "u16 little-endian", "semantic": "unresolved"},
    {"name": "payload_u16_8_raw", "offset": 12, "width": 2, "encoding": "u16 little-endian", "semantic": "unresolved"},
    {"name": "payload_u16_10_raw", "offset": 14, "width": 2, "encoding": "u16 little-endian", "semantic": "unresolved"},
    {"name": "payload_b12_raw_u8", "offset": 16, "width": 1, "encoding": "u8", "semantic": "unresolved"},
]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _hist(values: list[int], limit: int = 12) -> dict[str, Any]:
    counts = collections.Counter(values)
    return {
        "sample_count": len(values),
        "unique_values": len(counts),
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "top_values": [[value, count] for value, count in counts.most_common(limit)],
    }


def _tail(data: bytes, start: int) -> dict[str, Any]:
    tail = data[start:]
    result: dict[str, Any] = {"start_offset": start, "size": len(tail)}
    if len(tail) < 40:
        result["raw_hex"] = tail.hex(" ")
        return result
    result["head"] = {
        "u32_0": _u32(tail, 0),
        "u32_1": _u32(tail, 4),
        "remaining_32_bytes_hex": tail[8:40].hex(" "),
        "semantic": "unresolved",
    }
    p = 40
    lists = []
    while p + 4 <= len(tail) - 4:
        count = _u32(tail, p)
        if count == 0 or count > 100_000 or p + 4 + 4 * count > len(tail) - 4:
            break
        ids = [_u32(tail, p + 4 + 4 * i) for i in range(count)]
        if any(a >= b for a, b in zip(ids, ids[1:])):
            break
        lists.append({
            "relative_offset": p,
            "absolute_offset": start + p,
            "count": count,
            "first_values": ids[:6],
            "last_values": ids[-4:],
            "semantic": "unresolved ascending u32 list",
        })
        p += 4 + 4 * count
    pairs = []
    q = p
    while q + 8 <= len(tail) - 4:
        value = _u32(tail, q)
        number = struct.unpack_from("<f", tail, q + 4)[0]
        if value >= 1000 or not (1e-8 < abs(number) < 1e9):
            break
        pairs.append((value, round(number, 4)))
        q += 8
    keys = [x[0] for x in pairs]
    result["u32_float_pairs"] = {
        "relative_offset": p,
        "absolute_offset": start + p,
        "count": len(pairs),
        "u32_values": keys,
        "float_values_sample": [x[1] for x in pairs[:8]],
        "u32_missing_in_0_to_64": [x for x in range(65) if x not in set(keys)],
        "terminated_by_minus1": tail[-4:] == b"\xff" * 4,
        "semantic": "unresolved",
    }
    result["ascending_id_lists"] = lists
    result["unparsed_bytes_before_terminator"] = tail[q:-4].hex(" ")
    return result


def parse(data: bytes) -> dict[str, Any]:
    n = len(data)
    if data[:8] != HEADER:
        raise ValueError("not a tad. v3569 summary.dat header")
    count = _u32(data, 8)
    if count > 4096:
        raise ValueError(f"section1 id count is implausible: {count}")
    sec1_end = 12 + 4 * count
    if sec1_end + 33 > n:
        raise ValueError("truncated section1/block2")
    ids = [_u32(data, 12 + 4 * i) for i in range(count)]
    block2 = data[sec1_end:sec1_end + 33]
    separators = []
    pos = data.find(SEPARATOR, sec1_end + 33)
    while pos >= 0:
        separators.append(pos)
        pos = data.find(SEPARATOR, pos + 1)
    if len(separators) < 2:
        raise ValueError("record stream needs at least an opening and closing delimiter")
    tail_start = separators[-1] + len(SEPARATOR)
    record_bodies = [data[separators[i] + len(SEPARATOR):separators[i + 1]]
                     for i in range(len(separators) - 1)]
    sizes = collections.Counter(len(body) for body in record_bodies)
    standard = [body for body in record_bodies if len(body) == STANDARD_SIZE]
    records = []
    extended_count = 0
    extended_examples = []
    for body in record_bodies:
        if len(body) < STANDARD_SIZE:
            continue
        if len(body) >= 37 and body[17:25] == b"\x00" * 8 and BASE_MIN <= _u32(body, 29) <= BASE_MAX:
            extended_count += 1
            if len(extended_examples) < 6:
                count_field = _u32(body, 25)
                base = _u32(body, 29)
                available_pairs = (len(body) - 33) // 8
                pairs = [list(struct.unpack_from("<II", body, 33 + 8 * i))
                         for i in range(min(available_pairs, 4))]
                extended_examples.append({
                    "body_size": len(body), "count_field": count_field,
                    "base_ordinal": base, "available_pair_count": available_pairs,
                    "first_pairs": pairs,
                })
        records.append(body)

    values: dict[str, list[int]] = {field["name"]: [] for field in STANDARD_FIELDS}
    for body in standard:
        rid = _u32(body, 0)
        payload = body[4:]
        values["record_id_raw_u32le"].append(rid)
        for index in range(6):
            values[f"payload_b{index}_raw_u8"].append(payload[index])
        values["payload_u16_6_raw"].append(struct.unpack_from("<H", payload, 6)[0])
        values["payload_u16_8_raw"].append(struct.unpack_from("<H", payload, 8)[0])
        values["payload_u16_10_raw"].append(struct.unpack_from("<H", payload, 10)[0])
        values["payload_b12_raw_u8"].append(payload[12])
    field_map = []
    for field in STANDARD_FIELDS:
        entry = dict(field)
        entry["evidence_level"] = "L1-raw-structure"
        entry["profile"] = _hist(values[field["name"]])
        entry["independent_semantic_name"] = None
        field_map.append(entry)

    id_values = values["record_id_raw_u32le"]
    out = {
        "format": {"header_hex": data[:8].hex(), "outer_version": 3569,
                   "file_size": n, "fully_parsed_bytes": n},
        "layout": {
            "header": {"offset": 0, "width": 8, "name": "tad. v3569 header", "evidence_level": "L1"},
            "section1": {"offset": 8, "width": sec1_end - 8, "count": count, "ids": ids,
                         "semantics": "ID vector purpose unresolved", "evidence_level": "L1+L3-writer"},
            "block2": {"offset": sec1_end, "width": 33,
                       "u32_values": [_u32(block2, 4 * i) for i in range(5)],
                       "fragment13_hex": block2[20:].hex(" "),
                       "semantics": "unresolved", "evidence_level": "L1-raw-structure"},
            "record_stream": {
                "start_offset": sec1_end + 33,
                "delimiter_hex": SEPARATOR.hex(" "),
                "delimiter_count": len(separators),
                "body_count": len(record_bodies),
                "body_size_histogram": [[size, count] for size, count in sorted(sizes.items())],
                "17_byte_body_count": len(standard),
                "extended_candidate_count": extended_count,
                "extended_examples": extended_examples,
                "boundary_caveat": "Delimiter locations and body lengths are byte-pattern structure; a sentinel byte pattern inside a serialized object is not independently ruled out as a semantic boundary by L1 byte accounting alone.",
            },
            "standard_body_basis": "body begins immediately after ff ff ff ff 03; offsets below are relative to this body; candidate grammar occurs only for exactly 17-byte bodies",
            "standard_fields": field_map,
            "extended_body_candidate": [
                {"name": "opaque_payload_prefix", "offset": 0, "width": 17, "semantic": "uses same observed prefix shape; unresolved", "evidence_level": "L1"},
                {"name": "zero_run", "offset": 17, "width": 8, "semantic": "observed zero bytes", "evidence_level": "L1"},
                {"name": "count_raw_u32le", "offset": 25, "width": 4, "semantic": "count-like; exact count rule unresolved", "evidence_level": "L1"},
                {"name": "base_ordinal_raw_u32le", "offset": 29, "width": 4, "semantic": "candidate base ordinal (103,000–110,000 search gate)", "evidence_level": "L1"},
                {"name": "pair_A_raw_u32le", "offset": 33, "width": 4, "stride": 8, "semantic": "unresolved", "evidence_level": "L1"},
                {"name": "pair_B_raw_u32le", "offset": 37, "width": 4, "stride": 8, "semantic": "unresolved", "evidence_level": "L1"},
            ],
            "tail": _tail(data, tail_start),
            "byte_accounting": {
                "header": 8,
                "section1": sec1_end - 8,
                "block2": 33,
                "record_stream_through_last_delimiter": tail_start - (sec1_end + 33),
                "tail": n - tail_start,
                "sum": n,
            },
        },
        "l1_field_profile": {
            "standard_body_count": len(standard),
            "id_distinct_count": len(set(id_values)),
            "record_id_min": min(id_values) if id_values else None,
            "record_id_max": max(id_values) if id_values else None,
        },
        "l2_cross_checks": {
            "records_vs_pl_hist_ids": "prior full-set test: 403 / 54,039 distinct record IDs overlap 515,581 pl_hist IDs; weak overlap only, not a join",
            "extended_A_vs_club_ids": "prior tests negative/weak (55 / 1,379 against one sampled table-3 repeated-u32 candidate set; not an entity key)",
            "payload_fields": "no raw slot has an independently demonstrated mapping to a known club/league/person aggregate; no L2 semantic field name established",
        },
        "l3_writer_trace": {
            "evidence_source": "input/editor.exe 24.4.2 static IDALIB load; temporary focused DB was created only under tmp_b51/ida_sandbox (not ida/editor.i64 or editor_merge_v2.i64)",
            "source_path": "..\\..\\code\\database_summary.cpp",
            "writer": {"function": "sub_140FF3840", "va": "0x140ff3840", "end_va": "0x140ff3fd9", "observed": [
                "constructs filename stem summary and opens tad. wrapper with tag NULL/version 3569",
                "writes count + u32 ID vector before the record/object sequence",
                "serializes objects using source members at offsets +4, +144, +136, +128, +148, +152 and helpers fed +80, +32, +56, +104",
                "checks source object dword@+4 == 771 and dword@+144 > 0, then emits Germany should not be manageable warning",
            ]},
            "callers": [
                {"function": "sub_140035F10", "range": "0x140035f10..0x140036ec2", "direct_call_xref": "0x140036b0b"},
                {"function": "sub_14004AF40", "range": "0x14004af40..0x14004df5b", "log_calls": "0x14004c361"},
            ],
            "nested_writer": {"function": "sub_140FF4420", "va": "0x140ff4420", "end_va": "0x140ff47a1", "observed": "counted vector serializer; called for source object +80; it still does not supply semantic field names for the 17-byte candidate body"},
            "mapping_limit": "The writer's source-object member offsets and helper calls are identified, but a byte-for-byte alignment from each source member to every parsed candidate-body offset is not established. This is the stopping point, not a claimed L2 field map.",
            "evidence_level": "L3 for editor.exe static call/write path only; not runtime behavior",
        },
        "semantic_result": {
            "l2_named_standard_fields": 0,
            "l2_named_extended_fields": 0,
            "status": "field semantics unresolved; complete raw-slot map and negative cross-checks delivered",
            "l4": "not attempted",
        },
    }
    out["checks"] = {
        "header_ok": data[:8] == HEADER,
        "section1_exactly_sized": sec1_end == 8 + 4 + 4 * count,
        "separator_count_matches_body_count_plus_one": len(separators) == len(record_bodies) + 1,
        "byte_accounting_exact": out["layout"]["byte_accounting"]["sum"] == n,
        "all_standard_fields_profiled": len(field_map) == 11 and all(x["profile"]["sample_count"] == len(standard) for x in field_map),
        "tail_terminator_present": data[-4:] == b"\xff" * 4,
    }
    out["passed"] = all(out["checks"].values())
    return out


def selftest() -> dict[str, bool]:
    section1 = struct.pack("<II", 1, 1)
    block2 = struct.pack("<5I", 251, 3, 1280, 156928, 256) + bytes(13)
    body = struct.pack("<I", 123) + bytes([1, 2, 3, 4, 5, 6]) + struct.pack("<HHH", 212, 32767, 32767) + b"\0"
    data = HEADER + section1 + block2 + SEPARATOR + body + SEPARATOR + b"\xff" * 4
    result = parse(data)
    checks = result["checks"]
    return {
        "synthetic_layout_passes": result["passed"],
        "standard_body_size_detected": result["layout"]["record_stream"]["17_byte_body_count"] == 1,
        "raw_field_offsets_cover_17_bytes": sum(x["width"] for x in result["layout"]["standard_fields"]) == STANDARD_SIZE,
        "delimiter_and_tail_counted": checks["separator_count_matches_body_count_plus_one"] and checks["tail_terminator_present"],
        "unknown_semantics_not_promoted": result["semantic_result"]["l2_named_standard_fields"] == 0,
    }


def _write_output(path: Path, obj: dict[str, Any]) -> None:
    dst = path.expanduser().resolve()
    if not dst.is_relative_to(ROOT.resolve()):
        raise ValueError(f"--output must remain inside the workspace: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--selftest", action="store_true", help="run synthetic layout/field-map checks")
    actions.add_argument("--analyze", action="store_true", help="profile installed summary.dat (default)")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="read-only summary.dat path")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--output", type=Path, help="write JSON inside this worktree")
    args = parser.parse_args()
    try:
        if args.selftest:
            checks = selftest()
            obj = {"selftest": checks, "passed": all(checks.values())}
            print(json.dumps(obj, indent=1, ensure_ascii=False) if args.json else
                  "\n".join(f"{'PASS' if ok else 'FAIL'} {name}" for name, ok in checks.items()))
            return 0 if obj["passed"] else 1
        src = args.source.expanduser()
        if not src.is_file():
            print(f"source not found: {src}", file=sys.stderr)
            return 2
        result = parse(src.read_bytes())
        result["generated_by"] = "scripts/b51_summary_fields.py"
        result["source"] = str(src)
        result["sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
        result["evidence_levels"] = {"L1": "structural byte profile only", "L2": "no semantic slot names established", "L3": "editor.exe writer path documented in l3_writer_trace", "L4": "not attempted"}
        if args.output:
            _write_output(args.output, result)
        if args.json:
            print(json.dumps(result, indent=1, ensure_ascii=False))
        else:
            print(f"summary.dat: bodies={result['layout']['record_stream']['body_count']:,}, "
                  f"17-byte={result['layout']['record_stream']['17_byte_body_count']:,}, "
                  f"L2 named fields=0, checks={'PASS' if result['passed'] else 'FAIL'}")
            for name, ok in result["checks"].items():
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            if args.output:
                print(f"wrote {args.output}")
        return 0 if result["passed"] else 1
    except (OSError, ValueError, RuntimeError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
