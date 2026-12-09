#!/usr/bin/env python3
"""Offline T08 sianim parser checks and JSON inventory generator."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))

import sianim_codec as sc  # noqa: E402

SOURCE = Path(r"<steam-lib>/steamapps/common/Football Manager 27\shared\data\sianim\animations")
OUT = REPO_ROOT / "tracks" / "t08_sianim_binary" / "out"
T04_CATALOG = REPO_ROOT / "tracks" / "t04_assets_sianim" / "out" / "sianim_catalog.json"

FILES = (
    "locomotion.amd",
    "locomotion_female.amd",
    "locomotion_female.cat",
    "locomotion_male.amd",
    "locomotion_male.cat",
    "locomotion_official.amd",
    "locomotion_official.cat",
    "pack.cat",
)
EXPECTED_SIZES = {
    "locomotion.amd": 5,
    "locomotion_female.amd": 7_076_130,
    "locomotion_female.cat": 29_717_081,
    "locomotion_male.amd": 8_259_025,
    "locomotion_male.cat": 35_442_004,
    "locomotion_official.amd": 648_569,
    "locomotion_official.cat": 3_026_725,
    "pack.cat": 29_805_693,
}
EXPECTED_AMD_COUNTS = {
    "locomotion_male.amd": 1_447,
    "locomotion_female.amd": 1_503,
    "locomotion_official.amd": 2_550,
}
EXPECTED_NAME_ROOTS = {
    "STABcutscene": 1,
    "cutscene": 876,
    "female": 1_607,
    "game": 44,
    "male": 3_292,
}


def _read_sources() -> tuple[dict[str, bytes], list[dict[str, Any]]]:
    blobs: dict[str, bytes] = {}
    records: list[dict[str, Any]] = []
    for filename in FILES:
        path = SOURCE / filename
        raw = path.read_bytes()
        blobs[filename] = raw
        parsed = sc.parse_amd(raw, filename) if filename.endswith(".amd") else sc.parse_cat(raw, filename)
        records.append({
            "filename": filename,
            "source_relative_path": f"shared/data/sianim/animations/{filename}",
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "first_16_bytes_hex": raw[:16].hex(" "),
            "parsed": parsed,
        })
    return blobs, records


def _schema_context() -> dict[str, Any] | None:
    if not T04_CATALOG.is_file():
        return None
    catalog = json.loads(T04_CATALOG.read_text(encoding="utf-8"))
    return {
        "source": "tracks/t04_assets_sianim/out/sianim_catalog.json",
        "file_counts": catalog.get("file_counts"),
        "schema_count": catalog.get("schemas", {}).get("count"),
        "feature_count_distribution": catalog.get("schemas", {}).get("feature_count_distribution"),
        "event_families": catalog.get("schemas", {}).get("event_families"),
        "relationship_to_amd_cat": "未在目录中建立二进制条目到 JSON schema 的逐项映射；仅作旁证上下文。",
    }


def _name_comparison(records: list[dict[str, Any]]) -> dict[str, Any]:
    pack = next(item["parsed"] for item in records if item["filename"] == "pack.cat")
    catalog = pack.get("path_catalog") or {}
    names = catalog.get("names", [])
    male = {name[5:] for name in names if name.startswith("male/")}
    female = {name[7:] for name in names if name.startswith("female/")}
    common = sorted(male & female)
    return {
        "method": "只比较 pack.cat 路径名去掉首级 male/ 或 female/ 后的精确字符串；不推断骨架或动画等价性。",
        "male_path_count": sum(name.startswith("male/") for name in names),
        "female_path_count": sum(name.startswith("female/") for name in names),
        "exact_common_suffix_count": len(common),
        "male_only_suffix_count": len(male - female),
        "female_only_suffix_count": len(female - male),
        "common_suffix_examples": common,
        "official_library_name_paths": None,
        "official_note": "未发现可与 locomotion_official.cat/amd 逐项关联的独立 official 名称表。",
    }


def analyze() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, bytes]]:
    blobs, records = _read_sources()
    total = sum(len(blob) for blob in blobs.values())
    inventory = {
        "title": "FM27 sianim AMD/CAT 离线结构清单",
        "source_root": str(SOURCE),
        "read_only_source": True,
        "analysis_scope": "animations/ 下目标 8 个 AMD/CAT 文件；仅记录已验证的结构，不推定未知语义。",
        "file_count": len(records),
        "total_size_bytes": total,
        "files": records,
        "pack_name_comparison": _name_comparison(records),
        "schema_context": _schema_context(),
        "unresolved": [
            "CAT 动画数据区的完整条目边界/数量/时长/帧率/骨骼与轨道类型尚未解码。",
            "AMD 原始 start/end/tag 数值与 CAT 字节偏移、clip ID 或名称之间的单位/映射尚未证实。",
            "没有从 AMD/CAT 二进制中验证出骨架映射或压缩轨道解码规则。",
        ],
    }
    return inventory, records, blobs


def _amd_spec(records: list[dict[str, Any]]) -> dict[str, Any]:
    observed = {}
    for item in records:
        parsed = item["parsed"]
        if parsed.get("status") == "parsed":
            observed[item["filename"]] = {
                "file_size": parsed["file_size"],
                "table_count": parsed["candidate_table_count"],
                "table_end": parsed["table_end"],
                "echoed_count": parsed["echoed_count"],
                "trailing_f32": parsed["trailing_f32"],
                "payload_offset": parsed["payload_offset"],
                "row_summary": parsed["row_summary"],
            }
    tiny = next(item["parsed"] for item in records if item["filename"] == "locomotion.amd")
    return {
        "format": "FM27 sianim AMD (observed subset)",
        "endianness": "little-endian for observed integer and float fields",
        "confidence": "表格边界与字段宽度经三份完整 AMD 文件验证；payload 与字段语义未完全破译。",
        "layout": [
            {"offset": 0, "size": 1, "type": "u8", "label": "byte0", "observed_value": 4, "semantic_meaning": "unknown"},
            {"offset": 1, "size": 2, "type": "u16", "label": "row_count_candidate", "note": "在三份完整文件中等于后续 11-byte row 数量；不得套用于 5-byte stub。"},
            {"offset": 3, "size": "11 * row_count", "type": "row array", "label": "index_table", "row_fields": [
                {"offset": 0, "size": 4, "type": "u32", "label": "start", "semantic_meaning": "unknown; raw numeric range endpoint"},
                {"offset": 4, "size": 4, "type": "u32", "label": "end", "semantic_meaning": "unknown; raw numeric range endpoint"},
                {"offset": 8, "size": 2, "type": "u16", "label": "tag", "semantic_meaning": "unknown categorical value"},
                {"offset": 10, "size": 1, "type": "u8", "label": "flags", "semantic_meaning": "unknown; observed zero in parsed rows"},
            ]},
            {"offset": "3 + 11 * row_count", "size": 2, "type": "u16", "label": "echoed_count", "note": "三份完整文件中与表头 row_count 相等。"},
            {"offset": "5 + 11 * row_count", "size": 4, "type": "f32", "label": "trailing_f32", "semantic_meaning": "unknown scalar"},
            {"offset": "9 + 11 * row_count", "size": "remaining bytes", "type": "opaque payload", "note": "解析器报告按 f32 投影的字数与尾余字节，但不把其语义命名为姿态/特征/帧。"},
        ],
        "complete_file_observations": observed,
        "short_variant": {
            "file": "locomotion.amd",
            "size": tiny["file_size"],
            "bytes_hex": tiny["header_hex"],
            "status": tiny["status"],
            "note": "5 bytes 不足以容纳候选表；offset 1 的 u16=0x0c00 仅保留为原始候选值，不认定为条目数。",
        },
        "recognized_path_catalog_found_in_amd": False,
        "cat_linkage": "尚未证实 AMD start/end/tag 与对应 CAT 中具体 clip/name 的关联关系。",
    }


def _cat_spec(records: list[dict[str, Any]]) -> dict[str, Any]:
    observations = {}
    for item in records:
        if item["filename"].endswith(".cat"):
            parsed = item["parsed"]
            observations[item["filename"]] = {
                "file_size": parsed["file_size"],
                "magic_hex": parsed["magic_hex"],
                "version": parsed["version"],
                "status": parsed["status"],
                "decoded_clip_count": parsed.get("decoded_clip_count"),
                "path_catalog_count": (parsed.get("path_catalog") or {}).get("name_count"),
                "path_catalog_root_counts": (parsed.get("path_catalog") or {}).get("root_counts"),
                "path_catalog_start": (parsed.get("path_catalog") or {}).get("byte_start"),
                "path_catalog_end_exclusive": (parsed.get("path_catalog") or {}).get("byte_end_exclusive"),
                "path_catalog_trailer": parsed.get("path_catalog_trailer"),
            }
    return {
        "format": "FM27 sianim CAT (observed subset)",
        "confidence": "8-byte file header 在 4 个 CAT 中一致；pack.cat 末尾路径名块可完整提取；其余 CAT 主体仍为 opaque binary。",
        "header": [
            {"offset": 0, "size": 4, "type": "bytes", "hex": "43 41 54 00", "ascii": "CAT\\0"},
            {"offset": 4, "size": 4, "type": "u32", "endianness": "little", "observed_value": 38, "hex": "26 00 00 00"},
            {"offset": 8, "size": "remaining bytes", "type": "opaque body", "note": "未识别出经验证的完整 clip directory、数据块压缩或动画轨道解码结构。"},
        ],
        "recognized_path_catalog": {
            "file": "pack.cat",
            "range": "由 NUL 分隔的可打印 ASCII 路径名连续区间；边界与每个名称逐项验证。",
            "name_count": (observations.get("pack.cat", {}).get("path_catalog_count")),
            "root_counts": observations.get("pack.cat", {}).get("path_catalog_root_counts"),
            "trailer": observations.get("pack.cat", {}).get("path_catalog_trailer"),
            "meaning": "识别到的资源路径目录；不等同于已解码 CAT clip 条目计数。",
        },
        "file_observations": observations,
        "unresolved": [
            "male/female/official/pack CAT 的实际动画 clip 数量与边界。",
            "时长、帧率、骨骼数、轨道类型及骨架映射。",
            "压缩/量化算法与解压参数。",
            "pack.cat 路径名与三个 locomotion AMD/CAT 文件之间的逐项索引关系。",
        ],
    }


def write_json_outputs(inventory: dict[str, Any], records: list[dict[str, Any]]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    payloads = {
        "amd_format_spec.json": _amd_spec(records),
        "cat_format_spec.json": _cat_spec(records),
        "sianim_inventory.json": inventory,
    }
    for filename, payload in payloads.items():
        (OUT / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"WROTE {OUT / filename}")


def selftest(inventory: dict[str, Any], records: list[dict[str, Any]], blobs: dict[str, bytes]) -> None:
    assert len(records) == 8, f"expected 8 source files, got {len(records)}"
    assert inventory["total_size_bytes"] == sum(EXPECTED_SIZES.values())
    by_name = {item["filename"]: item for item in records}
    assert set(by_name) == set(FILES)
    for filename, size in EXPECTED_SIZES.items():
        assert by_name[filename]["size_bytes"] == size, (filename, by_name[filename]["size_bytes"], size)

    stub = by_name["locomotion.amd"]["parsed"]
    assert stub["status"] == "short_opaque_stub"
    assert stub["header_hex"] == "04 00 0c 40 71"
    for filename, count in EXPECTED_AMD_COUNTS.items():
        parsed = by_name[filename]["parsed"]
        assert parsed["status"] == "parsed", filename
        assert parsed["byte0"] == 4
        assert parsed["candidate_table_count"] == count
        assert parsed["row_summary"]["count"] == count
        assert parsed["echo_matches_table_count"] is True
        assert len(parsed["records"]) == count
        assert parsed["row_summary"]["flag_counts"] == {"0": count}
        assert parsed["row_summary"]["start_order_breaks"] == 3
        assert all(row["start"] <= row["end"] for row in parsed["records"])
        assert sc.find_path_catalog(blobs[filename]) is None

    for filename in ("locomotion_female.cat", "locomotion_male.cat", "locomotion_official.cat", "pack.cat"):
        parsed = by_name[filename]["parsed"]
        assert parsed["status"] == "header_parsed_body_opaque", filename
        assert parsed["magic_matches_CAT_NUL"] is True
        assert parsed["version"] == sc.CAT_VERSION
    pack = by_name["pack.cat"]["parsed"]
    names = pack.get("path_catalog")
    assert names and names["name_count"] == 5_820
    assert names["duplicate_name_count"] == 0
    assert names["root_counts"] == EXPECTED_NAME_ROOTS
    assert pack["path_catalog_trailer"]["u32_le"] == 419_732
    compare = inventory["pack_name_comparison"]
    assert compare["exact_common_suffix_count"] == 5
    assert compare["male_only_suffix_count"] == 3_287
    assert compare["female_only_suffix_count"] == 1_602

    print("T08 selftest: PASS")
    for filename in FILES:
        item = by_name[filename]
        p = item["parsed"]
        if p.get("status") == "parsed":
            detail = f"{p['candidate_table_count']} AMD rows"
        elif filename.endswith(".cat") and p.get("version") is not None:
            detail = f"CAT version {p['version']}"
        else:
            detail = p.get("status")
        print(f"  {filename}: {item['size_bytes']} bytes; {detail}")
    print(f"  pack.cat path names: {names['name_count']}; roots={names['root_counts']}")
    print(f"  total: {inventory['total_size_bytes']} bytes")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="parse and verify all eight read-only source files")
    group.add_argument("--write-json", action="store_true", help="write the three inventory/spec JSON files under T08 out/")
    args = parser.parse_args()
    inventory, records, blobs = analyze()
    if args.selftest:
        selftest(inventory, records, blobs)
    else:
        write_json_outputs(inventory, records)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
