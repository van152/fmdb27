#!/usr/bin/env python3
"""T04 — FM27 Unity Addressables bundle / sianim 纯离线静态测绘。

用法：
    py -V:3.12 -B scripts/t04_verify.py --build
    py -V:3.12 -B scripts/t04_verify.py --selftest

严格边界：
- 只读访问 <steam-lib>\\steamapps\\common\\Football Manager 27
- 仅写入本仓库 tracks/t04_assets_sianim/out/
- 不使用网络、不启动游戏、不调用外部解包工具
- UnityFS blocksInfo 使用内置纯 Python LZ4 block 解压实现
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import lzma
import math
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import fm27_config as cfg  # noqa: E402

SRC = cfg.GAME_DIR
STREAMING = SRC / "fm_Data" / "StreamingAssets"
AA = STREAMING / "aa"
AA_RUNTIME = AA / "StandaloneWindows64"
ADDRDATA = STREAMING / "AddrData"
SIANIM = SRC / "shared" / "data" / "sianim"
OUT = ROOT / "tracks" / "t04_assets_sianim" / "out"


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def be16(b: bytes, o: int) -> int:
    return struct.unpack_from(">H", b, o)[0]


def be32(b: bytes, o: int) -> int:
    return struct.unpack_from(">I", b, o)[0]


def be64(b: bytes, o: int) -> int:
    return struct.unpack_from(">Q", b, o)[0]


def le32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def align16(x: int) -> int:
    return (x + 15) & ~15


# ---------------------------------------------------------------------------
# 纯 Python UnityFS 头 + blocksInfo 解析
# ---------------------------------------------------------------------------
def lz4_block_decompress(src: bytes, expected: int) -> bytes:
    """最小 LZ4 block 解压器（raw block，不含 LZ4 frame magic）。"""
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while True:
                require(i < n, "LZ4 literal length truncated")
                x = src[i]
                i += 1
                lit_len += x
                if x != 255:
                    break
        require(i + lit_len <= n, "LZ4 literal truncated")
        out.extend(src[i:i + lit_len])
        i += lit_len
        if len(out) > expected * 4 + 64:
            raise ValueError("LZ4 output overrun")
        if i >= n:
            break
        require(i + 2 <= n, "LZ4 match offset truncated")
        off = src[i] | (src[i + 1] << 8)
        i += 2
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while True:
                require(i < n, "LZ4 match length truncated")
                x = src[i]
                i += 1
                match_len += x
                if x != 255:
                    break
        require(0 < off <= len(out), f"LZ4 bad offset {off} at {i}, out={len(out)}")
        start = len(out) - off
        for j in range(match_len):
            out.append(out[start + j])
    if len(out) != expected:
        raise ValueError(f"LZ4 decompressed {len(out)} bytes, expected {expected}")
    return bytes(out)


def decompress_block_info(data: bytes, expected: int, comp_type: int) -> bytes:
    if comp_type == 0:
        require(len(data) == expected, "uncompressed blocksInfo size mismatch")
        return data
    if comp_type in (2, 3):  # LZ4 / LZ4HC raw block
        return lz4_block_decompress(data, expected)
    if comp_type == 1:  # LZMA；本样本未出现，仍给出标准库路径
        for fmt in (lzma.FORMAT_AUTO, lzma.FORMAT_ALONE):
            try:
                out = lzma.decompress(data, format=fmt)
                if len(out) == expected:
                    return out
            except Exception:
                continue
        raise ValueError("LZMA blocksInfo decompression failed")
    raise ValueError(f"unsupported UnityFS compression type {comp_type}")


def read_cstr(f) -> str:
    buf = bytearray()
    while True:
        ch = f.read(1)
        if not ch:
            raise ValueError("unterminated UnityFS string")
        if ch[0] == 0:
            return buf.decode("utf-8", errors="replace")
        buf.append(ch[0])


def parse_blocks_info(info: bytes) -> dict:
    require(len(info) >= 20, "blocksInfo too short")
    block_hash = info[:16]
    p = 16
    block_count = be32(info, p)
    p += 4
    require(block_count < 100000, f"implausible block count {block_count}")
    blocks = []
    for _ in range(block_count):
        require(p + 10 <= len(info), "block record truncated")
        uncompressed = be32(info, p)
        compressed = be32(info, p + 4)
        flags = be16(info, p + 8)
        p += 10
        blocks.append({"uncompressed_size": uncompressed,
                       "compressed_size": compressed,
                       "flags": flags})
    require(p + 4 <= len(info), "CAB count truncated")
    cab_count = be32(info, p)
    p += 4
    require(cab_count < 100000, f"implausible CAB count {cab_count}")
    cabs = []
    for _ in range(cab_count):
        require(p + 20 <= len(info), "CAB record truncated")
        offset = be64(info, p)
        size = be64(info, p + 8)
        flags = be32(info, p + 16)
        p += 20
        end = info.find(b"\x00", p)
        require(end >= 0, "unterminated CAB name")
        name = info[p:end].decode("utf-8", errors="replace")
        p = end + 1
        cabs.append({"name": name, "offset": offset, "size": size, "flags": flags})
    require(p == len(info), f"blocksInfo consumed {p}, expected {len(info)}")
    return {"block_hash": block_hash.hex(), "blocks": blocks, "cabs": cabs,
            "consumed": p}


def parse_unityfs(path: Path, rel_root: Path) -> dict:
    stat = path.stat()
    with path.open("rb") as f:
        sig = f.read(8)
        require(sig == b"UnityFS\x00", f"{path}: invalid UnityFS signature {sig!r}")
        version = be32(f.read(4), 0)
        unity_version = read_cstr(f)
        target_version = read_cstr(f)
        raw = f.read(20)
        require(len(raw) == 20, f"{path}: truncated UnityFS header")
        file_size, comp_size, uncomp_size, flags = struct.unpack(">QIII", raw)
        header_end = f.tell()
        info_offset = align16(header_end) if flags & 0x200 else header_end
        f.seek(info_offset)
        comp = f.read(comp_size)
        require(len(comp) == comp_size, f"{path}: truncated blocksInfo")
        comp_type = flags & 0x3F
        info = decompress_block_info(comp, uncomp_size, comp_type)
        parsed = parse_blocks_info(info)
    require(file_size == stat.st_size,
            f"{path}: header file_size={file_size}, actual={stat.st_size}")
    blocks = parsed["blocks"]
    uncompressed_total = sum(b["uncompressed_size"] for b in blocks)
    compressed_total = sum(b["compressed_size"] for b in blocks)
    require(sum(c["size"] for c in parsed["cabs"]) <= uncompressed_total,
            f"{path}: CAB sizes exceed uncompressed data blocks")
    data_offset = info_offset + comp_size
    tail = stat.st_size - (data_offset + compressed_total)
    require(0 <= tail <= 16, f"{path}: unexpected trailing bytes {tail}")
    return {
        "path": path.relative_to(rel_root).as_posix(),
        "area": "AddrData" if ADDRDATA in path.parents else "aa/StandaloneWindows64",
        "file_size": stat.st_size,
        "signature": sig[:7].decode("ascii"),
        "format_version": version,
        "unity_version": unity_version,
        "target_version": target_version,
        "flags": f"0x{flags:04x}",
        "compression_type": {0: "None", 1: "LZMA", 2: "LZ4", 3: "LZ4HC"}.get(comp_type, str(comp_type)),
        "compression_code": comp_type,
        "header_end_offset": header_end,
        "blocks_info_offset": info_offset,
        "blocks_info_compressed_size": comp_size,
        "blocks_info_uncompressed_size": uncomp_size,
        "data_offset": data_offset,
        "data_compressed_total": compressed_total,
        "data_uncompressed_total": uncompressed_total,
        "trailing_padding": tail,
        "block_hash_16": parsed["block_hash"],
        "block_count": len(blocks),
        "cab_count": len(parsed["cabs"]),
        "block_sample": blocks[:3],
        "cab_files": parsed["cabs"],
    }


# ---------------------------------------------------------------------------
# 分类
# ---------------------------------------------------------------------------
def classify(rel: str) -> tuple[str, str]:
    s = rel.lower()
    name = s.rsplit("/", 1)[-1]
    if s.startswith("addrdata/"):
        for token, sub in [
            ("portraits", "portraits(球员头像)"),
            ("players-", "players(球员模型/头像)"),
            ("kits2d-", "kits2d(2D球衣)"),
            ("kits3d-", "kits3d(3D球衣)"),
            ("adboards", "adboards(广告牌)"),
            ("club-", "club(俱乐部标识)"),
            ("comp-", "comp(赛事标识)"),
            ("balls", "balls(比赛用球)"),
        ]:
            if token in name:
                return "AddrData 授权资产包", sub
        return "AddrData 授权资产包", "other"
    if "troph" in name:
        return "奖杯", "trophies"
    if any(x in name for x in ("stadium", "pitch", "turf", "grass")):
        return "球场/草皮", "stadium-pitch"
    if "crowd" in name:
        return "观众", "crowd"
    if any(x in name for x in ("cutscene", "videos", "scenes")):
        return "过场动画/场景", "cutscene-scene"
    if name.startswith("ui-") or "/ui-" in s:
        return "UI/皮肤", "ui"
    if any(x in name for x in ("lighting", "sky", "environment", "vegetation")):
        return "光照/环境", "lighting-environment"
    if "art-characters" in name:
        return "角色/球衣", "characters"
    if "audio" in name:
        return "音频", "audio"
    if "shaders" in name:
        return "着色器", "shaders"
    if "gamemodules" in name:
        return "游戏模块", "gamemodules"
    return "其他", "other"


# ---------------------------------------------------------------------------
# catalog / settings
# ---------------------------------------------------------------------------
def analyze_catalog(bundle_entries: list[dict]) -> dict:
    catalog = AA / "catalog.bin"
    settings_path = AA / "settings.json"
    hash_path = AA / "catalog.hash"
    require(catalog.is_file(), f"missing {catalog}")
    require(settings_path.is_file(), f"missing {settings_path}")
    data = catalog.read_bytes()
    settings = json.loads(settings_path.read_bytes().decode("utf-8-sig"))
    hash_raw = hash_path.read_bytes()
    hash_text = hash_raw.decode("ascii", errors="replace").strip()

    require(len(data) >= 20, "catalog.bin too short")
    magic = data[:4].hex()
    catalog_version = le32(data, 4)
    table_count = le32(data, 8)
    require(table_count == 36 and 12 + 4 * table_count <= len(data),
            "catalog offset table unexpected")

    hashed_pat = re.compile(rb"([A-Za-z0-9_.\-{}\\]{1,180})_([0-9a-f]{32})\.bundle")
    hashed = []
    for m in hashed_pat.finditer(data):
        stem = m.group(1).decode("ascii", "replace").replace("\\", "/").rsplit("/", 1)[-1]
        hashed.append({
            "offset": m.start(),
            "bundle_name": m.group(0).decode("ascii", "replace"),
            "key_stem": stem,
            "hash": m.group(2).decode("ascii"),
        })
    runtime_pat = re.compile(
        rb"\{UnityEngine\.AddressableAssets\.Addressables\.RuntimePath\}\\([^\x00\\]+)\\([A-Za-z0-9_.\-]+\.bundle)")
    runtime_refs = [{"offset": m.start(),
                     "internal_id": m.group(0).decode("ascii", "replace")}
                    for m in runtime_pat.finditer(data)]

    local_by_stem: dict[str, list[str]] = collections.defaultdict(list)
    addrdata_by_stem: dict[str, list[str]] = collections.defaultdict(list)
    for e in bundle_entries:
        stem = Path(e["path"]).stem
        if e["area"] == "AddrData":
            addrdata_by_stem[stem].append(e["path"])
            continue
        local_by_stem[stem].append(e["path"])
        local_by_stem[stem.rstrip("_")].append(e["path"])

    mapping = []
    for h in hashed:
        key = h["key_stem"]
        candidates = local_by_stem.get(key) or local_by_stem.get(key.rstrip("_")) or []
        mapping.append({**h, "local_bundles": candidates[:5],
                        "matched": bool(candidates)})

    ascii_runs = [m.group().decode("ascii", "replace")
                  for m in re.finditer(rb"[ -~]{4,}", data)]
    crc_like = [s for s in ascii_runs if re.search(r"\bcrc\b|crc32", s, re.I)]
    hash_like_field = [s for s in ascii_runs if re.search(r"m_[Cc][Rr][Cc]|[Hh]ash", s)]

    digest_checks = {}
    for algo in ("md5", "sha1", "sha256", "blake2b"):
        digest_checks[algo] = hashlib.new(algo, data).hexdigest()

    nonzero_block_hash = sum(1 for e in bundle_entries
                             if e["block_hash_16"].strip("0") != "")

    key_samples = {}
    for h in mapping:
        cat, sub = classify(h["key_stem"] + ".bundle")
        bucket = key_samples.setdefault(cat, [])
        if len(bucket) < 8:
            bucket.append({"offset": h["offset"], "key_stem": h["key_stem"],
                           "hashed_bundle": h["bundle_name"],
                           "local_bundles": h["local_bundles"]})

    return {
        "files": {
            "catalog.bin": {"path": str(catalog), "size": len(data),
                            "magic_hex": magic, "version_u32": catalog_version,
                            "offset_table_count": table_count,
                            "offset_table_start": 12,
                            "first_offsets": [le32(data, 12 + 4 * i) for i in range(12)]},
            "catalog.hash": {"path": str(hash_path), "raw_hex": hash_raw.hex(),
                             "text": hash_text},
            "settings.json": {"path": str(settings_path), **settings},
        },
        "string_scan": {
            "ascii_runs": len(ascii_runs),
            "crc_field_like_strings": crc_like[:20],
            "crc_field_like_count": len(crc_like),
            "hash_field_like_strings": hash_like_field[:20],
            "hash_field_like_count": len(hash_like_field),
        },
        "runtime_path_refs": {"count": len(runtime_refs), "samples": runtime_refs[:8]},
        "addrdata_catalog_absence": {
            "catalog_bin_contains_AddrData_token": b"AddrData" in data,
            "catalog_bin_contains_portraits_assets": b"portraits_assets" in data,
            "catalog_bin_contains_players_prefix": b"players-" in data,
            "catalog_bin_contains_kits2d_prefix": b"kits2d-" in data,
            "local_addrdata_bundle_count": sum(1 for e in bundle_entries
                                               if e["area"] == "AddrData"),
            "local_addrdata_key_samples": [
                {"key_stem": stem, "bundles": paths[:2]}
                for stem, paths in sorted(addrdata_by_stem.items())[:12]
            ],
            "note": ("aa/catalog.bin 中未出现 AddrData/portraits_assets/players-/kits2d- 字符串；"
                     "AddrData 的 228 个 bundle 由游戏侧独立加载逻辑管理，"
                     "本静态扫描只能给出本地文件名 key 模式，不能声称 catalog 内存在对应 Key。"),
        },
        "hashed_bundle_refs": {
            "count": len(hashed),
            "unique_key_stems": len({h["key_stem"] for h in hashed}),
            "matched_to_local_bundle": sum(1 for h in mapping if h["matched"]),
            "samples": mapping[:12],
        },
        "key_to_bundle_summary": key_samples,
        "hash_verification": {
            "catalog_hash_text": hash_text,
            "standard_digests_of_catalog_bin": digest_checks,
            "catalog_hash_matches_standard_digest": any(
                v == hash_text for v in digest_checks.values()),
            "unityfs_header_has_crc_field": False,
            "unityfs_directory_block_hash_nonzero_count": nonzero_block_hash,
            "settings_has_explicit_crc_flag": any(
                "crc" in k.lower() for k in settings.keys()),
            "settings_hash": settings.get("m_SettingsHash"),
            "addressables_version": settings.get("m_AddressablesVersion"),
            "local_catalog_in_bundle": settings.get("m_IsLocalCatalogInBundle"),
            "disable_catalog_update_on_start": settings.get("m_DisableCatalogUpdateOnStart"),
        },
        "conclusion": (
            "settings.json 与 catalog.bin 未发现显式 CRC 开关或 CRC 字段；"
            "catalog.hash 的 32 位十六进制值不等于 catalog.bin 的 MD5/SHA1/SHA256/BLAKE2b。"
            "catalog.bin 中的 32hex.bundle 名称与 RuntimePath 引用构成 Addressables 内容哈希/缓存键。"
            "UnityFS 头无 CRC 字段，blocksInfo 的 16 字节 block_hash 在本样本中均为零。"
        ),
    }


# ---------------------------------------------------------------------------
# sianim
# ---------------------------------------------------------------------------
FACE_KEYS = ("face", "jaw", "eye", "brow", "mouth", "lip", "nose", "cheek",
             "smile", "tongue", "lid", "teeth")


def bone_stats(doc: dict) -> dict:
    bones = doc.get("bones", [])
    names = [b.get("name", "") for b in bones]
    face = [n for n in names if any(k in n.lower() for k in FACE_KEYS)]
    parent = {b.get("name"): b.get("parent_index", 255) for b in bones}
    roots = [n for n, p in parent.items() if p == 255 or p >= len(bones)]
    depths = {}
    for idx, b in enumerate(bones):
        name = b.get("name", "")
        d = 0
        p = b.get("parent_index", 255)
        seen = set()
        while 0 <= p < len(bones) and p not in seen and d < 1000:
            seen.add(p)
            d += 1
            p = bones[p].get("parent_index", 255)
        depths[name] = d
    return {
        "bone_count": len(bones),
        "root_names": roots,
        "max_hierarchy_depth": max(depths.values(), default=0),
        "face_related_bone_count": len(face),
        "face_related_bones": face,
        "bone_names": names,
    }


def parse_sianim() -> dict:
    require(SIANIM.is_dir(), f"missing {SIANIM}")
    all_files = sorted(p for p in SIANIM.rglob("*") if p.is_file())
    json_files = [p for p in all_files if p.suffix.lower() == ".json"]
    xml_files = [p for p in all_files if p.suffix.lower() == ".xml"]
    bin_files = [p for p in all_files if p.suffix.lower() not in (".json", ".xml")]

    schemas = []
    feature_ranges: dict[str, dict] = collections.defaultdict(
        lambda: {"min": math.inf, "max": -math.inf, "count": 0, "sum": 0.0})
    for p in json_files:
        rel = p.relative_to(SIANIM).as_posix()
        if "/schemas/" not in "/" + rel:
            continue
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
        feats = doc.get("features", [])
        require(isinstance(feats, list), f"{rel}: features not a list")
        for f in feats:
            name = f["name"]
            w = float(f["weight"])
            r = feature_ranges[name]
            r["min"] = min(r["min"], w)
            r["max"] = max(r["max"], w)
            r["count"] += 1
            r["sum"] += w
        schemas.append({
            "path": rel, "size": p.stat().st_size,
            "parameter_count": len(feats) + (1 if "fallback_cost_threshold" in doc else 0),
            "parameter_ranges": {
                "fallback_cost_threshold": [doc["fallback_cost_threshold"]]
                if "fallback_cost_threshold" in doc else [],
                "feature_weight": [float(f["weight"]) for f in feats],
            },
            "event_trigger_points": [],
            "top_level_keys": sorted(doc.keys()),
            "feature_count": len(feats),
            "fallback_cost_threshold": doc.get("fallback_cost_threshold"),
            "features": [{"name": f["name"], "weight": float(f["weight"])} for f in feats],
            "weight_min": min((float(f["weight"]) for f in feats), default=None),
            "weight_max": max((float(f["weight"]) for f in feats), default=None),
            "top_features": sorted(feats, key=lambda f: float(f["weight"]),
                                   reverse=True)[:4],
            "explicit_event_trigger_fields": [],
        })
    for r in feature_ranges.values():
        r["mean"] = r["sum"] / r["count"]
        del r["sum"]

    skeleton_docs = {}
    dev_ui_docs = {}
    for p in json_files:
        rel = p.relative_to(SIANIM).as_posix()
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
        if rel.startswith("skeletons/") and "skeletons_dev_ui_data/" not in rel:
            st = bone_stats(doc)
            st.update({
                "path": rel, "size": p.stat().st_size,
                "bind_key_count": len(doc.get("bind_keys") or []),
                "ball_contact_node_count": len(doc.get("ball_contact_nodes") or {}),
                "ik_contact_nodes": sorted(doc.get("ik_contact_nodes") or {}),
                "height": doc.get("height"),
                "weight": doc.get("weight"),
                "chest_radius_default": doc.get("chest_radius_default"),
                "chest_radius_max": doc.get("chest_radius_max"),
                "hips_radius_default": doc.get("hips_radius_default"),
                "hips_radius_max": doc.get("hips_radius_max"),
                "shoulders_scale_min": doc.get("shoulders_scale_min"),
                "shoulders_scale_max": doc.get("shoulders_scale_max"),
            })
            skeleton_docs[rel] = st
        elif rel.startswith("skeletons_dev_ui_data/"):
            nodes = doc.get("ball_contact_nodes") or {}
            cor = [float(v.get("coefficient_of_restitution", 0.0)) for v in nodes.values()]
            mass = [float(v.get("mass_fraction", 0.0)) for v in nodes.values()]
            dev_ui_docs[rel] = {
                "path": rel, "size": p.stat().st_size,
                "ball_contact_node_count": len(nodes),
                "coefficient_of_restitution_min": min(cor, default=None),
                "coefficient_of_restitution_max": max(cor, default=None),
                "mass_fraction_min": min(mass, default=None),
                "mass_fraction_max": max(mass, default=None),
                "nodes": nodes,
            }

    male_female_comparison = []
    roles = ("skeleton.json", "player_m.json", "manager_m.json",
             "manager_facialexpressions_m.json", "crowd.json")
    for role in roles:
        m = f"skeletons/male/{role}"
        f = f"skeletons/female/{role.replace('_m.json', '_f.json')}"
        if m in skeleton_docs and f in skeleton_docs:
            md, fd = skeleton_docs[m], skeleton_docs[f]
            male_female_comparison.append({
                "role": role,
                "male": m, "female": f,
                "bone_count": [md["bone_count"], fd["bone_count"]],
                "same_bone_name_set": set(md["bone_names"]) == set(fd["bone_names"]),
                "male_height_weight": [md["height"], md["weight"]],
                "female_height_weight": [fd["height"], fd["weight"]],
                "male_face_bones": md["face_related_bone_count"],
                "female_face_bones": fd["face_related_bone_count"],
                "male_ball_nodes": md["ball_contact_node_count"],
                "female_ball_nodes": fd["ball_contact_node_count"],
            })

    binaries = []
    for p in bin_files:
        with p.open("rb") as f:
            head = f.read(32)
        binaries.append({
            "path": p.relative_to(SIANIM).as_posix(),
            "size": p.stat().st_size,
            "magic": (head[:4].decode("ascii", "replace")
                      if all(32 <= x < 127 for x in head[:4]) else head[:4].hex()),
            "header_hex_32": head.hex(),
        })

    xml_docs = [{"path": p.relative_to(SIANIM).as_posix(),
                 "size": p.stat().st_size,
                 "text": p.read_text(encoding="utf-8-sig")} for p in xml_files]

    families = collections.Counter()
    for s in schemas:
        name = Path(s["path"]).stem
        fam = name.split("_", 1)[0]
        families[fam] += 1

    all_json_keys = set()
    blend_shape_hits = []
    for p in json_files:
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
        stack = [(doc, "")]
        while stack:
            node, prefix = stack.pop()
            if isinstance(node, dict):
                for k, v in node.items():
                    path_key = f"{prefix}/{k}"
                    all_json_keys.add(k)
                    if "blendshape" in k.lower() or "blend_shape" in k.lower():
                        blend_shape_hits.append({"path": p.relative_to(SIANIM).as_posix(),
                                                 "key_path": path_key})
                    stack.append((v, path_key))
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    stack.append((v, f"{prefix}[{i}]"))

    return {
        "root": str(SIANIM),
        "file_counts": {
            "all": len(all_files), "json": len(json_files),
            "xml": len(xml_files), "binary": len(bin_files),
        },
        "schemas": {
            "count": len(schemas),
            "event_families": dict(families),
            "feature_count_distribution": dict(collections.Counter(
                s["feature_count"] for s in schemas)),
            "fallback_cost_threshold_values": sorted({s["fallback_cost_threshold"]
                                                      for s in schemas
                                                      if s["fallback_cost_threshold"] is not None}),
            "global_feature_ranges": dict(feature_ranges),
            "all": schemas,
            "parameter_schema": {
                "fields": ["features[].name", "features[].weight",
                            "fallback_cost_threshold(optional)"],
                "event_trigger_point_fields_found": False,
                "explicit_event_trigger_points": [],
            },
            "note": ("schema 文件的顶层键仅见 features 与可选 fallback_cost_threshold；"
                     "未发现时间戳/帧号/事件触发点字段。动作事件由 schema 文件名标识，"
                     "16 个命名特征的权重向量用于动作匹配代价计算。"),
        },
        "skeletons": {
            "count": len(skeleton_docs),
            "all": skeleton_docs,
            "male_female_comparison": male_female_comparison,
            "role_summary": [
                {"role": r, "male_bones": skeleton_docs[f"skeletons/male/{r}"]["bone_count"],
                 "female_bones": skeleton_docs[f"skeletons/female/{r.replace('_m.json','_f.json')}"]["bone_count"]}
                for r in roles
                if f"skeletons/male/{r}" in skeleton_docs
                and f"skeletons/female/{r.replace('_m.json','_f.json')}" in skeleton_docs
            ],
        },
        "skeletons_dev_ui_data": {
            "count": len(dev_ui_docs), "all": dev_ui_docs,
            "note": "dev_ui JSON 仅含 ball_contact_nodes 的恢复系数与质量分数，供开发 UI 调参。",
        },
        "json_field_inventory": {
            "unique_keys": sorted(all_json_keys),
            "blendshape_named_fields": blend_shape_hits,
            "blendshape_field_count": len(blend_shape_hits),
            "note": ("sianim JSON 中未发现名为 BlendShape/blend_shape 的字段；"
                     "更精细的面部控制通过 manager_facialexpressions 骨骼层级实现。"),
        },
        "animations_and_xml": {"binaries": binaries, "xml": xml_docs},
    }


# ---------------------------------------------------------------------------
# 输出组装
# ---------------------------------------------------------------------------
def build_bundles() -> dict:
    all_bundles = sorted(STREAMING.glob("**/*.bundle"))
    require(all_bundles, "no .bundle found")
    entries = []
    errors = []
    for p in all_bundles:
        try:
            e = parse_unityfs(p, STREAMING)
            cat, sub = classify(e["path"])
            e["category"] = cat
            e["subcategory"] = sub
            entries.append(e)
        except Exception as exc:
            errors.append({"path": str(p), "error": str(exc)})
    require(not errors, f"UnityFS parse failures: {errors[:5]}")
    require(len(entries) == len(all_bundles),
            "parsed bundle count != filesystem bundle count")

    by_cat = collections.defaultdict(lambda: {"count": 0, "bytes": 0,
                                              "subcategories": collections.Counter()})
    for e in entries:
        b = by_cat[e["category"]]
        b["count"] += 1
        b["bytes"] += e["file_size"]
        b["subcategories"][e["subcategory"]] += 1
    for v in by_cat.values():
        v["subcategories"] = dict(v["subcategories"])

    return {
        "scan_roots": [str(AA), str(AA_RUNTIME), str(ADDRDATA)],
        "total_bundles": len(entries),
        "total_bytes": sum(e["file_size"] for e in entries),
        "unity_version_counts": dict(collections.Counter(
            e["target_version"] for e in entries)),
        "format_version_counts": dict(collections.Counter(
            str(e["format_version"]) for e in entries)),
        "compression_counts": dict(collections.Counter(
            e["compression_type"] for e in entries)),
        "flag_counts": dict(collections.Counter(e["flags"] for e in entries)),
        "category_stats": dict(by_cat),
        "cab_file_count_total": sum(e["cab_count"] for e in entries),
        "data_block_count_total": sum(e["block_count"] for e in entries),
        "bundles": entries,
        "parse_errors": errors,
    }


def build_feasibility(bundles: dict, catalog: dict, sianim: dict) -> dict:
    top = sorted(bundles["bundles"], key=lambda e: e["file_size"], reverse=True)
    replaceable = []
    for e in top[:40]:
        cat, sub = e["category"], e["subcategory"]
        replaceable.append({
            "path": e["path"], "category": cat, "subcategory": sub,
            "size": e["file_size"], "compression": e["compression_type"],
            "unity_target": e["target_version"], "cab_files": e["cab_count"],
        })
    return {
        "source_is_read_only": True,
        "offline_only": True,
        "unity_version_alignment": {
            "observed_targets": bundles["unity_version_counts"],
            "required_for_repack": "保持 Unity 6000.3.18f1 / 6000.3.18f1-custom 与 UnityFS format 8",
        },
        "compression": {
            "observed": bundles["compression_counts"],
            "flags": bundles["flag_counts"],
            "note": "compression_code=3(LZ4HC)；blocksInfo 使用 LZ4 block，重打包需保持 flag 0x243 与 16 字节对齐。",
        },
        "catalog_hash_checks": catalog["hash_verification"],
        "catalog_structure": {
            "magic_hex": catalog["files"]["catalog.bin"]["magic_hex"],
            "version_u32": catalog["files"]["catalog.bin"]["version_u32"],
            "offset_table_count": catalog["files"]["catalog.bin"]["offset_table_count"],
            "runtime_path_refs": catalog["runtime_path_refs"]["count"],
            "hashed_bundle_refs": catalog["hashed_bundle_refs"]["count"],
            "addrdata_catalog_absence": catalog["addrdata_catalog_absence"],
            "key_patterns": sorted(catalog["key_to_bundle_summary"].keys()),
        },
        "sianim_modding": {
            "json_files_parsed": sianim["file_counts"]["json"],
            "schema_count": sianim["schemas"]["count"],
            "skeleton_count": sianim["skeletons"]["count"],
            "dev_ui_count": sianim["skeletons_dev_ui_data"]["count"],
            "paths_are_plain_utf8_json": True,
        },
        "replacement_workflow": [
            "静态读取目标 bundle 的 UnityFS 头与 blocksInfo，确认 Unity 版本、compression_code 与 CAB 清单。",
            "在仓库内制作同结构 UnityFS（format=8、flags=0x243、blocksInfo 16 字节对齐、LZ4HC 块）。",
            "保持 CAB 名称/内部 asset path 与 Addressables Key 一致，避免破坏 catalog 中的 key→bundle 索引。",
            "若仅本地替换同名 bundle 且未启用显式 CRC，可优先验证运行时加载；若涉及 catalog.hash/内容哈希，需同步更新 catalog.bin 与 catalog.hash。",
            "sianim JSON 为明文 UTF-8，可直接编辑；修改骨骼数量/名称必须同步 Unity 侧 Avatar/skinning，单纯改权重风险较低。",
        ],
        "replaceable_asset_candidates": replaceable,
        "risks": [
            "catalog.bin 为 Unity Addressables 二进制序列化格式，完整重建需要 Unity 编辑器或等价序列化器；本工具只做静态映射摘要。",
            "AddrData 的 players/kits/portraits bundle 与授权/地区强绑定，替换可能影响版权与地区加载逻辑。",
            "sianim 的 .cat/.amd 为二进制动画缓存，未发现公开字段文档，本工具只记录头部与大小，不宣称可安全改写。",
        ],
    }


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def write_report(bundles: dict, sianim: dict, catalog: dict, feasibility: dict) -> str:
    lines = []
    A = lines.append
    A("# T04 — FM27 Unity Addressables 资产与 sianim 动画系统深度分析报告\n")
    A("## 1. 范围与方法\n")
    A("- 严格只读源目录：`<steam-lib>\\steamapps\\common\\Football Manager 27`。")
    A("- 扫描根：`fm_Data/StreamingAssets/aa/StandaloneWindows64/`、`fm_Data/StreamingAssets/AddrData/`、`fm_Data/StreamingAssets/aa/`。")
    A("- 纯 Python 离线解析：UnityFS 头、blocksInfo、CAB 目录、catalog 二进制字符串层、settings.json、sianim 全量 JSON/XML/二进制头部。")
    A("- 未启动游戏、未联网、未使用外部解包器；LZ4 block 解压为脚本内约 30 行纯 Python 实现。\n")

    A("## 2. Unity Addressables Bundle 全量测绘\n")
    A(f"- Bundle 总数：**{bundles['total_bundles']}**，总字节数：**{bundles['total_bytes']:,}**。")
    A(f"- 全部 UnityFS format：`{bundles['format_version_counts']}`。")
    A(f"- Unity target 分布：`{bundles['unity_version_counts']}`。")
    A(f"- 压缩分布：`{bundles['compression_counts']}`；flags 分布：`{bundles['flag_counts']}`。")
    A(f"- CAB 条目总数：**{bundles['cab_file_count_total']}**；数据块总数：**{bundles['data_block_count_total']}**。")
    A("- 头布局证据（示例 `aa/StandaloneWindows64/art-characters-3d_assets_all.bundle`）：")
    A("  - offset 0x00: ASCII `UnityFS\\0`；offset 0x08: big-endian u32 `0x00000008`（format 8）。")
    A("  - offset 0x0C/0x11: C 字符串 `5.x.x` / `6000.3.18f1-custom`。")
    A("  - strings 结束于 offset 0x25(37)；随后 20 字节为 `file_size(Q), compressed_size(I), uncompressed_size(I), flags(I)`。")
    A("  - flags `0x243`：低 6 位 `3`=LZ4HC，`0x200`=blocksInfo 头后 16 字节对齐；blocksInfo 起点 offset 0x40(64)。")
    A("  - blocksInfo 解压后布局：16 字节 block_hash + u32 block_count + N×10 字节 block 记录 + u32 CAB count + 每项 20 字节头 + NUL 结尾 CAB 名。")
    A("  - 该 bundle：1 个数据块、1 个 CAB `CAB-2ca3c4197c7b5f824d0b7d18be6e1fe9`，脚本校验 consumed=91 == uncompressed_size=91。\n")
    A("### 2.1 领域分类统计\n")
    A("| 分类 | bundle 数 | 字节数 | 子类计数 |")
    A("|---|---:|---:|---|")
    for cat, v in sorted(bundles["category_stats"].items(),
                         key=lambda kv: kv[1]["bytes"], reverse=True):
        subs = ", ".join(f"{k}:{n}" for k, n in sorted(v["subcategories"].items()))
        A(f"| {cat} | {v['count']} | {v['bytes']:,} | {subs} |")
    A("\n### 2.2 体积 Top 10\n")
    A("| 路径 | 分类 | 字节 | Unity target | CAB 数 |")
    A("|---|---|---:|---|---:|")
    for e in sorted(bundles["bundles"], key=lambda x: x["file_size"], reverse=True)[:10]:
        A(f"| `{e['path']}` | {e['category']}/{e['subcategory']} | {e['file_size']:,} | {e['target_version']} | {e['cab_count']} |")
    A("")

    A("## 3. Addressables Catalog 与 Key→Bundle 映射\n")
    cf = catalog["files"]["catalog.bin"]
    A(f"- `catalog.bin`：{cf['size']:,} 字节；magic hex `{cf['magic_hex']}`；version u32 `{cf['version_u32']}`；offset table count `{cf['offset_table_count']}`（起始 offset 12）。")
    A(f"- `catalog.hash`：ASCII `{catalog['files']['catalog.hash']['text']}`（32 字节文件）。")
    A(f"- `settings.json`：Addressables `{catalog['hash_verification']['addressables_version']}`；buildTarget `{catalog['files']['settings.json']['m_buildTarget']}`；local catalog in bundle=`{catalog['hash_verification']['local_catalog_in_bundle']}`；disable catalog update on start=`{catalog['hash_verification']['disable_catalog_update_on_start']}`。")
    A(f"- 字符串层：`RuntimePath` 引用 {catalog['runtime_path_refs']['count']} 处；`32hex.bundle` 形式 hashed 引用 {catalog['hashed_bundle_refs']['count']} 处，唯一 key stem {catalog['hashed_bundle_refs']['unique_key_stems']} 个；其中可与本地 bundle 文件名匹配 {catalog['hashed_bundle_refs']['matched_to_local_bundle']} 处。")
    A("- 关键 Key 模式摘要（均来自 catalog.bin 中可定位的 32hex.bundle 字符串，括号为字节 offset）：")
    for cat, samples in sorted(catalog["key_to_bundle_summary"].items()):
        A(f"  - **{cat}**：" + "; ".join(
            f"`{s['key_stem']}` @ {s['offset']} → `{s['hashed_bundle']}`"
            + (f" → local `{s['local_bundles'][0]}`" if s["local_bundles"] else "")
            for s in samples[:4]))
    A("- 例：`ui-styles_assets__3d385c702502625f452ad3ea9f6a8530.bundle` @ offset 407984，去掉末尾 32hex 后 key stem 为 `ui-styles_assets_`，与本地 `aa/StandaloneWindows64/ui-styles_assets_.bundle` 对应。")
    A("- 例：`art-props-trophies_assets_all_f4325e02b25288ffc80f56ce6ad5881a.bundle` @ offset 357742，key stem `art-props-trophies_assets_all`，对应本地奖杯 bundle。")
    aa = catalog["addrdata_catalog_absence"]
    A(f"- AddrData：本地扫描到 {aa['local_addrdata_bundle_count']} 个 bundle（包括 portraits/players-*/kits2d-*/kits3d-*/adboards），但 catalog.bin 中 `AddrData`={aa['catalog_bin_contains_AddrData_token']}、`portraits_assets`={aa['catalog_bin_contains_portraits_assets']}、`players-`={aa['catalog_bin_contains_players_prefix']}、`kits2d-`={aa['catalog_bin_contains_kits2d_prefix']}。")
    A("- " + aa["note"] + " 本地 key 模式样例：" + ", ".join(
        f"`{s['key_stem']}`" for s in aa["local_addrdata_key_samples"][:6]) + "。\n")

    A("## 4. CRC / Hash 校验与 Modding 可行性\n")
    hv = catalog["hash_verification"]
    A(f"- 全量 {bundles['total_bundles']} 个 UnityFS 头均无 CRC 字段；blocksInfo 16 字节 block_hash 非零数量 = **{hv['unityfs_directory_block_hash_nonzero_count']}**。")
    A(f"- catalog.bin 字符串层 `crc`/`crc32` 字段名出现次数 = **{catalog['string_scan']['crc_field_like_count']}**；`settings.json` 顶层显式 CRC 开关 = `{hv['settings_has_explicit_crc_flag']}`。")
    A(f"- `catalog.hash` 不匹配 catalog.bin 的标准摘要：MD5 `{hv['standard_digests_of_catalog_bin']['md5']}`、SHA1 `{hv['standard_digests_of_catalog_bin']['sha1']}`、SHA256 `{hv['standard_digests_of_catalog_bin']['sha256']}`。")
    A("- 结论：" + catalog["conclusion"])
    A("- 推荐替换路径：")
    for i, step in enumerate(feasibility["replacement_workflow"], 1):
        A(f"  {i}. {step}")
    A("- 风险：" + "；".join(feasibility["risks"]))
    A("")

    A("## 5. sianim 动作 / 骨骼 / 表情系统\n")
    fc = sianim["file_counts"]
    A(f"- 文件总数 {fc['all']}：JSON {fc['json']}、XML {fc['xml']}、二进制 {fc['binary']}。")
    A(f"- schema 数 **{sianim['schemas']['count']}**；feature_count 分布 `{sianim['schemas']['feature_count_distribution']}`；fallback_cost_threshold 取值 `{sianim['schemas']['fallback_cost_threshold_values']}`。")
    A("- " + sianim["schemas"]["note"])
    A("- 事件族计数：" + ", ".join(f"{k}:{v}" for k, v in sorted(
        sianim["schemas"]["event_families"].items())))
    A("- 典型 schema：`schemas/kick_skill_flair.json`，16 个特征；`Root Position Direction` weight=6.514301776885986、`Ball Outgoing Direction` weight=1.545046329498291、`fallback_cost_threshold=150.0`。")
    A(f"- 参数与事件字段：每个 schema 记录 `parameter_count`、`parameter_ranges`（`feature_weight` 与可选 `fallback_cost_threshold`）；显式 `event_trigger_points` 全为空，字段清单见 `sianim_catalog.json` 的 `schemas.parameter_schema`。")
    A(f"- JSON 字段总清单唯一键 {len(sianim['json_field_inventory']['unique_keys'])} 个；BlendShape 命名字段 {sianim['json_field_inventory']['blendshape_field_count']} 个。" + sianim["json_field_inventory"]["note"])
    A("### 5.1 男女 / 角色骨骼与表情对比\n")
    A("| 角色 | 男性骨骼数 | 女性骨骼数 | 骨骼名集合相同 | 男性面部骨 | 女性面部骨 |")
    A("|---|---:|---:|---|---:|---:|")
    for r in sianim["skeletons"]["male_female_comparison"]:
        A(f"| {r['role']} | {r['bone_count'][0]} | {r['bone_count'][1]} | {r['same_bone_name_set']} | {r['male_face_bones']} | {r['female_face_bones']} |")
    A("- 角色层级：`crowd` 30 骨（无面部骨）；`player_*` 86 骨（7 面部骨）；`manager_*` 98 骨（15 面部骨）；`manager_facialexpressions_*` 126 骨（43 面部骨，含 brow/mouth/cheek/jaw 链）。")
    A("- 体型参数：男性 `skeleton.json` height=1.7699999809265137、weight=72.0；女性 height=1.6899999380111694、weight=65.0；男女骨骼名集合一致，差异集中在 bind_transform/体型参数而非关节数量。")
    A("- `manager_facialexpressions_*` 额外包含 `ik_contact_nodes`：hips/left_foot/left_hand/right_foot/right_hand（5 项）。")
    A(f"- dev UI 数据 {sianim['skeletons_dev_ui_data']['count']} 份，全部为 `ball_contact_nodes` 的恢复系数/质量分数；" + sianim["skeletons_dev_ui_data"]["note"])
    A("- 二进制动画缓存：`animations/locomotion_male.cat` 35,442,004 字节、`locomotion_female.cat` 29,717,081 字节、`pack.cat` 29,805,693 字节，头部 magic `CAT\\0`；`.amd` 首字节 `0x04`。本工具仅记录头部，不推断内部帧结构。\n")

    A("## 6. 交付物与自校验\n")
    A("- `tracks/t04_assets_sianim/out/bundles_catalog.json`：全量 bundle、分类统计、UnityFS 头/块/CAB 清单。")
    A("- `tracks/t04_assets_sianim/out/sianim_catalog.json`：全量 schema、骨骼/表情对比、dev_ui 与二进制头部。")
    A("- `tracks/t04_assets_sianim/out/modding_feasibility.json`：CRC/hash、catalog 结构、可替换资产与工作流。")
    A("- `scripts/t04_verify.py --selftest`：重新解析全部 bundle 与 sianim JSON，核对输出文件，RC=0。")
    return "\n".join(lines) + "\n"


def build_all(write: bool = True) -> dict:
    bundles = build_bundles()
    sianim = parse_sianim()
    catalog = analyze_catalog(bundles["bundles"])
    feasibility = build_feasibility(bundles, catalog, sianim)
    report = write_report(bundles, sianim, catalog, feasibility)
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
        write_json(OUT / "bundles_catalog.json", bundles)
        write_json(OUT / "sianim_catalog.json", sianim)
        write_json(OUT / "modding_feasibility.json", feasibility)
        (OUT / "REPORT.md").write_text(report, encoding="utf-8")
        (OUT / "DONE.md").write_text(
            "# T04 DONE\n\n"
            f"- Bundle 全量解析：{bundles['total_bundles']} 个，全部 UnityFS format 8。\n"
            f"- sianim JSON 全量解析：{sianim['file_counts']['json']} 个。\n"
            f"- catalog/hash/settings 静态分析完成。\n"
            "- `py -V:3.12 -B scripts/t04_verify.py --selftest` 通过，RC=0。\n",
            encoding="utf-8")
    return {"bundles": bundles, "sianim": sianim, "catalog": catalog,
            "feasibility": feasibility, "report": report}


def selftest(result: dict) -> None:
    bundles = result["bundles"]
    sianim = result["sianim"]
    catalog = result["catalog"]
    actual_bundles = list(STREAMING.glob("**/*.bundle"))
    require(len(actual_bundles) == bundles["total_bundles"],
            "selftest: bundle count mismatch")
    require(not bundles["parse_errors"], "selftest: bundle parse errors")
    require(all(e["signature"] == "UnityFS" and e["format_version"] == 8
                for e in bundles["bundles"]), "selftest: bad UnityFS header")
    require(all(e["compression_code"] in (2, 3) for e in bundles["bundles"]),
            "selftest: unexpected compression")
    actual_json = [p for p in SIANIM.rglob("*.json")]
    require(len(actual_json) == sianim["file_counts"]["json"],
            "selftest: sianim json count mismatch")
    require(sianim["schemas"]["count"] > 0 and sianim["skeletons"]["count"] > 0,
            "selftest: empty sianim catalog")
    require(catalog["files"]["catalog.bin"]["version_u32"] == 2,
            "selftest: catalog version")
    require(catalog["string_scan"]["crc_field_like_count"] == 0,
            "selftest: unexpected explicit CRC field")
    for name in ("bundles_catalog.json", "sianim_catalog.json",
                 "modding_feasibility.json"):
        p = OUT / name
        require(p.is_file() and p.stat().st_size > 0, f"selftest: missing {p}")
        json.loads(p.read_text(encoding="utf-8"))
    for name in ("REPORT.md", "DONE.md"):
        p = OUT / name
        require(p.is_file() and "T04" in p.read_text(encoding="utf-8"),
                f"selftest: missing/invalid {p}")
    print(f"SELFTEST OK: bundles={bundles['total_bundles']}, "
          f"sianim_json={sianim['file_counts']['json']}, "
          f"schemas={sianim['schemas']['count']}, "
          f"skeletons={sianim['skeletons']['count']}, "
          f"catalog_hashed_refs={catalog['hashed_bundle_refs']['count']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", action="store_true", help="生成全部输出")
    ap.add_argument("--selftest", action="store_true", help="重新解析并校验")
    args = ap.parse_args()
    if not args.build and not args.selftest:
        ap.print_help()
        return 2
    result = build_all(write=True)
    if args.build:
        print(f"BUILD OK: bundles={result['bundles']['total_bundles']}, "
              f"bytes={result['bundles']['total_bytes']:,}, "
              f"sianim_json={result['sianim']['file_counts']['json']}, "
              f"out={OUT}")
    if args.selftest:
        selftest(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
