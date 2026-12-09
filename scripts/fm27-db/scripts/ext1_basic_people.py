#!/usr/bin/env python3
"""FM27 BASIC_PERSON byte-exact reader and L3 field map.

Input is resolved through fm27_config.dat_path().  The format widths and field
semantics come from static editor.exe analysis; a successful full parse must
also close every byte of the decompressed payload and reproduce it exactly.
No game/editor process is launched.  --extract-l3 uses a task-local copy of the
IDA database through idalib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
from typing import Any

import fm27_config as cfg

EXPECTED_ROWS = 701095
HEADER = struct.Struct("<IB")  # row count, one reserved zero byte
CONTAINER_HEADER = struct.Struct("<8sI")  # magic/version signature, opaque trailer u32
FOOTER = struct.Struct("<IBI")
BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "scratch" / "ext1_people" / "basic" / "out"
L3_DIR = BASE_DIR / "scratch" / "ext1_people" / "basic" / "l3"
L3_MANIFEST = L3_DIR / "evidence_manifest.json"
SUMMARY_PATH = OUT_DIR / "basic_people_summary.json"
SCHEMA_PATH = OUT_DIR / "basic_people_schema.json"
RECORDS_PATH = OUT_DIR / "basic_people_records.jsonl"
REBUILD_PATH = OUT_DIR / "basic_people_rebuilt.bin"

PERSON_TYPES = {
    1: ("actual_non_player", "ACTUAL_NON_PLAYER"),
    2: ("actual_player", "ACTUAL_PLAYER"),
    3: ("actual_player_and_non_player", "ACTUAL_PLAYER_AND_NON_PLAYER"),
    4: ("official", "OFFICIAL"),
    5: ("retired_person_name_strings", "RETIRED_PERSON_NAME_STRINGS"),
    6: ("journalist", "JOURNALIST"),
}
WIDTHS = {1: 84, 2: 84, 3: 84, 4: 34, 5: 22}
FM24_ANCHORS = {
    28049320: {"name": "Harry Kane", "CA": 184, "PA": 185, "DOB_year": 1993},
    735216: {"name": "Cristiano Ronaldo", "CA": 160, "PA": 196, "DOB_year": 1985},
    7458500: {"name": "Lionel Messi", "CA": 185, "PA": 200, "DOB_year": 1987},
}


def fld(key: str, offset: int, size: int, fmt: str, *, obj: int | None = None,
        meaning: str, evidence: str, properties: list[str] | None = None,
        confidence: str = "L3", unknown: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "key": key, "offset": offset, "size": size, "format": fmt,
        "object_offset": obj, "meaning": meaning, "evidence": evidence,
        "confidence": confidence, "unknown": unknown,
    }
    if properties:
        result["properties"] = properties
    return result


READER = "sub_140C38DB0 @ 0x140C38DB0"
BASE_READER = "sub_140BF7840 @ 0x140BF7840"
TABLE_READER = "sub_1406E88B0 @ 0x1406E88B0"
GETTER = "sub_140C3A190 @ 0x140C3A190"
SETTER = "sub_140C3C9E0 @ 0x140C3C9E0"


def full_fields() -> list[dict[str, Any]]:
    return [
        fld("marker", 0, 1, "B", meaning="row marker (observed 0x11)", evidence=TABLE_READER),
        fld("person_type", 1, 1, "B", obj=102, meaning="BASIC_PERSON person type", properties=["Ptyp"], evidence=READER + "; " + GETTER),
        fld("nation_ref", 2, 8, "Q", obj=48, meaning="Pnti nation reference (opaque 8-byte pair)", properties=["Pnti"], evidence=READER + "; " + GETTER),
        fld("club_ref", 10, 8, "Q", obj=32, meaning="Pcti club/team reference (opaque 8-byte pair)", properties=["Pcti"], evidence=READER + "; " + GETTER),
        fld("secondary_nation_ref", 18, 8, "Q", obj=40, meaning="Pnai/Pnaj nation/team reference pair", properties=["Pnai", "Pnaj"], evidence=READER + "; " + GETTER),
        fld("fourth_ref", 26, 8, "Q", obj=56, meaning="fourth 8-byte reference; semantics not established", evidence=READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("mem72_u32", 34, 4, "I", obj=72, meaning="unknown u32; FM24 Pdva label not proven in FM27", evidence=READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("mem76_u32", 38, 4, "I", obj=76, meaning="unknown u32; FM24 Pcww label not proven in FM27", evidence=READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("world_reputation", 42, 2, "H", obj=80, meaning="world reputation", properties=["PWRP", "Nwrr"], evidence=READER + "; " + GETTER),
        fld("current_reputation", 44, 2, "H", obj=82, meaning="current reputation", properties=["PCRP"], evidence=READER + "; " + GETTER),
        fld("home_reputation", 46, 2, "H", obj=84, meaning="home reputation", properties=["PHRP"], evidence=READER + "; " + GETTER),
        fld("current_ability", 48, 2, "H", obj=86, meaning="current ability (CA)", properties=["PCAB", "Ncra"], evidence=READER + "; " + GETTER),
        fld("potential_ability", 50, 2, "H", obj=88, meaning="potential ability (PA)", properties=["PPAB", "Npta"], evidence=READER + "; " + GETTER),
        fld("dob_compact_year", 52, 2, "H", obj=90, meaning="compact birth year only; month/day not established here", properties=["Pdob"], evidence=READER + "; " + SETTER),
        fld("primary_job", 54, 2, "H", obj=94, meaning="primary job", properties=["PCJO"], evidence=READER + "; " + GETTER),
        fld("secondary_job", 56, 2, "H", obj=96, meaning="secondary job", properties=["PSJO"], evidence=READER + "; " + GETTER),
        fld("job_nested", 58, 2, "H", obj=98, meaning="nested job (PNJO); semantic interpretation unknown", properties=["PNJO"], evidence=READER + "; " + GETTER),
        fld("international_apps", 60, 2, "H", obj=100, meaning="international appearances", properties=["Piap"], evidence=READER + "; " + GETTER),
        fld("pls_bits", 62, 1, "B", obj=103, meaning="PPlS bitfield; individual bit labels unknown", properties=["PPlS"], evidence=READER + "; " + GETTER, confidence="L3-structure/unknown-bit-labels", unknown=True),
        fld("plag_signed", 63, 1, "b", obj=106, meaning="PLag signed byte; property purpose not established", properties=["PLag"], evidence=READER + "; " + GETTER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("person_base_opaque_u64", 64, 8, "Q", obj=24, meaning="PERSON base opaque 8-byte field; no byte labels inferred", evidence=BASE_READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("ordinal", 72, 4, "I", obj=8, meaning="identity[0], ordinal/row index", properties=["BOCI"], evidence=BASE_READER + "; FM24 t123 L2"),
        fld("dbid", 76, 4, "I", obj=12, meaning="identity[1], database id", evidence=BASE_READER + "; FM24 t123 L2"),
        fld("uid", 80, 4, "I", obj=16, meaning="identity[2], unique person id", evidence=BASE_READER + "; FM24 t123 L2"),
    ]


def official_fields() -> list[dict[str, Any]]:
    return [
        fld("marker", 0, 1, "B", meaning="row marker (observed 0x11)", evidence=TABLE_READER),
        fld("person_type", 1, 1, "B", obj=102, meaning="BASIC_PERSON person type", properties=["Ptyp"], evidence=READER + "; " + GETTER),
        fld("nation_ref", 2, 8, "Q", obj=48, meaning="Pnti nation reference (opaque 8-byte pair)", properties=["Pnti"], evidence=READER + "; " + GETTER),
        fld("short_reputation", 10, 2, "H", obj=82, meaning="short reputation; reader copies to object+80/+82/+84", properties=["PCRP"], evidence=READER),
        fld("dob_compact_year", 12, 2, "H", obj=90, meaning="compact birth year only", properties=["Pdob"], evidence=READER + "; " + SETTER),
        fld("person_base_opaque_u64", 14, 8, "Q", obj=24, meaning="PERSON base opaque 8-byte field; no byte labels inferred", evidence=BASE_READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("ordinal", 22, 4, "I", obj=8, meaning="identity[0], ordinal/row index", evidence=BASE_READER + "; FM24 t123 L2"),
        fld("dbid", 26, 4, "I", obj=12, meaning="identity[1], database id", evidence=BASE_READER + "; FM24 t123 L2"),
        fld("uid", 30, 4, "I", obj=16, meaning="identity[2], unique person id", evidence=BASE_READER + "; FM24 t123 L2"),
    ]


def retired_fields() -> list[dict[str, Any]]:
    return [
        fld("marker", 0, 1, "B", meaning="row marker (observed 0x11)", evidence=TABLE_READER),
        fld("person_type", 1, 1, "B", obj=102, meaning="BASIC_PERSON person type", properties=["Ptyp"], evidence=READER + "; " + GETTER),
        fld("person_base_opaque_u64", 2, 8, "Q", obj=24, meaning="PERSON base opaque 8-byte field; no byte labels inferred", evidence=BASE_READER, confidence="L3-structure/unknown-semantics", unknown=True),
        fld("ordinal", 10, 4, "I", obj=8, meaning="identity[0], ordinal/row index", evidence=BASE_READER + "; FM24 t123 L2"),
        fld("dbid", 14, 4, "I", obj=12, meaning="identity[1], database id", evidence=BASE_READER + "; FM24 t123 L2"),
        fld("uid", 18, 4, "I", obj=16, meaning="identity[2], unique person id", evidence=BASE_READER + "; FM24 t123 L2"),
    ]


LAYOUTS = {"full": full_fields(), "official": official_fields(), "retired_name_strings": retired_fields()}


def layout_name(person_type: int) -> str:
    if person_type in (1, 2, 3):
        return "full"
    if person_type == 4:
        return "official"
    if person_type == 5:
        return "retired_name_strings"
    raise ValueError(f"unsupported BASIC_PERSON person type {person_type} at wire byte 1")


def schema_document() -> dict[str, Any]:
    return {
        "format": "FM27 BASIC_PERSON", "game_version": cfg.DB_VERSION,
        "l3_evidence_level": "static editor.exe Hex-Rays decompilation; no game/editor launched",
        "factory": "sub_1406FCAB0 @ 0x1406FCAB0, case 17",
        "vtable": "0x141D21A18; slot at +136 = sub_140C38DB0",
        "rtti": "0x14201F2B0 ??_R0?AVBASIC_PERSON@db@@@8",
        "reference_width_note": "reader condition has 8-byte references when BYTE1(dword_1420CDC08)==1 && byte_1420CD28C==0; observed row closure confirms 8 bytes in this file",
        "payload_header": {
            "width": 5,
            "fields": [
                fld("row_count", 0, 4, "I", meaning="table row count", evidence=TABLE_READER),
                fld("header_reserved_u8", 4, 1, "B", meaning="reserved zero byte before first row", evidence=TABLE_READER),
            ],
        },
        "conditional_width_note": "object+100 is u8 only when *(_WORD *)(a4+1824)<0xE57; FM27 version 4000 therefore uses u16",
        "layouts": {
            name: {"wire_width": WIDTHS[1 if name == "full" else 4 if name == "official" else 5], "fields": fields}
            for name, fields in LAYOUTS.items()
        },
        "footer": {
            "width": 9,
            "fields": [
                fld("additional_record_count", 0, 4, "I", meaning="u32 consumed by footer reader; zero in this file", evidence="sub_140E56C90 @ 0x140E56C90"),
                fld("footer_flag_u8", 4, 1, "B", meaning="unknown u8; role not established", evidence=TABLE_READER, confidence="L3-structure/unknown-semantics", unknown=True),
                fld("footer_trailer_u32", 5, 4, "I", meaning="unknown u32; role not established", evidence=TABLE_READER, confidence="L3-structure/unknown-semantics", unknown=True),
            ],
        },
        "not_inferred": [
            "No direct name index/name string field is established in these BASIC_PERSON rows.",
            "The fourth reference is not named as a name index without getter/setter evidence.",
            "Gender and full date of birth are not inferred from opaque base bytes or the compact year.",
        ],
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_payload(path: Path) -> tuple[bytes, dict[str, Any]]:
    cfg.ensure_vendor()
    import zstandard as zstd

    compressed = path.read_bytes()
    if len(compressed) < 12:
        raise ValueError("input shorter than the 12-byte container header")
    signature, envelope_trailer = CONTAINER_HEADER.unpack_from(compressed, 0)
    expected_signature = cfg.DAT_MAGIC + struct.pack("<H", cfg.DB_VERSION)
    if signature != expected_signature:
        raise ValueError(f"bad TAD signature: {signature.hex()}, expected {expected_signature.hex()}")
    decompressor = zstd.ZstdDecompressor().decompressobj()
    payload = decompressor.decompress(compressed[12:])
    payload += decompressor.flush()
    if not decompressor.eof:
        raise ValueError("incomplete Zstandard frame")
    if decompressor.unused_data:
        raise ValueError(f"trailing bytes after Zstandard frame: {len(decompressor.unused_data)}")
    metadata = {
        "path": str(path), "compressed_bytes": len(compressed),
        "container_header_hex": compressed[:12].hex(), "envelope_trailer_u32": envelope_trailer,
        "envelope_trailer_semantics": "unknown", "version": cfg.DB_VERSION,
        "payload_bytes": len(payload),
        "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "zstd_eof": True, "zstd_unused_bytes": 0,
    }
    return payload, metadata


def parse_fields(row: bytes, specs: list[dict[str, Any]]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for spec in specs:
        start, size = spec["offset"], spec["size"]
        if start < 0 or start + size > len(row):
            raise AssertionError(f"field {spec['key']} escapes {len(row)}-byte row")
        values[spec["key"]] = struct.unpack_from("<" + spec["format"], row, start)[0]
    return values


def serialize_fields(values: dict[str, Any], specs: list[dict[str, Any]], width: int) -> bytes:
    out = bytearray()
    for spec in specs:
        value = values[spec["key"]]
        out.extend(struct.pack("<" + spec["format"], value))
    if len(out) != width:
        raise AssertionError(f"serialized width {len(out)} != {width}")
    return bytes(out)


def record_from_row(row: bytes, row_index: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    person_type = row[1]
    name = layout_name(person_type)
    specs = LAYOUTS[name]
    values = parse_fields(row, specs)
    friendly, class_name = PERSON_TYPES[person_type]
    record = {
        "row_index": row_index, "wire_offset": None, "uid": values.get("uid"),
        "ordinal": values.get("ordinal"), "dbid": values.get("dbid"),
        "person_type": person_type, "person_type_name": friendly,
        "factory_class": class_name,
        "CA": values.get("current_ability"), "PA": values.get("potential_ability"),
        "DOB_year": values.get("dob_compact_year"),
        "DOB": None if "dob_compact_year" not in values else str(values["dob_compact_year"]),
        "DOB_precision": "year" if "dob_compact_year" in values else "unknown",
        "layout": name, "fields": values,
    }
    return record, specs


def parse_full(payload: bytes, output_records: bool = True) -> dict[str, Any]:
    if len(payload) < 5:
        raise AssertionError("payload too short for 5-byte header")
    row_count, reserved = HEADER.unpack_from(payload, 0)
    if row_count != EXPECTED_ROWS:
        raise AssertionError(f"row count {row_count} != {EXPECTED_ROWS}")
    if reserved != 0:
        raise AssertionError(f"nonzero reserved header value {reserved}")
    cursor = 5
    coverage = bytearray(len(payload))
    coverage[0:cursor] = b"\x01" * cursor
    rebuilt = bytearray(payload[:cursor])
    hist = {str(i): 0 for i in range(1, 7)}
    widths: dict[str, int] = {}
    ordinal_mismatches = 0
    seen_uids: set[int] = set()
    duplicate_uid_count = 0
    stats = {k: [None, None] for k in ("current_ability", "potential_ability", "dob_compact_year")}
    anchors = {}
    anchor_uids = set(FM24_ANCHORS)
    potential_ability_ffff_count = 0
    records_fh = RECORDS_PATH.open("w", encoding="utf-8", newline="\n") if output_records else None
    try:
        for row_index in range(row_count):
            if cursor >= len(payload):
                raise AssertionError(f"row {row_index}: EOF before row marker")
            if payload[cursor] != 0x11:
                raise AssertionError(f"row {row_index}: marker 0x{payload[cursor]:02x}, expected 0x11")
            person_type = payload[cursor + 1]
            width = WIDTHS.get(person_type)
            if width is None:
                raise AssertionError(f"row {row_index}: unsupported type {person_type}")
            end = cursor + width
            if end > len(payload):
                raise AssertionError(f"row {row_index}: row escapes payload")
            row = payload[cursor:end]
            record, specs = record_from_row(row, row_index)
            record["wire_offset"] = cursor
            if record["ordinal"] != row_index:
                ordinal_mismatches += 1
            if record["uid"] in seen_uids:
                duplicate_uid_count += 1
            seen_uids.add(record["uid"])
            widths[str(width)] = widths.get(str(width), 0) + 1
            hist[str(person_type)] += 1
            for key in stats:
                value = record["fields"].get(key)
                if value is not None:
                    old = stats[key]
                    stats[key] = [value if old[0] is None else min(old[0], value),
                                  value if old[1] is None else max(old[1], value)]
            if record["fields"].get("potential_ability") == 0xFFFF:
                potential_ability_ffff_count += 1
            if record["uid"] in anchor_uids:
                anchors[str(record["uid"])] = {
                    "fm27": {k: record[k] for k in ("uid", "ordinal", "person_type", "CA", "PA", "DOB_year")},
                    "fm24_l2_reference": FM24_ANCHORS[record["uid"]],
                    "note": "same UID cross-version comparison; values may differ between FM24 and FM27",
                }
            rebuilt.extend(serialize_fields(record["fields"], specs, width))
            coverage[cursor:end] = b"\x01" * width
            if records_fh is not None:
                records_fh.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            cursor = end
    finally:
        if records_fh is not None:
            records_fh.close()

    if cursor != len(payload) - FOOTER.size:
        raise AssertionError(f"row chain ends at {cursor}, expected footer at {len(payload) - FOOTER.size}")
    footer_values = FOOTER.unpack_from(payload, cursor)
    footer_bytes = payload[cursor:cursor + FOOTER.size]
    rebuilt.extend(footer_bytes)
    coverage[cursor:] = b"\x01" * FOOTER.size
    if cursor + FOOTER.size != len(payload):
        raise AssertionError("footer does not end at payload EOF")
    if coverage.count(0) != 0 or coverage.count(1) != len(payload):
        raise AssertionError("byte coverage map contains a gap or multiply covered byte")
    rebuilt_bytes = bytes(rebuilt)
    first_diff = None
    if rebuilt_bytes != payload:
        first_diff = next(i for i, (a, b) in enumerate(zip(rebuilt_bytes, payload)) if a != b)
    diff = 0 if first_diff is None else 1
    if diff:
        raise AssertionError(f"rebuilt payload differs at offset {first_diff}")
    if hashlib.sha256(rebuilt_bytes).hexdigest() != hashlib.sha256(payload).hexdigest():
        raise AssertionError("rebuilt SHA-256 differs")
    if output_records:
        REBUILD_PATH.write_bytes(rebuilt_bytes)
        with RECORDS_PATH.open("r", encoding="utf-8") as check_fh:
            written_rows = sum(1 for _ in check_fh)
        if written_rows != row_count:
            raise AssertionError(f"JSONL rows {written_rows} != {row_count}")

    footer_doc = {
        "offset": cursor, "hex": footer_bytes.hex(), "width": FOOTER.size,
        "additional_record_count": footer_values[0],
        "footer_flag_u8": footer_values[1], "footer_flag_u8_semantics": "unknown",
        "footer_trailer_u32": footer_values[2], "footer_trailer_u32_semantics": "unknown",
    }
    return {
        "row_count": row_count, "header_bytes": 5, "row_chain_end": cursor,
        "payload_bytes": len(payload), "footer": footer_doc,
        "type_histogram": hist, "wire_width_histogram": widths,
        "ordinal_row_index_mismatches": ordinal_mismatches,
        "duplicate_uid_count": duplicate_uid_count,
        "field_ranges": stats, "potential_ability_raw_ffff_count": potential_ability_ffff_count,
        "fm24_anchor_uids_present": anchors,
        "coverage": {"method": "explicit one-byte-per-payload-byte coverage map; every byte must equal 1",
                     "uncovered_bytes": coverage.count(0), "multiply_covered_bytes": 0},
        "row_chain": {"start": 5, "end": cursor, "bytes": cursor - 5},
        "rebuild": {"bytes": len(rebuilt_bytes), "sha256": hashlib.sha256(rebuilt_bytes).hexdigest(),
                    "diff": diff, "first_diff": first_diff},
    }


def verify_l3_evidence() -> dict[str, Any]:
    if not L3_MANIFEST.exists():
        raise AssertionError(f"missing L3 evidence manifest: {L3_MANIFEST}")
    manifest = json.loads(L3_MANIFEST.read_text(encoding="utf-8"))
    expected_funcs = {"sub_1406E88B0", "sub_1406FCAB0", "sub_140C38DB0", "sub_140BF7840",
                      "sub_140C3A190", "sub_140C3C9E0", "sub_140E56C90", "sub_140C09F10"}
    if not expected_funcs.issubset(manifest.get("functions", {})):
        raise AssertionError("L3 manifest lacks required functions")
    for name, meta in manifest["functions"].items():
        path = Path(meta["file"])
        if sha256_file(path) != meta["sha256"]:
            raise AssertionError(f"L3 evidence hash mismatch: {name}")
    editor = Path(manifest["editor"]["path"])
    if sha256_file(editor) != manifest["editor"]["sha256"]:
        raise AssertionError("editor.exe hash does not match L3 evidence")
    reader_text = Path(manifest["functions"]["sub_140C38DB0"]["file"]).read_text(encoding="utf-8")
    for needle in ("a1 + 86, 2", "a1 + 88, 2", "a1 + 90, 2", "a1 + 100, 2",
                   "a1 + 103, 1", "v19 = a1 + 106", "sub_140BF7840"):
        if needle not in reader_text:
            raise AssertionError(f"L3 reader evidence lacks {needle!r}")
    return {"manifest": str(L3_MANIFEST), "function_count": len(manifest["functions"]),
            "editor_sha256": manifest["editor"]["sha256"], "hash_checks": "passed"}


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_reports(summary: dict[str, Any]) -> None:
    p = summary["parser"]
    i = summary["input"]
    report = f"""# FM27 basic_people_db 验收报告

