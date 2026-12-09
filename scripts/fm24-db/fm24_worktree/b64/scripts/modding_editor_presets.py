#!/usr/bin/env python3
"""Read-only extractor/analyser for FM24 data/sicomps/comps.dbc.

The DBC v4/mode2 wrapper embeds a resource-FMF archive at byte offset 8.
Input archives are never modified. Extracted members and JSON indexes are
written only below reports/editor_presets/.
Run with: python -I scripts/modding_editor_presets.py
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DEFAULT_DBC = GAME / "data" / "sicomps" / "comps.dbc"
DEFAULT_TXT = GAME / "data" / "sicomps" / "comps.txt"
OUT = ROOT / "reports" / "editor_presets"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
MAX_DIRECTORY_STRING = 4096
MAX_ITEMS = 100000
MAX_ENTRY = 256 * 1024 * 1024

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(ROOT / "tools" / "python"))
import zstandard as zstd  # noqa: E402


class DirectoryReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.entries: list[dict] = []

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise ValueError("truncated FMF directory")
        result = self.data[self.pos:self.pos + n]
        self.pos += n
        return result

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def string(self) -> str:
        length = self.u32()
        if length > MAX_DIRECTORY_STRING:
            raise ValueError(f"implausible directory string length {length}")
        return self.take(length).decode("utf-8")

    def directory(self, parent: PurePosixPath = PurePosixPath(), depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("excessive directory nesting")
        folder_name = self.string()
        folder = parent / folder_name if folder_name else parent
        count = self.u32()
        if count > MAX_ITEMS or len(self.entries) + count > MAX_ITEMS:
            raise ValueError("excessive FMF file count")
        for _ in range(count):
            name, ext = self.string(), self.string()
            offset, packed, size, time1, time2 = struct.unpack("<5Q", self.take(40))
            member = folder / (name + ext)
            self.entries.append({
                "path": str(member), "offset": offset, "packed_size": packed,
                "size": size, "time_fields": [time1, time2],
            })
        folder_count = self.u32()
        if folder_count > MAX_ITEMS:
            raise ValueError("excessive FMF folder count")
        for _ in range(folder_count):
            self.directory(folder, depth + 1)


def read_blocks(data: bytes, start: int, packed: int, expected_size: int | None = None) -> bytes:
    end = start + packed
    if start < 0 or end > len(data):
        raise ValueError("FMF member exceeds embedded archive")
    pos = start
    parts: list[bytes] = []
    total = 0
    while pos < end:
        if end - pos < 4:
            raise ValueError("truncated compressed-block length")
        block_size = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if block_size == 0 or block_size > end - pos:
            raise ValueError("invalid compressed block length")
        frame = data[pos:pos + block_size]
        pos += block_size
        frame_size = zstd.frame_content_size(frame)
        if frame_size == zstd.CONTENTSIZE_ERROR:
            raise ValueError("invalid Zstandard frame")
        if frame_size >= 0 and (frame_size > MAX_ENTRY or total + frame_size > MAX_ENTRY):
            raise ValueError("decoded member exceeds research safety limit")
        raw = zstd.ZstdDecompressor().decompress(frame, max_output_size=MAX_ENTRY)
        if frame_size >= 0 and len(raw) != frame_size:
            raise ValueError("Zstandard decoded-size mismatch")
        if total + len(raw) > MAX_ENTRY:
            raise ValueError("decoded member exceeds research safety limit")
        parts.append(raw)
        total += len(raw)
    result = b"".join(parts)
    if expected_size is not None and len(result) != expected_size:
        raise ValueError(f"member size mismatch: expected {expected_size}, got {len(result)}")
    return result


def read_member(data: bytes, start: int, packed: int, expected_size: int) -> bytes:
    end = start + packed
    if start < 0 or end > len(data):
        raise ValueError("FMF member exceeds embedded archive")
    blob = data[start:end]
    if blob.startswith(bytes.fromhex("28 b5 2f fd")):
        frame_size = zstd.frame_content_size(blob)
        if frame_size == zstd.CONTENTSIZE_ERROR or (frame_size >= 0 and frame_size > MAX_ENTRY):
            raise ValueError("invalid/oversized direct-Zstd member")
        raw = zstd.ZstdDecompressor().decompress(blob, max_output_size=MAX_ENTRY)
        if len(raw) != expected_size or (frame_size >= 0 and len(raw) != frame_size):
            raise ValueError("direct-Zstd member size mismatch")
        return raw
    return read_blocks(data, start, packed, expected_size)


def parse_embedded_fmf(dbc: bytes, archive_start: int = 8) -> tuple[dict, DirectoryReader]:
    if len(dbc) < archive_start + 26 or dbc[archive_start:archive_start + 9] != FMF_MAGIC:
        raise ValueError("missing embedded resource-FMF header at DBC offset 8")
    toc_rel, base_rel = struct.unpack_from("<2Q", dbc, archive_start + 9)
    toc = archive_start + 9 + toc_rel
    base = archive_start + 9 + base_rel
    if not (archive_start + 26 <= base <= toc < len(dbc)):
        raise ValueError(f"embedded FMF offsets outside DBC: base={base}, toc={toc}, len={len(dbc)}")
    if dbc[toc:toc + 9] != FMF_MAGIC:
        raise ValueError("embedded FMF has no secondary directory signature")
    directory_blob = dbc[toc + 9:]
    # The embedded comps archive stores its directory as a direct Zstd frame;
    # normal resource FMFs commonly use the u32-length-prefixed block form.
    if directory_blob.startswith(bytes.fromhex("28 b5 2f fd")):
        decoded_size = zstd.frame_content_size(directory_blob)
        if decoded_size == zstd.CONTENTSIZE_ERROR or decoded_size > MAX_ENTRY:
            raise ValueError("invalid/oversized direct-Zstd directory")
        raw_directory = zstd.ZstdDecompressor().decompress(
            directory_blob, max_output_size=MAX_ENTRY)
        if decoded_size >= 0 and len(raw_directory) != decoded_size:
            raise ValueError("direct-Zstd directory size mismatch")
    else:
        raw_directory = read_blocks(dbc, toc + 9, len(dbc) - toc - 9)
    reader = DirectoryReader(raw_directory)
    reader.directory()
    if reader.pos != len(raw_directory):
        raise ValueError(f"unparsed directory trailer ({len(raw_directory) - reader.pos} bytes)")
    seen: set[str] = set()
    for entry in reader.entries:
        rel = PurePosixPath(entry["path"])
        if rel.is_absolute() or ".." in rel.parts or not rel.parts:
            raise ValueError(f"unsafe archive path: {entry['path']!r}")
        if entry["path"] in seen:
            raise ValueError(f"duplicate archive member path: {entry['path']}")
        seen.add(entry["path"])
        if entry["size"] > MAX_ENTRY or base + entry["offset"] + entry["packed_size"] > toc:
            raise ValueError(f"member outside FMF data area: {entry['path']}")
    return {
        "archive_start": archive_start, "base_offset": base, "toc_offset": toc,
        "directory_offset": toc + 9, "directory_size": len(raw_directory),
    }, reader


def parse_comps_txt(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    pattern = re.compile(r"^(.*?)\((\d+)\),(\d+)\s*$")
    with path.open("r", encoding="utf-8-sig", errors="replace") as stream:
        for line_no, line in enumerate(stream, 1):
            match = pattern.match(line.rstrip("\r\n"))
            if match:
                rows.append({"name": match.group(1), "branch": int(match.group(2)),
                             "listed_count": int(match.group(3)), "line": line_no})
            elif line.strip():
                rows.append({"raw": line.rstrip("\r\n"), "line": line_no})
    return rows


def load_schema_codes() -> set[str]:
    path = ROOT / "reports" / "editor_schema" / "master.json"
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {code for code in data.get("field_codes", {})
            if len(code) == 4 and code.isascii() and
            all(ch.isalnum() or ch == "+" for ch in code)}


def correlate_comps_txt(member_path: str, rows_by_key: dict) -> dict | None:
    name = PurePosixPath(member_path).stem
    for prefix in ("comp_", "nation_", "continent_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    try:
        short_name, branch_text = name.rsplit("_", 1)
        return rows_by_key.get((short_name, int(branch_text)))
    except (ValueError, TypeError):
        return None


def describe_member(raw: bytes, path: str, schema_codes: set[str]) -> dict:
    suffix = PurePosixPath(path).suffix.lower()
    info: dict = {"extension": suffix, "decoded_size": len(raw),
                  "sha256": hashlib.sha256(raw).hexdigest(), "kind": "binary"}
    if len(raw) >= 9 and raw[:6] == b"\x03\x01cbd.":
        version, mode = struct.unpack_from("<HB", raw, 6)
        info.update({"kind": "dbc-binary", "dbc_header": {
            "signature": "03 01 cbd.", "version": version, "mode": mode,
            "header_hex": raw[:9].hex(" "), "body_prefix_hex": raw[9:33].hex(" ")}})
        hits = collections.Counter()
        for token in re.findall(rb"[A-Za-z0-9+]{4}", raw):
            code = token[::-1].decode("ascii", "ignore")
            if code in schema_codes:
                hits[code] += 1
        info["schema_field_code_candidates"] = [
            {"field_code": code, "occurrences": count}
            for code, count in hits.most_common(40)]
        info["schema_field_code_candidate_count"] = sum(hits.values())
        return info
    stripped = raw.lstrip(b"\xef\xbb\xbf\x00\t\r\n ")
    if suffix in (".xml", ".xmlc") or stripped.startswith(b"<"):
        try:
            text = raw.decode("utf-8-sig")
            root = ET.fromstring(text)
            tags = collections.Counter(elem.tag for elem in root.iter())
            info.update({"kind": "xml", "xml_root": root.tag,
                         "xml_elements": sum(tags.values()),
                         "xml_tag_counts": dict(sorted(tags.items()))})
            # Keep an exact, short snippet only; the raw member is also extracted.
            info["text_preview"] = text[:280]
            return info
        except (UnicodeDecodeError, ET.ParseError):
            pass
    try:
        text = raw.decode("utf-8-sig")
        if not any(ord(ch) < 9 or 13 < ord(ch) < 32 for ch in text):
            info.update({"kind": "utf8-text", "text_preview": text[:280]})
            return info
    except UnicodeDecodeError:
        pass
    strings = [m.decode("ascii", "replace") for m in re.findall(rb"[ -~]{8,}", raw)[:12]]
    if strings:
        info["printable_ascii_samples"] = strings
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_DBC)
    parser.add_argument("--comps-txt", type=Path, default=DEFAULT_TXT)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--no-extract", action="store_true", help="index and inspect without writing member files")
    args = parser.parse_args()
    out = args.out.resolve()
    args.out = out  # QA: relative --out crashed later uses; keep everything absolute
    if not out.is_relative_to(ROOT.resolve()):
        raise SystemExit("--out must be inside this workspace")
    args.out.mkdir(parents=True, exist_ok=True)
    dbc = args.source.read_bytes()
    if len(dbc) < 9 or dbc[:6] != b"\x03\x01cbd.":
        raise SystemExit("unsupported DBC wrapper signature")
    version, mode = struct.unpack_from("<HB", dbc, 6)
    if version != 4 or mode != 2:
        raise SystemExit(f"expected DBC version=4/mode=2, got {version}/{mode}")
    fmf, reader = parse_embedded_fmf(dbc)
    txt_rows = parse_comps_txt(args.comps_txt)
    txt_by_key = {(row.get("name"), row.get("branch")): row for row in txt_rows
                  if row.get("name") is not None and row.get("branch") is not None}
    schema_codes = load_schema_codes()

    member_root = args.out / "comps_fmf"
    if not args.no_extract:
        # This directory is exclusively this script's generated output.
        if member_root.exists():
            shutil.rmtree(member_root)
        member_root.mkdir(parents=True, exist_ok=True)

    extension_counts: collections.Counter = collections.Counter()
    kind_counts: collections.Counter = collections.Counter()
    dbc_header_counts: collections.Counter = collections.Counter()
    field_code_counts: collections.Counter = collections.Counter()
    members = []
    for entry in reader.entries:
        raw = read_member(dbc, fmf["base_offset"] + entry["offset"],
                          entry["packed_size"], entry["size"])
        analysis = describe_member(raw, entry["path"], schema_codes)
        extension_counts[analysis["extension"]] += 1
        kind_counts[analysis["kind"]] += 1
        if "dbc_header" in analysis:
            key = f"v{analysis['dbc_header']['version']}/mode{analysis['dbc_header']['mode']}"
            dbc_header_counts[key] += 1
            for hit in analysis.get("schema_field_code_candidates", []):
                field_code_counts[hit["field_code"]] += hit["occurrences"]
        row = {**entry, **analysis}
        txt_match = correlate_comps_txt(entry["path"], txt_by_key)
        if txt_match:
            row["comps_txt"] = txt_match
        if not args.no_extract:
            destination = member_root.joinpath(*PurePosixPath(entry["path"]).parts).resolve()
            if not destination.is_relative_to(member_root.resolve()):
                raise ValueError(f"unsafe destination for {entry['path']}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            row["output"] = destination.relative_to(ROOT).as_posix()
        members.append(row)

    report = {
        "source": str(args.source), "source_size": len(dbc),
        "source_sha256": hashlib.sha256(dbc).hexdigest(),
        "dbc_header": {"signature": "03 01 cbd.", "version": version, "mode": mode,
                        "embedded_fmf_offset": 8},
        "fmf": {**fmf, "signature": "02 01 fmf. 08 00 00",
                "member_count": len(members), "extracted": not args.no_extract},
        "comps_txt": {"source": str(args.comps_txt), "record_count": len(txt_rows),
                      "matching_member_records": sum("comps_txt" in x for x in members),
                      "records": txt_rows},
        "content_summary": {"extensions": dict(sorted(extension_counts.items())),
                            "kinds": dict(sorted(kind_counts.items())),
                            "dbc_header_variants": dict(sorted(dbc_header_counts.items())),
                            "schema_field_code_candidates_top": [
                                {"field_code": code, "occurrences": count}
                                for code, count in field_code_counts.most_common(100)]},
        "members": members,
        "interpretation": (
            "Archive members are stored verbatim below comps_fmf/. XML members are parsed for "
            "structural summaries; other payloads are labeled from their byte/text evidence. "
            "This index does not claim semantic DBC field decoding."
        ),
    }
    index_path = args.out / "comps_fmf_index.json"
    index_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"DBC v{version}/mode{mode}; {len(members)} members; "
          f"extensions={dict(extension_counts)}; output={index_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
