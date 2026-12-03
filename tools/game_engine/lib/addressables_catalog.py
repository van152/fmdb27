#!/usr/bin/env python3
"""Offline structural reader for Unity Addressables v2 binary catalogs.

This parser deliberately distinguishes fields proven by the byte stream from
fields which require Unity's runtime object resolver. It validates the v2
header/offset directory and recovers the bundle locator records stored as
length-prefixed strings. No Unity/game code is executed.
"""
from __future__ import annotations

from collections import Counter
import re
import struct
from typing import Any

MAGIC = bytes.fromhex("42 89 e3 0d")
VERSION = 2
BUNDLE_RE = re.compile(rb"[A-Za-z0-9_.-]+_[0-9a-f]{32}\.bundle")
ASCII_RE = re.compile(rb"[\x20-\x7e]{1,256}")
PROVIDER_RE = re.compile(
    rb"(?:UnityEngine\.ResourceManagement\.ResourceProviders\.[A-Za-z0-9_.]+|"
    rb"SI\.Addressables\.Runtime\.[A-Za-z0-9_.]+)"
)


class CatalogError(ValueError):
    """Malformed or unsupported Addressables catalog."""


def _u32(data: bytes, pos: int) -> int:
    if pos < 0 or pos + 4 > len(data):
        raise CatalogError(f"u32 outside catalog at 0x{pos:x}")
    return struct.unpack_from("<I", data, pos)[0]


def _lp(data: bytes, pos: int, *, max_len: int = 1 << 20) -> tuple[bytes, int] | None:
    """Read one u32-length-prefixed byte string, returning None if implausible."""
    if pos < 0 or pos + 4 > len(data):
        return None
    n = _u32(data, pos)
    start = pos + 4
    if n > max_len or start + n > len(data):
        return None
    return data[start:start + n], start + n


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


def _provider_inventory(data: bytes) -> list[str]:
    providers = {m.group().decode("ascii") for m in PROVIDER_RE.finditer(data)}
    return sorted(providers)