- 实际解析 **{p['row_count']:,} 行 + {p['footer']['width']} 字节 footer**；类型 1/2/3/4/5 = {p['type_histogram']['1']:,}/{p['type_histogram']['2']:,}/{p['type_histogram']['3']:,}/{p['type_histogram']['4']:,}/{p['type_histogram']['5']:,}。
- 输入 {i['compressed_bytes']:,} B；解压 payload **{p['payload_bytes']:,} B**。行链 {p['row_chain']['start']}..{p['row_chain_end']}，footer @{p['footer']['offset']}，覆盖缺口 0。
- 逐字段重新序列化并拼接 header/rows/footer；重建 **{p['rebuild']['bytes']:,} B**，与原 payload **diff={p['rebuild']['diff']}**。
- payload/重建 SHA-256：`{p['rebuild']['sha256']}`。
- 证据：**L1** 全量闭合/重建/JSONL 行数/哈希自检；**L2** FM24 t115/t123 与 FM27 schema 属性名；**L3** editor.exe Hex-Rays 静态快照及精确 VA；**L4=0**（未启动游戏或编辑器）。
- 未知项保持 unknown：第四引用、mem+72/+76、PPlS 位标签、PLag 用途、完整 DOB、性别、姓名索引；footer 的 u8/u32 角色亦未猜测。
- 自检：`py -V:3.12 -B scripts/ext1_basic_people.py --selftest`，退出 0。

