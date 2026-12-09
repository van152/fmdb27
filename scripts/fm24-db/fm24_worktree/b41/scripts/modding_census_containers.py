#!/usr/bin/env python3
"""Read-only FM24 installed-data and save-member container census.

The game data tree is scanned by file prefix only, then its .fmf archives are
tried with the existing editor-AFE crypto reader and resource-FMF reader. The
existing save reader is imported and its parse/validate APIs are used without
calling its writing CLI. Reports are written only beneath this workspace.
"""
from __future__ import annotations

import collections
import hashlib
import io
import json
import struct
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools" / "python"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import zstandard as zstd
import modding_decode_dbc as dbc_reader
import modding_editor_fmf_crypto as fmf_crypto
import modding_read_fmf as resource_fmf
import modding_read_save as save_reader

GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DEFAULT_DATA = GAME / "data"
DEFAULT_SAVE = ROOT / "reports" / "save_decode" / "samples" / "1 1-大连人.fm"
DEFAULT_REPORT_DIR = ROOT / "reports" / "qa"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def within_workspace(path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f"report output must remain inside workspace {ROOT}: {resolved}")
    return resolved


def relative_to_data(path: Path, data_root: Path) -> str:
    try:
        return path.relative_to(data_root).as_posix()
    except ValueError:
        return path.as_posix()


def is_fmf_save(path: Path, prefix: bytes) -> bool:
    if prefix[:9] != FMF_MAGIC or len(prefix) < 26 or prefix[25] != 3:
        return False
    try:
        with path.open("rb") as handle:
            handle.seek(9)
            toc_field = struct.unpack("<Q", handle.read(8))[0]
            toc = 9 + toc_field
            if toc < 26 or toc + 9 > path.stat().st_size:
                return False
            handle.seek(toc)
            return handle.read(9) == FMF_MAGIC
    except (OSError, struct.error):
        return False


def magic_category(path: Path, prefix: bytes) -> str:
    first = prefix[:9]
    if len(first) >= 6 and first[2:6] == b"fmf.":
        return "fmf.(save)" if is_fmf_save(path, prefix) else "fmf."
    if len(first) >= 6 and first[2:6] == b"afe.":
        return "afe."
    if len(first) >= 6 and first[2:6] == b"cbd.":
        return "cbd."
    if len(first) >= 6 and first[2:6] == b"tad.":
        return "tad."
    if len(first) >= 6 and first[2:6] == b"tmc.":
        return "tmc."
    return "其他未知魔数"


def scan_data(data_root: Path) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, list[dict[str, Any]]]]:
    if not data_root.is_dir():
        raise FileNotFoundError(f"game data directory not found: {data_root}")
    files: list[dict[str, Any]] = []
    counts: collections.Counter[str] = collections.Counter()
    unknown: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    candidates = sorted((p for p in data_root.rglob("*") if p.is_file()),
                        key=lambda p: p.as_posix().casefold())
    for path in candidates:
        try:
            with path.open("rb") as handle:
                prefix = handle.read(24)
            size = path.stat().st_size
            category = magic_category(path, prefix)
            row = {
                "path": relative_to_data(path, data_root),
                "size": size,
                "extension": path.suffix.lower(),
                "magic_category": category,
                "first_24_bytes_hex": prefix.hex(),
                "first_9_bytes_hex": prefix[:9].hex(),
            }
            files.append(row)
            counts[category] += 1
            if category == "其他未知魔数":
                unknown[prefix[:9].hex() or "<empty>"].append(row)
        except OSError as exc:
            row = {"path": relative_to_data(path, data_root), "error": f"{type(exc).__name__}: {exc}"}
            files.append(row)
            counts["读取失败"] += 1
    for category in ("fmf.", "fmf.(save)", "afe.", "cbd.", "tad.", "tmc.", "其他未知魔数", "读取失败"):
        counts.setdefault(category, 0)
    return files, dict(sorted(counts.items())), dict(sorted(unknown.items()))


