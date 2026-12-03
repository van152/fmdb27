#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T14 — global-metadata.dat v39 枚举值 / 核心结构体字段的构建与验证器。

用法:
    py -V:3.12 -B scripts/t14_verify.py --build
    py -V:3.12 -B scripts/t14_verify.py --selftest

所有输入来自 Z: 只读源目录的 global-metadata.dat；所有输出仅写入
tracks/t14_il2cpp_enums_types/out/ 与 lib/il2cpp_enums.py。绝不启动或调试游戏。
"""

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "lib"))

import fm27_config as cfg
from il2cpp_v39 import MetadataV39
from il2cpp_enums import (
    STANDARD_ENUM_TRUTH,
    EnumsV39,
    T_DEFAULT_BLOB,
    T_FIELD_DEFAULT,
    read_compressed_i32,
    read_compressed_u32,
    zigzag_decode,
)

GAME = cfg.GAME_DIR
OUT = REPO / "tracks" / "t14_il2cpp_enums_types" / "out"
MD_PATH = GAME / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"

ARTIFACTS = (
    "all_fm_si_enums.json",
    "tactics_match_enums.json",
    "core_structs_fields.json",
)


def _meta() -> MetadataV39:
    return MetadataV39(MD_PATH)


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    md = _meta()
    ex = EnumsV39(md)
    validation = ex.standard_enum_validation()
    if not validation["all_pass"]:
        raise SystemExit("标准枚举铁证未全部通过，拒绝构建产物")

    fm_si = ex.fm_si_enums()
    tactics = ex.tactics_match_enums()
    structs = ex.core_structs()
    source = md.source()

    payloads = {
        "all_fm_si_enums.json": {
            "source": {
                "file": source["file"],
                "size": source["size"],
                "sha256": source["sha256"],
                "sanity": source["sanity"],
                "version": source["version"],
            },
            "note": "枚举值来自 T7 fieldDefaultValue(dataIndex:u32@6) + T8 defaultValues_blob "
                    "(IL2CPP ReadCompressedUInt32 + zigzag / 定长原始 LE)；"
                    "全部 14 个标准枚举铁证通过后才导出。",
            "validation": {
                "expected_members": validation["expected_members"],
                "matched_members": validation["matched_members"],
                "all_pass": validation["all_pass"],
            },
            "enum_count": len(fm_si),
            "enums": fm_si,
        },
        "tactics_match_enums.json": {
            "source": {"file": str(MD_PATH), "sha256": source["sha256"]},
            "note": "Tactics / Match / Position / Role / Duty / Event / UI-Skin 专题枚举汇总；"
                    "值同 all_fm_si_enums.json，均经二进制实证解码。",
            "enum_count": len(tactics),
            "enums": tactics,
        },
        "core_structs_fields.json": {
            "source": {"file": str(MD_PATH), "sha256": source["sha256"]},
            "struct_count": structs["struct_count"],
            "structs": structs["structs"],
        },
    }
    for name, obj in payloads.items():
        (OUT / name).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(f"T14 BUILD OK -> {OUT}")
    print(
        f"  validation {validation['matched_members']}/{validation['expected_members']}; "
        f"FM/SI enums {len(fm_si)}; structs {structs['struct_count']}"
    )


def _check(cond: bool, label: str, failures: list) -> None:
    status = "PASS" if cond else "FAIL"
    print(f"  [{status}] {label}")
    if not cond:
        failures.append(label)


def selftest() -> int:
    failures: list = []
    print("T14 SELFTEST")
    print("== 1. 数据源完整性 ==")
    md = _meta()
    _check(md.sanity == 0xFAB11BAF, "metadata sanity = 0xFAB11BAF", failures)
    _check(md.version == 39, "metadata version = 39", failures)
    _check(
        int(md.t(T_FIELD_DEFAULT)["stride"]) == 10,
        "T7 fieldDefaultValue stride = 10", failures,
    )
    _check(
        int(md.t(T_DEFAULT_BLOB)["size"]) > 200000,
        "T8 defaultValues blob size > 200000", failures,
    )
    ex = EnumsV39(md)
    defaults = ex.field_defaults()
    max_di = max(di for _, di in defaults.values())
    blob_size = int(md.t(T_DEFAULT_BLOB)["size"])
    _check(
        max_di == blob_size - 1,
        f"max dataIndex {max_di} == T8 size-1 {blob_size - 1} (u32@6 铁证)", failures,
    )

    print("== 2. 压缩整数原语 ==")
    cases = [
        (b"\x00", 0), (b"\x02", 1), (b"\x40", 32),
        (b"\x01", -1), (b"\x03", -2),
        (b"\x80\x80", 64), (b"\x81\x00", 128),
        (b"\xC0\x00\x40\x00", 8192),
        (b"\xF0\x00\x00\x00\x80", 1073741824),
    ]
    ok = True
    for raw, expected in cases:
        try:
            val, _ = read_compressed_i32(raw + b"\x00" * 8, 0)
        except Exception:
            val = None
        if val != expected:
            ok = False
            print(f"    raw={raw.hex()}: got {val}, expected {expected}")
    _check(ok, "压缩整数 zigzag 原语 (含 -1/-2/边界)", failures)
    _check(zigzag_decode(0xFFFFFFFF) == -2147483648, "zigzag(0xFFFFFFFF) = int.MinValue", failures)
    _check(read_compressed_u32(b"\xff", 0) == (0xFFFFFFFF, 1), "0xFF 特殊编码", failures)

    print("== 3. 标准枚举铁证（二进制实证，禁止臆测）==")
    validation = ex.standard_enum_validation()
    for c in validation["checks"]:
        _check(
            c["status"] == "pass",
            f"{c['name']} {c['matched']}/{c['total']}" + (
                f" mismatch={c['mismatches']}" if c.get("mismatches") else ""
            ),
            failures,
        )
    _check(
        validation["all_pass"] and validation["matched_members"] >= 130,
        f"标准枚举总计 {validation['matched_members']}/{validation['expected_members']} 全部通过",
        failures,
    )

    print("== 4. 全量枚举解析无报错 ==")
    enums = ex.all_enums()
    total_members = sum(int(e["member_count"]) for e in enums)
    decoded_members = sum(int(e["decoded_count"]) for e in enums)
    _check(len(enums) >= 2100, f"枚举类型数 {len(enums)} >= 2100", failures)
    _check(total_members >= 19000, f"枚举成员总数 {total_members} >= 19000", failures)
    _check(
        decoded_members == total_members,
        f"全部 {total_members} 个成员均有实证解码值", failures,
    )

    print("== 5. FM.*/SI.* 枚举完整性 ==")
    fm_si = ex.fm_si_enums()
    fm_count = sum(1 for n in fm_si if n.startswith("FM."))
    si_count = sum(1 for n in fm_si if n.startswith("SI."))
    _check(len(fm_si) >= 220, f"FM/SI 枚举数 {len(fm_si)} >= 220", failures)
    _check(fm_count > 0 and si_count > 0, f"FM.*={fm_count}, SI.*={si_count}", failures)
    _check(
        all(v["decoded_count"] == v["member_count"] for v in fm_si.values()),
        "所有 FM/SI 枚举成员全部解码", failures,
    )

    print("== 6. 关键专题枚举抽查 ==")
    spot = {
        "FM.UI.TacticMentalities": {
            "None": 0, "VeryDefensive": 1, "Defensive": 2, "Cautious": 3,
            "Balanced": 4, "Positive": 5, "Attacking": 6, "VeryAttacking": 7,
        },
        "FM.UI.TacticalStyles": {"Invalid": -1, "ControlPossession": 0, "Gegenpress": 1},
        "FM.UI.Formation": {"FormationNotSet": 0, "FormationStart": 1, "Formation442": 3},
        "FM.Match.MatchEventType": {"Goal": 0, "Foul": 1, "FreeKick": 2, "CornerKick": 3},
    }
    for full, expected in spot.items():
        got = fm_si.get(full, {}).get("values", {})
        ok = all(got.get(k) == v for k, v in expected.items())
        _check(ok, f"{full} 关键值匹配 {expected}", failures)

    print("== 7. 核心结构体字段 ==")
    structs = ex.core_structs()
    _check(structs["struct_count"] > 50, f"桥接结构体数 {structs['struct_count']} > 50", failures)
    _check(
        all(len(s["fields"]) == s["field_count"] for s in structs["structs"]),
        "所有结构体字段列表完整", failures,
    )

    print("== 8. 产物文件 ==")
    for name in ARTIFACTS:
        p = OUT / name
        _check(p.exists() and p.stat().st_size > 0, f"{name} 已生成且非空", failures)
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                _check(isinstance(data, dict) and len(data) > 0, f"{name} JSON 可解析", failures)
            except Exception as exc:
                _check(False, f"{name} JSON 解析失败: {exc}", failures)

    print()
    if failures:
        print(f"SELFTEST FAILED: {len(failures)} 项失败")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("SELFTEST PASSED: 所有校验通过，RC=0")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="T14 IL2CPP enums/types verify")
    parser.add_argument("--build", action="store_true", help="生成 T14 JSON 产物")
    parser.add_argument("--selftest", action="store_true", help="执行全量自检")
    args = parser.parse_args()
    if args.build:
        build()
        return 0
    if args.selftest:
        return selftest()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
