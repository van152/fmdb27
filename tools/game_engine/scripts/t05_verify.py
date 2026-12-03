#!/usr/bin/env python3
"""T05 — FM27 media.fmf / achievements.fmf / filters.fmf / settings.fmf /
versus comps / languages.fmf 纯只读验证与深度挖掘。

用法:
    py -V:3.12 -B scripts/t05_verify.py --build
    py -V:3.12 -B scripts/t05_verify.py --selftest

所有输出仅写入 tracks/t05_media_languages/out/；源码目录 <BYOG_PATH> 保持 100% 只读。
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import afe_codec as ac  # noqa: E402
import fm27_config as cfg  # noqa: E402
from w2_02_containers import (  # noqa: E402
    decompress_region, flatten_files, parse_directory_tree,
    serialize_directory_tree, sha256,
)

SRC = cfg.GAME_DIR / "data" / "game_simulation"
OUT = ROOT / "tracks" / "t05_media_languages" / "out"
ET = ac.ET

# ---------------------------------------------------------------- helpers
def require(ok, message):
    if not ok:
        raise AssertionError(message)


def strip_comment(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\[COMMENT:.*?\]", "", value, flags=re.S).strip()


def attr(el, name):
    return el.get(name) if isinstance(el.tag, str) else None


def elem_fields(el):
    """Return {id: value} for direct element children (scalars)."""
    out = {}
    for c in el:
        if not isinstance(c.tag, str):
            continue
        key = c.get("id")
        if key and c.get("value") is not None:
            out[key] = c.get("value")
    return out


def symbolic_names(text: str):
    return re.findall(r"\b[A-Z][A-Z0-9_]{3,}\b", text or "")


def all_text(root):
    parts = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            if el.text:
                parts.append(el.text)
            continue
        for k in ("id", "value"):
            if el.get(k):
                parts.append(el.get(k))
        if el.text:
            parts.append(el.text)
    return "\n".join(parts)


def load_archive(name):
    path = SRC / name
    require(path.is_file(), f"missing source archive: {path}")
    raw = path.read_bytes()
    a = ac.Archive(raw)
    rebuilt = a.build()
    require(rebuilt == raw, f"{name}: Archive(data).build() != data")
    return raw, a


def xml_member(a, member):
    found = [i for i, f in enumerate(a.entries) if f["path"] == member]
    require(len(found) == 1, f"member not unique: {member}")
    root = ac.xml(a.content[found[0]])
    return a.content[found[0]], root


# ---------------------------------------------------------------- media.fmf
MEDIA_KEYWORDS = {
    "takeover": r"takeover|consortium|tycoon|change.of.owner|ownership|new owner",
    "stadium": r"stadium|new ground|expansion|expand",
    "transfer": r"transfer bid|transfer request|transfer rumour|transfer listing|transfer offer",
    "contract_renewal": r"contract renewal|new contract|contract negotiation|re-sign|resign",
    "player_unhappy": r"unhappy|unhappiness|wants to leave|dissatisf|want(s)? away",
    "dressing_room": r"dressing room|dressing-room|squad chemistry|chemistry|clique|leader",
    "assistant_advice": r"assistant|backroom advice|advice",
    "board": r"board|chairman|director",
    "media_pressure": r"media handling|press conference|media speculation|job speculation",
    "youth": r"youth|academy|wonderkid",
    "super_league": r"super league",
    "women": r"women|female|women's",
    "world_cup": r"world cup",
    "brexit": r"brexit",
    "covid": r"covid|pandemic",
}
COND_LIST_IDS = {"rule", "rulf", "timeline_event_conditions", "conditions", "requirements"}
EFFECT_IDS = {"prom", "new_promises", "broken_promises", "meaning", "reaction_data",
              "effects", "impacts", "nors", "coms"}


def analyze_media():
    raw, a = load_archive("media.fmf")
    require(len(a.entries) == 651, f"expected 651 media members, got {len(a.entries)}")

    ext = collections.Counter()
    cats = collections.Counter()
    cat_ext = collections.defaultdict(collections.Counter)
    files = []
    condition_symbols = collections.Counter()
    effect_symbols = collections.Counter()
    keyword_hits = collections.defaultdict(list)

    for i, f in enumerate(a.entries):
        path = f["path"]
        ext[f.get("ext", "")] += 1
        parts = path.split("/")
        cat = parts[1] if len(parts) > 1 else "?"
        cats[cat] += 1
        cat_ext[cat][f.get("ext", "")] += 1
        payload = a.content[i]
        rec = {"path": path, "category": cat, "ext": f.get("ext", ""),
               "size": f["size"], "kind": ac.kind(payload), "sha256": sha256(payload)}
        if not path.endswith(".xml"):
            files.append(rec)
            continue
        root = ac.xml(payload)
        tags = collections.Counter(el.tag for el in root.iter() if isinstance(el.tag, str))
        ids = collections.Counter(el.get("id") for el in root.iter()
                                  if isinstance(el.tag, str) and el.get("id"))
        rec.update(xml={
            "tags": dict(tags),
            "translation_count": tags.get("translation", 0) + tags.get("translation_list", 0),
            "record_count": tags.get("record", 0),
            "list_count": tags.get("list", 0),
            "integer_count": tags.get("integer", 0),
            "boolean_count": tags.get("boolean", 0),
            "top_ids": dict(ids.most_common(12)),
        })

        # 条件规则：list id=rule/rulf/timeline_event_conditions 内的 record，
        # 读取 ccon 等整数并以紧邻注释中的符号名作为语义标签。
        cond_records = 0
        cond_values = []
        local_cond_symbols = []
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            if el.tag == "list" and el.get("id") in COND_LIST_IDS:
                for child in el:
                    if isinstance(child.tag, str) and child.tag == "record":
                        cond_records += 1
                        for field in child:
                            if not isinstance(field.tag, str):
                                if field.text:
                                    syms = symbolic_names(field.text)
                                    local_cond_symbols.extend(syms)
                                    condition_symbols.update(syms)
                                continue
                            if field.get("value") and field.get("id") in (
                                    "ccon", "tcon", "pcon", "icon", "test", "id", "value", "rule"):
                                cond_values.append((field.get("id"), field.get("value")))
                            if field.text:
                                syms = symbolic_names(field.text)
                                local_cond_symbols.extend(syms)
                                condition_symbols.update(syms)
        rec["conditions"] = {
            "rule_records": cond_records,
            "rule_values": cond_values[:40],
            "symbols": sorted(set(local_cond_symbols))[:40],
        }

        effects = collections.Counter()
        for el in root.iter():
            if isinstance(el.tag, str) and el.get("id") in EFFECT_IDS:
                effects[el.get("id")] += 1
            elif not isinstance(el.tag, str) and el.text:
                for sym in symbolic_names(el.text):
                    if sym.startswith(("PROMISE_", "INTERACTION_", "PRESS_CONFERENCE_",
                                       "BOUNDARY", "EFFECT", "IMPACT", "MOOD_", "RELATION")):
                        effect_symbols[sym] += 1
        rec["effects"] = dict(effects)

        text = all_text(root)
        matched = []
        for kw, pattern in MEDIA_KEYWORDS.items():
            n = len(re.findall(pattern, text, flags=re.I))
            if n:
                matched.append((kw, n))
                keyword_hits[kw].append({"path": path, "category": cat, "count": n,
                                         "condition_symbols": sorted(set(local_cond_symbols))[:12]})
        rec["keyword_hits"] = dict(matched)
        files.append(rec)

    # 高价值事件：按命中关键词归组，保留每个组的代表文件（含条件符号）。
    high_value = []
    for kw, group in keyword_hits.items():
        group_sorted = sorted(group, key=lambda x: (-x["count"], x["path"]))
        high_value.append({
            "keyword": kw,
            "file_count": len(group),
            "total_hits": sum(x["count"] for x in group),
            "categories": dict(collections.Counter(x["category"] for x in group)),
            "top_files": group_sorted[:25],
        })
    high_value.sort(key=lambda x: (-x["file_count"], x["keyword"]))

    total_xml = sum(1 for f in files if f["ext"] == ".xml")
    result = {
        "source": str(SRC / "media.fmf"),
        "source_bytes": len(raw),
        "sha256": sha256(raw),
        "roundtrip_exact": True,
        "members": len(a.entries),
        "member_extensions": dict(ext),
        "xml_files_parsed": total_xml,
        "categories": dict(cats),
        "category_extensions": {k: dict(v) for k, v in cat_ext.items()},
        "condition_symbol_frequency": dict(condition_symbols.most_common(200)),
        "effect_symbol_frequency": dict(effect_symbols.most_common(120)),
        "high_value_triggers": high_value,
        "files": files,
    }
    return result


# ---------------------------------------------------------------- achievements
def analyze_achievements():
    raw, a = load_archive("achievements.fmf")
    require(len(a.entries) == 1, "achievements.fmf member count changed")
    payload, root = xml_member(a, "achievements/achievements.xml")
    items = root.find('list[@id="items"]')
    require(items is not None, "achievements: missing items list")
    records = items.findall("record")
    achievements, stat_groups = [], []
    for r in records:
        fields = elem_fields(r)
        name = fields.get("name", "")
        if "display_name" not in fields:
            stat_groups.append({"name": name, "statvalue": fields.get("statvalue", ""),
                                "enabled": fields.get("enabled", "")})
            continue
        mapping = {}
        for child in r:
            if isinstance(child.tag, str) and child.get("id") == "mappings":
                mapping = elem_fields(child)
        achievements.append({
            "name": name,
            "display_name": strip_comment(fields.get("display_name")),
            "description": strip_comment(fields.get("description")),
            "enabled": fields.get("enabled"),
            "type": fields.get("type"),
            "max_value": fields.get("max_value"),
            "file": fields.get("file"),
            "translation_ids": {
                e.get("id"): e.get("translation_id")
                for e in r if isinstance(e.tag, str) and e.get("translation_id")
            },
            "platform_mappings": mapping,
        })
    require(len(achievements) == 52, f"expected 52 achievements, got {len(achievements)}")
    return {
        "source": str(SRC / "achievements.fmf"), "source_bytes": len(raw),
        "sha256": sha256(raw), "roundtrip_exact": True,
        "top_level_records": len(records), "achievement_count": len(achievements),
        "stat_group_count": len(stat_groups),
        "types": dict(collections.Counter(x["type"] for x in achievements)),
        "platform_coverage": {
            k: sum(1 for x in achievements if k in x["platform_mappings"])
            for k in ("steamworks", "epicstore", "ms_store", "game_center",
                      "xbox_edition", "playstation")
        },
        "achievements": achievements, "stat_groups": stat_groups,
    }


# ---------------------------------------------------------------- filters
def analyze_filters():
    raw, a = load_archive("filters.fmf")
    payload, root = xml_member(a, "filters/person_filter_metadata.xml")
    items = root.find('list[@id="items"]')
    require(items is not None, "filters: missing items list")
    records = items.findall("record")
    fields_out = []
    hidden = 0
    for r in records:
        f = elem_fields(r)
        name_raw = f.get("name", "")
        category_raw = f.get("category", "")
        subcategory_raw = f.get("subcategory", "")
        is_hidden = any("%person#1-hidden" in v for v in (name_raw, category_raw, subcategory_raw))
        hidden += int(is_hidden)
        search_filter = ""
        modes = []
        for c in r:
            if not isinstance(c.tag, str):
                continue
            if c.get("id") == "search_filter":
                sub = elem_fields(c)
                search_filter = sub.get("id", "")
            if c.get("id") in ("mode", "valid_type"):
                modes.append((c.get("id"), c.get("value")))
        fields_out.append({
            "id": f.get("id", ""),
            "name": strip_comment(name_raw),
            "category": strip_comment(category_raw),
            "subcategory": strip_comment(subcategory_raw),
            "search_filter": search_filter,
            "valid_type": next((v for k, v in modes if k == "valid_type"), ""),
            "mode": next((v for k, v in modes if k == "mode"), ""),
            "hidden_marker": is_hidden,
            "translation_ids": {
                e.get("id"): e.get("translation_id")
                for e in r if isinstance(e.tag, str) and e.get("translation_id")
            },
        })
    require(len(fields_out) == 443, f"expected 443 filter fields, got {len(fields_out)}")
    return {
        "source": str(SRC / "filters.fmf"), "source_bytes": len(raw),
        "sha256": sha256(raw), "roundtrip_exact": True,
        "members": [f["path"] for f in a.entries],
        "filter_field_count": len(fields_out),
        "hidden_marker_count": hidden,
        "modes": dict(collections.Counter(x["mode"] for x in fields_out if x["mode"])),
        "valid_types": dict(collections.Counter(x["valid_type"] for x in fields_out if x["valid_type"])),
        "categories": dict(collections.Counter(x["category"] for x in fields_out if x["category"]).most_common(40)),
        "fields": fields_out,
    }


# ---------------------------------------------------------------- settings
SETTING_PLATFORMS = ("windows", "mac", "console", "fmt_console", "handheld", "ios", "switch")


def parse_settings_xml(root):
    out = {}
    for el in root:
        if not isinstance(el.tag, str):
            continue
        key = el.get("id")
        if key and el.get("value") is not None:
            out[key] = {"type": el.tag, "value": el.get("value")}
    return out


def analyze_settings():
    raw, a = load_archive("settings.fmf")
    by = {f["path"]: a.content[i] for i, f in enumerate(a.entries)}
    platforms = {}
    for name in (*SETTING_PLATFORMS, "default"):
        member = f"settings/{name}/application_settings.xml"
        require(member in by, f"missing {member}")
        platforms[name] = parse_settings_xml(ac.xml(by[member]))
    default = platforms["default"]
    all_ids = sorted(set().union(*[set(v) for v in platforms.values()]))
    diffs = []
    for key in all_ids:
        if key not in default:
            diffs.append({"id": key, "kind": "platform_only",
                          "values": {p: platforms[p][key]["value"]
                                     for p in platforms if key in platforms[p]}})
            continue
        overrides = {p: platforms[p][key]["value"] for p in SETTING_PLATFORMS
                     if key in platforms[p] and platforms[p][key]["value"] != default[key]["value"]}
        if overrides:
            diffs.append({"id": key, "kind": "override",
                          "default": default[key]["value"],
                          "default_type": default[key]["type"],
                          "overrides": overrides})
    hidden_switches = [
        {"id": k, "type": v["type"], "value": v["value"]}
        for k, v in sorted(default.items())
        if v["type"] == "boolean" and v["value"].lower() in ("false", "0", "no")
    ]
    config = by.get("settings/config.xml", b"")
    return {
        "source": str(SRC / "settings.fmf"), "source_bytes": len(raw),
        "sha256": sha256(raw), "roundtrip_exact": True,
        "members": [f["path"] for f in a.entries],
        "platforms": list(SETTING_PLATFORMS),
        "platform_setting_counts": {p: len(platforms[p]) for p in platforms},
        "default_settings": {k: v for k, v in sorted(default.items())},
        "platform_differences": diffs,
        "default_off_boolean_switches": hidden_switches,
        "platform_only_settings": [d for d in diffs if d["kind"] == "platform_only"],
        "config_xml": config.decode("utf-8-sig", errors="replace"),
    }


# ---------------------------------------------------------------- versus comps
def analyze_versus():
    folder = SRC / "versus comps"
    out = []
    for path in sorted(folder.glob("*.xml")):
        root = ac.xml(path.read_bytes())
        tags = collections.Counter(el.tag for el in root.iter() if isinstance(el.tag, str))
        lists = collections.Counter(el.get("id") for el in root.iter()
                                    if isinstance(el.tag, str) and el.tag == "list" and el.get("id"))
        out.append({"file": path.name, "bytes": path.stat().st_size,
                    "root": root.tag, "tags": dict(tags), "list_ids": dict(lists),
                    "sha256": sha256(path.read_bytes())})
    return {"source": str(folder), "template_count": len(out) - 1,
            "files": out}


# ---------------------------------------------------------------- languages.fmf
LANG_MAGIC = bytes.fromhex("030163746c2e1000")


def lowlevel_languages(raw):
    require(raw.startswith(cfg.FMF_MAGIC), "languages.fmf: bad FMF magic")
    x1, x2 = struct.unpack_from("<QQ", raw, 9)
    toc, base = 9 + x1, 9 + x2
    require(25 <= base <= toc <= len(raw) - 9 and raw[toc:toc + 9] == cfg.FMF_MAGIC,
            "languages.fmf: bad FMF offsets")
    toc_frame = raw[toc + 9:]
    dir_data, used = decompress_region(toc_frame)
    require(used == len(toc_frame), "languages.fmf: trailing bytes in TOC frame")
    tree, used2 = parse_directory_tree(dir_data)
    require(used2 == len(dir_data), "languages.fmf: TOC directory not closed")
    require(serialize_directory_tree(tree) == dir_data,
            "languages.fmf: directory roundtrip failed")
    members = list(flatten_files(tree))
    for m in members:
        start = base + m["offset"]
        end = start + m["packed_size"]
        require(base <= start <= end <= toc, f"languages.fmf: bad member extent {m['path']}")
    return base, toc, members, tree


def inflate_member(raw, base, m, *, first_only=False):
    # 用 memoryview 避免每次解帧都复制剩余字节串（成员可达 15MB、上万帧）。
    frame = memoryview(raw)[base + m["offset"]:base + m["offset"] + m["packed_size"]]
    require(bytes(frame[:4]) == cfg.ZSTD_MAGIC, f"{m['path']}: not a zstd frame")
    out = bytearray()
    pos = 0
    nframes = 0
    while pos < len(frame):
        plain, consumed = decompress_region(frame[pos:])
        nframes += 1
        out.extend(plain)
        pos += consumed
        if first_only or not plain:
            break
    return out, nframes


def inflate_ltc_tail(raw, base, m, idx_start):
    """只解压索引表所在帧及其后帧（避免为头部解压整本 20~70MB 语言）。

    每个 zstd 帧解压为 4096B 明文（末帧可更短），故索引起始帧为 idx_start//4096。
    返回 (tail_bytes, tail_plain_base, frame_count) 或 None 表示对齐失败需全量解压。
    """
    frame = raw[base + m["offset"]:base + m["offset"] + m["packed_size"]]
    bounds = []
    pos = 0
    while True:
        k = frame.find(cfg.ZSTD_MAGIC, pos)
        if k < 0:
            break
        bounds.append(k)
        pos = k + 4
    if not bounds:
        return None
    k = max(0, idx_start // 4096 - 1)
    if k >= len(bounds):
        return None
    out = bytearray()
    mv = memoryview(frame)
    for b in bounds[k:]:
        try:
            plain, _ = decompress_region(mv[b:])
        except Exception:
            return None
        out.extend(plain)
    tail_base = k * 4096
    rel = idx_start - tail_base
    if 0 <= rel + 8 <= len(out):
        off, sid = struct.unpack_from("<II", out, rel)
        if (off & 0x7fffffff) < idx_start and sid != 0:
            return bytes(out), tail_base, len(bounds)
    return None


def parse_ltc_header(plain, m):
    """解析 .ltc 头部：8B 头 + data_size + flags + 长度前缀语言名。"""
    require(len(plain) >= 32 and plain[:8] == LANG_MAGIC,
            f"{m['path']}: unexpected .ltc header")
    data_size = struct.unpack_from("<I", plain, 8)[0]
    flags = struct.unpack_from("<I", plain, 12)[0]
    name_len = struct.unpack_from("<I", plain, 16)[0]
    require(0 < name_len < 128 and 20 + name_len <= len(plain),
            f"{m['path']}: bad language name length")
    name = plain[20:20 + name_len].decode("utf-8")
    total = m["size"]
    idx_start = 8 + data_size
    require(idx_start < total, f"{m['path']}: index start beyond plaintext")
    return {
        "path": m["path"], "language": name, "magic": plain[:8].hex(),
        "data_size": data_size, "flags": flags, "name_len": name_len,
        "plaintext_size": total, "index_start": idx_start,
    }


def scan_index(plain, pos, idx_start, total):
    """从 pos 起统计 [u32 flags|offset][u32 id] 索引项，直到哨兵/非法项。"""
    count = 0
    while pos + 8 <= total:
        off, sid = struct.unpack_from("<II", plain, pos)
        if (off & 0x7fffffff) >= idx_start or sid == 0:
            break
        count += 1
        pos += 8
    require(count > 100_000, f"implausible index entry count {count}")
    return count


def extract_ltc_strings(plain, header, *, max_strings=None):
    idx_start = header["index_start"]
    total = header["plaintext_size"]
    count = header["string_count"]
    if max_strings is not None:
        count = min(count, max_strings)
    strings = []
    for j in range(count):
        off, sid = struct.unpack_from("<II", plain, idx_start + j * 8)
        # offset 高 1 位为标志位；实测偏移基准：去标志后 +9 为长度字段地址
        p = (off & 0x7fffffff) + 9
        if p < 0 or p + 4 > idx_start:
            continue
        ln = struct.unpack_from("<I", plain, p)[0]
        if not (1 <= ln <= 4096) or p + 4 + ln > total:
            continue
        try:
            text = plain[p + 4:p + 4 + ln].decode("utf-8")
        except UnicodeDecodeError:
            continue
        strings.append((sid, text))
    return strings


LANG_KEYWORDS = {
    "takeover": r"takeover",
    "tycoon": r"tycoon",
    "son": r"\bson\b|sons? of",
    "brexit": r"brexit",
    "covid_pandemic": r"covid|pandemic|coronavirus",
    "super_league": r"super league",
    "women": r"\bwomen\b|\bwoman\b|female",
    "world_cup": r"world cup",
    "console": r"\bconsole\b",
    "editor": r"\beditor\b",
    "fantasy": r"fantasy",
}


def analyze_languages():
    path = SRC / "languages.fmf"
    raw = path.read_bytes()
    base, toc, members, tree = lowlevel_languages(raw)
    require(len(members) == 26, f"expected 26 languages.fmf members, got {len(members)}")
    require(all(isinstance(el, dict) for el in [tree]), "languages.fmf: bad tree")

    # 单个成员按需解压：头部只读第一帧（4KB），全量解压只对英文/中文进行，
    # 且全部在内存中完成，绝不把 200MB 文本转存到硬盘。
    headers = []
    sample_details = []
    for m in members:
        if not m["path"].endswith(".ltc"):
            first, nframes = inflate_member(raw, base, m, first_only=True)
            sample_details.append({"path": m["path"], "ext": m["ext"],
                                   "offset": m["offset"], "packed_size": m["packed_size"],
                                   "size": m["size"], "first_frame_kind": ac.kind(first),
                                   "first_frame_head": first[:80].hex(),
                                   "first_frame_frames": nframes})
            continue
        first, _ = inflate_member(raw, base, m, first_only=True)
        h = parse_ltc_header(first, m)
        h["offset"] = m["offset"]
        h["packed_size"] = m["packed_size"]
        h["t1"], h["t2"] = m["t1"], m["t2"]
        tail = inflate_ltc_tail(raw, base, m, h["index_start"])
        if tail is not None:
            tail_plain, tail_base, nframes = tail
            count = scan_index(tail_plain, h["index_start"] - tail_base,
                               h["index_start"], len(tail_plain) + tail_base)
            h["index_scan_mode"] = "tail-frames"
        else:
            # 对齐失败时退回全量解压（只读、内存内）
            plain, nframes = inflate_member(raw, base, m)
            require(len(plain) == m["size"], f"{m['path']}: inflated size mismatch")
            count = scan_index(plain, h["index_start"], h["index_start"], len(plain))
            h["index_scan_mode"] = "full"
            del plain
        h["string_count"] = count
        h["index_end"] = h["index_start"] + count * 8
        h["trailing_bytes"] = m["size"] - h["index_end"]
        h["zstd_frames"] = nframes
        headers.append(h)

    require(len(headers) == 21, f"expected 21 .ltc languages, got {len(headers)}")
    require(sum(h["string_count"] for h in headers) > 4_000_000,
            "languages.fmf: implausible total string count")

    # 英文/中文全文检索（内存解压，不落盘）
    keyword_results = {}
    decoded = {}
    for lang in ("languages/english.ltc", "languages/chinese.ltc"):
        m = next(x for x in members if x["path"] == lang)
        header = next(h for h in headers if h["path"] == lang)
        plain, nframes = inflate_member(raw, base, m)
        require(len(plain) == header["plaintext_size"],
                f"{lang}: inflated size mismatch")
        strings = extract_ltc_strings(plain, header)
        decode_rate = len(strings) / header["string_count"]
        require(decode_rate > 0.80,
                f"{lang}: index offset-bias 9 decode rate too low: {decode_rate:.3f}")
        decoded[lang] = {"language": header["language"], "total_index_entries": header["string_count"],
                         "decoded_strings": len(strings), "decode_rate": round(decode_rate, 4),
                         "zstd_frames": nframes,
                         "sample_strings": [t for _, t in strings[:12]]}
        per_kw = {}
        for kw, pattern in LANG_KEYWORDS.items():
            rx = re.compile(pattern, re.I)
            hits = [(sid, text) for sid, text in strings if rx.search(text)]
            per_kw[kw] = {
                "count": len(hits),
                "samples": [{"id": sid, "text": t[:160]} for sid, t in hits[:12]],
            }
        keyword_results[lang] = per_kw
        del plain, strings

    config_member = next(m for m in members if m["path"] == "languages/config.xml")
    config_bytes, _ = inflate_member(raw, base, config_member)
    return {
        "source": str(path), "source_bytes": len(raw), "sha256": sha256(raw),
        "container": {"magic": raw[:9].hex(), "toc_offset": toc, "body_base": base,
                      "toc_frame_bytes": len(raw) - toc - 9,
                      "directory_bytes": len(decompress_region(raw[toc + 9:])[0]),
                      "directory_roundtrip_exact": True,
                      "member_count": len(members),
                      "compression": "multi-frame zstd (per member, 4096-byte chunks)"},
        "members": [{"path": m["path"], "offset": m["offset"],
                     "packed_size": m["packed_size"], "size": m["size"],
                     "t1": m["t1"], "t2": m["t2"]} for m in members],
        "language_headers": headers,
        "total_language_strings": sum(h["string_count"] for h in headers),
        "non_ltc_members": sample_details,
        "config_xml": config_bytes.decode("utf-8-sig", errors="replace"),
        "decoded_languages": decoded,
        "keyword_search": keyword_results,
        "note": "Archive(data) 拒绝本档案：成员是多帧 zstd；此处用 decompress_region 顺序解帧，只读采样。",
    }


# ---------------------------------------------------------------- orchestration
def run_all():
    return {
        "media": analyze_media(),
        "achievements": analyze_achievements(),
        "filters": analyze_filters(),
        "settings": analyze_settings(),
        "versus": analyze_versus(),
        "languages": analyze_languages(),
    }


def write_outputs(res):
    OUT.mkdir(parents=True, exist_ok=True)
    media = res["media"]
    hidden = res["achievements"]
    filt = res["filters"]
    settings = res["settings"]
    versus = res["versus"]
    langs = res["languages"]

    media_catalog = {
        k: media[k] for k in (
            "source", "source_bytes", "sha256", "roundtrip_exact", "members",
            "member_extensions", "xml_files_parsed", "categories",
            "category_extensions", "condition_symbol_frequency",
            "effect_symbol_frequency", "high_value_triggers", "files")
    }
    media_catalog["trigger_and_effect_matrix"] = {
        h["keyword"]: {"file_count": h["file_count"], "total_hits": h["total_hits"],
                       "categories": h["categories"]}
        for h in media["high_value_triggers"]
    }
    (OUT / "media_logic_catalog.json").write_text(
        json.dumps(media_catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    hidden_doc = {
        "achievements": hidden,
        "person_filters": filt,
        "settings": settings,
        "versus_comps": versus,
    }
    (OUT / "hidden_events_and_settings.json").write_text(
        json.dumps(hidden_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    (OUT / "languages_fmf_spec.json").write_text(
        json.dumps(langs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify_outputs(res):
    """--selftest: 重跑全部解析并对产物做交叉校验。"""
    for name in ("media_logic_catalog.json", "hidden_events_and_settings.json",
                 "languages_fmf_spec.json"):
        p = OUT / name
        require(p.is_file() and p.stat().st_size > 1000, f"missing/empty output: {p}")
        json.loads(p.read_text(encoding="utf-8"))

    media = res["media"]
    require(media["members"] == 651 and media["xml_files_parsed"] == 515,
            "media.fmf 651/515 count regression")
    require(media["roundtrip_exact"], "media.fmf roundtrip failed")
    require(sum(media["categories"].values()) == 651, "media category sum mismatch")

    hidden = res["achievements"]
    require(hidden["achievement_count"] == 52 and hidden["stat_group_count"] == 6,
            "achievements count regression")
    require(all(x["display_name"] and x["description"] for x in hidden["achievements"]),
            "achievement missing display_name/description")

    filt = res["filters"]
    require(filt["filter_field_count"] == 443, "filters count regression")
    require(len({x["id"] for x in filt["fields"]}) >= 400, "filter ids not diverse")

    settings = res["settings"]
    require(set(settings["platforms"]) == set(SETTING_PLATFORMS), "platform set mismatch")
    require(len(settings["default_settings"]) >= 60, "default settings too few")
    require(settings["default_off_boolean_switches"], "no default-off switches found")

    versus = res["versus"]
    require(versus["template_count"] == 4, "versus template count mismatch")

    langs = res["languages"]
    require(len(langs["members"]) == 26 and len(langs["language_headers"]) == 21,
            "languages.fmf member/language count regression")
    require(langs["total_language_strings"] > 4_000_000, "language string count implausible")
    en = langs["decoded_languages"]["languages/english.ltc"]
    zh = langs["decoded_languages"]["languages/chinese.ltc"]
    require(en["decoded_strings"] > 150_000 and zh["decoded_strings"] > 150_000,
            "ltc decoded string count regression")
    require(en["zstd_frames"] > 5000 and zh["zstd_frames"] > 7000,
            "ltc multi-frame structure regression")
    for lang in ("languages/english.ltc", "languages/chinese.ltc"):
        kws = langs["keyword_search"][lang]
        require("takeover" in kws and "son" in kws, "keyword search incomplete")

    # 产物与本次分析交叉核对
    mc = json.loads((OUT / "media_logic_catalog.json").read_text(encoding="utf-8"))
    require(mc["members"] == media["members"] and mc["categories"] == media["categories"],
            "media_logic_catalog.json out of sync")
    hd = json.loads((OUT / "hidden_events_and_settings.json").read_text(encoding="utf-8"))
    require(hd["achievements"]["achievement_count"] == hidden["achievement_count"]
            and hd["person_filters"]["filter_field_count"] == filt["filter_field_count"],
            "hidden_events_and_settings.json out of sync")
    ls = json.loads((OUT / "languages_fmf_spec.json").read_text(encoding="utf-8"))
    require(ls["total_language_strings"] == langs["total_language_strings"],
            "languages_fmf_spec.json out of sync")


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true", help="重新分析并写入三个 JSON 产物")
    group.add_argument("--selftest", action="store_true", help="全量重跑并断言产物一致，RC=0")
    args = ap.parse_args()
    try:
        res = run_all()
        if args.build:
            write_outputs(res)
            verify_outputs(res)
            print(f"T05 build OK: media={res['media']['members']} files "
                  f"({res['media']['xml_files_parsed']} XML), "
                  f"achievements={res['achievements']['achievement_count']}, "
                  f"filters={res['filters']['filter_field_count']}, "
                  f"languages={len(res['languages']['language_headers'])} "
                  f"({res['languages']['total_language_strings']} strings)")
        else:
            verify_outputs(res)
            print("T05 selftest OK: 6/6 archives verified, 3/3 JSON products consistent, RC=0")
        return 0
    except (AssertionError, OSError, ValueError, KeyError, struct.error) as exc:
        print(f"T05 FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(cli())
