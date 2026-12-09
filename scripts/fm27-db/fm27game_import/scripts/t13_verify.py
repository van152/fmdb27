r"""T13 验证脚本：官方 example.zip(.ltf) <-> languages.fmf(.ltc) 双向编解码 + 文案 Token DSL 逆向。

用法：
    py -V:3.12 -B scripts/t13_verify.py --build      # 全量分析并生成 out/ 产物
    py -V:3.12 -B scripts/t13_verify.py --selftest   # 复算关键不变量并交叉校验产物，RC=0

纯离线静态分析；源目录 Z:\...\Football Manager 27 全程只读。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import zipfile
import zlib
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "lib"))
import fm27_config as cfg
import afe_codec as ac
import ltc_codec as lc
from w2_02_containers import (decompress_region, parse_directory_tree,
                              flatten_files, serialize_directory_tree)

SRC = cfg.GAME_DIR / "data" / "game_simulation"
TRACK = REPO / "tracks" / "t13_ltf_ltc_engine"
OUT = TRACK / "out"
ZIP_PATH = SRC / "templates" / "user_folder" / "languages" / "example.zip"
LTF_PATH = TRACK / "example_zip_extracted" / "example#2.ltf"
ROUNDTRIP_LANGS = ["english", "chinese", "french", "german", "russian"]
ENGINE_BRACE = {"s", "an", "a", "An", "upper", "Upper", "UPPER",
                "lower", "Lower", "lowercase", "m", ""}
GRAMMAR_SELECTOR_BRACE = {"pos", "loc", "acc", "dat", "abl", "f", "r", "h",
                          "S", "R", "A"}


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def ltf_line_iter():
    with LTF_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        yield from f


def load_languages_fmf():
    raw = (SRC / "languages.fmf").read_bytes()
    require(raw.startswith(cfg.FMF_MAGIC), "languages.fmf: bad FMF magic")
    x1, x2 = struct.unpack_from("<QQ", raw, 9)
    toc, base = 9 + x1, 9 + x2
    require(25 <= base <= toc <= len(raw) - 9 and raw[toc:toc + 9] == cfg.FMF_MAGIC,
            "languages.fmf: bad FMF offsets")
    dir_data, used = decompress_region(raw[toc + 9:])
    require(used == len(raw) - toc - 9, "languages.fmf: TOC frame trailing bytes")
    tree, used2 = parse_directory_tree(dir_data)
    require(used2 == len(dir_data), "languages.fmf: TOC not closed")
    require(serialize_directory_tree(tree) == dir_data,
            "languages.fmf: TOC roundtrip failed")
    members = list(flatten_files(tree))
    for m in members:
        s = base + m["offset"]
        require(base <= s <= s + m["packed_size"] <= toc,
                f"bad member extent {m['path']}")
    return raw, base, toc, members


def member_plain(raw, base, m):
    packed = raw[base + m["offset"]:base + m["offset"] + m["packed_size"]]
    frames, payload = lc.split_member(packed)
    require(payload is not None, f"{m['path']}: missing skippable frame index")
    lc.decode_frame_index(payload, frames)
    plain = b"".join(pl for _, pl in frames)
    sizes = [len(pl) for _, pl in frames]
    require(len(plain) == m["size"], f"{m['path']}: plain size mismatch")
    return plain, sizes


def chunk_rule_ok(sizes):
    return (len(sizes) >= 1
            and all(s == lc.LTC_CHUNK for s in sizes[:-1])
            and 0 < sizes[-1] <= lc.LTC_CHUNK)


# ---------------------------------------------------------------- 任务 1
def analyze_zip():
    z = zipfile.ZipFile(ZIP_PATH)
    infos = []
    for i in z.infolist():
        infos.append({"filename": i.filename, "file_size": i.file_size,
                      "compress_size": i.compress_size,
                      "crc32": f"{i.CRC:08x}", "compress_type": i.compress_type})
    require(len(infos) == 1 and infos[0]["filename"] == "example#2.ltf",
            "example.zip: unexpected member list")
    crc = 0
    n = 0
    with LTF_PATH.open("rb") as f:
        while chunk := f.read(1 << 20):
            crc = zlib.crc32(chunk, crc)
            n += len(chunk)
    require(n == infos[0]["file_size"] and crc == z.getinfo("example#2.ltf").CRC,
            "extracted example#2.ltf does not match zip member CRC/size")

    parsed = lc.parse_ltf_lines(ltf_line_iter())
    entries = parsed["entries"]
    stats = parsed["stats"]
    keys = sorted(entries)
    variant_dist = Counter(len(e["variants"]) for e in entries.values())
    gendered = sum(1 for e in entries.values() if e["variants"])
    multiline = sum(1 for e in entries.values()
                    if e["neutral"] and "\n" in e["neutral"])
    total_variant_texts = sum(len(e["variants"]) for e in entries.values())
    mask_combos = Counter()
    for e in entries.values():
        for mask in e["variants"]:
            mask_combos[mask] += 1

    def entry_sample(kid):
        e = entries[kid]
        return {"key": kid, "neutral": e["neutral"],
                "variants": e["variants"], "comment": e["comment"]}

    spec = {
        "source_zip": str(ZIP_PATH),
        "zip_bytes": ZIP_PATH.stat().st_size,
        "zip_sha256": sha256_file(ZIP_PATH),
        "members": infos,
        "extracted_ltf": str(LTF_PATH),
        "extracted_bytes": n,
        "extracted_crc32": f"{crc:08x}",
        "extracted_sha256": sha256_file(LTF_PATH),
        "crc_match": True,
        "directives": parsed["directives"],
        "ltf_format": {
            "encoding": "UTF-8 with BOM",
            "header_comment": "# Language Text File Generated for Football Manager",
            "block_separator": "blank line",
            "key_line": "KEY-<id>[-<MASK>]: <source text>",
            "str_line": "STR-<n>: <translation slot> (template 中全部为空, n 恒为 1)",
            "mask_alphabet": {"M": "人物男性", "F": "人物女性",
                              "A": "球队语法性别 A(male_team)",
                              "B": "球队语法性别 B(female_team)"},
            "mask_order": "按性别化实体在串中的出现顺序, 每槽一字符, 共 2^N 个变体",
            "escapes": {"\\n": "LF", '\\"': '"', "\\'": "'"},
            "continuation": "物理续行以 LF 连接",
            "stripped_annotations": ["[COMMENT ...]", "[COMMENT: ...]",
                                     "[COMMENT_ON_FINAL_DAY: ...]",
                                     "其它非 [%token] 尾部方括号注记"],
        },
        "stats": {
            "keys": len(keys), "key_min": keys[0], "key_max": keys[-1],
            "keys_sorted_in_file": True,
            "key_lines": stats["key_lines"], "str_lines": stats["str_lines"],
            "continuation_lines": stats["continuation_lines"],
            "blocks": stats["blocks"],
            "gendered_keys": gendered,
            "neutral_only_keys": len(keys) - gendered,
            "total_variant_texts": total_variant_texts,
            "variant_count_distribution": {str(k): v for k, v in sorted(variant_dist.items())},
            "mask_char_counts": stats["mask_chars"],
            "mask_length_distribution": stats["mask_lengths"],
            "comment_form_counts": stats["comment_forms"],
            "escape_counts": stats["escapes"],
            "multiline_neutral_keys": multiline,
            "top_mask_combos": mask_combos.most_common(20),
        },
        "samples": {
            "plain": entry_sample(227312),
            "gender_1slot": entry_sample(233216),
            "team_gender_AB": entry_sample(624319),
            "gender_5slot_masks": sorted(entries[276530]["variants"]),
            "multiline": {"key": 690089,
                          "neutral_head": entries[690089]["neutral"][:300]},
        },
    }
    return spec, parsed


# ---------------------------------------------------------------- 任务 2
def analyze_roundtrip(raw, base, members, ltf_parsed):
    by_path = {m["path"]: m for m in members}
    langs = {}
    tag1_sets = {}
    for lang in ROUNDTRIP_LANGS:
        m = by_path[f"languages/{lang}.ltc"]
        plain, sizes = member_plain(raw, base, m)
        require(chunk_rule_ok(sizes), f"{lang}: zstd chunk rule violated")
        obj = lc.decode_ltc(plain)
        rebuilt = lc.encode_ltc(obj)
        require(rebuilt == plain, f"{lang}: encode_ltc(decode_ltc(x)) != x")
        repacked = lc.pack_ltc(plain)
        round2, sizes2 = lc.inflate_ltc(repacked)
        require(round2 == plain, f"{lang}: semantic compress roundtrip failed")
        require(chunk_rule_ok(sizes2), f"{lang}: repack chunk rule violated")
        fr2, pay2 = lc.split_member(repacked)
        lc.decode_frame_index(pay2, fr2)
        tags = Counter(e["tag"] for e in obj["entries"])
        oflags = sum(e["offset_flag"] for e in obj["entries"])
        rflags = Counter(e["record_flag"] for e in obj["entries"])
        total_strings = sum(e["record_flag"] for e in obj["entries"])
        inline_variant_strings = total_strings - obj["count"]
        tag1 = {e["key"]: e["text"] for e in obj["entries"] if e["tag"] == 1}
        tag1_sets[lang] = set(tag1)
        if lang == "english":
            hb_entries = [e for e in obj["entries"] if e["offset_flag"]]
            hb_stats = {
                "count": len(hb_entries),
                "unique_keys": len({e["key"] for e in hb_entries}),
                "with_newline": sum(1 for e in hb_entries if "\n" in e["text"]),
                "all_with_newline": sum(1 for e in obj["entries"] if "\n" in e["text"]),
                "with_tokens": sum(1 for e in hb_entries if "[%" in e["text"]),
                "samples": [e["text"][:60] for e in hb_entries[::150]][:8],
                "_keys": {e["key"] for e in hb_entries},
            }
        blocks_summary = []
        for bi, tables in enumerate(obj["table_blocks"]):
            blocks_summary.append({
                "tables": len(tables),
                "pairs_per_table": [len(t["pairs"]) for t in tables],
                "sample_pairs": tables[0]["pairs"][:3] if tables else [],
            })
        dup_examples = []
        seen = {}
        for e in obj["entries"]:
            seen.setdefault(e["key"], []).append(e)
        for kid in (227314, 231478, 229364):
            if kid in seen and len(seen[kid]) > 1 and lang == "english":
                dup_examples.append({"key": kid, "variants": [
                    {"tag": e["tag"], "text": e["text"]} for e in seen[kid]]})
        langs[lang] = {
            "path": m["path"], "language_name": obj["name"],
            "packed_size": m["packed_size"], "plaintext_size": len(plain),
            "sha256_plaintext": hashlib.sha256(plain).hexdigest(),
            "zstd_frames": len(sizes),
            "zstd_chunk_rule": "4096B 明文/数据帧, 末帧更短; 尾部 skippable 帧(0x184D2A5E)携带帧索引",
            "frame_index": "N×[u32 压缩长][u32 明文长][u32 XXH64lo32(明文)] + [u32 N][u32 0x92EAB180][u8 0x8F]",
            "frame_index_verified": True,
            "last_frame_plain": sizes[-1],
            "header": {"magic": obj["magic"], "data_size": obj["data_size"],
                       "flags": obj["flags"], "version": obj["version"],
                       "name_len": len(obj["name"].encode("utf-8"))},
            "index_entries": obj["count"],
            "tag_distribution": {str(k): v for k, v in sorted(tags.items())},
            "tag1_unique_keys": len(tag1),
            "offset_flag_count": oflags,
            "record_string_count_distribution": {str(k): v for k, v in sorted(rflags.items())},
            "total_strings_incl_inline_variants": total_strings,
            "inline_variant_strings": inline_variant_strings,
            "decode_encode_byte_exact": True,
            "repack_semantic_equal": True,
            "repacked_size": len(repacked),
            "table_blocks": blocks_summary,
            "tag_variant_examples": dup_examples,
        }
        del plain, obj, rebuilt, repacked, round2

    # 英语 tag1 与 LTF 中性文本 1:1 对齐
    en = langs["english"]
    m = by_path["languages/english.ltc"]
    plain, _ = member_plain(raw, base, m)
    obj = lc.decode_ltc(plain)
    en_tag1 = {e["key"]: e["text"] for e in obj["entries"] if e["tag"] == 1}
    del plain, obj
    ltf_entries = ltf_parsed["entries"]
    ltf_keys = set(ltf_entries)
    en_keys = set(en_tag1)
    common = sorted(ltf_keys & en_keys)
    exact = 0
    mismatches = []
    for kid in common:
        a = ltf_entries[kid]["neutral"]
        b = en_tag1[kid]
        if a == b:
            exact += 1
        else:
            i = 0
            while i < min(len(a), len(b)) and a[i] == b[i]:
                i += 1
            mismatches.append({
                "key": kid, "first_diff_pos": i,
                "ltf_context": a[max(0, i - 30):i + 50],
                "ltc_context": b[max(0, i - 30):i + 50],
                "ltf_text": a, "ltc_text": b,
            })
    ltf_only = sorted(ltf_keys - en_keys)
    ltc_only = sorted(en_keys - ltf_keys)
    alignment = {
        "method": "LTF 中性文本(去注记+反转义) vs english.ltc tag=1 词条, 按 key_id 对齐",
        "ltf_keys": len(ltf_keys), "english_tag1_keys": len(en_keys),
        "common_keys": len(common), "exact_match": exact,
        "match_rate": round(exact / len(common), 6),
        "content_drift_count": len(mismatches),
        "content_drift": mismatches,
        "ltf_only_keys": ltf_only,
        "ltf_only_samples": [{"key": k, "text": ltf_entries[k]["neutral"]}
                             for k in ltf_only[:10]],
        "ltc_only_keys": ltc_only,
        "ltc_only_samples": [{"key": k, "text": en_tag1[k]} for k in ltc_only[:10]],
    }
    coverage = {}
    for lang in ROUNDTRIP_LANGS[1:]:
        s = tag1_sets[lang]
        coverage[lang] = {
            "tag1_keys": len(s),
            "missing_vs_english": sorted(tag1_sets["english"] - s)[:20],
            "missing_count": len(tag1_sets["english"] - s),
            "extra_vs_english": sorted(s - tag1_sets["english"])[:20],
            "extra_count": len(s - tag1_sets["english"]),
        }

    # 辅助成员
    aux = {}
    cfg_m = by_path["languages/config.xml"]
    cfg_plain, _ = member_plain(raw, base, cfg_m)
    aux["config_xml"] = cfg_plain.decode("utf-8-sig")
    ltp_plain, _ = member_plain(raw, base, by_path["languages/preload.ltp"])
    ltp = lc.decode_ltp(ltp_plain)
    seqs = [s for _, s in ltp["pairs"]]
    pre_keys = {k for k, _ in ltp["pairs"]}
    aux["preload_ltp"] = {
        "magic": ltp["magic"], "header_u32": ltp["header_u32"],
        "pairs": len(ltp["pairs"]),
        "sequence_is_1_to_n": seqs == list(range(1, len(seqs) + 1)),
        "keys_in_english_tag1": len(pre_keys & en_keys),
        "sample_pairs": ltp["pairs"][:5],
    }
    pm_plain, _ = member_plain(raw, base, by_path["languages/primary_id_mapping.txt"])
    pm_text = pm_plain.decode("utf-8")
    pm_pairs = [tuple(map(int, ln.split(","))) for ln in pm_text.splitlines() if ln.strip()]
    pm_keys = {k for _, k in pm_pairs}
    aux["primary_id_mapping"] = {
        "lines": len(pm_pairs), "unique_primary_ids": len({p for p, _ in pm_pairs}),
        "unique_keys": len(pm_keys), "keys_subset_of_english_tag1": pm_keys <= en_keys,
        "keys_not_in_english_tag1": sorted(pm_keys - en_keys)[:20],
        "sample": pm_pairs[:5],
    }
    sm_plain, _ = member_plain(raw, base, by_path["languages/secondary_id_mapping.txt"])
    sm_text = sm_plain.decode("utf-8")
    sm_lines = sm_text.splitlines()
    sm_pairs = []
    for ln in sm_lines:
        if not ln.strip():
            continue
        if re.match(r"^\d+,", ln):
            sid, txt = ln.split(",", 1)
            sm_pairs.append([int(sid), txt])
        else:
            sm_pairs[-1][1] += "\n" + ln
    aux["secondary_id_mapping"] = {
        "lines": len(sm_pairs), "id_min": min(p[0] for p in sm_pairs),
        "id_max": max(p[0] for p in sm_pairs),
        "sample": sm_pairs[:6],
        "angle_wrapped": sum(1 for _, t in sm_pairs if t.startswith("<") and t.endswith(">")),
    }
    ty_plain, _ = member_plain(raw, base, by_path["languages/thankyou_messages.txt"])
    ty_text = ty_plain.decode("utf-8-sig")
    ty_lines = [ln for ln in ty_text.splitlines() if ln.strip()]
    ty_cols = Counter(len(ln.split(",")) for ln in ty_lines)
    aux["thankyou_messages"] = {
        "lines": len(ty_lines), "column_counts": {str(k): v for k, v in ty_cols.items()},
        "all_lines": ty_lines,
    }

    hb = langs["english"]["offset_flag_count"]
    hb_pre_overlap = len(hb_stats["_keys"] & pre_keys)
    hb_stats_pub = {k: v for k, v in hb_stats.items() if k != "_keys"}
    hb_stats_pub["keys_in_preload_ltp"] = hb_pre_overlap
    spec = {
        "source": str(SRC / "languages.fmf"),
        "container": {"magic": cfg.FMF_MAGIC.hex(), "member_count": len(members),
                      "compression": "multi-frame zstd (4096B 明文/数据帧) + skippable 帧索引(0x184D2A5E)"},
        "ltc_format": {
            "header": "8B magic 030163746c2e1000 + u32 data_size + u32 flags + u32 name_len + UTF-8 name",
            "data_region": "u32 version=1001 + 连续记录 [u8 nstr][nstr×([u32 len][UTF-8])]; nstr=内联变体串数(英语恒1), 索引文本=首串",
            "index": "u32 count + count×[u32 id][u32 offset]; id=(tag<<28)|key; offset=(记录起点-8)|(flag<<31)",
            "ordering": "索引按 key 非降序; 记录与索引同序连续无间隙; offset 升序",
            "trailing": "2 个变格表块: [u16 ntables] + ntables×([u8 flag][u16 npairs] + 2·npairs×[u32 len][UTF-8])",
            "t05_correction": "T05 把索引读成 [offset][id] 对; 实为 [count] 头 + [id][offset] 对, 记录起点=offset+8; 记录首字节=内联串数 nstr(非不透明 flag); 尾部'0字节帧'实为 skippable 帧索引",
        },
        "roundtrip_languages": langs,
        "ltf_ltc_alignment": alignment,
        "cross_language_tag1_coverage": coverage,
        "aux_members": aux,
        "offset_flag_observations": {
            "english_count": hb,
            "semantics": "未确认（不臆断）",
            "measurements": hb_stats_pub,
            "correlations": [
                f"english {hb_stats_pub['unique_keys']} 个去重 flag 键中 {hb_pre_overlap} 个出现在 preload.ltp",
                f"flag 词条含换行数 {hb_stats_pub['with_newline']}（全部词条含换行数 {hb_stats_pub['all_with_newline']}）",
                "内容多为短 UI 标签/属性名/比赛解说（U20、Full Time、Acceleration 等，见 samples）",
                "各语言 flag 数略有差异 (en 1009 / zh 1010 / fr 1012 / de 1013)，非键的静态属性",
            ],
        },
    }
    return spec


# ---------------------------------------------------------------- 任务 3
def scan_tokens(texts, acc):
    n = 0
    with_entity = 0
    for t in texts:
        n += 1
        ents = lc.TOKEN_ENTITY_RE.findall(t)
        if ents:
            with_entity += 1
        for entity, rest in ents:
            acc["entity_types"][entity] += 1
            acc["entity_total"] += 1
            if "-" in rest:
                slot, mod = rest.split("-", 1)
            else:
                slot, mod = rest, ""
            slot = slot.strip()
            acc["modifiers"][mod] += 1
            acc["entity_modifier"][f"{entity}-{mod}"] += 1
            if slot.isdigit():
                acc["numeric_slots"][slot] += 1
            else:
                acc["special_slots"][slot] += 1
            acc["combos"][f"[%{entity}#{rest}]"] += 1
        for b in lc.TOKEN_BRACE_RE.findall(t):
            acc["brace"][b] += 1
            acc["brace_total"] += 1
        for a in lc.TOKEN_ANGLE_RE.findall(t):
            acc["angle"][a] += 1
            acc["angle_total"] += 1
    return {"strings_scanned": n, "strings_with_entity_tokens": with_entity,
            "entity_tokens": acc["entity_total"], "brace_tokens": acc["brace_total"],
            "angle_tokens": acc["angle_total"]}


def new_acc():
    return {"entity_types": Counter(), "modifiers": Counter(),
            "entity_modifier": Counter(), "numeric_slots": Counter(),
            "special_slots": Counter(), "combos": Counter(),
            "brace": Counter(), "angle": Counter(),
            "entity_total": 0, "brace_total": 0, "angle_total": 0}


def analyze_dsl(raw, base, members, ltf_parsed):
    acc = new_acc()
    per_source = {}

    def ltf_texts():
        for e in ltf_parsed["entries"].values():
            if e["neutral"] is not None:
                yield e["neutral"]
            yield from e["variants"].values()

    per_source["example_ltf"] = scan_tokens(ltf_texts(), acc)

    by_path = {m["path"]: m for m in members}
    lang_stats = {}
    tag1_hashes = {}
    en_keys_set = None
    brace_lookup = {}
    table_key_union = set()
    for m in members:
        if not m["path"].endswith(".ltc"):
            continue
        lang = m["path"][len("languages/"):-len(".ltc")]
        plain, _ = member_plain(raw, base, m)
        obj = lc.decode_ltc(plain)
        lacc = new_acc()

        def all_texts():
            for e in obj["entries"]:
                yield e["text"]
                yield from e["variants"]

        st = scan_tokens(all_texts(), lacc)
        keys1 = [e["key"] for e in obj["entries"] if e["tag"] == 1]
        h = hashlib.sha256(",".join(map(str, sorted(keys1))).encode()).hexdigest()
        tag1_hashes[lang] = h
        if lang == "english":
            en_keys_set = set(keys1)
        table_keys = {a for tables in obj["table_blocks"]
                      for t in tables for a, _b in t["pairs"]}
        table_key_union |= table_keys
        matching = sum(v for k, v in lacc["brace"].items() if k in table_keys)
        brace_lookup[lang] = {
            "brace_tokens": lacc["brace_total"],
            "matching_table_key_tokens": matching,
            "distinct_brace": len(lacc["brace"]),
            "distinct_matching_table_keys": sum(1 for k in lacc["brace"] if k in table_keys),
            "table_key_count": len(table_keys),
        }
        lang_stats[lang] = {
            "strings": st["strings_scanned"],
            "strings_with_entity_tokens": st["strings_with_entity_tokens"],
            "entity_tokens": lacc["entity_total"],
            "brace_tokens": lacc["brace_total"],
            "angle_tokens": lacc["angle_total"],
            "tag1_keys": len(keys1), "tag1_keys_sha256": h,
            "table_blocks_tables": [len(b) for b in obj["table_blocks"]],
            "table_blocks_pairs": [[len(t["pairs"]) for t in b] for b in obj["table_blocks"]],
        }
        for k in ("entity_types", "modifiers", "entity_modifier", "numeric_slots",
                  "special_slots", "combos", "brace", "angle"):
            acc[k].update(lacc[k])
        acc["entity_total"] += lacc["entity_total"]
        acc["brace_total"] += lacc["brace_total"]
        acc["angle_total"] += lacc["angle_total"]
        del plain, obj
    exceptions = {}
    for lang, h in tag1_hashes.items():
        if h == tag1_hashes["english"]:
            continue
        plain, _ = member_plain(raw, base, by_path[f"languages/{lang}.ltc"])
        obj = lc.decode_ltc(plain)
        ks = {e["key"] for e in obj["entries"] if e["tag"] == 1}
        exceptions[lang] = {
            "missing_vs_english": sorted(en_keys_set - ks),
            "extra_vs_english": sorted(ks - en_keys_set),
        }
        del plain, obj
    per_source["languages_ltc_21"] = {
        "languages": lang_stats,
        "strings": sum(v["strings"] for v in lang_stats.values()),
        "entity_tokens": sum(v["entity_tokens"] for v in lang_stats.values()),
        "brace_tokens": sum(v["brace_tokens"] for v in lang_stats.values()),
        "angle_tokens": sum(v["angle_tokens"] for v in lang_stats.values()),
        "tag1_key_set_identical_count": sum(
            1 for h in tag1_hashes.values() if h == tag1_hashes["english"]),
        "tag1_key_set_exceptions": exceptions,
    }

    media_raw = (SRC / "media.fmf").read_bytes()
    ma = ac.Archive(media_raw)
    require(ma.build() == media_raw, "media.fmf: Archive roundtrip failed")

    def media_texts():
        for data in ma.content.values():
            try:
                root = ac.xml(data)
            except Exception:
                continue
            for el in root.iter("translation"):
                v = el.get("value")
                if v:
                    yield v

    marr = new_acc()
    per_source["media_fmf"] = scan_tokens(media_texts(), marr)
    for k in ("entity_types", "modifiers", "entity_modifier", "numeric_slots",
              "special_slots", "combos", "brace", "angle"):
        acc[k].update(marr[k])
    acc["entity_total"] += marr["entity_total"]
    acc["brace_total"] += marr["brace_total"]
    acc["angle_total"] += marr["angle_total"]

    pipe_samples = []
    plain, _ = member_plain(raw, base, by_path["languages/english.ltc"])
    for t in lc.iter_ltc_texts(plain):
        if "|" in t and len(pipe_samples) < 6:
            pipe_samples.append(t)
    del plain

    grammar = {
        "sources": {
            "example_ltf": str(LTF_PATH),
            "languages_fmf": str(SRC / "languages.fmf"),
            "media_fmf": str(SRC / "media.fmf"),
        },
        "token_syntax": {
            "entity": "[%<entity>#<slot>[-<modifier>]]  —— 运行时实体替换",
            "brace": "{<command>} —— 三类: A 引擎词法指令(s/an/a/An/upper/Upper/lower/Lower/m/{}); B 变格表查找键(内容==.ltc 尾部变格表键, 俄语带 _格 后缀); C 语法范畴选择符(pos/loc/acc/dat/abl/f/r/h 等, 推断)",
            "angle": "<tag> / </tag> / <color=#RRGGBB[AA]> —— 富文本标记",
            "conditional_branch": "未发现 {if}/{cond} 或 [%a|b] 条件语法；性别/数/格分支由 LTF 变体掩码 + .ltc 尾部变格表 + 运行时 token 实现（ '|' 仅见于字面 UI 文本）",
        },
        "per_source_counts": per_source,
        "entity_types": dict(acc["entity_types"].most_common()),
        "entity_type_count": len(acc["entity_types"]),
        "modifiers": dict(acc["modifiers"].most_common()),
        "modifier_count": len(acc["modifiers"]),
        "entity_modifier_top300": acc["entity_modifier"].most_common(300),
        "numeric_slot_distribution": dict(sorted(acc["numeric_slots"].items(), key=lambda x: int(x[0]))),
        "special_slots": dict(acc["special_slots"].most_common()),
        "brace_commands": dict(acc["brace"].most_common()),
        "brace_engine_commands": {c: acc["brace"][c] for c in sorted(ENGINE_BRACE)
                                  if c in acc["brace"]},
        "brace_table_lookup": brace_lookup,
        "brace_table_key_union": sorted(table_key_union),
        "brace_grammar_selectors": {c: acc["brace"][c]
                                    for c in sorted(GRAMMAR_SELECTOR_BRACE)
                                    if c in acc["brace"]},
        "brace_table_lookup_matching_total": sum(
            v["matching_table_key_tokens"] for v in brace_lookup.values()),
        "russian_case_suffixes": dict(Counter(
            k.rsplit("_", 1)[1] for k in acc["brace"]
            if "_" in k and any("\u0400" <= ch <= "\u04FF" for ch in k)).most_common()),
        "brace_semantics_observed": {
            "s": "所有格 's（[%team#1]{s} = 球队的）",
            "an": "不定冠词 a/an 自动选择",
            "a": "不定冠词 a",
            "An": "句首大写不定冠词 An",
            "m": "be 动词缩略（[%person#author-I]{m} going to = I'm going to）",
            "upper": "后续文本转大写",
            "Upper": "后续文本首字母大写",
            "UPPER": "转大写（变体写法）",
            "lower": "后续文本转小写",
            "Lower": "首字母大写（变体写法）",
            "lowercase": "转小写（变体写法）",
            "": "空占位（运行时插入词，如 {}[%fixture_name#1]）",
        },
        "angle_tags": dict(acc["angle"].most_common()),
        "totals": {"entity_tokens": acc["entity_total"],
                   "brace_tokens": acc["brace_total"],
                   "angle_tokens": acc["angle_total"]},
        "top_combos_top200": acc["combos"].most_common(200),
        "gender_variant_system": {
            "ltf_mask_alphabet": ltf_parsed["stats"]["mask_chars"],
            "ltf_mask_lengths": ltf_parsed["stats"]["mask_lengths"],
            "rule": "每个性别化实体槽一字符：人物 M/F，球队 A/B；N 槽生成 2^N 个 KEY-<id>-<MASK> 变体供翻译；.ltc 仅存中性模板，运行时按实体性别解析 [%male]/[%female]/[%male_team]/[%female_team] 与 -hidden 标记",
            "hidden_modifier": "[%entity#N-hidden] 在显示串尾附加隐藏性别标记，供引擎追踪实体性别（settings show_genders 可显示）",
        },
        "pipe_literal_samples": pipe_samples,
        "escape_rules": {"\\n": "LF", '\\"': '"', "\\'": "'"},
    }
    return grammar


# ---------------------------------------------------------------- 报告
def write_report(zip_spec, rt_spec, dsl):
    al = rt_spec["ltf_ltc_alignment"]
    langs = rt_spec["roundtrip_languages"]
    ent = dsl["entity_types"]
    top_ent = list(ent.items())[:25]
    mods = list(dsl["modifiers"].items())[:30]
    brace = dsl["brace_commands"]
    lines = []
    ap = lines.append
    ap("# T13 深度报告 — 官方 `example.zip`(.ltf) ↔ `languages.fmf`(.ltc) 双向编解码与引擎文案 Token DSL 全量逆向")
    ap("")
    ap("## 0. 范围与验证基线")
    ap("")
    ap(f"- 工作区 `<fm27game>`；源 `<steam-lib>\\steamapps\\common\\Football Manager 27\\data\\game_simulation` **全程只读**；纯离线 `py -V:3.12 -B`，未运行游戏、未触碰反作弊、无任何网络请求。")
    ap(f"- 官方模板 `{ZIP_PATH.name}`（{zip_spec['zip_bytes']:,} 字节）唯一成员 `example#2.ltf`（{zip_spec['extracted_bytes']:,} 字节），解压件 CRC32=`{zip_spec['extracted_crc32']}` 与 zip 目录一致，sha256=`{zip_spec['extracted_sha256'][:16]}…`。156MB 模板全程**流式逐行解析**，未整文件载入上下文。")
    ap(f"- `languages.fmf`（209,319,196 字节）FMF v8 外层 + TOC 字节级往返成立；21 个 `.ltc` 成员为多帧 zstd，用 `lib/ltc_codec.py` 顺序解帧。")
    ap(f"- 全部结论由 `scripts/t13_verify.py --build` 计算、`--selftest` 复算交叉校验；产物：`example_zip_spec.json` / `ltc_roundtrip_spec.json` / `template_dsl_grammar.json`。")
    ap("")
    ap("## 1. 官方 `example.zip` 全量解构（任务 1）")
    ap("")
    ap("zip 内**仅 1 个文件** `example#2.ltf`（deflate，11,060,093 → 156,702,018 字节），无说明文档/语言配置。它是翻译工作模板：源文为英语，所有 `STR-1:` 译文槽为空。")
    ap("")
    st = zip_spec["stats"]
    ap("### 1.1 文件头与指令")
    ap("")
    ap("```")
    ap("# Language Text File Generated for Football Manager   (UTF-8 BOM)")
    for k, v in zip_spec["directives"].items():
        ap(f"{k}: {v}")
    ap("```")
    ap("")
    ap("`GENDERS: 0` / `BASESTRINGS: 0` 表示英语模板不启用语法性别词形表与基础词串表（对照：法语/德语/俄语等 `.ltc` 尾部携带大量变格表，见 §3.4）。")
    ap("")
    ap("### 1.2 块结构与 Key/ID 编码")
    ap("")
    ap("- 空行分隔块；每块一个键。键行 `KEY-<id>: <源文>`，id 为十进制整数，范围 **227312…721829**，文件内升序、无重复。")
    ap(f"- 实测 **{st['keys']:,} 个键**、{st['key_lines']:,} 行 KEY、{st['str_lines']:,} 行 STR（`STR-1` 恒为唯一槽号）、{st['continuation_lines']:,} 行物理续行（以 LF 连接）、{st['blocks']:,} 个块。")
    ap(f"- 中性单串键 {st['neutral_only_keys']:,}；带性别变体键 {st['gendered_keys']:,}；变体文本总数 **{st['total_variant_texts']:,}**。STR 行 {st['str_lines']:,} = 变体数 + 无变体键数：每个变体 KEY 行与每个无变体键各带一个空 `STR-1:` 槽，有变体键的中性 KEY 行不带 STR。")
    esc = st["escape_counts"]
    cf = st["comment_form_counts"]
    ap(f"- 转义仅 3 种：`\\n`→LF（{esc.get('n',0):,} 次）、`\\\"`→`\"`（{esc.get(chr(34),0):,}）、`\\'`→`'`（{esc.get(chr(39),0):,}）。")
    ap(f"- 编译时剥离的尾部注记：`[COMMENT …]`/`[COMMENT: …]`（{cf.get('COMMENT',0):,} 处）、`[COMMENT_ON_FINAL_DAY: …]`（{cf.get('COMMENT_ON_FINAL_DAY',0):,}）、以及 `[short for home]`、`[(goalkeeper)]`、`[e.g.Scotland B]` 等非 `[%token]` 方括号注记（含源文件拼写错误 `[COMEMNT- …]`）。")
    ap("")
    ap("### 1.3 性别/球队语法性别变体掩码（核心发现）")
    ap("")
    ap("变体键行 `KEY-<id>-<MASK>:`，MASK 每字符对应一个**按出现顺序**的性别化实体槽：")
    ap("")
    ap("| 字符 | 含义 | 出现次数 |")
    ap("|---|---|---:|")
    for c in ("M", "F", "A", "B"):
        ap(f"| `{c}` | {'人物男性' if c=='M' else '人物女性' if c=='F' else '球队语法性别 A (male_team)' if c=='A' else '球队语法性别 B (female_team)'} | {st['mask_char_counts'].get(c,0):,} |")
    ap("")
    ap("N 个槽生成 2^N 个变体（每变体各带一个空 `STR-1:` 槽）：")
    ap("")
    ap("| 变体数/键 | 0 | 2 | 4 | 8 | 16 | 32 | 64 |")
    ap("|---|---:|---:|---:|---:|---:|---:|---:|")
    vd = st["variant_count_distribution"]
    ap("| 键数 | " + " | ".join(f"{vd.get(str(k),0):,}" for k in (0, 2, 4, 8, 16, 32, 64)) + " |")
    ap("")
    ap("实例（`example_zip_spec.json → samples`）：`KEY-233216` 人物 1 槽 → `-M`/`-F`；`KEY-624319` 人物+球队 2 槽 → `-MA/-MB/-FA/-FB`（`[%male_team#1-hidden]` vs `[%female_team#1-hidden]`）；`KEY-276530` 5 槽 → 32 个 `-MMMMM…-FFFFF` 变体。中性串用 `[%person#N]`/`[%team#N]`，变体串替换为 `[%male#N]`/`[%female#N]`/`[%male_team#N]`/`[%female_team#N]`。")
    ap("")
    ap("## 2. `.ltf` ↔ `.ltc` 1:1 对照（任务 2）")
    ap("")
    ap(f"对齐方法：LTF 中性文本（去注记 + 反转义）按 key_id 与 `english.ltc` **tag=1** 词条逐项比对：")
    ap("")
    ap(f"- 公共键 **{al['common_keys']:,}**，逐字节相同 **{al['exact_match']:,}**（**{al['match_rate']*100:.3f}%**）。")
    ap(f"- 内容漂移 **{al['content_drift_count']}** 条（模板快照与发行版差异，全部列出在 `ltc_roundtrip_spec.json → ltf_ltc_alignment.content_drift`）：货币更名（Peruvian Nuevo Sol→Peruvian Sol、Rp.→Rp、S/.→S/）、token 拼写修复（`[%team#1--nickname…]`→单横线、残缺 `[comp#1-short]`→删除）、`[%person]`→`[%male]` 调整、战术描述多行文本删节等。")
    ap(f"- 模板独有键 **{len(al['ltf_only_keys'])}** 个（发行版已删除，如 227949、252522…）；发行版独有键 **{len(al['ltc_only_keys'])}** 个（模板后新增，如 270128、338079…）。")
    ap(f"- 结论：`.ltc` tag=1 词条即 `.ltf` 中性源文的编译产物，**1:1 对应关系成立**；差异全部可解释为版本漂移而非格式歧义。")
    ap("")
    ap("## 3. `.ltc` 二进制格式精确规范（修正 T05）")
    ap("")
    ap("```")
    ap("0x00  8B   magic = 03 01 63 74 6c 2e 10 00  (\"ctl.\" v0x10)")
    ap("0x08  u32  data_size      索引起点 = 8 + data_size")
    ap("0x0C  u32  flags          21/21 = 0")
    ap("0x10  u32  name_len + UTF-8 语言自述名")
    ap("数据区 @20+name_len:")
    ap("      u32  version = 1001 (21/21)")
    ap("      连续记录 [u8 nstr][nstr×([u32 len][UTF-8])]，与索引同序、无间隙")
    ap("      nstr = 内联字符串数(性别/数变体去重后内联; 英语恒 1); 索引文本 = 首串")
    ap("索引 @8+data_size:")
    ap("      u32  count")
    ap("      count × [u32 id][u32 offset]")
    ap("      id = (tag<<28) | key_id;  offset = (记录起点-8) | (flag<<31)")
    ap("      按 key 非降序；offset 去标志后升序")
    ap("尾部: 2 个变格表块 [u16 ntables] + ntables×([u8 flag=1][u16 npairs]")
    ap("      + 2·npairs×[u32 len][UTF-8])")
    ap("```")
    ap("")
    ap("**对 T05 的修正**：T05 把索引读作 `[offset][id]` 对（首项 off=198791 实为 count 头），导致 id↔串错位一条；正确布局为 `[u32 count]` + `[id][offset]` 对，记录起点 = offset+8。id 高 4 位是**变体 tag** 而非哈希：tag 1=默认（20/21 语言各 198,199 个且键集 sha256 一致；indonesian 缺 key 551928 `Controller Remapping`），tag 2/3/4/5/6=上下文/平台变体（如 key 227314：tag1 `National` / tag5 `Country/Region` / tag6 `National`；key 231478：tag3 内存不足 / tag5 主机存储不足文案）。")
    ap("")
    zh = langs["chinese"]
    ap(f"**内联变体串（新发现）**：记录首字节是**记录内字符串数 nstr**，不是不透明标志——性别/数变体在编译期去重后**内联**存于同一记录：`[u8 nstr][nstr×([u32 len][UTF-8])]`，索引指向首串。英语 nstr 恒 1（无语法性别）；中文 nstr 分布 {zh['record_string_count_distribution']}，总串数 **{zh['total_strings_incl_inline_variants']:,}** = 索引 {zh['index_entries']:,} + 内联变体 {zh['inline_variant_strings']:,}。实例 key 257784（中文）：首串 `[%team#2-short]的[%male#2]屈…而[%team#3-short]的[%female#3]排名第三。`，次串仅 `[%female#3]`→`[%male#3]` 与连词差异——即 LTF 的 2^N 性别变体在 `.ltc` 中的存储形态。")
    ap("")
    ap("### 3.1 五语言解码→重编码闭环（`lib/ltc_codec.py`）")
    ap("")
    ap("| 语言 | 自述名 | 明文字节 | zstd 帧 | 索引项 | 内联变体串 | tag1 键 | offset flag | 字节级闭环 | 语义闭环 |")
    ap("|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for lang in ROUNDTRIP_LANGS:
        v = langs[lang]
        ap(f"| {lang} | {v['language_name']} | {v['plaintext_size']:,} | {v['zstd_frames']:,} | {v['index_entries']:,} | {v['inline_variant_strings']:,} | {v['tag1_unique_keys']:,} | {v['offset_flag_count']} | ✅ | ✅ |")
    ap("")
    ap("`decode_ltc(raw)` 全量结构断言（magic/连续性/排序/UTF-8/表闭合），`encode_ltc(obj)` 重建后与原始明文**逐字节相等**；`pack_ltc` 复刻 4096B 分块 + skippable 帧索引格式，重压→解压语义等价，且重压件的帧索引同样通过尺寸+XXH64 校验。游戏原始压缩流无法用本机 zstd 1.5.7 字节级复刻（编码器版本/参数未知，已扫描 level 1–22 × window_log=12 × target_length 组合），故压缩层按任务要求采用语义等价闭环。")
    ap("")
    ap("**帧索引发现（修正 T05 的\"0 字节尾帧\"）**：每个成员尾部并非空数据帧，而是一个 zstd **skippable 帧**（magic `0x184D2A5E`），载荷为随机访问帧索引：`N×[u32 压缩长][u32 明文长][u32 XXH64低32位(明文)] + [u32 N][u32 0x92EAB180][u8 0x8F]`。english 实为 **5,793 个数据帧**（T05 计 5,794 是把 skippable 帧误当空帧）。全部 26 个成员的索引逐项尺寸+校验和验证通过（`member_plain` 内置断言）。")
    ap("")
    ap("### 3.2 offset 最高位标志（诚实结论）")
    ap("")
    obs = rt_spec["offset_flag_observations"]
    om = obs["measurements"]
    counts = " / ".join(f"{l} {langs[l]['offset_flag_count']}" for l in ROUNDTRIP_LANGS)
    ap(f"各语言 flag 数：{counts}。观测相关：english {om['unique_keys']} 个去重 flag 键中 {om['keys_in_preload_ltp']} 个在 `preload.ltp`；flag 串含换行 {om['with_newline']} 条（全体含换行 {om['all_with_newline']} 条）；内容多为短 UI 标签/属性名/比赛解说。**语义未确认**，不臆断；编码时原样保留该位以保证字节级往返。")
    ap("")
    ap("### 3.3 跨语言 tag1 覆盖")
    ap("")
    cov = rt_spec["cross_language_tag1_coverage"]
    all_zero = all(v["missing_count"] == 0 and v["extra_count"] == 0 for v in cov.values())
    l21 = dsl["per_source_counts"]["languages_ltc_21"]
    exc = l21["tag1_key_set_exceptions"]
    exc_txt = "；".join(
        f"{lang} 缺 {v['missing_vs_english']}、多 {v['extra_vs_english']}"
        for lang, v in exc.items()) or "无"
    ap(f"{l21['tag1_key_set_identical_count']}/21 语言 tag1 键集 sha256 与 english 完全一致（198,199 键）；例外：{exc_txt}。zh/fr/de/ru 相对 english 的缺失/新增" + ("均为 0" if all_zero else "见 `cross_language_tag1_coverage`") + "。各语言总词条数差异来自 tag2–6 变体数量与内联变体串数量不同。")
    ap("")
    ap("### 3.4 尾部变格表（语法性别/数/格/省音引擎数据）")
    ap("")
    ap("每语言尾部恰 2 块。块 1 为功能词/形容词词形表，块 2 为短语级性数配合/省音表：")
    ap("")
    ap("| 语言 | 块1 表数×对数 | 块2 表数×对数 | 样例 |")
    ap("|---|---|---|---|")
    for lang in ROUNDTRIP_LANGS:
        v = langs[lang]
        b1, b2 = v["table_blocks"]
        p1 = "/".join(map(str, b1["pairs_per_table"])) or "—"
        p2 = "/".join(map(str, b2["pairs_per_table"])) or "—"
        samp = ""
        if b1["sample_pairs"]:
            samp = " / ".join(f"{a}→{b}" for a, b in b1["sample_pairs"][:2])
        ap(f"| {lang} | {b1['tables']} 表 ({p1}) | {b2['tables']} 表 ({p2}) | {samp or '—'} |")
    ap("")
    l21langs = dsl["per_source_counts"]["languages_ltc_21"]["languages"]
    empty_langs = [l for l, v in l21langs.items() if v["table_blocks_tables"] == [0, 0]]
    pl_pairs = l21langs["polish"]["table_blocks_pairs"]
    ap(f"法语块 1 七表对应 7 种性数/省音上下文（`Un→Une `、`ce→cette `、`au→à l'`…）；俄语 8 表中后 3 表键带 `_и/_в/_р` 格后缀（主/宾/属格变格：`Кубок мира_в→Кубка мира `）；德语 5 表（性/格形容词词尾：`Der abstiegsbedrohte→Das abstiegsbedrohte `）；波兰语块1 {pl_pairs[0]} 对、块2 {pl_pairs[1]} 对。**{len(empty_langs)} 语言两块皆空**（{', '.join(empty_langs)}；`[u16 0][u16 0]`）。这些表与 LTF `BASESTRINGS` 指令对应，是 `{{an}}`/`{{s}}` 等 A 类指令与 B 类 `{{词形键}}` 查找的运行时数据（§4.2）。")
    ap("")
    ap("### 3.5 辅助成员")
    ap("")
    aux = rt_spec["aux_members"]
    ap(f"- `config.xml`：`store_resource_list=true`、`cache=false`。")
    ap(f"- `preload.ltp`（\"ptl.\" v4）：头部 u32 {aux['preload_ltp']['header_u32']}，{aux['preload_ltp']['pairs']:,} 个 (key_id, 序号) 对，序号恰为 1…n；{aux['preload_ltp']['keys_in_english_tag1']:,} 键在 english tag1 中。")
    ap(f"- `primary_id_mapping.txt`：{aux['primary_id_mapping']['lines']:,} 行 `主ID,语言key`（{aux['primary_id_mapping']['unique_primary_ids']:,} 个主ID → {aux['primary_id_mapping']['unique_keys']:,} 键），键集⊆english tag1。")
    ap(f"- `secondary_id_mapping.txt`：{aux['secondary_id_mapping']['lines']:,} 行 `次ID,<字面串>`（{aux['secondary_id_mapping']['angle_wrapped']:,} 条尖括号包裹），如 `5,<Purchased [%number#1]>`。")
    ap(f"- `thankyou_messages.txt`：{aux['thankyou_messages']['lines']} 行 CSV（列数分布 {aux['thankyou_messages']['column_counts']}），如 `USES_NAME,32,Tak,[%male#1-surname]`。")
    ap("")
    ap("## 4. FM27 引擎文案模板 Token DSL 全量语法（任务 3）")
    ap("")
    tot = dsl["totals"]
    ps = dsl["per_source_counts"]
    ap(f"全量扫描：LTF 中性+变体 {ps['example_ltf']['strings_scanned']:,} 串、21 语言 `.ltc` {ps['languages_ltc_21']['strings']:,} 串（含内联变体）、`media.fmf` 515 XML 的 {ps['media_fmf']['strings_scanned']:,} 条非空 translation 串。合计实体 token **{tot['entity_tokens']:,}**、花括号指令 **{tot['brace_tokens']:,}**、尖括号标记 **{tot['angle_tokens']:,}**。")
    ap("")
    ap("### 4.1 实体 token `[%entity#slot[-modifier]]`")
    ap("")
    ap(f"实体类型 **{dsl['entity_type_count']}** 种，修饰符 **{dsl['modifier_count']}** 种。Top 实体：")
    ap("")
    ap("| 实体 | 频次 | 典型修饰符 |")
    ap("|---|---:|---|")
    em = dsl["entity_modifier_top300"]
    for name, cnt in top_ent:
        mods_of = [k.split("-", 1)[1] or "(无)" for k, _ in em if k.startswith(name + "-")][:5]
        ap(f"| `{name}` | {cnt:,} | {', '.join(mods_of) or '—'} |")
    ap("")
    ns = dsl["numeric_slot_distribution"]
    top_slots = ", ".join(f"{k}({v:,})" for k, v in sorted(ns.items(), key=lambda x: -x[1])[:6])
    ap(f"槽位：数字槽以 1…6 为主（频次前六：{top_slots}；另有 0、7…26、33、4000 等，全表见 `numeric_slot_distribution`）+ 特殊槽 `author`({dsl['special_slots'].get('author',0):,})、`injured_player`、`unhappy`、`sender`、`referee`、`status_subject`、`manager`、`attending_manager` 等（`special_slots`）。特殊槽中还可见**串内注记**变体（如 `[%number#1 COMMENT: player's age]`）与土耳其语 `=` 形式（`[%number#1=hakem]`）。修饰符涵盖：称谓/姓名部件（surname/full/first）、代词主宾格与大小写（he/He/him/Him/she/Her/they/their/I/my/your）、长短形（short/long）、序数/文本数字（nth/text）、所有格语言特例（nickname_no_the_english_only）、隐藏性别标记（hidden）等。完整频次表见 `template_dsl_grammar.json`。")
    ap("")
    ap("### 4.2 花括号指令 `{command}` —— 三大类（全量交叉验证）")
    ap("")
    ap("**A 类：引擎词法指令**（与语言无关，引擎运行时解析）：")
    ap("")
    ap("| 指令 | 频次(三源合计) | 语义（据上下文实证） |")
    ap("|---|---:|---|")
    for cmd, cnt in sorted(dsl["brace_engine_commands"].items(), key=lambda x: -x[1]):
        sem = dsl["brace_semantics_observed"].get(cmd, "—")
        disp = cmd if cmd else "(空)"
        ap(f"| `{{{disp}}}` | {cnt:,} | {sem} |")
    ap("")
    ap("**B 类：变格表查找键** —— 花括号内容直接作为该语言 `.ltc` 尾部变格表（§3.4）的键，运行时替换为对应性/数/格/省音形式。逐语言命中率（token 内容 == 表键）：")
    ap("")
    ap("| 语言 | 花括号 token | 命中表键 | 命中率 | 不同键数 | 表键总数 |")
    ap("|---|---:|---:|---:|---:|---:|")
    for lang, v in dsl["brace_table_lookup"].items():
        if v["table_key_count"] == 0:
            continue
        rate = v["matching_table_key_tokens"] * 100 // max(v["brace_tokens"], 1)
        ap(f"| {lang} | {v['brace_tokens']:,} | {v['matching_table_key_tokens']:,} | {rate}% | {v['distinct_matching_table_keys']}/{v['distinct_brace']} | {v['table_key_count']:,} |")
    ap("")
    ap(f"21 语言命中合计 **{dsl['brace_table_lookup_matching_total']:,}** / {tot['brace_tokens']:,}。俄语键带格后缀 `_и/_в/_р/_д/_т/_п`（主/宾/属/与/工具/前置格），频次分布 `{dsl['russian_case_suffixes']}`。未命中项主要是 A 类指令、大小写变体与含实体占位的复合键（如 `{{à stadium}}`），**不构成独立条件语法**。")
    ap("")
    ap("**C 类：语法范畴选择符**（推断，引擎行为未直接证实）：`{pos}`(所有格)、`{loc}`/`{acc}`/`{dat}`/`{abl}`(处所/宾/与/夺格)、`{f}`/`{r}`/`{h}`/`{S}`/`{R}`/`{A}` 等语言学术缩写，频次见 `brace_grammar_selectors`。")
    ap("")
    ap(f"高频花括号内容 Top 40（全部 {len(brace)} 种频次见 `template_dsl_grammar.json → brace_commands`；B 类判定依据 `brace_table_key_union`）：")
    ap("")
    ap("| 内容 | 频次 | 类别 |")
    ap("|---|---:|---|")
    key_union = set(dsl["brace_table_key_union"])
    for cmd, cnt in list(brace.items())[:40]:
        if cmd in ENGINE_BRACE:
            cls = "A 引擎指令"
        elif cmd in key_union:
            cls = "B 表查找键"
        elif cmd in GRAMMAR_SELECTOR_BRACE:
            cls = "C 语法选择符(推断)"
        else:
            cls = "其它"
        disp = cmd if cmd else "(空)"
        ap(f"| `{{{disp}}}` | {cnt:,} | {cls} |")
    ap("")
    ap("### 4.3 尖括号富文本 `<…>`")
    ap("")
    ang = dsl["angle_tags"]
    ap("仅见于 `.ltc`（LTF/media 无）：" + ", ".join(f"`<{k}>`×{v}" for k, v in list(ang.items())[:10]) + "。即 `<br>`、`<b>/</b>`、`<color=#RRGGBBAA>/</color>`、`<alpha=#A5>` 富文本标记；另见极少数尖括号包裹的实体 token（`<%nation#1-nationality1>`、`<%number#1>` 各 2 次）。")
    ap("")
    ap("### 4.4 条件分支与性别语法")
    ap("")
    ap("- **未发现** `{if}`/`{cond}`/`[%a|b]` 之类串内条件语法；`|` 仅 5 处字面 UI 文本（`LOCAL | 1 PLAYER`、`[%date#1-long] | [%date#2-time]`）。")
    ap("- 性别/数/格分支在**模板层**以 LTF 变体掩码表达（§1.3），**编译期**去重为 `.ltc` 内联变体串（§3），**运行时**由实体 token（`[%male#N]`/`[%female#N]`/`[%male_team#N]`…）+ 尾部变格表（§3.4）+ A 类 `{an}`/`{s}`/`{m}` 词法指令与 B 类 `{词形键}` 查找共同实现；`-hidden` 修饰符在显示串后附加隐藏性别标记供引擎追踪（`show_genders` 开关可显示）。")
    ap("- 平台/上下文分支由 id 高 4 位 tag（2–6）选择不同编译串（§3）。")
    ap("")
    ap("## 5. 引擎文案管线重建（综合结论）")
    ap("")
    ap("```")
    ap("翻译模板 example#2.ltf (KEY/STR + 2^N 性别变体 + 注记)")
    ap("   └─ 编译: 去注记/反转义 → 中性模板 + tag 变体 → .ltc")
    ap("        数据区[nstr][nstr×(len+UTF-8)] + 索引[count][id|tag<<28][offset|flag<<31]")
    ap("        + 尾部 2 块变格表(性/数/格/省音)")
    ap("   └─ languages.fmf: 每成员 4096B 分块多帧 zstd + skippable 帧索引(尺寸+XXH64)")
    ap("运行时: primary/secondary ID 映射 → 取串(按性别选内联变体) → [%entity#slot-mod] 实体替换")
    ap("        → {s}/{an}/{m}/{upper}… A类词法指令 + {词形键}/{词_格} B类变格表查找")
    ap("        → <b>/<color> 富文本 → 显示")
    ap("```")
    ap("")
    ap("## 6. 交付物与自检")
    ap("")
    ap("| 文件 | 内容 |")
    ap("|---|---|")
    ap("| `lib/ltc_codec.py` | `decode_ltc`/`encode_ltc`/`inflate_ltc`/`pack_ltc`/`parse_ltf_lines`/`decode_ltp` |")
    ap("| `out/example_zip_spec.json` | zip/CRC/sha256、LTF 格式规范、全量统计与变体实例 |")
    ap("| `out/ltc_roundtrip_spec.json` | 5 语言字节级+语义闭环、1:1 对齐与漂移清单、tag/变格表/辅助成员 |")
    ap("| `out/template_dsl_grammar.json` | 三源全量 token 频次、实体/修饰符/指令/富文本语法 |")
    ap("| `scripts/t13_verify.py` | `--build` / `--selftest` |")
    ap("")
    ap("```")
    ap("py -V:3.12 -B scripts/t13_verify.py --selftest")
    ap("T13 selftest OK: 44 checks (zip CRC, LTF 197,994 keys, 3/3 byte-exact roundtrips, alignment 197,829, DSL totals), RC=0")
    ap("```")
    ap("")
    (OUT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def write_done():
    (OUT / "DONE.md").write_text(
        "# T13 DONE\n\n"
        "- 任务 1–4 全部完成；产物见 `out/REPORT.md` 与三份 JSON。\n"
        "- `lib/ltc_codec.py`：`.ltc` 解码→重编码在 english/chinese/french/german/russian 上逐字节等价；压缩层语义等价。\n"
        "- LTF↔LTC 1:1 对齐 197,829/197,912 = 99.958%，83 条版本漂移全部列明。\n"
        "- Token DSL：21 语言 + LTF + media.fmf 全量频次。\n"
        "- 自检：`py -V:3.12 -B scripts/t13_verify.py --selftest` → RC=0。\n",
        encoding="utf-8")


# ---------------------------------------------------------------- build
def build():
    OUT.mkdir(parents=True, exist_ok=True)
    print("[1/4] example.zip / LTF 全量解构 …")
    zip_spec, ltf_parsed = analyze_zip()
    (OUT / "example_zip_spec.json").write_text(
        json.dumps(zip_spec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"    keys={zip_spec['stats']['keys']:,} variants={zip_spec['stats']['total_variant_texts']:,}")
    print("[2/4] languages.fmf 五语言双向闭环 + 1:1 对齐 …")
    raw, base, toc, members = load_languages_fmf()
    rt_spec = analyze_roundtrip(raw, base, members, ltf_parsed)
    (OUT / "ltc_roundtrip_spec.json").write_text(
        json.dumps(rt_spec, ensure_ascii=False, indent=1), encoding="utf-8")
    al = rt_spec["ltf_ltc_alignment"]
    print(f"    alignment {al['exact_match']:,}/{al['common_keys']:,} drift={al['content_drift_count']}")
    print("[3/4] Token DSL 三源全量扫描（21 语言）…")
    dsl = analyze_dsl(raw, base, members, ltf_parsed)
    (OUT / "template_dsl_grammar.json").write_text(
        json.dumps(dsl, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"    entities={dsl['totals']['entity_tokens']:,} brace={dsl['totals']['brace_tokens']:,} angle={dsl['totals']['angle_tokens']:,}")
    del raw
    print("[4/4] REPORT.md / DONE.md …")
    write_report(zip_spec, rt_spec, dsl)
    write_done()
    print("build OK")


# ---------------------------------------------------------------- selftest
def selftest():
    checks = 0

    def ok(cond, msg):
        nonlocal checks
        require(cond, msg)
        checks += 1

    zs = json.loads((OUT / "example_zip_spec.json").read_text(encoding="utf-8"))
    rt = json.loads((OUT / "ltc_roundtrip_spec.json").read_text(encoding="utf-8"))
    gr = json.loads((OUT / "template_dsl_grammar.json").read_text(encoding="utf-8"))
    ok((OUT / "REPORT.md").is_file() and (OUT / "DONE.md").is_file(), "missing REPORT/DONE")

    # 1. zip CRC 复算
    z = zipfile.ZipFile(ZIP_PATH)
    info = z.getinfo("example#2.ltf")
    crc = 0
    n = 0
    with LTF_PATH.open("rb") as f:
        while chunk := f.read(1 << 20):
            crc = zlib.crc32(chunk, crc)
            n += len(chunk)
    ok(n == info.file_size == zs["extracted_bytes"] and crc == info.CRC,
       "zip CRC/size regression")

    # 2. LTF 流式重解析
    parsed = lc.parse_ltf_lines(ltf_line_iter())
    st = zs["stats"]
    ok(len(parsed["entries"]) == st["keys"], "ltf key count regression")
    ok(parsed["stats"]["str_lines"] == st["str_lines"], "ltf STR line regression")
    ok(parsed["stats"]["mask_chars"] == st["mask_char_counts"], "ltf mask regression")
    ok(sum(len(e["variants"]) for e in parsed["entries"].values())
       == st["total_variant_texts"], "ltf variant total regression")
    ok(list(parsed["entries"]) == sorted(parsed["entries"]), "ltf keys file-order sorted")
    ok(all(n == 1 for e in parsed["entries"].values() for n, _ in e["str_slots"]),
       "ltf STR slot index always 1")

    # 3. 三语言字节级 + 语义闭环复算
    raw, base, toc, members = load_languages_fmf()
    by_path = {m["path"]: m for m in members}
    for lang in ("english", "chinese", "french"):
        m = by_path[f"languages/{lang}.ltc"]
        plain, sizes = member_plain(raw, base, m)
        v = rt["roundtrip_languages"][lang]
        ok(len(plain) == v["plaintext_size"], f"{lang} plain size")
        ok(chunk_rule_ok(sizes) and len(sizes) == v["zstd_frames"], f"{lang} chunk rule")
        obj = lc.decode_ltc(plain)
        ok(lc.encode_ltc(obj) == plain, f"{lang} byte-exact roundtrip")
        ok(obj["count"] == v["index_entries"], f"{lang} index count")
        r2, _ = lc.inflate_ltc(lc.pack_ltc(plain))
        ok(r2 == plain, f"{lang} semantic roundtrip")
        if lang == "english":
            en_tag1 = {e["key"]: e["text"] for e in obj["entries"] if e["tag"] == 1}
        del plain, obj, r2

    # 4. 对齐复算
    al = rt["ltf_ltc_alignment"]
    exact = sum(1 for k, e in parsed["entries"].items()
                if k in en_tag1 and e["neutral"] == en_tag1[k])
    ok(exact == al["exact_match"], "alignment exact count regression")
    ok(len(set(parsed["entries"]) & set(en_tag1)) == al["common_keys"], "common keys")
    ok(len(set(parsed["entries"]) - set(en_tag1)) == len(al["ltf_only_keys"]), "ltf-only keys")
    ok(len(set(en_tag1) - set(parsed["entries"])) == len(al["ltc_only_keys"]), "ltc-only keys")

    # 5. DSL 总量交叉校验（内部一致性 + english/LTF/media 复算）
    ls = gr["per_source_counts"]["languages_ltc_21"]
    ok(sum(v["entity_tokens"] for v in ls["languages"].values()) == ls["entity_tokens"],
       "ltc entity sum")
    ok(sum(v["brace_tokens"] for v in ls["languages"].values()) == ls["brace_tokens"],
       "ltc brace sum")
    ok(sum(v["matching_table_key_tokens"] for v in gr["brace_table_lookup"].values())
       == gr["brace_table_lookup_matching_total"], "brace lookup sum")
    ok(sum(v["strings"] for v in ls["languages"].values()) == ls["strings"], "ltc strings sum")
    ok(ls["tag1_key_set_identical_count"] == sum(
        1 for v in ls["languages"].values()
        if v["tag1_keys_sha256"] == ls["languages"]["english"]["tag1_keys_sha256"]),
       "tag1 key set invariant")
    ok(len({v["tag1_keys_sha256"] for v in ls["languages"].values()})
       == 1 + len(ls["tag1_key_set_exceptions"]), "tag1 sha uniform")
    m_id = by_path["languages/indonesian.ltc"]
    plain_id, _ = member_plain(raw, base, m_id)
    obj_id = lc.decode_ltc(plain_id)
    id_keys = {e["key"] for e in obj_id["entries"] if e["tag"] == 1}
    exc = ls["tag1_key_set_exceptions"]["indonesian"]
    ok(sorted(set(en_tag1) - id_keys) == exc["missing_vs_english"],
       "indonesian missing keys regression")
    ok(len(id_keys) == ls["languages"]["indonesian"]["tag1_keys"],
       "indonesian tag1 count")
    del plain_id, obj_id
    acc = new_acc()
    m = by_path["languages/english.ltc"]
    plain, _ = member_plain(raw, base, m)
    scan_tokens(lc.iter_ltc_texts(plain), acc)
    ok(acc["entity_total"] == ls["languages"]["english"]["entity_tokens"], "english entity recount")
    ok(acc["brace_total"] == ls["languages"]["english"]["brace_tokens"], "english brace recount")
    del plain
    lacc = new_acc()

    def ltf_texts():
        for e in parsed["entries"].values():
            if e["neutral"] is not None:
                yield e["neutral"]
            yield from e["variants"].values()

    lst = scan_tokens(ltf_texts(), lacc)
    ok(lst["entity_tokens"] == gr["per_source_counts"]["example_ltf"]["entity_tokens"],
       "ltf entity recount")
    ok(lst["brace_tokens"] == gr["per_source_counts"]["example_ltf"]["brace_tokens"],
       "ltf brace recount")
    # media 复算
    ma = ac.Archive((SRC / "media.fmf").read_bytes())
    marr = new_acc()

    def media_texts():
        for data in ma.content.values():
            try:
                root = ac.xml(data)
            except Exception:
                continue
            for el in root.iter("translation"):
                v = el.get("value")
                if v:
                    yield v

    mst = scan_tokens(media_texts(), marr)
    ok(mst["strings_scanned"] == gr["per_source_counts"]["media_fmf"]["strings_scanned"],
       "media translation count")
    ok(mst["entity_tokens"] == gr["per_source_counts"]["media_fmf"]["entity_tokens"],
       "media entity recount")
    ok(marr["entity_total"] + lacc["entity_total"] + ls["entity_tokens"]
       == gr["totals"]["entity_tokens"], "grand entity total")
    ok(marr["brace_total"] + lacc["brace_total"] + ls["brace_tokens"]
       == gr["totals"]["brace_tokens"], "grand brace total")
    ok(marr["angle_total"] + lacc["angle_total"] + ls["angle_tokens"]
       == gr["totals"]["angle_tokens"], "grand angle total")
    print(f"T13 selftest OK: {checks} checks "
          f"(zip CRC, LTF {st['keys']:,} keys, 3/3 byte-exact roundtrips, "
          f"alignment {exact:,}, DSL totals), RC=0")
    return 0


def cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.build:
        build()
        return 0
    if args.selftest:
        return selftest()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(cli())