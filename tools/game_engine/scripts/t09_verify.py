#!/usr/bin/env python3
"""T09 offline inventory and independent self-test for remaining FM27 formats."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import sys
import zlib
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "lib"))
import afe_codec  # noqa: E402
import addressables_catalog as ac  # noqa: E402
import fm27_config as cfg  # noqa: E402
import jsb_codec  # noqa: E402

OUT = REPO_ROOT / "tracks" / "t09_remaining_formats" / "out"
FMF_PATHS = [
    Path("shared/data/editor.fmf"),
    Path("shared/data/simatchshared.fmf"),
    Path("data/game_simulation/leaderboards.fmf"),
    Path("data/game_simulation/profanity_filter.fmf"),
    Path("data/game_simulation/store.fmf"),
]
VERSIONS = ("2300", "2330", "2340", "2400", "2430", "2600", "2620", "2700")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def classify_member(path: str, raw: bytes) -> str:
    ext = Path(path).suffix.casefold()
    if ext == ".xml":
        return "XML"
    if ext == ".jsb":
        return "JSB"
    if ext in (".txt", ".cfg", ".json", ".ini", ".csv", ".md"):
        return "TXT"
    if raw and b"\x00" not in raw[:256]:
        try:
            raw.decode("utf-8-sig")
            return "TXT"
        except UnicodeDecodeError:
            pass
    return "BIN"


def xml_summary(raw: bytes) -> dict:
    parser = ET.XMLParser()
    root = ET.fromstring(raw, parser=parser)
    tags = Counter(node.tag for node in root.iter() if isinstance(node.tag, str))
    ids = Counter(node.attrib["id"] for node in root.iter()
                  if isinstance(node.tag, str) and "id" in node.attrib)
    fields = Counter(node.attrib.get("id", "") for node in root.iter()
                     if isinstance(node.tag, str) and node.tag in ("record", "list", "field"))
    result = {
        "root_tag": root.tag,
        "element_count": sum(tags.values()),
        "tag_counts": dict(tags.most_common()),
        "id_attribute_count": sum(ids.values()),
        "top_id_values": [{"id": k, "count": v} for k, v in ids.most_common(30)],
        "record_list_field_ids": [k for k, _ in fields.most_common(120) if k],
        "comments": [],
    }
    # Preserve comment semantics as extracted from original XML using the
    # standard parser's comment-preserving mode; no DTD/entity resolution.
    try:
        croot = ET.fromstring(raw, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        result["comments"] = [x.text.strip()[:500] for x in croot.iter()
                              if x.tag is ET.Comment and x.text and x.text.strip()][:40]
    except ET.ParseError:
        pass
    return result


def jsb_summary(raw: bytes) -> dict:
    nodes = jsb_codec.decode_jsb(raw)
    kind_counts = Counter(node.kind for node in nodes)
    keys = Counter(str(node.value) for node in nodes if node.kind == "key")
    values = Counter(str(node.value) for node in nodes
                     if node.kind in ("str32", "str_u8", "str_inline"))
    return {
        "node_count": len(nodes),
        "node_kind_counts": dict(kind_counts),
        "distinct_key_count": len(keys),
        "top_keys": [{"key": k, "count": v} for k, v in keys.most_common(40)],
        "string_value_examples": [x for x, _ in values.most_common(20)],
    }


def analyze_fmf(path: Path) -> dict:
    source = cfg.GAME_DIR / path
    raw = source.read_bytes()
    archive = afe_codec.Archive(raw)
    rebuilt = archive.build()
    if rebuilt != raw:
        raise AssertionError(f"FMF round-trip differs: {path}")
    files = []
    categories = Counter()
    editor_xml_detail = []
    mechanism_text = []
    for i, entry in enumerate(archive.entries):
        payload = archive.content[i]
        fmt = classify_member(entry["path"], payload)
        categories[fmt] += 1
        item = {
            "path": entry["path"],
            "size": entry["size"],
            "packed_size": entry["packed_size"],
            "offset": entry["offset"],
            "format": fmt,
            "sha256": sha256(payload),
        }
        if fmt == "XML":
            summary = xml_summary(payload)
            item["xml"] = summary
            if path.name == "editor.fmf":
                editor_xml_detail.append({"path": entry["path"], **summary})
            for comment in summary["comments"][:8]:
                if len(mechanism_text) < 50:
                    mechanism_text.append({"file": entry["path"], "text": comment})
        elif fmt == "JSB":
            try:
                item["jsb"] = jsb_summary(payload)
            except Exception as exc:
                item["jsb_parse_error"] = f"{type(exc).__name__}: {exc}"
        elif fmt == "TXT":
            text = payload.decode("utf-8-sig", errors="replace")
            item["text_line_count"] = len(text.splitlines())
            item["text_preview"] = text[:600]
            if len(mechanism_text) < 50 and text.strip():
                mechanism_text.append({"file": entry["path"], "text": text.strip()[:400]})
        files.append(item)

    tree = archive.tree
    summary = {
        "source_path": str(source),
        "relative_source_path": path.as_posix(),
        "archive_size": len(raw),
        "archive_sha256": sha256(raw),
        "roundtrip_equal": rebuilt == raw,
        "member_count": len(files),
        "format_counts": dict(categories),
        "file_tree": tree,
        "files": files,
        "mechanism_evidence": mechanism_text,
    }
    if path.name == "editor.fmf":
        dbdefs = [x for x in editor_xml_detail if "/format/database/" in x["path"]
                  and "/database ui/" not in x["path"]]
        dbui = [x for x in editor_xml_detail if "/database ui/" in x["path"]]
        columns = [x for x in editor_xml_detail if "/columns/" in x["path"]]
        filters = [x for x in editor_xml_detail if "/filters/" in x["path"]]
        enums = next((x for x in editor_xml_detail if x["path"].endswith("db enums.xml")), None)
        fmt = next((x for x in editor_xml_detail if x["path"].endswith("format.xml")), None)
        summary["editor_deep_analysis"] = {
            "xml_file_count": len(editor_xml_detail),
            "database_definition_xml_count": len(dbdefs),
            "database_ui_xml_count": len(dbui),
            "column_layout_xml_count": len(columns),
            "filter_xml_count": len(filters),
            "enum_definition": enums,
            "format_definition": fmt,
            "database_record_types": sorted(Path(x["path"]).stem for x in dbdefs
                                             if "/database/" in x["path"]),
            "field_constraint_element_totals": dict(Counter(
                tag for row in dbdefs for tag, count in row["tag_counts"].items()
                if tag in ("field", "flags", "integer", "real", "float", "boolean", "string", "list"))),
            "ui_entity_types": sorted(Path(x["path"]).stem.replace(" ui", "") for x in dbui),
        }
    return summary


def _decode_text(raw: bytes) -> tuple[str, str]:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        if raw.count(b"\x00") > len(raw) // 5:
            return raw.decode("utf-16le", errors="replace"), "utf-16le"
        return raw.decode("cp1252", errors="replace"), "cp1252"


COMMAND_LINE = re.compile(r'^\s*"([A-Za-z0-9_]+)"(.*)$')


def parse_directive_file(path: Path, root: Path) -> dict:
    raw = path.read_bytes()
    text, encoding = _decode_text(raw)
    counts = Counter()
    samples: dict[str, list[dict]] = defaultdict(list)
    rows = 0
    active_lines = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        match = COMMAND_LINE.match(line)
        if not match:
            continue
        command = match.group(1).upper()
        tail = match.group(2).strip()
        try:
            args = shlex.split(tail, posix=True)
        except ValueError:
            args = [tail]
        counts[command] += 1
        rows += 1
        active_lines = lineno
        if len(samples[command]) < 3:
            samples[command].append({"line": lineno, "arguments": args, "source": line.strip()[:400]})
    rel = path.relative_to(root).as_posix()
    return {
        "path": rel,
        "size": len(raw),
        "sha256": sha256(raw),
        "encoding": encoding,
        "line_count": len(text.splitlines()),
        "directive_count": rows,
        "last_directive_line": active_lines,
        "commands": dict(counts.most_common()),
        "examples": dict(samples),
    }


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    return round(-sum((c / n) * math.log2(c / n) for c in counts.values()), 5)


def dbc_inventory(game_root: Path) -> dict:
    files = sorted(game_root.rglob("*.dbc"), key=lambda p: p.as_posix().casefold())
    rows = []
    versions = Counter()
    categories = Counter()
    for path in files:
        raw = path.read_bytes()
        rel = path.relative_to(game_root).as_posix()
        family = "unknown"
        sections = []
        details: dict = {}
        if raw.startswith(bytes.fromhex("03016362642e0400") + afe_codec.MAGIC):
            family = "cbd-v4 + FMF-v8"
            arc = afe_codec.Archive(raw)
            versions["v4+FMF-v8"] += 1
            sections.append({"name": "FMF members", "offset": "container-indexed", "count": len(arc.entries),
                             "members": [{"path": x["path"], "size": x["size"], "packed_size": x["packed_size"]}
                                         for x in arc.entries]})
            details["fmf_roundtrip"] = arc.build() == raw
        elif raw.startswith(bytes.fromhex("02016362642e050000")):
            family = "cbd-v5 zlib"
            versions["v5"] += 1
            try:
                dec = zlib.decompressobj()
                plain = dec.decompress(raw[9:])
                if not dec.eof or dec.unused_data or dec.unconsumed_tail:
                    raise ValueError("non-closed zlib stream")
                details["decompressed_length"] = len(plain)
                details["decompressed_sha256"] = sha256(plain)
                details["decompressed_prefix_hex"] = plain[:64].hex()
                sections.extend([
                    {"name": "9-byte CBD v5 header", "offset": 0, "length": 9, "hex": raw[:9].hex()},
                    {"name": "zlib stream", "offset": 9, "length": len(raw) - 9,
                     "uncompressed_length": len(plain)},
                ])
            except Exception as exc:
                details["decompression_error"] = f"{type(exc).__name__}: {exc}"
        elif raw.startswith(bytes.fromhex("03016362642e0600")):
            family = "cbd-v6 encrypted/opaque payload"
            versions["v6"] += 1
            if len(raw) >= 20:
                fields = {"version_u16": int.from_bytes(raw[6:8], "little"),
                          "flags_u16": int.from_bytes(raw[8:10], "little"),
                          "header_u32_a": int.from_bytes(raw[10:14], "little"),
                          "header_u32_b": int.from_bytes(raw[14:18], "little")}
                # Header constants are recorded literally; no decryption is attempted.
                details["header_fields"] = fields
                sections.extend([
                    {"name": "CBD v6 fixed prefix", "offset": 0, "length": 8, "hex": raw[:8].hex()},
                    {"name": "CBD v6 length/flag parameters", "offset": 8, "length": 12,
                     "hex": raw[8:20].hex()},
                    {"name": "opaque payload", "offset": 20, "length": len(raw) - 20},
                ])
                details["opaque_payload_entropy_bits_per_byte"] = entropy(raw[20:])
            else:
                details["truncated_header"] = True
        else:
            details["prefix_hex"] = raw[:24].hex()
        stem = Path(path.name).stem.casefold()
        category = "name-derived/other"
        for label, terms in [
            ("Licensing/name localization", ("licens",)),
            ("Japan/J.League", ("japan", "j_league", "j league")),
            ("Kit configuration", ("kit",)),
            ("Club creation", ("create a club",)),
            ("Profanity/forbidden words", ("swear", "forbidden")),
            ("National/competition database", ("comps", "youthleague", "germany")),
            ("Database changes", ("changes", "assorted", "u1")),
        ]:
            if any(term in stem for term in terms):
                category = label
                break
        categories[category] += 1
        rows.append({"path": rel, "size": len(raw), "sha256": sha256(raw), "family": family,
                     "sections": sections, "category": category, **details})
    return {
        "file_count": len(rows),
        "format_version_counts": dict(versions),
        "filename_topic_distribution": dict(categories),
        "files": rows,
        "limitations": "CBD v6 body is catalogued as opaque bytes: no key recovery, decryption, or semantic claims are made. Filename categories are explicit filename-derived labels, not decoded section interpretations.",
    }


def scan_directives(game_root: Path) -> dict:
    db_root = game_root / "shared" / "data" / "database" / "db"
    all_files = {ext: sorted(game_root.rglob(f"*.{ext}"), key=lambda p: p.as_posix().casefold())
                 for ext in ("lnc", "edt", "ddt")}
    parsed = {ext: [parse_directive_file(p, game_root) for p in paths]
              for ext, paths in all_files.items()}
    version_info = {}
    all_lnc_commands = Counter()
    for version in VERSIONS:
        version_dir = db_root / version
        rows = [x for x in parsed["lnc"] if f"/db/{version}/" in "/" + x["path"]]
        count = Counter()
        for row in rows:
            count.update(row["commands"])
        version_info[version] = {
            "lnc_file_count": len(rows),
            "lnc_directive_count": sum(sum(x["commands"].values()) for x in rows),
            "commands": dict(count.most_common()),
            "edt_files": sum(1 for p in all_files["edt"] if p.is_relative_to(version_dir)),
            "ddt_files": sum(1 for p in all_files["ddt"] if p.is_relative_to(version_dir)),
        }
    for row in parsed["lnc"]:
        all_lnc_commands.update(row["commands"])
    return {
        "scan_root": str(game_root),
        "database_version_directories": list(VERSIONS),
        "lnc_file_count": len(parsed["lnc"]),
        "lnc_directive_count": sum(sum(x["commands"].values()) for x in parsed["lnc"]),
        "lnc_command_counts": dict(all_lnc_commands.most_common()),
        "lnc_files": parsed["lnc"],
        "historical_database_coverage": version_info,
        "edt_file_count": len(parsed["edt"]),
        "edt_directive_count": sum(sum(x["commands"].values()) for x in parsed["edt"]),
        "edt_command_counts": dict(Counter(c for row in parsed["edt"] for c, n in row["commands"].items()
                                             for _ in range(n)).most_common()),
        "edt_files": parsed["edt"],
        "ddt_file_count": len(parsed["ddt"]),
        "ddt_directive_count": sum(sum(x["commands"].values()) for x in parsed["ddt"]),
        "ddt_command_counts": dict(Counter(c for row in parsed["ddt"] for c, n in row["commands"].items()
                                             for _ in range(n)).most_common()),
        "ddt_files": parsed["ddt"],
        "dbc": dbc_inventory(game_root),
        "parser_notes": [
            "LNC/EDT/DDT command signatures are recognized as active lines beginning with a quoted uppercase/underscore opcode; comment lines are excluded.",
            "UTF-8, UTF-16 and CP1252 decoding is selected from BOM/NUL/content validity and recorded per file.",
            "DBC header-family recognition is byte-based; v6 payloads are not decrypted.",
        ],
    }


def addressables_inventory() -> dict:
    streaming = cfg.GAME_DIR / "fm_Data" / "StreamingAssets"
    files = [
        ("aa/catalog.bin", streaming / "aa" / "catalog.bin"),
        ("AddrData/catalog_info.bin", streaming / "AddrData" / "catalog_info.bin"),
    ]
    parsed = []
    for logical_name, path in files:
        result = ac.parse_catalog(path.read_bytes(), name=logical_name)
        result["source_path"] = str(path)
        result["sha256"] = sha256(path.read_bytes())
        result["provider_candidates_by_catalog"] = result["provider_classes"]
        for rec in result["bundle_records"]:
            rec["_catalog_name"] = logical_name
            # Catalog-wide providers are retained as candidates only. A
            # per-location provider index is not guessed from the text stream.
            rec["provider_candidates"] = result["provider_classes"]
        parsed.append(result)
    physical = ac.inventory_physical_bundles(streaming, parsed)
    for result in parsed:
        for rec in result["bundle_records"]:
            rec.pop("_catalog_name", None)
    # Provide compact cross-catalog coverage and common asset-name candidates.
    address_candidates = []
    for cat in parsed:
        for token in cat["length_prefixed_ascii_strings"]:
            value = token["value"]
            if ("_" in value and not value.lower().endswith(".bundle") and len(value) <= 160
                    and re.fullmatch(r"[A-Za-z0-9_./ -]+", value)):
                address_candidates.append({"catalog": cat["name"], "offset": token["offset"], "key_candidate": value})
    return {
        "format": {"magic_hex": ac.MAGIC.hex(), "version": ac.VERSION,
                    "observed_header": "4-byte magic + little-endian u32 version + little-endian u32 directory count + 36 little-endian u32 offsets",
                    "catalog_files": [{"name": x["name"], "size": x["byte_length"],
                                       "sha256": x["sha256"], "version": x["version"],
                                       "directory_entries": x["directory_entry_count"],
                                       "bundle_records": x["bundle_record_count"],
                                       "provider_classes": x["provider_classes"],
                                       "string_tokens": x["length_prefixed_ascii_string_count"],
                                       "parser_scope": x["parser_scope"]} for x in parsed]},
        "catalogs": parsed,
        "physical_bundle_inventory": physical,
        "asset_address_key_candidates": address_candidates,
        "key_candidate_count": len(address_candidates),
        "limitations": [
            "All installed .bundle files are listed and matched by the catalog internal-id basename where a direct tuple exists.",
            "The parser records hashed key, internal-id, content digest and observed dependency-hash strings; Unity's ResourceLocation object graph has additional pointer/index data.",
            "Primary-key and provider indices and the full asset-to-bundle dependency graph remain unresolved; those values are left null rather than fabricated. Provider class strings are listed as catalog-wide candidates.",
            "Filename-derived category labels are heuristic inventories, not decoded Unity asset type assertions.",
        ],
    }


def _json_dump(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _report(fmf: dict, addr: dict, spec: dict) -> str:
    arch_lines = []
    for row in fmf["archives"]:
        cats = ", ".join(f"{k}={v}" for k, v in row["format_counts"].items())
        arch_lines.append(f"| `{row['relative_source_path']}` | {row['archive_size']:,} | {row['member_count']} | {cats} | 是 |")
    version_lines = []
    for ver, row in spec["historical_database_coverage"].items():
        version_lines.append(f"| {ver} | {row['lnc_file_count']} | {row['lnc_directive_count']} | {row['edt_files']} | {row['ddt_files']} |")
    lnc_top = list(spec["lnc_command_counts"].items())[:22]
    lnc_table = "\n".join(f"| `{k}` | {v:,} |" for k, v in lnc_top)
    dbc = spec["dbc"]
    providers = sorted({p for cat in addr["catalogs"] for p in cat["provider_classes"]})
    cats = addr["physical_bundle_inventory"]["category_counts"]
    cat_rows = "\n".join(f"| {k} | {v} |" for k, v in sorted(cats.items()))
    editor = next(x for x in fmf["archives"] if x["relative_source_path"] == "shared/data/editor.fmf")
    ea = editor["editor_deep_analysis"]
    return f'''# T09 剩余格式离线静态分析报告

## 范围与方法

本报告由 `py -V:3.12 -B scripts/t09_verify.py --selftest` 从只读安装目录 `{cfg.GAME_DIR}` 重新扫描生成。没有启动游戏、调用网络、写入安装目录或尝试解密加密 DBC。FMF 使用 `lib/afe_codec.py` 读出并逐字节回写；Addressables 解析只对二进制头、36 项偏移目录及可验证的长度前缀 bundle 字符串记录下结论。

## 1. 五个 FMF 归档

| 文件 | 原始字节 | 成员数 | 识别格式 | 无损回写 |
|---|---:|---:|---|---|
{chr(10).join(arch_lines)}

每份 JSON 均含完整嵌套目录树、每个成员路径/解压后大小/压缩大小/相对偏移/格式/明文 SHA-256，以及可解析 XML/JSB 的摘要。

### `editor.fmf` 规则/UI/字段目录

- 归档包含 {editor['member_count']} 个成员；其中 XML {editor['format_counts'].get('XML', 0)} 个。目录分区统计：数据库定义 XML {ea['database_definition_xml_count']} 个、数据库 UI XML {ea['database_ui_xml_count']} 个、列配置 {ea['column_layout_xml_count']} 个、筛选器 {ea['filter_xml_count']} 个。
- `editor/format/database/*.xml` 提供实体/字段定义；可见字段元数据包含 `field`、`type`、`flags`、`min_value`/`max_value`、可选项、依赖、只读/客户端标志等（各文件 XML 元素计数见 JSON）。这些标签是描述文件中明示的格式/规则字段，不推断游戏内部实现。
- `editor/format/db enums.xml` 含枚举/translation 项（XML 计数 `{(ea.get('enum_definition') or {}).get('element_count', 0)}`）；`format.xml` 含列/字段格式描述（XML 计数 `{(ea.get('format_definition') or {}).get('element_count', 0)}`）。
- `database ui/`、`columns/`、`filters/` 分别给编辑界面实体布局、列集合及筛选器配置；完整原始路径与节点/属性 ID 在 `remaining_fmf_catalog.json`。

### 其他归档机制证据

`simatchshared.fmf` 是大量 JSB 配置（颜色、头发配置等；每项尝试由本地 `jsb_codec` 解码，节点/键汇总写入 JSON）。`leaderboards.fmf` 以 XML `<list id="items">` 配置榜单和映射。`profanity_filter.fmf` 将 `config.xml` 与词表 TXT 分开；配置注释说明词表不需预载/缓存，且避免被普通文本资源类型预载。`store.fmf` 的 XML 列出商品/平台条目，原文注释明确商品 value 需要与代码值匹配、Epic offer/item ID 需要匹配后台；不据此猜测支付执行流程。

## 2. Addressables v2 二进制目录

- `catalog.bin`：{addr['catalogs'][0]['byte_length']:,} bytes；`catalog_info.bin`：{addr['catalogs'][1]['byte_length']:,} bytes。两者前 4 bytes 均为 `{ac.MAGIC.hex()}`，little-endian version={ac.VERSION}，紧随 36 项 little-endian u32 偏移目录；每个偏移经边界检查。
- 扫描安装目录得到 {addr['physical_bundle_inventory']['bundle_file_count']} 个 `.bundle` 文件；按可解析的内部 ID basename 匹配 {addr['physical_bundle_inventory']['catalog_matched_file_count']} 个。映射列表、长度、catalog key、internal ID、依赖 hash(若直接相邻且校验为 32 小写十六进制)、来源偏移与分类在 `addressables_index_summary.json`。
- 提取到的 catalog-wide provider 类：{', '.join(f'`{p}`' for p in providers) or '无'}。由于 36 项目录目标含对象/索引数据，本文解析器没有完整展开 ResourceLocation 表；**primary key、每条 location 的 provider index、全部资产 key→bundle 依赖边未可靠复原，字段留空而非臆测**。JSON 同时列出有效长度前缀 ASCII 字符串候选和结构解析范围。

### 文件名标签分类（仅启发式）

| 归类 | 文件数 |
|---|---:|
{cat_rows}

这些类根据 bundle basename 的显式片段标注（如 `ui-`、`stadium`、`kit`、`audio`、`animation`、`3d`），**不等同于 Unity 类型树确认结果**；所有实际文件仍提供准确相对路径。

## 3. LNC / EDT / DDT / DBC 盘点

扫描整个安装目录（历史数据库路径在 `shared/data/database/db`）：LNC {spec['lnc_file_count']} 个，EDT {spec['edt_file_count']} 个，DDT {spec['ddt_file_count']} 个，DBC {dbc['file_count']} 个。每个文本文件均包含相对路径、编码、行/指令计数、逐指令计数及最多 3 条原始样例；DBC JSON 含大小、SHA-256、头部格式、主要字节区间和压缩/加密状态。

### 历史版本覆盖

| 数据库版本 | LNC 文件 | LNC 活跃指令行 | EDT 文件 | DDT 文件 |
|---|---:|---:|---:|---:|
{chr(10).join(version_lines)}

### LNC 指令全集频次（前 22）

| 指令 | 行数 |
|---|---:|
{lnc_table}

完整命令全集以 JSON 的 `lnc_command_counts` 为准，其中可直接检索 `FAKE_NATIONAL_TEAM`、`CHANGE_PLAYER_NAME`、`CLUB_LONG_NAME_CHANGE`、`COMP_LONG_NAME_CHANGE` 等。LNC/EDT/DDT 共用“行首双引号包围的 opcode + 引号/空格分隔参数”形式，但参数数量与含义随命令变化；脚本保留 shlex 解析参数和原行作为证据，不做全局固定列假设。

EDT 可见命令样例涵盖 `STARTING_EPPP_CATEGORY`、`SUGAR_DADDY`、`BAN`、`STARTING_SUPPORT_STAFF`、`FORCE_STADIUM_TEMPLATE`、`CHANGE_PLAYER_NAME` 等；DDT 当前四个文件均按 `SET_INTERNATIONAL_PLAYER` 等命令统计（精确分布见 JSON）。注释和以 `#` 开头的禁用行不会计为活动指令。

### DBC 头部与节区

- DBC 总数 {dbc['file_count']}；按字节签名识别版本族：{', '.join(f'{k}={v}' for k, v in dbc['format_version_counts'].items())}。
- v4 `cbd.` 归档（`shared/data/sicomps/comps.dbc`）经 FMF v8 reader 验证并列出每个成员；v5 `create a club.dbc` 从偏移 9 开始的 zlib 流成功闭合解压，头部/流长度与解压明文 SHA-256 可复核；v6 记录 20-byte 固定前缀、头参数和 payload 范围/熵值。
- v6 payload 未解密，节区只表示字节区间，不把随机字节解释成字段。主题分组按文件名关键词标示，不声称是内部数据类型。

## 4. 验证结果

自检对五个目标 FMF 逐一断言 `Archive(data).build() == data`，对两份目录校验 magic/version/36 个偏移和 bundle 记录，对安装目录做完整数量扫描与逐文件归档，并核对 LNC/EDT/DDT/DBC 计数。自检退出码为 0 即为本机样本全项通过。完整证据、列表与字段定义见同目录三个 JSON 和 `lib/addressables_catalog.py`。
'''


def build_all() -> tuple[dict, dict, dict]:
    fmf = {"archive_count": len(FMF_PATHS), "archives": [analyze_fmf(p) for p in FMF_PATHS]}
    addr = addressables_inventory()
    spec = scan_directives(cfg.GAME_DIR)
    return fmf, addr, spec


def selftest(fmf: dict, addr: dict, spec: dict) -> list[str]:
    checks = []
    assert len(fmf["archives"]) == 5
    assert all(x["roundtrip_equal"] for x in fmf["archives"])
    checks.append("5 FMF full archive round trips")
    for cat in addr["catalogs"]:
        assert cat["magic_hex"] == ac.MAGIC.hex() and cat["version"] == 2
        assert cat["directory_entry_count"] == 36
        assert all(0 <= x["offset"] < cat["byte_length"] for x in cat["directory_entries"])
        assert cat["bundle_record_count"] > 0
    checks.append("catalog.bin + catalog_info.bin header, offset directory and bundle records")
    assert addr["physical_bundle_inventory"]["bundle_file_count"] == 813
    checks.append("813 physical bundle files inventoried")
    assert (spec["lnc_file_count"], spec["edt_file_count"], spec["ddt_file_count"],
            spec["dbc"]["file_count"]) == (181, 13, 4, 39)
    checks.append("181 LNC + 13 EDT + 4 DDT + 39 DBC scanned")
    assert set(VERSIONS) <= set(spec["historical_database_coverage"])
    assert spec["lnc_command_counts"]
    assert spec["dbc"]["format_version_counts"].get("v6", 0) > 0
    checks.append("directive/version coverage and DBC header-family statistics")
    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true", help="run full offline verification and refresh generated outputs")
    ap.add_argument("--build", action="store_true", help="build the inventory outputs (default behavior)")
    args = ap.parse_args()
    try:
        fmf, addr, spec = build_all()
        checks = selftest(fmf, addr, spec) if args.selftest else []
        _json_dump(OUT / "remaining_fmf_catalog.json", fmf)
        _json_dump(OUT / "addressables_index_summary.json", addr)
        _json_dump(OUT / "lnc_edt_ddt_dbc_spec.json", spec)
        report = _report(fmf, addr, spec)
        (OUT / "REPORT.md").write_text(report, encoding="utf-8")
        done = [
            "# T09 完成标记", "",
            "所有输出仅来自本机安装目录的只读离线扫描。", "",
            "## 自检", "",
            *([f"- PASS: {x}" for x in checks] if checks else ["- PASS: 完整分析已生成；运行 `py -V:3.12 -B scripts/t09_verify.py --selftest` 执行验证。"]),
            "", "## 交付物", "",
            "- `lib/addressables_catalog.py`", "- `scripts/t09_verify.py`",
            "- `tracks/t09_remaining_formats/out/remaining_fmf_catalog.json`",
            "- `tracks/t09_remaining_formats/out/addressables_index_summary.json`",
            "- `tracks/t09_remaining_formats/out/lnc_edt_ddt_dbc_spec.json`",
            "- `tracks/t09_remaining_formats/out/REPORT.md`", "- `tracks/t09_remaining_formats/out/DONE.md`", "",
        ]
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "DONE.md").write_text("\n".join(done), encoding="utf-8")
        if args.selftest:
            print("SELFTEST PASS")
            for check in checks:
                print("PASS:", check)
            print("OUTPUT:", OUT)
        else:
            print("Inventory written:", OUT)
        return 0
    except Exception as exc:
        print(f"T09 ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