def inspect_chunked_afe(path: Path) -> dict[str, Any]:
    """Read the AFE variant whose trailing directory and members use block zstd."""
    length = path.stat().st_size
    with path.open("rb") as handle:
        header = handle.read(26)
        if header[:9] != fmf_crypto.AFE_MAGIC:
            raise ValueError(f"not an AFE container: {header[:9].hex()}")
        toc = 9 + struct.unpack_from("<Q", header, 9)[0]
        data_base = 9 + struct.unpack_from("<Q", header, 17)[0]
        if not (26 <= data_base <= toc < length):
            raise ValueError(f"invalid AFE offsets: base={data_base}, toc={toc}, size={length}")
        handle.seek(toc)
        if handle.read(9) != fmf_crypto.DIRECTORY_MAGIC:
            raise ValueError("missing fmf. marker after AFE data region")
        directory = resource_fmf.read_blocks(handle, toc + 9, length - toc - 9)
        reader = resource_fmf.DirectoryReader(directory)
        reader.directory()
        if reader.pos != len(directory):
            raise ValueError(f"unparsed directory bytes: {len(directory) - reader.pos}")
        entries = []
        for item in reader.entries:
            start = data_base + int(item["offset"])
            end = start + int(item["packed_size"])
            if start < data_base or end > toc or end < start or item["packed_size"] < 40:
                raise ValueError(f"invalid encrypted member bounds: {item['path']}")
            handle.seek(start)
            packed = handle.read(item["packed_size"])
            envelope, body = packed[:40], packed[40:]
            clear = fmf_crypto.decrypt_body(envelope, body)
            with io.BytesIO(clear) as member_stream:
                plaintext = resource_fmf.read_blocks(member_stream, 0, len(clear), item["size"])
            fmf_crypto.verify_plaintext(item["path"], plaintext)
            entries.append({"path": item["path"], "packed_size": item["packed_size"],
                            "size": item["size"], "decrypted_size": len(plaintext),
                            "decrypted_sha256": sha256(plaintext),
                            "first_16_bytes_hex": plaintext[:16].hex()})
        return {"file_size": length, "data_base": data_base, "toc_offset": toc,
                "directory_size": len(directory), "entry_count": len(entries), "members": entries}