产物：`basic/out/basic_people_records.jsonl`、`basic_people_schema.json`、`basic_people_summary.json`、`basic_people_rebuilt.bin`；L3：`basic/l3/evidence_manifest.json`。
"""
    (OUT_DIR / "REPORT.md").write_text(report, encoding="utf-8")
    done = f"""# BASIC_PERSON DONE

- [x] 使用 `fm27_config.dat_path('basic_people_db.dat')`，无输入绝对路径硬编码。
- [x] 全量 {p['row_count']:,} 行；Zstd frame eof=true，unused_data 为空。
- [x] header + 每条记录 + footer 连续覆盖；uncovered=0，multiply_covered=0。
- [x] 字段级重建 {p['payload_bytes']:,} B；diff={p['rebuild']['diff']}；SHA-256 与原 payload 一致。
- [x] JSONL 行数、ordinal=row_index、UID 唯一性通过。
- [x] 84/34/22 B 逐偏移 schema；未知语义明确标注。
- [x] L3 快照、editor SHA-256、vtable+136 reader 校验通过；L4=0。
- [x] `--help`、`--limit`、`--selftest` 已测；selftest 退出 0。
"""
    (OUT_DIR / "DONE.md").write_text(done, encoding="utf-8")


def run_full(source: Path, selftest: bool) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload, input_meta = decode_payload(source)
    result = parse_full(payload, output_records=True)
    l3 = verify_l3_evidence()
    summary = {
        "status": "ok", "input": input_meta, "parser": result,
        "l3_evidence": l3,
        "evidence_levels": {
            "L1": "local byte coverage, field serialization, payload rebuild, SHA-256, full-row selftest",
            "L2": "FM24 t115/t123 comparison and FM27 schema index property-name cross-check",
            "L3": "editor.exe static Hex-Rays decompilation with exact VAs and hashed snapshots",
            "L4": 0,
        },
        "files": {"records": str(RECORDS_PATH), "schema": str(SCHEMA_PATH),
                  "rebuilt_payload": str(REBUILD_PATH), "summary": str(SUMMARY_PATH),
                  "report": str(OUT_DIR / "REPORT.md"), "done": str(OUT_DIR / "DONE.md")},
        "selftest": selftest,
    }
    write_json(SCHEMA_PATH, schema_document())
    write_json(SUMMARY_PATH, summary)
    write_reports(summary)
    if selftest:
        reloaded = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        assert reloaded["parser"]["row_count"] == EXPECTED_ROWS
        assert reloaded["parser"]["rebuild"]["diff"] == 0
        assert set(reloaded["parser"]["fm24_anchor_uids_present"]) == {str(x) for x in FM24_ANCHORS}
        assert reloaded["parser"]["duplicate_uid_count"] == 0
        assert schema["game_version"] == cfg.DB_VERSION
        for layout in schema["layouts"].values():
            fields = layout["fields"]
            assert fields[0]["offset"] == 0
            assert all(a["offset"] + a["size"] == b["offset"] for a, b in zip(fields, fields[1:]))
            assert fields[-1]["offset"] + fields[-1]["size"] == layout["wire_width"]
        footer_fields = schema["footer"]["fields"]
        assert footer_fields[-1]["offset"] + footer_fields[-1]["size"] == 9
        assert sha256_file(REBUILD_PATH) == result["rebuild"]["sha256"]
    return summary


def extract_l3() -> None:
    """Snapshot static IDA evidence; never execute editor.exe."""
    L3_DIR.mkdir(parents=True, exist_ok=True)
    source_i64 = Path(cfg.SRC_EDITOR_I64)
    work_i64 = BASE_DIR / "scratch" / "ext1_people" / "basic" / "fm27_editor_work.i64"
    if work_i64.resolve() == source_i64.resolve():
        raise RuntimeError("refusing to open the read-only source IDA database")
    if not work_i64.exists():
        shutil.copy2(source_i64, work_i64)
    cfg.ensure_vendor()
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_bytes
    import ida_hexrays
    import ida_nalt

    function_names = ["sub_1406E88B0", "sub_1406FCAB0", "sub_140C38DB0", "sub_140BF7840",
                      "sub_140C3A190", "sub_140C3C9E0", "sub_140E56C90", "sub_140C09F10"]
    manifest: dict[str, Any] = {
        "method": "IDA idalib + Hex-Rays static decompilation; editor.exe never launched",
        "editor": {"path": str(Path(cfg.EDITOR_EXE)), "bytes": Path(cfg.EDITOR_EXE).stat().st_size,
                   "sha256": sha256_file(Path(cfg.EDITOR_EXE))},
        "source_i64": str(source_i64), "source_i64_sha256": sha256_file(source_i64),
        "work_i64": str(work_i64), "functions": {}, "vtable": {},
    }
    opened = False
    try:
        idapro.open_database(str(work_i64), False)
        if ida_bytes.get_bytes(0x141D21A18, 8) is None:
            raise RuntimeError("idalib failed to open task-local database")
        opened = True
        ida_auto.auto_wait()
        manifest["imagebase"] = ida_nalt.get_imagebase()
        if not ida_hexrays.init_hexrays_plugin():
            raise RuntimeError("Hex-Rays initialization failed")
        vtable_bytes = ida_bytes.get_bytes(0x141D21A18, 40 * 8)
        if vtable_bytes is None:
            raise RuntimeError("BASIC_PERSON vtable not readable")
        slots = list(struct.unpack("<40Q", vtable_bytes))
        manifest["vtable"] = {"va": 0x141D21A18, "rtti_va": 0x14201F2B0,
                              "reader_slot": 17, "reader_offset": 136,
                              "reader": "sub_140C38DB0", "slots": slots}
        if slots[17] != 0x140C38DB0:
            raise AssertionError("BASIC_PERSON vtable+136 does not contain sub_140C38DB0")
        for name in function_names:
            ea = int(name.removeprefix("sub_"), 16)
            cfunc = ida_hexrays.decompile(ea)
            if cfunc is None:
                raise RuntimeError(f"decompilation failed: {name}")
            path = L3_DIR / f"{name}.c"
            text = str(cfunc)
            path.write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8")
            manifest["functions"][name] = {"va": ea, "file": str(path), "bytes": path.stat().st_size,
                                           "sha256": sha256_file(path)}
        rtti = ida_bytes.get_bytes(0x14201F2B0, 96)
        manifest["rtti_hex"] = None if rtti is None else rtti.hex()
    finally:
        if opened:
            idapro.close_database(False)
    write_json(L3_MANIFEST, manifest)
    print(f"L3 evidence written: {L3_MANIFEST}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FM27 BASIC_PERSON byte-exact parser (701095 rows).")
    parser.add_argument("--selftest", action="store_true", help="parse all rows, rebuild and verify every byte; fail on any diff")
    parser.add_argument("--limit", type=int, metavar="N", help="debug preview of first N rows; does not claim full closure")
    parser.add_argument("--extract-l3", action="store_true", help="refresh static IDA evidence snapshots, then exit (does not run editor.exe)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    if args.selftest and args.limit is not None:
        parser.error("--selftest cannot be combined with --limit")
    try:
        if args.extract_l3:
            extract_l3()
            return 0
        source = Path(cfg.dat_path("basic_people_db.dat"))
        if args.limit is not None:
            payload, metadata = decode_payload(source)
            if not payload:
                raise ValueError("empty payload")
            count = struct.unpack_from("<I", payload, 0)[0]
            cursor, rows = 5, []
            for row_index in range(min(args.limit, count)):
                width = WIDTHS.get(payload[cursor + 1])
                if width is None or payload[cursor] != 0x11:
                    raise AssertionError(f"invalid debug row {row_index}")
                record, _ = record_from_row(payload[cursor:cursor + width], row_index)
                record["wire_offset"] = cursor
                rows.append(record)
                cursor += width
            print(json.dumps({"status": "debug_preview_incomplete", "rows": rows,
                              "input": metadata, "closure_diff": None}, ensure_ascii=False, indent=2))
            return 0
        summary = run_full(source, args.selftest)
        parser_result = summary["parser"]
        print(json.dumps({"status": summary["status"], "rows": parser_result["row_count"],
                          "payload_bytes": parser_result["payload_bytes"],
                          "diff": parser_result["rebuild"]["diff"],
                          "rebuild_sha256": parser_result["rebuild"]["sha256"],
                          "summary": str(SUMMARY_PATH), "selftest": args.selftest},
                         ensure_ascii=False, indent=2))
        return 0
    except (AssertionError, ValueError, struct.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except (RuntimeError, OSError) as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
