#!/usr/bin/env python3
"""T12 offline inventory, cross-version diff and artifact self-test.

Run with: py -V:3.12 -B scripts\\t12_verify.py --selftest
Only the installed database tree is read; all generated files stay in this repo.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import traceback
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "lib"))
import db_evolution as evo  # noqa: E402
import fm27_config as cfg  # noqa: E402

SOURCE_ROOT = cfg.GAME_DIR / "shared" / "data" / "database" / "db"
OUT_DIR = REPO_ROOT / "tracks" / "t12_db_evolution" / "out"
VERSIONS = evo.VERSIONS
FOCUS_FILES = (
    "server_db.dat", "client_db.dat", "people_db.dat", "basic_people_db.dat",
    "pl_hist_dt.dat", "non_pl_hist_dt.dat", "pl_hist_id.dat",
    "non_pl_hist_id.dat", "lang_db.dat", "lang_update_db.dat",
)


class VerifyError(RuntimeError):
    """A failed local-evidence or artifact consistency check."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise VerifyError(message)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def _decode_fmf_member(version: str, filename: str, member_path: str) -> bytes:
    """Read/decompress one member from the immutable installation tree."""
    source = evo.version_dir(SOURCE_ROOT, version) / filename
    raw = source.read_bytes()
    _offset, info = evo.parse_fmf(raw, filename)
    member = next((m for m in info.members if m["path"] == member_path), None)
    require(member is not None, f"{version}/{filename}: missing {member_path}")
    start = info.base + member["offset"]
    frame = raw[start:start + member["packed_size"]]
    require(len(frame) == member["packed_size"], f"{filename}:{member_path}: truncated member")
    if frame[:4] == evo.ZSTD_MAGIC:
        obj = evo.zstandard.ZstdDecompressor().decompressobj()
        payload = obj.decompress(frame)
        require(obj.eof and not obj.unused_data,
                f"{filename}:{member_path}: member is not exactly one Zstd frame")
    else:
        # The T12 member inspector supports stored/zlib legacy members too.
        import zlib
        if len(frame) >= 2 and frame[0] & 15 == 8 and int.from_bytes(frame[:2], "big") % 31 == 0:
            payload = zlib.decompress(frame)
        else:
            payload = frame
    require(len(payload) == member["size"],
            f"{filename}:{member_path}: unpacked size differs from directory")
    return payload


def validate_2700_fixed_strides() -> list[dict[str, Any]]:
    """Recheck T17's three ordinal-backed row widths from source member bytes."""
    specs = (
        ("server_db.dat", "server_db/table_21.dat", 181, 170, 52406),
        ("client_db.dat", "client_db/table_21.dat", 38, 27, 52406),
        ("client_db.dat", "client_db/table_25.dat", 127, 116, 8084),
    )
    verified = []
    for filename, member_path, expected_width, ordinal_offset, expected_count in specs:
        payload = _decode_fmf_member("2700", filename, member_path)
        require(payload[:6] == evo.DAT_MAGIC and len(payload) >= 12,
                f"2700/{filename}:{member_path}: missing inner tad. header")
        version_word = struct.unpack_from("<H", payload, 6)[0]
        count = struct.unpack_from("<I", payload, 8)[0]
        data_bytes = len(payload) - 12
        require(count == expected_count,
                f"2700/{filename}:{member_path}: count {count} != {expected_count}")
        trailing_bytes = data_bytes - count * expected_width
        require(trailing_bytes == 10,
                f"2700/{filename}:{member_path}: expected 10 observed tail bytes, got {trailing_bytes}")
        require(ordinal_offset + 4 <= expected_width,
                f"2700/{filename}:{member_path}: ordinal offset outside row")
        matching = 0
        for ordinal in range(count):
            value = struct.unpack_from("<I", payload,
                                       12 + ordinal * expected_width + ordinal_offset)[0]
            matching += value == ordinal
        require(matching == count,
                f"2700/{filename}:{member_path}: ordinal checks {matching}/{count}")
        verified.append({
            "source_file": filename,
            "member_path": member_path,
            "member_inner_header_hex": payload[:12].hex(),
            "inner_version_word_u16_at_6": version_word,
            "declared_count_u32_at_8": count,
            "member_payload_bytes": len(payload),
            "record_data_relative_offset": 12,
            "record_stride_bytes": expected_width,
            "trailing_bytes_after_stride_records": trailing_bytes,
            "trailing_bytes_hex": payload[-trailing_bytes:].hex(),
            "ordinal_field_relative_offset": ordinal_offset,
            "ordinal_field_value_rule": "u32 at each row equals zero-based row ordinal",
            "ordinal_matches": matching,
            "confidence": "high: count*stride plus verified 10-byte tail; every ordinal checked against source bytes",
        })
    return verified