def _bundle_records(data: bytes) -> list[dict[str, Any]]:
    """Recover concrete bundle identifier/internal-id/hash string tuples.

    In the game samples the first string is the catalog's hashed bundle key.
    It is followed by a length-prefixed internal-id (a runtime path for
    catalog.bin, a GUID path for catalog_info.bin). Addressables' serialized
    bytes then carry a 32-hex dependency/hash string, either immediately after
    the internal-id or after its 16-byte content digest.
    """
    records: list[dict[str, Any]] = []
    aliases: dict[str, set[str]] = {}
    split_root_keys: dict[str, list[tuple[str, int, str]]] = {}
    split_root_entries: list[tuple[str, int, str]] = []
    runtime_root = "{UnityEngine.AddressableAssets.Addressables.RuntimePath}\\StandaloneWindows64\\"
    seen: set[tuple[int, str]] = set()
    for match in BUNDLE_RE.finditer(data):
        key = match.group().decode("ascii")
        pos = match.start()
        stem = key[:-(32 + len("_.bundle"))]
        if stem in ("1990-2010", "2010-present", "pre-1990"):
            split_root_keys.setdefault(key.rsplit("_", 1)[-1][:-7], []).append((key, pos, stem))
            split_root_entries.append((key, pos, stem))
        # The candidate must be a real length-prefixed string, not a substring
        # in another string or a coincidental byte sequence.
        if pos < 4 or _u32(data, pos - 4) != len(match.group()):
            continue
        first = _lp(data, match.end(), max_len=4096)
        if first is None:
            continue
        internal_raw, cursor = first
        internal_id = _text(internal_raw)
        content_digest = key.rsplit("_", 1)[-1][:-7]
        synthesized_internal_id = False
        leaf_mode = False
        if internal_id.casefold().endswith(".bundle") and "/" not in internal_id and "\\" not in internal_id:
            internal_id = runtime_root + internal_id
            synthesized_internal_id = True
            leaf_mode = True
        elif "/" in internal_id and "_assets_" in internal_id and ".bundle" not in internal_id:
            aliases.setdefault(content_digest, set()).add(internal_id.rsplit("/", 1)[0])
            continue
        # Range/year-split bundles serialize the group directory after the
        # hashed key, with the leaf name stored in a parallel key table.
        if ".bundle" not in internal_id or ("\\" not in internal_id and "/" not in internal_id):
            key_stem = key[:-(32 + len("_.bundle"))]
            group = internal_id
            if (re.fullmatch(r"[A-Za-z0-9_.-]+", group)
                    and key_stem in ("1990-2010", "2010-present", "pre-1990")
                    and "_assets_" in group):
                internal_id = ("{UnityEngine.AddressableAssets.Addressables.RuntimePath}"
                               "\\StandaloneWindows64\\" + group + "\\" + key_stem + ".bundle")
                synthesized_internal_id = True
            else:
                continue
        dep_hash = None
        dep_hash_offset = None
        # catalog_info.bin: the bundle's raw 16-byte digest follows its GUID
        # internal-id, then a length-prefixed 32-character dependency hash.
        if internal_id.startswith("{") and cursor + 16 <= len(data):
            raw_digest = data[cursor:cursor + 16]
            if raw_digest.hex() == content_digest:
                lp = _lp(data, cursor + 16, max_len=128)
                if lp and len(lp[0]) == 32 and re.fullmatch(rb"[0-9a-f]{32}", lp[0]):
                    dep_hash = lp[0].decode("ascii")
                    dep_hash_offset = cursor + 20
        # catalog.bin: optional dependency hash follows the runtime path.
        if dep_hash is None:
            lp = _lp(data, cursor, max_len=128)
            if lp and len(lp[0]) == 32 and re.fullmatch(rb"[0-9a-f]{32}", lp[0]):
                dep_hash = lp[0].decode("ascii")
                dep_hash_offset = cursor + 4
        normalized_id = internal_id.replace("\\", "/")
        base_name = normalized_id.rsplit("/", 1)[-1]
        if "/StandaloneWindows64/" in normalized_id:
            relative_suffix = "aa/StandaloneWindows64/" + normalized_id.split("/StandaloneWindows64/", 1)[1]
        elif "/AddrData/" in normalized_id:
            relative_suffix = "AddrData/" + normalized_id.split("/AddrData/", 1)[1]
        else:
            relative_suffix = None
        marker = (pos, key)
        if marker in seen:
            continue
        seen.add(marker)
        records.append({
            "catalog_key": key,
            "catalog_key_offset": pos,
            "internal_id": internal_id,
            "internal_id_offset": match.end() + 4,
            "physical_bundle_name": base_name,
            "physical_relative_path": relative_suffix,
            "internal_id_synthesized_from_group": synthesized_internal_id and not leaf_mode,
            "internal_id_linked_by_digest": leaf_mode,
            "content_digest_hex": content_digest,
            "dependency_hash": dep_hash,
            "dependency_hash_offset": dep_hash_offset,
            "primary_key": None,
            "provider": None,
            "field_resolution": {
                "catalog_key": "length-prefixed UTF-8 string ending in _<32-hex>.bundle",
                "internal_id": ("hashed key stem + length-prefixed group directory for split-range entries"
                                if synthesized_internal_id else "following length-prefixed UTF-8 string"),
                "content_digest_hex": "32-hex suffix corroborated by the 16-byte digest in catalog_info.bin",
                "dependency_hash": "32-hex length-prefixed value when present",
                "primary_key": "not independently identified in the binary object graph",
                "provider": "provider classes are inventoried globally; location-to-provider index not decoded",
            },
        })
    group_records = [r for r in records if r["internal_id_synthesized_from_group"]]
    for record in records:
        if not record["internal_id_linked_by_digest"]:
            continue
        groups = aliases.get(record["content_digest_hex"], set())
        if not groups:
            continue
        alias_group = sorted(groups)[0]
        full_groups = set()
        for group_record in group_records:
            normalized = group_record["internal_id"].replace(chr(92), "/")
            tail = normalized.split("/StandaloneWindows64/", 1)[1]
            candidate = tail.rsplit("/", 1)[0]
            if candidate.endswith(alias_group):
                full_groups.add(candidate)
        group = next(iter(full_groups)) if len(full_groups) == 1 else alias_group
        record["internal_id"] = runtime_root + group + "\\" + record["physical_bundle_name"]
        record["physical_relative_path"] = "aa/StandaloneWindows64/" + group + "/" + record["physical_bundle_name"]
        record["field_resolution"]["internal_id"] = "leaf + group alias joined by matching 32-hex digest"
    known_paths = {r.get("physical_relative_path") for r in records}
    for digest, alias_groups in aliases.items():
        root_keys = split_root_keys.get(digest, [])
        if not root_keys:
            continue
        for alias_group in sorted(alias_groups):
            full_groups = set()
            for group_record in group_records:
                normalized = group_record["internal_id"].replace(chr(92), "/")
                tail = normalized.split("/StandaloneWindows64/", 1)[1]
                candidate = tail.rsplit("/", 1)[0]
                if candidate.endswith(alias_group):
                    full_groups.add(candidate)
            for group in sorted(full_groups):
                key, key_offset, stem = root_keys[0]
                name = stem + ".bundle"
                relative_path = "aa/StandaloneWindows64/" + group + "/" + name
                if relative_path in known_paths:
                    continue
                internal_id = runtime_root + group + "\\" + name
                records.append({
                    "catalog_key": key, "catalog_key_offset": key_offset,
                    "internal_id": internal_id, "internal_id_offset": None,
                    "physical_bundle_name": name,
                    "physical_relative_path": relative_path,
                    "internal_id_synthesized_from_group": True,
                    "internal_id_linked_by_digest": True,
                    "content_digest_hex": digest, "dependency_hash": None,
                    "dependency_hash_offset": None, "primary_key": None, "provider": None,
                    "field_resolution": {
                        "catalog_key": "length-prefixed hashed bundle key; offset recorded",
                        "internal_id": "root key stem + group alias sharing digest; group prefix corroborated by direct group records",
                        "content_digest_hex": "32-hex key suffix shared with the grouped asset-address record",
                        "dependency_hash": "not resolved from separated pointer tables",
                        "primary_key": "not independently identified in the binary object graph",
                        "provider": "catalog-wide provider candidates only",
                    },
                })
                known_paths.add(relative_path)
    # The 48 range-split bundle keys are serialized in 16 consecutive
    # 3-entry groups (1990-2010, 2010-present, pre-1990). Each group's first
    # locator carries the full directory, so the two adjacent key records can
    # be linked to that exact directory without filename-only joins.
    split_root_entries.sort(key=lambda x: x[1])
    if len(split_root_entries) == 48 and len(group_records) == 16:
        for group_index, group_record in enumerate(group_records):
            block = split_root_entries[group_index * 3:(group_index + 1) * 3]
            if [x[2] for x in block] != ["1990-2010", "2010-present", "pre-1990"]:
                continue
            normalized = group_record["internal_id"].replace(chr(92), "/")
            group = normalized.split("/StandaloneWindows64/", 1)[1].rsplit("/", 1)[0]
            for key, key_offset, stem in block:
                name = stem + ".bundle"
                relative_path = "aa/StandaloneWindows64/" + group + "/" + name
                if relative_path in known_paths:
                    continue
                records.append({
                    "catalog_key": key, "catalog_key_offset": key_offset,
                    "internal_id": runtime_root + group + "\\" + name,
                    "internal_id_offset": None, "physical_bundle_name": name,
                    "physical_relative_path": relative_path,
                    "internal_id_synthesized_from_group": True,
                    "internal_id_linked_by_digest": True,
                    "content_digest_hex": key.rsplit("_", 1)[-1][:-7],
                    "dependency_hash": None, "dependency_hash_offset": None,
                    "primary_key": None, "provider": None,
                    "field_resolution": {
                        "catalog_key": "length-prefixed hashed bundle key at recorded offset",
                        "internal_id": "full directory from the group's 1990-2010 locator + adjacent three-key block order",
                        "content_digest_hex": "32-hex suffix of the exact catalog key",
                        "dependency_hash": "not resolved from the split pointer table",
                        "primary_key": "not independently identified in the binary object graph",
                        "provider": "catalog-wide provider candidates only",
                    },
                })
                known_paths.add(relative_path)
    return records


