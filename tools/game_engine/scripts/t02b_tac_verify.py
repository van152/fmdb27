#!/usr/bin/env python3
"""Offline inventory, lossless parse, byte-diff and self-test for FM27 TAC/STRA."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import difflib
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "lib"))
import afe_codec  # noqa: E402
import fm27_config as cfg  # noqa: E402
import tac_codec  # noqa: E402

TRACK = REPO_ROOT / "tracks" / "t02_physics_tactics_xg" / "tac_deep"
SOURCE = cfg.GAME_DIR / "shared" / "data" / "simatch.fmf"
PREFIX = "simatch/tactics/"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_tac_path(path: str) -> dict:
    rel = path[len(PREFIX):]
    folder, filename = rel.split("/", 1)
    require(filename.endswith(".tac"), f"unexpected tactic path: {path}")
    stem = filename[:-4]
    serial_text, sep, rest = stem.partition("--")
    require(sep and serial_text.isdigit(), f"cannot parse tactic index: {path}")
    # A few official filenames contain a trailing space before the extension.
    rest = rest.rstrip()
    style_suffix = " - " + folder
    require(rest.endswith(style_suffix), f"filename/style mismatch: {path}")
    formations = rest[:-len(style_suffix)]
    ip, sep, oop = formations.partition(" _ ")
    require(sep and ip and oop, f"cannot parse IP/OOP labels from filename: {path}")
    return {"style_folder": folder, "index": int(serial_text),
            "ip_formation_filename": ip, "oop_formation_filename": oop}


def parse_styles(data: bytes) -> list[dict]:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(data, parser=parser)
    require(root.tag == "record", "unexpected styles.xml root")
    styles = []
    for rec in root.findall("record"):
        folder = rec.get("folder", "")
        info = {
            "id": int(rec.get("id", "-1")),
            "folder": folder,
            "tactical_style_id": rec.get("tactical_style_id"),
            "display_name": next((x.get("value", "") for x in rec.findall("translation")
                                   if x.get("id") == "text"), ""),
            "preferred_roles": [],
        }
        role_list = next((x for x in rec.findall("list") if x.get("id") == "preferred_roles"), None)
        if role_list is not None:
            pending = None
            for child in role_list:
                if child.tag is ET.Comment:
                    match = re.search(r"TPRF_([A-Z0-9_]+)", child.text or "")
                    pending = match.group(1) if match else None
                elif child.tag == "integer":
                    info["preferred_roles"].append({
                        "id": int(child.get("value", "0")), "symbolic_name": pending})
                    pending = None
        styles.append(info)
    return styles


def record_offsets(ast: dict) -> list[dict]:
    offset = len(ast["prologue_u8"])
    out = []
    for i, rec in enumerate(ast["records"]):
        out.append({"index": i, "offset": offset, "length": 2 + len(rec["payload_u8"]),
                    "leading_tag_hex": bytes(rec["payload_u8"][:2]).hex()})
        offset += 2 + len(rec["payload_u8"])
    return out


def _hex_preview(data: bytes, cap: int = 48) -> dict:
    return {"hex_prefix": data[:cap].hex(), "omitted_bytes": max(0, len(data) - cap)}


def byte_hunks(left: bytes, right: bytes) -> list[dict]:
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    hunks = []
    for op, a0, a1, b0, b1 in matcher.get_opcodes():
        if op == "equal":
            continue
        old, new = left[a0:a1], right[b0:b1]
        row = {"op": op, "reference_span": [a0, a1], "file_span": [b0, b1],
               "reference_length": len(old), "file_length": len(new)}
        row.update({"reference": _hex_preview(old), "file": _hex_preview(new)})
        hunks.append(row)
    return hunks


def parse_inventory() -> tuple[list[dict], list[dict], bytes]:
    require(SOURCE.is_file(), f"missing read-only source archive: {SOURCE}")
    archive_bytes = SOURCE.read_bytes()
    archive = afe_codec.Archive(archive_bytes)
    tactics, styles_resources = [], []
    for index, entry in enumerate(archive.entries):
        path = entry["path"]
        if not path.startswith(PREFIX):
            continue
        data = archive.content[index]
        if path.endswith(".tac"):
            meta = parse_tac_path(path)
            ast = tac_codec.decode_tac(data)
            rebuilt = tac_codec.encode_tac(ast)
            require(rebuilt == data, f"TAC roundtrip mismatch: {path}")
            offsets = record_offsets(ast)
            require(offsets and offsets[0]["offset"] == 9, f"bad first record: {path}")
            require(offsets[-1]["offset"] + offsets[-1]["length"] == len(data),
                    f"TAC byte coverage gap: {path}")
            tactics.append({
                "path": path, **meta, "size_bytes": len(data), "sha256": sha256(data),
                "signature_hex": data[:6].hex(), "roundtrip_diff_bytes": 0,
                "ast": ast, "record_offsets": offsets,
            })
        elif path.endswith(".stra"):
            ast = tac_codec.decode_tac(data)
            rebuilt = tac_codec.encode_tac(ast)
            require(ast["format"] == "stra" and rebuilt == data,
                    f"STRA roundtrip mismatch: {path}")
            folder = Path(path).stem
            label = ast["trailer"]["label_ascii"]
            require(label in (f"LATEST_{folder}", folder), f"unexpected STRA label: {path}: {label}")
            styles_resources.append({
                "path": path, "style_folder": folder, "size_bytes": len(data),
                "sha256": sha256(data), "signature_hex": data[:6].hex(),
                "roundtrip_diff_bytes": 0, "ast": ast,
            })
    tactics.sort(key=lambda x: (x["style_folder"], x["index"]))
    styles_resources.sort(key=lambda x: x["style_folder"])
    require(len(tactics) == 90, f"expected 90 TAC files, found {len(tactics)}")
    require(len(styles_resources) == 11, f"expected 11 STRA files, found {len(styles_resources)}")
    require(all(x["signature_hex"] == tac_codec.TAC_MAGIC.hex() for x in tactics), "TAC magic mismatch")
    require(all(x["signature_hex"] == tac_codec.STRA_MAGIC.hex() for x in styles_resources), "STRA magic mismatch")
    return tactics, styles_resources, archive_bytes


def build_outputs() -> dict:
    tactics, stra, archive_bytes = parse_inventory()
    archive = afe_codec.Archive(archive_bytes)
    styles_entry = next((archive.content[i] for i, e in enumerate(archive.entries)
                         if e["path"] == PREFIX + "styles.xml"), None)
    require(styles_entry is not None, "styles.xml missing")
    styles = parse_styles(styles_entry)
    style_folders = {x["folder"] for x in styles}
    require(len(styles) == 11 and all(t["style_folder"] in style_folders for t in tactics),
            "styles.xml folder cross-reference failed")
    require(all(Counter(t["index"] for t in tactics if t["style_folder"] == folder)
                == Counter(range(1, 10)) for folder in {t["style_folder"] for t in tactics}),
            "each TAC style should contain indexes 1..9")

    counts = Counter(len(t["ast"]["records"]) for t in tactics)
    total_bytes = sum(t["size_bytes"] for t in tactics + stra)
    style_by_folder = {x["folder"]: x for x in styles}

    # Full file trees: TAC payload is represented as explicit u8 atoms, so no
    # unparsed/raw-bytes fallback can hide or discard any span.
    schema = {
        "schema_version": 1,
        "source": "shared/data/simatch.fmf :: simatch/tactics/ (read-only)",
        "source_archive_sha256": sha256(archive_bytes),
        "compression_observation": {
            "tac": "Direct 03 01 cat. stream; no outer zlib or Zstandard frame.",
            "stra": "Direct 03 01 rts. stream; no outer zlib or Zstandard frame.",
            "version": "No cbd.-style explicit version field is established by these observed envelopes.",
        },
        "wire_schema": {
            "tac": {
                "signature_hex": tac_codec.TAC_MAGIC.hex(),
                "prologue": "bytes 0..8; bytes 0..5 are signature, bytes 6..8 retained as observed prefix",
                "record_boundary": "D 00 at offset 9 and subsequent observed D 00 markers",
                "record_payload": "Every byte between record markers is an explicit u8 atom; no semantic field names are asserted.",
                "record_count_distribution": dict(sorted(counts.items())),
                "coverage": "prologue + each 2-byte marker + every payload u8 covers the complete file",
            },
            "stra": {
                "signature_hex": tac_codec.STRA_MAGIC.hex(),
                "body": "u8 preamble followed by FF + u32le ASCII byte length + ASCII label + 4-byte trailer",
                "coverage": "signature + preamble u8 + parsed trailer covers the complete file",
                "trailer_labels": {x["style_folder"]: x["ast"]["trailer"]["label_ascii"] for x in stra},
            },
            "semantic_limit": "Player-position arrays, role/duty IDs, mentality, team instructions and set-piece IDs remain unassigned: byte-accounted parsing is not semantic field decoding.",
        },
        "styles_xml": {
            "path": "simatch/tactics/styles.xml", "size_bytes": len(styles_entry),
            "sha256": sha256(styles_entry), "style_records": styles,
        },
        "tac_files": [{k: v for k, v in t.items() if k != "record_offsets"} for t in tactics],
        "stra_files": stra,
    }

    # Compare each template with the first numbered tactic sharing its style
    # and filename-IP label. Diffs are byte-level observations, not decoded fields.
    matrix = []
    groups = defaultdict(list)
    for t in tactics:
        groups[(t["style_folder"], t["ip_formation_filename"])].append(t)
    for members in groups.values():
        members.sort(key=lambda x: x["index"])
    for t in tactics:
        group = groups[(t["style_folder"], t["ip_formation_filename"])]
        reference = group[0]
        left = tac_codec.encode_tac(reference["ast"])
        right = tac_codec.encode_tac(t["ast"])
        left_records = reference["ast"]["records"]
        right_records = t["ast"]["records"]
        changed_records = []
        for ri in range(max(len(left_records), len(right_records))):
            old = left_records[ri]["payload_u8"] if ri < len(left_records) else None
            new = right_records[ri]["payload_u8"] if ri < len(right_records) else None
            if old != new:
                changed_records.append({"record_index": ri,
                                        "reference_payload_length": None if old is None else len(old),
                                        "file_payload_length": None if new is None else len(new)})
        semantic_unknown = {
            "ip_player_positions": None, "oop_player_positions": None,
            "ip_role_ids_and_duties": None, "oop_role_ids_and_duties": None,
            "mentality": None, "team_instructions": None, "set_piece_ids": None,
        }
        matrix.append({
            "path": t["path"], "style_folder": t["style_folder"], "style_id_from_styles_xml": style_by_folder[t["style_folder"]]["id"],
            "index": t["index"],
            "formation_labels_from_filename_only": {
                "ip": t["ip_formation_filename"], "oop": t["oop_formation_filename"]},
            "semantic_fields_not_decoded": semantic_unknown,
            "wire_observations": {
                "record_count": len(t["ast"]["records"]),
                "record_offsets_and_lengths": t["record_offsets"],
                "reference_path_same_style_and_same_filename_ip": reference["path"],
                "reference_oop_filename": reference["oop_formation_filename"],
                "changed_record_ordinals": changed_records,
                "byte_diff_hunks": byte_hunks(left, right),
                "byte_diff_count": sum(a != b for a, b in zip(left, right)) + abs(len(left) - len(right)),
            },
        })

    TRACK.mkdir(parents=True, exist_ok=True)
    write_json(TRACK / "tac_binary_schema.json", schema)
    write_json(TRACK / "ip_oop_diff_matrix.json", {
        "description": "90 official TAC files; formation labels are taken from filenames. Diffs are lossless wire-byte comparisons, not role/instruction semantics.",
        "tactic_count": len(matrix), "records": matrix,
    })
    (TRACK / "REPORT.md").write_text(build_report(tactics, stra, styles, schema, matrix, total_bytes), encoding="utf-8")
    (TRACK / "DONE.md").write_text(build_done(tactics, stra, matrix), encoding="utf-8")
    return {"tactics": tactics, "stra": stra, "styles": styles, "schema": schema,
            "matrix": matrix, "total_bytes": total_bytes}


def build_report(tactics, stra, styles, schema, matrix, total_bytes) -> str:
    counts = Counter(len(t["ast"]["records"]) for t in tactics)
    sizes = [x["size_bytes"] for x in tactics]
    straight = sum(x["roundtrip_diff_bytes"] == 0 for x in tactics)
    strait = sum(x["roundtrip_diff_bytes"] == 0 for x in stra)
    style_lines = []
    for s in styles:
        roles = ", ".join(f"{r['symbolic_name']}={r['id']}" for r in s["preferred_roles"]) or "无"
        style_lines.append(f"| {s['folder']} | {s['id']} | {s['tactical_style_id'] or '—'} | {roles} |")
    examples = []
    for name in ("gegenpress", "control_possession", "tiki-taka"):
        sample = [x for x in matrix if x["style_folder"] == name and x["index"] in (1, 2, 3)]
        if sample:
            descriptions = "; ".join(
                f"{x['index']}: OOP={x['formation_labels_from_filename_only']['oop']}, "
                f"records={x['wire_observations']['record_count']}, "
                f"changed_records_vs_ref={len(x['wire_observations']['changed_record_ordinals'])}, "
                f"byte_hunks={len(x['wire_observations']['byte_diff_hunks'])}"
                for x in sample)
            examples.append(f"- `{name}`（同一文件名 IP 标签组）：{descriptions}。差异仅为文件级/记录序号级字节事实，不等于 OOP 位置/角色语义解码。")
    return "\n".join([
        "# FM27 `.tac` / `.stra` 二进制结构深度静态分析（T02B）", "",
        "> 严格离线：仅用 Python 读取只读 `simatch.fmf`，没有联网、运行游戏或写入安装目录。",
        "> 重要范围声明：本次闭合了完整字节覆盖与无损编码，不把未知二进制数值臆断成位置、角色、职责或指令。", "",
        "## 1. 来源与验证", "",
        f"- 输入：`{SOURCE}`；外层 FMF 由 `lib/afe_codec.py` 解析。FMF SHA-256：`{schema['source_archive_sha256']}`。",
        f"- `simatch/tactics/`：90 个 `.tac`（{straight}/90 往返 `diff=0`）+ 11 个 `.stra`（{strait}/11 往返 `diff=0`）+ `styles.xml`。",
        f"- TAC 大小范围 {min(sizes)}–{max(sizes)} 字节；本轮 TAC/STRA 总字节数 {total_bytes}。",
        "- 可执行验证：`py -V:3.12 -B scripts/t02b_tac_verify.py --selftest`。脚本逐一检查来源签名、AST 全字节覆盖、回编码逐字节相同和样本数量。", "",
        "## 2. 已闭合的容器/记录边界", "",
        "### `.tac`", "",
        "- 固定签名为 `03 01 63 61 74 2e`（`\\x03\\x01cat.`）。偏移 `0x06..0x08` 为三字节前导，之后在偏移 `0x09` 出现 `44 00`（`D\\x00`）记录标记。",
        f"- 对全部 90 份资产，按每个 `D\\x00` 划分记录，并以 u8 原子保存标记间所有字节；记录数分布 `{dict(sorted(counts.items()))}`。每份 AST 的前导、记录标记和负载字节首尾连续覆盖文件，无未收录间隙。",
        "- 开头不是 zlib/Zstandard 外层帧；不同于 `cbd.` 线格式，未发现可验证的 `.tac` 显式 `cbd` 版本字段。这里只能确认已观察到的签名和记录边界，不将字节 6..8 命名为版本。", "",
        "### `.stra`", "",
        "- 固定签名为 `03 01 72 74 73 2e`（`\\x03\\x01rts.`）。11/11 文件均可闭合为：签名 + 逐字节前导 + `FF` + little-endian u32 ASCII 字节长度 + ASCII 标签 + 4 字节尾码。",
        "- 标签为 `LATEST_<style-folder>`（10 个普通风格）或 `clean_slate`；长度字段与 ASCII 字节数一致，尾部 4 字节作为原样尾码保存，不推断其枚举语义。",
        "- AST 不含未解码大块 `raw_bytes`；TAC 负载逐 u8 显式保存，STRA 前导逐 u8 保存，编码器可无损重建。", "",
        "## 3. 双阵型差分：证据与边界", "",
        "- 90 个官方 `.tac` 路径名均可提取 IP/OOP 阵型标签，且每个风格有 1..9 共 9 份。矩阵保存每份的路径、两套文件名标签、D\\x00 记录偏移/长度、同风格同 IP 文件的参考样本、变化记录序号和逐字节差异区间。",
        "- 文件名明确给出阵型名称，但不能据此证明二进制里的 11 个球员槽、角色/职责 ID 与哪段记录对应。变长及变化记录不能在缺少字段字典/类型长度证据下强行命名。",
        *examples, "",
        "## 4. `styles.xml` 交叉验证", "",
        "- 按 `folder` 将每个 `.tac` 风格路径与 `styles.xml` 风格记录关联。以下 preferred-role ID / TPRF 名称直接取自 XML 注释与整数值；它们是风格资源中的声明，不是已在 TAC 字节流内定位的角色 ID。", "",
        "| 风格目录 | XML style id | tactical_style_id | XML preferred-role IDs（符号名=数字） |", "|---|---:|---|---|",
        *style_lines, "",
        "- 因而无法声称已精确定位 Mentality、球队有球/转换/无球指令、定位球 ID 或 IP/OOP 11 人位置/角色/职责数组。也没有从出现某个小整数就映射 XML role ID；这是避免误报的必要限制。", "",
        "## 5. 产物与重复验证", "",
        "- `lib/tac_codec.py`：`decode_tac` / `encode_tac`，并提供 `decode_stra` / `encode_stra` 别名 API；识别两种签名，拒绝未知格式。",
        "- `tracks/t02_physics_tactics_xg/tac_deep/tac_binary_schema.json`：文件级完整 byte-accounted AST、格式边界和 XML 风格表。",
        "- `tracks/t02_physics_tactics_xg/tac_deep/ip_oop_diff_matrix.json`：90 行 IP/OOP 文件名标签与记录/字节差异矩阵。",
        "- `scripts/t02b_tac_verify.py`：支持 `--build`、`--selftest`；不会改动既有 T02 输出。", "",
        "## 6. 尚未破解项", "",
        "当前交付达到 90/90 + 11/11 的无损往返，但不等价于语义完全逆向。下一步若需确认球员位置/角色职责、Mentality、Team Instructions 与定位球字段，需要独立枚举/字段字典，或受控单变量官方样本及可验证的格式语义来源。此报告与 JSON 明确标为未解，不虚构字段含义。", ""
    ])


def build_done(tactics, stra, matrix) -> str:
    return "\n".join([
        "# T02B 完成记录", "",
        "- 已实现 TAC/STRA 完整字节覆盖 AST 与 `diff=0` 编解码。",
        f"- 通过覆盖：`.tac` {len(tactics)}/90；`.stra` {len(stra)}/11；IP/OOP 差分矩阵 {len(matrix)}/90。",
        "- `--selftest` 会从只读 FMF 重新提取并验证全部输入，并重建本目录交付物。",
        "- 限制：位置/角色/职责数组、Mentality、球队指令及定位球字段尚未语义确认；详见 `REPORT.md`。", ""
    ])


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="build schema, diff matrix and reports")
    group.add_argument("--selftest", action="store_true", help="build deliverables and verify every TAC/STRA roundtrip")
    args = parser.parse_args()
    try:
        result = build_outputs() if args.build or args.selftest else None
        if args.selftest:
            # build_outputs already validates every record; repeat a standalone
            # whole-file source decode/encode pass as the executable test.
            archive = afe_codec.Archive(SOURCE.read_bytes())
            seen = Counter()
            for i, entry in enumerate(archive.entries):
                if entry["path"].endswith((".tac", ".stra")) and entry["path"].startswith(PREFIX):
                    data = archive.content[i]
                    ast = tac_codec.decode_tac(data)
                    require(tac_codec.encode_tac(ast) == data, f"roundtrip diff != 0: {entry['path']}")
                    seen[ast["format"]] += 1
            require(seen == Counter({"tac": 90, "stra": 11}), f"bad counts {seen}")
            print("SELFTEST_OK tac=90/90 stra=11/11 roundtrip_diff=0 matrix=90 offline=1")
        else:
            print(f"BUILD_OK tac={len(result['tactics'])} stra={len(result['stra'])} matrix={len(result['matrix'])}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