def _fmt_bytes(value: int | None) -> str:
    return "—" if value is None else f"{value:,}"


def _member_count_changes(t: dict[str, Any]) -> tuple[int, int]:
    return (len(t["inner_declared_count_changes"]),
            len(t["exact_stride_candidate_changes"]))


def build_report(matrix: dict[str, Any], transitions: dict[str, Any],
                 fixed_strides: list[dict[str, Any]]) -> str:
    per = matrix["per_version"]
    lines = [
        "# T12：FM23–FM27 数据库二进制演化谱系",
        "",
        "## 范围、约束与证据口径",
        "",
        f"- 只读数据源：`{SOURCE_ROOT}`；覆盖目录版本 `{', '.join(VERSIONS)}`，每代扫描其 `{'{version}_fm'}` 目录下全部顶层 `.dat`。",
        "- 仅用本机 Python 标准库与已安装 `zstandard`，没有网络请求；游戏安装目录未写入。产物位于仓库 `tracks/t12_db_evolution/out/`。",
        "- JSON 对每个文件保存磁盘大小、前 128 字节、偏移 6 的原始 u16、容器类别/边界；FMF 每个子成员均校验压缩解码长度并提取字面内层头。TADC 的全部 seek-table 大小用于总量统计，首尾及周期抽样帧验证长度和校验和。",
        "- 偏移 6 的 u16 一律称为原始构建字，不将其臆称为格式版本。`inner_header` 偏移 8 的 u32 保留为声明值；精确整除得出的宽度标为候选，不据此虚构字段语义。",
        "- `people_db.dat` 的计数只覆盖解压开头最多 4,000,000 字节中可完整验证的标记记录，不等于全库人员总数；二进制自身没有在此分析中证明球员性别或字段含义，故不声称“男女合库”或新增字段语义。",
        "",
        "## 八代资产总览",
        "",
        "| 版本 | `.dat` 文件数 | 磁盘总字节 | 可计量未压缩字节* | 文件清单 |",
        "|---|---:|---:|---:|---|",
    ]
    for version in VERSIONS:
        item = per[version]
        names = ", ".join(f"`{name}`" for name in sorted(item["files"]))
        lines.append(
            f"| `{version}` | {item['file_count']} | {matrix['total_on_disk_bytes'][version]:,} | "
            f"{matrix['total_uncompressed_payload_bytes'][version]:,} | {names} |")
    lines += [
        "",
        "`*` 未压缩字节为各 FMF 子成员之和、Zstd/TADC 解压长度（TADC 按完整 seek table 的 dsize 求和）及原始容器负载长度之和；不代表语义记录数。每代每个文件的精确值、family、shell 长度、u16 构建字及 128 字节头部均在 `db_versions_matrix.json`。",
        "",
        "### 文件级头部 / 容器清单",
        "",
        "| 版本 | 文件 | 磁盘字节 | family | shell / 起点 | u16@6 | payload 字节 | FMF 成员 / TADC 帧 |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for version in VERSIONS:
        for name, item in sorted(per[version]["files"].items()):
            fmf = item.get("fmf") or {}
            tadc = item.get("tadc") or {}
            members = f"FMF {fmf['member_count']}" if fmf else (
                f"TADC {tadc['data_frames']}" if tadc else "—")
            lines.append(
                f"| `{version}` | `{name}` | {item['size']:,} | {item['family']} | "
                f"{item['shell_len']} | `0x{item['build_word']:04x}` | "
                f"{_fmt_bytes(item.get('payload_len'))} | {members} |")
    lines += ["", "## 相邻版本资产与头部演化", "",
              "| 转换 | 新增文件 | 移除文件 | 共有文件 | 总磁盘净变化（字节） | 内层声明计数变化 | 精确步长候选变化 |",
              "|---|---|---|---:|---:|---:|---:|"]
    for t in transitions["transitions"]:
        b, a = t["before"], t["after"]
        added = ", ".join(t["files_added"]) or "—"
        removed = ", ".join(t["files_removed"]) or "—"
        delta = matrix["total_on_disk_bytes"][a] - matrix["total_on_disk_bytes"][b]
        count_n, stride_n = _member_count_changes(t)
        lines.append(f"| `{b}→{a}` | {added} | {removed} | {t['files_common']} | {delta:+,} | {count_n} | {stride_n} |")
    lines += ["", "### 重点跳跃（FM24→FM26→FM27）", ""]
    for before, after in (("2430", "2600"), ("2600", "2620"), ("2620", "2700")):
        t = next(x for x in transitions["transitions"]
                 if x["before"] == before and x["after"] == after)
        lines.append(f"#### `{before} → {after}`")
        lines.append("")
        lines.append(f"- 文件新增：{', '.join(t['files_added']) or '无'}；移除：{', '.join(t['files_removed']) or '无'}。")
        lines.append(f"- 共有文件 {t['files_common']} 个；目录总磁盘字节变化 `{matrix['total_on_disk_bytes'][after] - matrix['total_on_disk_bytes'][before]:+,}`；可计量未压缩字节变化 `{matrix['total_uncompressed_payload_bytes'][after] - matrix['total_uncompressed_payload_bytes'][before]:+,}`。")
        lines.append("- 重点文件（磁盘字节；括号内为扫描器可计量 payload 字节）：")
        for filename in FOCUS_FILES:
            bi = per[before]["files"].get(filename)
            ai = per[after]["files"].get(filename)
            if bi or ai:
                left = f"{bi['size']:,} ({_fmt_bytes(bi.get('payload_len'))})" if bi else "缺失"
                right = f"{ai['size']:,} ({_fmt_bytes(ai.get('payload_len'))})" if ai else "缺失"
                lines.append(f"  - `{filename}`：{left} → {right} 字节。")
        if t["fmf_member_count_changes"]:
            lines.append(f"- FMF 成员数变化：`{json.dumps(t['fmf_member_count_changes'], ensure_ascii=False, sort_keys=True)}`。")
        if t["tadc_frame_count_changes"]:
            lines.append(f"- TADC 帧数变化：`{json.dumps(t['tadc_frame_count_changes'], ensure_ascii=False, sort_keys=True)}`。")
        examples = sorted(t["inner_declared_count_changes"].items())
        if examples:
            lines.append("- 内层 u32 声明计数有变化的成员样例（全部成员见 JSON）：")
            for key, pair in examples[:8]:
                lines.append(f"  - `{key}`：{pair[0]:,} → {pair[1]:,}。")
        stride_examples = sorted(t["exact_stride_candidate_changes"].items())
        if stride_examples:
            lines.append("- 精确整除宽度候选变化样例（非记录边界证明）：")
            for key, pair in stride_examples[:8]:
                lines.append(f"  - `{key}`：{pair[0]} → {pair[1]} 字节。")
        lines.append("")
    lines += [
        "## 内层子表与记录宽度证据",
        "",
        "- 每个 FMF 归档的路径、相对/绝对文件偏移、packed/unpacked 长度和内层头均列于矩阵 JSON。若成员以 `03 01 74 61 64 2e` 开始，读取其偏移 6 u16、偏移 8 u32 及负载长度；`exact_stride_candidate_bytes` 仅在 `(payload_bytes−12)` 可被声明计数整除时给出。跨版本中声明计数、payload 与候选宽度的变化全部列于 `schema_transitions.json`。",
        "- 2700 的三个固定步长由本自检直接重解压并逐行校验，而非只做除法；各成员记录数组之后另有 10 字节尾随数据：",
        "",
        "| 成员 | 声明行数 | 步长 | 尾随字节 | 行内 ordinal 偏移 | 验证 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for item in fixed_strides:
        lines.append(f"| `{item['source_file']}:{item['member_path']}` | {item['declared_count_u32_at_8']:,} | {item['record_stride_bytes']} | {item['trailing_bytes_after_stride_records']} | {item['ordinal_field_relative_offset']} | {item['ordinal_matches']:,}/{item['declared_count_u32_at_8']:,} 行值等于 0..N−1 |")
    lines += [
        "",
        "这些仅验证 2700 对应子表；不能单凭宽度变化判定具体新增了哪些字段。历史版本的步长候选及其余未解表保持为结构证据，不赋语义。",
        "",
        "## `people_db.dat` 有界前缀记录扫描",
        "",
        "| 版本 | 解压前缀内完整记录数 | 检查字节 | 首标记偏移 | 首尾 trailer u32 | trailer/前置 u32 相等 | stride overhead 范围 |",
        "|---|---:|---:|---:|---|---:|---:|",
    ]
    for version in VERSIONS:
        people = matrix["people_tables"].get(version)
        if not people:
            lines.append(f"| `{version}` | 缺少 people_db.dat | — | — | — | — | — |")
            continue
        overhead = (f"{people['stride_overhead_min']}..{people['stride_overhead_max']}"
                    if people.get("stride_overhead_min") is not None else "—")
        first_last = f"{people['first_trailer_u32']} → {people['last_trailer_u32']}"
        lines.append(
            f"| `{version}` | {people['scanned_records']:,} | {people['scanned_bytes']:,} / "
            f"{people['scan_limit']:,} | {people['header_pad_bytes']} | {first_last} | "
            f"{people['preceding_u32_matches_trailer']:,}/{people['preceding_u32_checks']:,} | {overhead} |")
    lines += [
        "",
        "以上是头部样本的标记/长度/8 个零字节/trailer 结构验证，不是全量人员数，也不证明人员类别或性别。未能从这些头部数据严谨推出单条整个人员记录宽度，故没有把名字变长或 compressed file 增长误报为新增字段。",
        "",
        "## 文件头十六进制与结构跃迁索引",
        "",
        "`db_versions_matrix.json` 的每个文件对象均含 `header_prefix_hex`（实际首 `min(128, 文件大小)` 字节）、`magic_hex`、`shell_len`、`build_word`、FMF/TADC/Zstd 结构信息；`schema_transitions.json` 完整列出 7 组相邻比较、文件增删、磁盘/payload 差、FMF 子成员增删、内层声明计数、payload 长度及候选步长变化。",
        "",
        "## 结论与限制",
        "",
        "1. 8 个保留版本的文件数与文件名并不齐全；缺失项已作为真实资产差异保留，不按版本号推测补齐。",
        "2. FMF 的目录成员偏移和解压大小由归档目录与逐成员解压相互校验；TADC 总未压缩长度取自完整 seek table，样本帧再逐一校验 frame 长度与存储 checksum。",
        "3. `people_db.dat`、历史库等只报告可复核的字节数、帧数、声明计数及有限样本。数据库增长不能单独证明男女合库、记录数或新字段；此类语义在本报告中明确不作猜测。",
        "4. 所有证据均为本机源二进制路径、偏移、计数或解码值；完整机器可复核数值见两个 JSON 与 `scripts/t12_verify.py`。",
        "",
    ]
    return "\n".join(lines)


def selftest() -> int:
    try:
        require(sys.version_info[:2] == (3, 12),
                f"expected Python 3.12, got {sys.version_info.major}.{sys.version_info.minor}")
        require(SOURCE_ROOT.is_dir(), f"database source directory missing: {SOURCE_ROOT}")
        for version in VERSIONS:
            directory = evo.version_dir(SOURCE_ROOT, version)
            require(directory.is_dir(), f"version directory missing: {directory}")
            require(bool(list(directory.glob("*.dat"))), f"no top-level .dat files: {directory}")
            nested = set(directory.rglob("*.dat")) - set(directory.glob("*.dat"))
            require(not nested, f"unscanned nested .dat files under {directory}: {sorted(nested)}")

        matrix = evo.build_matrix(SOURCE_ROOT, VERSIONS)
        require(matrix["versions"] == list(VERSIONS), "version ordering mismatch")
        total_files = 0
        total_members = 0
        for version in VERSIONS:
            version_item = matrix["per_version"][version]
            paths = sorted(p.name for p in evo.version_dir(SOURCE_ROOT, version).glob("*.dat"))
            require(sorted(version_item["files"]) == paths,
                    f"{version}: scanned file inventory differs from disk")
            require(version_item["file_count"] == len(paths),
                    f"{version}: file count mismatch")
            total_files += len(paths)
            for name, item in version_item["files"].items():
                prefix = bytes.fromhex(item["header_prefix_hex"])
                require(len(prefix) == min(128, item["size"]),
                        f"{version}/{name}: header prefix is not exact 128-byte bounded sample")
                require(prefix[:6].hex() == item["magic_hex"],
                        f"{version}/{name}: magic/header prefix mismatch")
                require(int.from_bytes(prefix[6:8], "little") == item["build_word"],
                        f"{version}/{name}: u16@6 mismatch")
                require(item["size"] > 0 and item["family"] in
                        {"FMF", "ZSTD1", "TADC", "TAD", "SUMMARY"},
                        f"{version}/{name}: invalid size/family")
                if item["family"] == "FMF":
                    fmf = item["fmf"]
                    require(fmf["member_count"] == len(fmf["members"]),
                            f"{version}/{name}: FMF member count mismatch")
                    require(sum(m["packed_size"] for m in fmf["members"]) == fmf["total_packed"],
                            f"{version}/{name}: FMF packed sizes mismatch")
                    require(sum(m["size"] for m in fmf["members"]) == fmf["total_unpacked"],
                            f"{version}/{name}: FMF unpacked sizes mismatch")
                    require(all(m["absolute_end_exclusive"] <= fmf["toc"]
                                for m in fmf["members"]),
                            f"{version}/{name}: FMF member boundary crosses TOC")
                    total_members += fmf["member_count"]
                elif item["family"] == "ZSTD1":
                    zstd = item["zstd"]
                    require(zstd["frame_count"] == len(zstd["frames"]) > 0,
                            f"{version}/{name}: Zstd frame count mismatch")
                    require(sum(x["compressed"] for x in zstd["frames"])
                            + zstd["inter_frame_prefix_bytes"]
                            == item["size"] - zstd["frame_start"],
                            f"{version}/{name}: Zstd frame/prefix tiling mismatch")
                    require(sum(x["uncompressed"] for x in zstd["frames"])
                            == item["payload_len"],
                            f"{version}/{name}: Zstd plaintext sum mismatch")
                elif item["family"] == "TADC":
                    tadc = item.get("tadc")
                    require(tadc and tadc["data_frames"] == tadc["seek_table_entries"] > 0,
                            f"{version}/{name}: TADC seek table missing")
                    require(tadc["uncompressed"] == item["payload_len"],
                            f"{version}/{name}: TADC plaintext sum mismatch")
                    require(tadc["frames_inflated"] == tadc["checksum_verified_frames"]
                            == len(tadc["sampled_frame_indices"]),
                            f"{version}/{name}: TADC sampled verification count mismatch")
        require(set(matrix["per_version"]) == set(VERSIONS), "not all eight versions scanned")

        transition_data = evo.build_transitions(matrix)
        require(len(transition_data["transitions"]) == len(VERSIONS) - 1,
                "transition count must be seven")
        fixed_strides = validate_2700_fixed_strides()
        transition_data.update({
            "schema_version": 1,
            "validated_2700_fixed_strides": fixed_strides,
            "stride_candidate_caveat": "inner-header exact quotient is arithmetic only unless a separate per-row invariant is verified",
            "people_table_scope_note": matrix["people_table_scope_note"],
            "evidence_scope": "local read-only database .dat files and decompressed FMF members",
        })

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        matrix_path = OUT_DIR / "db_versions_matrix.json"
        transitions_path = OUT_DIR / "schema_transitions.json"
        report_path = OUT_DIR / "REPORT.md"
        done_path = OUT_DIR / "DONE.md"
        write_json(matrix_path, matrix)
        write_json(transitions_path, transition_data)
        report_path.write_text(build_report(matrix, transition_data, fixed_strides),
                               encoding="utf-8")
        done_path.write_text(
            "# T12 完成\n\n"
            "- 已完成 FM23–FM27 八代数据库目录的离线 `.dat` 普查、容器与内层头扫描及相邻版本差分。\n"
            "- 已逐成员验证 FMF 解压长度；对 TADC 按完整 seek table 汇总并对样本帧验证；完成 2700 固定步长表的逐行 ordinal 自检。\n"
            "- 自检：`py -V:3.12 -B scripts/t12_verify.py --selftest`。\n"
            f"- 覆盖 `{len(VERSIONS)}` 个版本、`{total_files}` 个版本文件实例、`{total_members}` 个 FMF 成员；退出码 0。\n"
            "- 范围、证据与未知项见 `REPORT.md`；完整机器数据见两个 JSON。\n",
            encoding="utf-8")

        # Re-open all products and prove the written files agree with the scan.
        saved_matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        saved_transitions = json.loads(transitions_path.read_text(encoding="utf-8"))
        require(saved_matrix["versions"] == list(VERSIONS), "written matrix version check failed")
        require(sum(v["file_count"] for v in saved_matrix["per_version"].values()) == total_files,
                "written matrix file count check failed")
        require(len(saved_transitions["transitions"]) == 7,
                "written transition matrix count check failed")
        require(saved_transitions["validated_2700_fixed_strides"] == fixed_strides,
                "written fixed-stride evidence mismatch")
        require(report_path.stat().st_size > 5000 and done_path.exists(),
                "report/done artifact missing or unexpectedly short")
        print(f"T12 selftest: PASS; versions={len(VERSIONS)}, dat_instances={total_files}, "
              f"FMF_members={total_members}, fixed_stride_checks={len(fixed_strides)}, "
              f"output={OUT_DIR}")
        return 0
    except Exception:
        traceback.print_exc()
        print("T12 selftest: FAIL")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true",
                        help="scan all local versions, write products and verify them")
    args = parser.parse_args()
    if not args.selftest:
        parser.error("--selftest is required")
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main())