def try_official_fmf_archives(data_root: Path, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = sorted((p for p in data_root.rglob("*") if p.is_file() and p.suffix.lower() == ".fmf"),
                        key=lambda p: p.as_posix().casefold())
    results: list[dict[str, Any]] = []
    for path in candidates:
        with path.open("rb") as handle:
            short_prefix = handle.read(9)
        entry: dict[str, Any] = {
            "path": relative_to_data(path, data_root),
            "size": path.stat().st_size,
            "prefix_hex": short_prefix.hex(),
            "crypto_trial": None,
            "archive_classification": None,
        }
        try:
            parsed = fmf_crypto.parse_archive(path)
            decrypted: list[dict[str, Any]] = []
            db_changes: list[dict[str, Any]] = []
            for item, envelope, body in parsed["entries"]:
                clear = fmf_crypto.decrypt_body(envelope, body)
                fmf_crypto.verify_plaintext(item["path"], clear)
                info: dict[str, Any] = {"path": item["path"], "decrypted_size": len(clear),
                                        "decrypted_sha256": sha256(clear),
                                        "first_16_bytes_hex": clear[:16].hex()}
                if clear[2:6] == b"cbd." and len(clear) >= 9:
                    frame, payload = dbc_frame_payload(clear)
                    info["dbc_mode"] = clear[8]
                    info["zstd_frame_size"] = len(frame)
                    info["zstd_frame_sha256"] = sha256(frame)
                    info["payload_magic"] = payload[4:8].decode("latin-1", errors="replace") if len(payload) >= 8 else ""
                    if payload[4:8] == b"chcd":
                        decoded, _ = dbc_reader.parse_payload(payload, item["path"])
                        db_changes.append({"member": item["path"],
                                           "record_count": decoded["db_changes_table"]["record_count"],
                                           "payload_size": len(payload),
                                           "payload_sha256": sha256(payload)})
                decrypted.append(info)
            entry.update({
                "crypto_trial": "AFE parse/decryption succeeded; per-entry key/IV used",
                "archive_classification": "encrypted editor-data AFE archive",
                "archive_entry_count": parsed["entry_count"],
                "data_base": parsed["data_base"],
                "toc_offset": parsed["toc_offset"],
                "directory_size": parsed["directory_size"],
                "decrypted_members": decrypted,
                "db_changes_corpora": db_changes,
                "has_db_changes_corpus": bool(db_changes),
            })
        except Exception as crypto_exc:
            entry["crypto_trial"] = f"editor-AFE primary parser: {type(crypto_exc).__name__}: {crypto_exc}"
            if short_prefix == fmf_crypto.AFE_MAGIC:
                try:
                    fallback = inspect_chunked_afe(path)
                    entry.update({
                        "crypto_trial": ("primary AFE parser did not recognize block-framed directory; "
                                         "per-entry envelope decryption and block-zstd decode succeeded"),
                        "archive_classification": "encrypted AFE resource package (block-zstd variant)",
                        "resource_entry_count": fallback["entry_count"],
                        "data_base": fallback["data_base"],
                        "toc_offset": fallback["toc_offset"],
                        "directory_size": fallback["directory_size"],
                        "has_db_changes_corpus": False,
                        "decrypted_members": fallback["members"],
                    })
                    results.append(entry)
                    continue
                except Exception as fallback_exc:
                    entry["afe_block_variant_error"] = f"{type(fallback_exc).__name__}: {fallback_exc}"
            try:
                inspected = resource_fmf.inspect(path, extract=False)
                entry.update({
                    "archive_classification": "unencrypted resource-FMF package",
                    "resource_entry_count": inspected["entry_count"],
                    "directory_size": inspected["directory_size"],
                    "file_extensions": dict(sorted(inspected["extensions"].items())),
                    "has_db_changes_corpus": False,
                    "resource_member_samples": [e["path"] for e in inspected["entries"][:8]],
                })
            except Exception as resource_exc:
                entry["archive_classification"] = "unknown/unsupported .fmf container"
                entry["resource_parse_error"] = f"{type(resource_exc).__name__}: {resource_exc}"
        results.append(entry)
    return results


def dbc_frame_payload(blob: bytes) -> tuple[bytes, bytes]:
    if len(blob) < 9 or blob[2:6] != b"cbd.":
        raise ValueError(f"not a cbd. member: {blob[:16].hex()}")
    mode = blob[8]
    if mode == 0:
        frame = blob[9:]
    elif mode == 1:
        if len(blob) < 49:
            raise ValueError("truncated DBC AES envelope")
        envelope = blob[9:49]
        key_size, iv_size = struct.unpack_from("<II", envelope)
        if (key_size, iv_size) != (16, 16):
            raise ValueError("unsupported DBC AES envelope")
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        dec = Cipher(algorithms.AES(envelope[8:24]), modes.CTR(envelope[24:40])).decryptor()
        clear = dec.update(blob[49:]) + dec.finalize()
        if clear.startswith(ZSTD_MAGIC):
            frame = clear
        elif clear[4:8] == ZSTD_MAGIC:
            frame = clear[4:]
        else:
            raise ValueError(f"no internal zstd frame: {clear[:12].hex()}")
    else:
        raise ValueError(f"unsupported DBC mode {mode}")
    return frame, dbc_reader.zstd_decompress(frame)


def sample_member_names(entries: list[dict[str, Any]]) -> list[str]:
    by_path = {item["path"]: item for item in entries}
    picked: list[str] = []

    def add(path: str) -> None:
        if path in by_path and path not in picked:
            picked.append(path)

    exact_names = {
        "game_db.dat", "memory_pools.dat", "game_info.dat", "save_game_summary.dat",
        "humans.dat", "person_db_changes.cmt",
    }
    for entry in entries:
        if PurePosixPath(entry["path"]).name.lower() in exact_names:
            add(entry["path"])
    terms = ("language", "lang", "translation", "cache", "pool", "history", "hist", "person_db_changes")
    for term in terms:
        matches = [item for item in entries if term in item["path"].lower()]
        if matches:
            matches.sort(key=lambda item: (item["size"], item["path"].casefold()))
            for item in matches[:2]:
                add(item["path"])
    ordered = sorted(entries, key=lambda item: (item["size"], item["path"].casefold()))
    if ordered:
        for fraction in (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
            add(ordered[round(fraction * (len(ordered) - 1))]["path"])
    return picked


def classify_member_sample(path: str, clear: bytes) -> tuple[str, str]:
    name = PurePosixPath(path).name.lower()
    prefix = clear[:16]
    if any(token in name for token in ("language", "lang_", "translation", "locale", "localisation", "localization")):
        kind = "语言"
    elif any(token in name for token in ("memory_pool", "cache", "pool")):
        kind = "缓存"
    elif any(token in name for token in ("game_db", "table_", "person_db_changes", "db_changes", "database")):
        kind = "数据库"
    elif any(token in name for token in ("game_info", "summary", "humans", "hist", "config", "meta", "manifest")):
        kind = "元数据"
    else:
        kind = "未知"
    if clear[2:6] in (b"tad.", b"tmc."):
        content = clear[2:6].decode("ascii") + f" v{struct.unpack_from('<H', clear, 6)[0]}"
    elif clear[:4] == b"\x28\xb5\x2f\xfd":
        content = "Zstandard frame nested in member"
    else:
        content = "prefix " + prefix.hex()
    return kind, content


def census_save(save_path: Path) -> dict[str, Any]:
    if not save_path.is_file():
        raise FileNotFoundError(f"save sample not found: {save_path}")
    # Read-only APIs from the existing module; deliberately do not call its CLI,
    # ensure_save_copy(), extract_member(), or any function that writes files.
    parsed = save_reader.parse_save(save_path)
    validation = save_reader.validate_all_members(save_path, parsed)
    validation_by_path = {item["path"]: item for item in validation["members"]}
    entries = parsed["entries"]
    members: list[dict[str, Any]] = []
    for item in entries:
        result = validation_by_path[item["path"]]
        checksum_flag = bool(result["has_checksum"])
        members.append({
            "path": item["path"],
            "size": int(item["size"]),
            "packed_size": int(item["packed_size"]),
            "relative_offset": int(item["offset"]),
            "frame_content_size": result["frame_content_size"],
            "window_size": result["window_size"],
            "dictionary_id": result["dict_id"],
            "zstd_has_checksum": checksum_flag,
            "checksum_status": "verified" if checksum_flag else "no checksum flag; frame decompression/size verified",
            "decompressed_size": result["decoded_size"],
            "decompressed_sha256": result["decoded_sha256"],
        })
    sample_names = sample_member_names(entries)
    sample_by_path = {item["path"]: item for item in entries}
    save_bytes = save_path.read_bytes()
    samples: list[dict[str, Any]] = []
    for name in sample_names:
        item = sample_by_path[name]
        start = int(item["absolute_offset"])
        frame = save_bytes[start:start + int(item["packed_size"])]
        clear = save_reader.decompress_frame(frame, int(item["size"]))
        kind, content = classify_member_sample(name, clear)
        samples.append({
            "path": name,
            "size": len(clear),
            "packed_size": len(frame),
            "classification": kind,
            "content_signature": content,
            "prefix_32_hex": clear[:32].hex(),
            "sha256": sha256(clear),
            "zstd_has_checksum": validation_by_path[name]["has_checksum"],
        })
    extension_counts = collections.Counter(PurePosixPath(item["path"]).suffix.lower() for item in members)
    category_counts = collections.Counter(item["classification"] for item in samples)
    for category in ("数据库", "缓存", "元数据", "语言", "未知"):
        category_counts.setdefault(category, 0)
    checksum_count = sum(bool(item["zstd_has_checksum"]) for item in members)
    return {
        "source": str(save_path),
        "file_size": parsed["file_size"],
        "sha256": parsed["sha256"],
        "directory_member_count": parsed["directory_entry_count"],
        "fully_decompressed_member_count": validation["decompressed_member_count"],
        "verified_zstd_checksum_frames": checksum_count,
        "frames_without_checksum_flag": len(members) - checksum_count,
        "total_decoded_bytes": validation["total_decoded_bytes"],
        "extension_counts": dict(sorted(extension_counts.items())),
        "sample_classification_counts": dict(sorted(category_counts.items())),
        "sampled_decompressed_members": samples,
        "members": members,
    }


def render_markdown(data_root: Path, inventory: list[dict[str, Any]], counts: dict[str, int],
                    unknown_groups: dict[str, list[dict[str, Any]]], fmf_results: list[dict[str, Any]],
                    save: dict[str, Any]) -> str:
    fmf_rows = []
    for row in fmf_results:
        corpora = ", ".join(f"{x['member']} ({x['record_count']:,} rows)" for x in row.get("db_changes_corpora", [])) or "—"
        if row.get("archive_classification") == "unencrypted resource-FMF package":
            content = f"resource package; {row.get('resource_entry_count', '?')} members"
        else:
            content = corpora if corpora != "—" else str(row.get("archive_classification"))
        fmf_rows.append(f"| `{row['path']}` | {row['size']:,} | {row.get('crypto_trial', '')} | {content} |")

    magic_rows = "\n".join(f"| `{name}` | {count:,} |" for name, count in counts.items())
    unknown_lines: list[str] = []
    for prefix_hex, group in unknown_groups.items():
        sample_paths = ", ".join(f"`{item['path']}`" for item in group[:8])
        if len(group) > 8:
            sample_paths += f" …（另 {len(group) - 8} 个，完整列表见 JSON）"
        unknown_lines.append(f"| `{prefix_hex}` | {len(group):,} | {sample_paths} |")
    if not unknown_lines:
        unknown_lines.append("| — | 0 | — |")

    member_rows = []
    for item in save["members"]:
        member_rows.append("| `{}` | {:,} | {:,} | {} |".format(
            item["path"], item["size"], item["packed_size"], item["checksum_status"]))
    sample_rows = []
    for item in save["sampled_decompressed_members"]:
        sample_rows.append("| `{}` | {} | {:,} | `{}` | {} |".format(
            item["path"], item["classification"], item["size"], item["prefix_32_hex"], item["content_signature"]))

    archive_note = []
    for row in fmf_results:
        if row.get("has_db_changes_corpus"):
            archive_note.append(f"- 含 `chcd/db_changes`：`{row['path']}`；" + ", ".join(
                f"`{db['member']}` {db['record_count']:,} records" for db in row["db_changes_corpora"]) + ".")
        elif row.get("archive_classification") == "unencrypted resource-FMF package":
            archive_note.append(f"- 资源包：`{row['path']}`（{row['resource_entry_count']:,} 个目录成员；编辑器 AFE 解密试探不适用）。")
        elif row.get("archive_classification") == "encrypted AFE resource package (block-zstd variant)":
            archive_note.append(f"- 加密 AFE 资源包：`{row['path']}`（{row['resource_entry_count']:,} 个成员；目录/成员为 block-zstd 变体，已用 per-entry key/IV 解密并验证，不含 `chcd/db_changes`）。")
        else:
            archive_note.append(f"- 未能定性：`{row['path']}` — {row.get('resource_parse_error', row.get('crypto_trial', 'unknown'))}.")

    return f"""# FM24 容器与存档成员普查

## 范围与只读说明

- 游戏目录：`{data_root}`，递归枚举普通文件；每个文件读取前 24 bytes 并按魔数归类。覆盖 **{len(inventory):,} 个文件**。没有启动游戏、没有写游戏目录。
- 官方 `.fmf`：对 data/ 内每个扩展名为 `.fmf` 的文件，先调用 `modding_editor_fmf_crypto.py` 中只读解析/解密 API 尝试 AFE；非 AFE 用只读 resource-FMF parser 读取目录。`game/ads.fmf` 的 block-zstd AFE 变体另以内存方式解密/解块验证；均不提取到磁盘。
- 存档：`{save['source']}`（workspace 中既有样本），调用 `modding_read_save.parse_save()` 与 `validate_all_members()`；不调用其拷贝/提取/写索引 CLI。用户 Documents 全程只读。
- 完整逐文件数据清单与完整 1,092 成员记录：`reports/qa/CONTAINER_CENSUS.json`。此 JSON 是逐项文件名、大小、魔数 / 成员 checksum 状态的完整清单。

## data/ 文件魔数分类

| 类别 | 文件数 |
|---|---:|
{magic_rows}

其中 `.fmf` 扩展名文件 **{len(fmf_results)}** 个，逐个试探结果如下。分类以文件内容魔数/目录解析为准，不以扩展名单独推断。

| 官方 FMF 相对路径 | 大小 | editor-AFE 解密试探 | 内容判断 |
|---|---:|---|---|
{chr(10).join(fmf_rows)}

### 官方 FMF 归类结论

{chr(10).join(archive_note)}

未知魔数按首 9 bytes 分组（全部路径均在配套 JSON `unknown_magic_groups` 下，不以扩展名猜测）：

| 首 9 bytes | 文件数 | 路径示例 |
|---|---:|---|
{chr(10).join(unknown_lines)}

扫描覆盖校验：磁数分类文件数之和 `{sum(counts.values()):,}`，枚举文件数 `{len(inventory):,}`。完整的 **{len(inventory):,} 条**逐文件路径、大小、扩展名、首 9/24 bytes 见 JSON `data_files`。

## 大连人存档成员

目录项数 **{save['directory_member_count']:,}**；实际解压并校验 **{save['fully_decompressed_member_count']:,}/{save['directory_member_count']:,}**。扩展名统计：`{json.dumps(save['extension_counts'], ensure_ascii=False)}`。所有帧解压输出长度与 TOC size 相等；带 Zstd checksum flag 的 {save['verified_zstd_checksum_frames']:,} 帧均通过 zstandard 解压器的 checksum 校验；无 flag {save['frames_without_checksum_flag']:,} 帧（若有）仅记录解压/长度验证，不声称 checksum 验证。所有成员 SHA-256 写入 JSON。

### 抽样解压定性

按名称签名与解压内容前缀定性；这是抽样，而非未验证成员。分类计数：`{json.dumps(save['sample_classification_counts'], ensure_ascii=False)}`。成员路径中没有 `language/lang/translation/locale` 命名项，本次抽样没有语言类证据（不把未识别内容推断成语言数据）。`tad.` / `tmc.` 只作为格式家族证据，不等同于表结构已完整解析。

| 成员 | 类别 | 解压大小 | 前 32 bytes | 识别线索 |
|---|---|---:|---|---|
{chr(10).join(sample_rows)}

### 全部成员逐项清单

下表对每个目录成员列出路径、解压尺寸、压缩 frame 尺寸与 checksum 状态。`verified` 表示帧 checksum flag 开启且本次完整解压成功（库执行校验）；不表示有数字签名。

| 成员路径 | 解压大小 | Zstd frame 大小 | checksum 状态 |
|---|---:|---:|---|
{chr(10).join(member_rows)}

## 复跑

```powershell
python -I scripts\\modding_census_containers.py
```

脚本名：`scripts/modding_census_containers.py`。脚本不调用任何游戏进程或写源目录。
"""


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Read-only FM24 data/save container census")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    args = parser.parse_args()
    report_dir = within_workspace(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    data_root = args.data_root.resolve()
    save_path = args.save.resolve()

    inventory, counts, unknown_groups = scan_data(data_root)
    fmf_results = try_official_fmf_archives(data_root, inventory)
    save = census_save(save_path)
    evidence = {
        "game_data_root": str(data_root),
        "data_file_count": len(inventory),
        "magic_category_counts": counts,
        "unknown_magic_groups": unknown_groups,
        "data_files": inventory,
        "official_fmf_count": len(fmf_results),
        "official_fmf_trials": fmf_results,
        "save_census": save,
        "tool_usage": {
            "editor_crypto": "imported; parse_archive/decrypt_body/verify_plaintext called read-only",
            "resource_fmf": "imported; inspect(extract=False) called read-only",
            "modding_read_save": "imported; parse_save and validate_all_members called; no extraction or CLI output functions called",
        },
    }
    json_path = report_dir / "CONTAINER_CENSUS.json"
    json_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown = render_markdown(data_root, inventory, counts, unknown_groups, fmf_results, save)
    (report_dir / "CONTAINER_CENSUS.md").write_text(markdown, encoding="utf-8")
    print(f"Scanned {len(inventory)} data files; {len(fmf_results)} .fmf archives; "
          f"{save['directory_member_count']} save members.")
    print(f"WROTE {report_dir / 'CONTAINER_CENSUS.md'}")
    print(f"WROTE {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