def _string_tokens(data: bytes) -> list[dict[str, Any]]:
    """Collect printable ASCII strings with an exactly matching u32 length."""
    out: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for m in ASCII_RE.finditer(data):
        start = m.start()
        if start < 4 or _u32(data, start - 4) != len(m.group()):
            continue
        text = m.group().decode("ascii")
        if (start, text) not in seen:
            out.append({"offset": start, "value": text})
            seen.add((start, text))
    return out


def parse_catalog(data: bytes, *, name: str = "catalog") -> dict[str, Any]:
    """Parse the observed Addressables v2 header, directory and bundle strings."""
    if len(data) < 12 or data[:4] != MAGIC:
        raise CatalogError(f"{name}: unexpected magic or truncated header")
    version = _u32(data, 4)
    if version != VERSION:
        raise CatalogError(f"{name}: unsupported catalog version {version}")
    section_count = _u32(data, 8)
    if section_count != 36:
        raise CatalogError(f"{name}: expected observed 36-entry offset directory, got {section_count}")
    table_end = 12 + 4 * section_count
    if table_end > len(data):
        raise CatalogError(f"{name}: truncated offset directory")
    offsets = list(struct.unpack_from(f"<{section_count}I", data, 12))
    if any(off < table_end or off >= len(data) for off in offsets):
        raise CatalogError(f"{name}: directory target outside file")
    records = _bundle_records(data)
    tokens = _string_tokens(data)
    return {
        "name": name,
        "byte_length": len(data),
        "magic_hex": data[:4].hex(),
        "version": version,
        "directory_offset": 12,
        "directory_entry_count": section_count,
        "directory_entries": [{"index": i, "offset": off,
                               "leading_hex": data[off:off + 16].hex()}
                              for i, off in enumerate(offsets)],
        "provider_classes": _provider_inventory(data),
        "bundle_record_count": len(records),
        "bundle_records": records,
        "length_prefixed_ascii_string_count": len(tokens),
        "length_prefixed_ascii_strings": tokens,
        "parser_scope": (
            "Header/directory and bundle string tuples are structurally parsed. "
            "The complete Unity ResourceLocation object graph (including per-entry "
            "primary-key/provider indices and all asset-to-bundle edges) is not decoded."
        ),
    }


def inventory_physical_bundles(streaming_assets, catalog_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Match installed .bundle files to their exact catalog internal-id basenames."""
    from pathlib import Path

    streaming_assets = Path(streaming_assets)
    by_name: dict[str, list[dict[str, Any]]] = {}
    by_path: dict[str, list[dict[str, Any]]] = {}
    for cat in catalog_results:
        for rec in cat["bundle_records"]:
            rec["_catalog_name"] = cat["name"]
            by_name.setdefault(rec["physical_bundle_name"].casefold(), []).append(rec)
            if rec.get("physical_relative_path"):
                by_path.setdefault(rec["physical_relative_path"].casefold(), []).append(rec)
    files = sorted(streaming_assets.rglob("*.bundle"), key=lambda p: p.as_posix().casefold())
    rows = []
    matched = 0
    for path in files:
        rel = path.relative_to(streaming_assets).as_posix()
        refs = by_path.get(rel.casefold(), [])
        matched += bool(refs)
        categories = classify_bundle(path.name)
        rows.append({
            "relative_path": rel,
            "file_name": path.name,
            "size": path.stat().st_size,
            "catalog_matches": [
                {"catalog": rec["_catalog_name"], "catalog_key": rec["catalog_key"],
                 "internal_id": rec["internal_id"], "content_digest_hex": rec["content_digest_hex"],
                 "dependency_hash": rec["dependency_hash"], "primary_key": rec["primary_key"],
                 "provider": rec["provider"],
                 "internal_id_synthesized_from_group": rec["internal_id_synthesized_from_group"]}
                for rec in refs
            ],
            "category": categories,
        })
    return {
        "bundle_file_count": len(files),
        "catalog_matched_file_count": matched,
        "unmatched_file_count": len(files) - matched,
        "category_counts": dict(Counter(row["category"][0] for row in rows)),
        "files": rows,
    }


def classify_bundle(filename: str) -> list[str]:
    """Conservative filename/path category tags (not Unity type inference)."""
    n = filename.casefold()
    groups = []
    rules = [
        ("UI", ("ui-", "ui_", "interface", "visualtree", "font", "icon")),
        ("Skin/USS/UXML", ("skin", "style", "uss", "uxml", "visualtree", "visual-tree")),
        ("Stadium", ("stadium", "pitch", "stands", "seats")),
        ("Kit", ("kit", "shirt", "shorts", "sleeves", "boots")),
        ("Audio", ("audio", "sound", "music", "voice", "ambience")),
        ("Animation", ("animation", "anim", "motion", "tacticalanimations")),
        ("3D Mesh/Characters", ("3d", "mesh", "characters", "models", "props")),
        ("Portraits/Players", ("portrait", "players-", "player_", "face")),
        ("Video", ("video", "movie", "cutscene")),
        ("Graphics/Textures", ("texture", "material", "shader", "vfx", "sprite", "graphic")),
    ]
    for label, needles in rules:
        if any(x in n for x in needles):
            groups.append(label)
    return groups or ["Other/uncategorized"]
