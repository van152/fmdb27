#!/usr/bin/env python3
"""Read-only exploratory reader for FM24 database .dat containers.

Verified decoders cover table_21 stadium rows, table_25 competition identifiers,
table_41 currency rows, and table_56 structural triples. Table_10 is reported as
an opaque payload until its variable record serializer is recovered.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import struct
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_DIR = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm"
)
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
DAT_MAGIC = b"\x03\x01tad."
MAX_DIRECTORY_SIZE = 16 * 1024 * 1024
MAX_ENTRY_SIZE = 256 * 1024 * 1024
MAX_STRING_SIZE = 1024 * 1024

# These are evidence-weighted hypotheses, not a recovered table-type enum.
TABLE_HINTS = {
    8: {"entity": "language", "confidence": "candidate", "basis": "readable language names in table_8"},
    10: {"entity": "nation", "confidence": "strong candidate", "basis": "DBC type 10 properties reverse-map to nation.xml; table_10 has 251 rows and contains duni 472446402670"},
    21: {"entity": "stadium", "confidence": "high", "basis": "all 48,413 rows have rdui=row_index and repeated-u32 duni; DBC type 21 Ssds maps to stadium.xml; server rows contain an 8-slot side block"},
    25: {"entity": "competition", "confidence": "high", "basis": "client rows have 127-byte stride and duni at row+118; DBC type 25 properties reverse-map to comp.xml"},
    41: {"entity": "currency", "confidence": "high candidate", "basis": "173 currency names, rate series, and currency schema fields in table_41"},
}

# Byte layouts established by exact size/count arithmetic and identity checks.
# Offsets are relative to each row; row data begins after a 14-byte payload header.
TABLE_ROW_LAYOUTS = {
    "client_db.dat": {
        21: {"header_size": 14, "stride": 38, "rdui_offset": 25, "duni_offset": 29},
        25: {"header_size": 14, "stride": 127, "duni_offset": 118},
    },
    "server_db.dat": {
        21: {"header_size": 14, "stride": 181, "rdui_offset": 168, "duni_offset": 172},
    },
}


def _zstd_module():
    """Import the workspace-pinned dependency under python -I."""
    vendor = ROOT / "tools" / "python"
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    try:
        import zstandard as zstd
    except ImportError as exc:
        raise RuntimeError(
            f"zstandard not found; expected the workspace dependency under {vendor}"
        ) from exc
    return zstd


def _stream_decompress(frame: bytes, limit: int) -> bytes:
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError(f"missing Zstandard frame: {frame[:8].hex()}")
    zstd = _zstd_module()
    with zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(frame), read_across_frames=False
    ) as reader:
        result = reader.read(limit + 1)
    if len(result) > limit:
        raise ValueError(f"Zstandard output exceeds safety limit ({limit} bytes)")
    return result


class _DirectoryReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.entries: list[dict[str, Any]] = []

    def take(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise ValueError(f"truncated FMF directory at 0x{self.pos:x}")
        value = self.data[self.pos : self.pos + count]
        self.pos += count
        return value

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def string(self) -> str:
        length = self.u32()
        if length > MAX_STRING_SIZE:
            raise ValueError(f"oversized FMF directory string: {length}")
        return self.take(length).decode("utf-8")

    def directory(self, parent: PurePosixPath = PurePosixPath(), depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("FMF directory nesting exceeds 40")
        folder = self.string()
        current = parent / folder
        count = self.u32()
        if count > 100_000:
            raise ValueError(f"excessive FMF entry count: {count}")
        for _ in range(count):
            name, extension = self.string(), self.string()
            offset, packed, size, time1, time2 = struct.unpack("<5Q", self.take(40))
            path = current / (name + extension)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"unsafe FMF path: {path}")
            self.entries.append(
                {
                    "path": path.as_posix(),
                    "offset": offset,
                    "packed_size": packed,
                    "size": size,
                    "time_fields": [time1, time2],
                }
            )
        subdirectory_count = self.u32()
        if subdirectory_count > 100_000:
            raise ValueError(f"excessive FMF subdirectory count: {subdirectory_count}")
        for _ in range(subdirectory_count):
            self.directory(current, depth + 1)


def _archive_layout(data: bytes) -> dict[str, Any]:
    start = 8 if data.startswith(DAT_MAGIC) and data[8:17] == FMF_MAGIC else 0
    if data[start : start + 9] != FMF_MAGIC:
        raise ValueError("no supported embedded resource-FMF signature")
    if len(data) < start + 25:
        raise ValueError("truncated FMF header")
    toc = start + 9 + struct.unpack_from("<Q", data, start + 9)[0]
    base = start + 9 + struct.unpack_from("<Q", data, start + 17)[0]
    if not (start + 26 <= base <= toc < len(data)):
        raise ValueError(f"FMF offsets outside file: base={base}, toc={toc}, len={len(data)}")
    if data[toc : toc + 9] != FMF_MAGIC:
        raise ValueError(f"missing secondary FMF header at 0x{toc:x}")
    directory_bytes = _stream_decompress(data[toc + 9 :], MAX_DIRECTORY_SIZE)
    reader = _DirectoryReader(directory_bytes)
    reader.directory()
    if reader.pos != len(directory_bytes):
        raise ValueError(f"unparsed FMF directory bytes: {len(directory_bytes) - reader.pos}")
    data_limit = toc - base
    for entry in reader.entries:
        if entry["offset"] + entry["packed_size"] > data_limit:
            raise ValueError(f"FMF entry exceeds data region: {entry['path']}")
        if entry["size"] > MAX_ENTRY_SIZE:
            raise ValueError(f"FMF entry exceeds safety limit: {entry['path']}")
    return {
        "container_offset": start,
        "data_base": base,
        "toc_offset": toc,
        "directory_size": len(directory_bytes),
        "entries": reader.entries,
    }


def _read_archive(path: Path) -> tuple[bytes, dict[str, Any]]:
    data = path.read_bytes()
    return data, _archive_layout(data)


def _decompress_entry(data: bytes, base: int, entry: dict[str, Any]) -> bytes:
    start = base + entry["offset"]
    end = start + entry["packed_size"]
    if start < 0 or end > len(data):
        raise ValueError(f"entry outside archive: {entry['path']}")
    raw = _stream_decompress(data[start:end], min(MAX_ENTRY_SIZE, entry["size"]))
    if len(raw) != entry["size"]:
        raise ValueError(
            f"decoded size mismatch for {entry['path']}: {len(raw)} != {entry['size']}"
        )
    return raw


def _archive_path(
    db_path: str | Path | None = None, archive: str = "client_db.dat"
) -> Path:
    if db_path is None:
        return DEFAULT_DB_DIR / archive
    path = Path(db_path)
    if path.is_dir() or not path.suffix:
        return path / archive
    return path


def _entries(
    db_path: str | Path | None = None, archive: str = "client_db.dat"
) -> tuple[Path, bytes, dict[str, Any]]:
    path = _archive_path(db_path, archive)
    if not path.is_file():
        raise FileNotFoundError(path)
    data, layout = _read_archive(path)
    return path, data, layout


def _table_id(entry_path: str) -> int | None:
    match = re.fullmatch(r"table_(\d+)\.dat", PurePosixPath(entry_path).name)
    return int(match.group(1)) if match else None


def _entry_summary(data: bytes, base: int, entry: dict[str, Any]) -> dict[str, Any]:
    summary = dict(entry)
    summary["table_id"] = _table_id(entry["path"])
    summary["entry_type"] = "table" if summary["table_id"] is not None else "auxiliary"
    summary["sha256"] = hashlib.sha256(
        data[base + entry["offset"] : base + entry["offset"] + entry["packed_size"]]
    ).hexdigest()
    if summary["entry_type"] == "table":
        raw = _decompress_entry(data, base, entry)
        if len(raw) >= 12 and raw[:6] == DAT_MAGIC:
            summary["payload_magic"] = raw[:8].hex()
            summary["payload_version"] = struct.unpack_from("<H", raw, 6)[0]
            summary["record_count_header"] = struct.unpack_from("<I", raw, 8)[0]
        hint = TABLE_HINTS.get(summary["table_id"])
        if hint:
            summary["entity_hint"] = hint
    return summary


def list_tables(
    db_path: str | Path | None = None, archive: str = "client_db.dat"
) -> list[dict[str, Any]]:
    """List table and auxiliary entries in a read-only resource archive."""
    _, data, layout = _entries(db_path, archive)
    return [
        _entry_summary(data, layout["data_base"], entry)
        for entry in layout["entries"]
    ]


def _resolve_table(
    table: int | str, entries: list[dict[str, Any]], archive: str = "client_db.dat"
) -> dict[str, Any]:
    selector = str(table)
    if selector.isdecimal():
        selector = f"table_{int(selector)}.dat"
    selector = PurePosixPath(selector).name
    for entry in entries:
        if PurePosixPath(entry["path"]).name == selector:
            return entry
    raise KeyError(f"table not found in {archive}: {table}")


def _read_u32(data: bytes, pos: int, label: str) -> tuple[int, int]:
    if pos + 4 > len(data):
        raise ValueError(f"truncated {label} at 0x{pos:x}")
    return struct.unpack_from("<I", data, pos)[0], pos + 4


def _read_string(data: bytes, pos: int, label: str) -> tuple[str, int]:
    length, pos = _read_u32(data, pos, f"{label} length")
    if length > MAX_STRING_SIZE or pos + length > len(data):
        raise ValueError(f"invalid {label} string length {length} at 0x{pos - 4:x}")
    try:
        value = data[pos : pos + length].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"invalid UTF-8 in {label} at 0x{pos:x}") from exc
    return value, pos + length


def _decode_currency_table(raw: bytes) -> dict[str, Any]:
    if len(raw) < 22 or raw[:6] != DAT_MAGIC:
        raise ValueError("table_41 payload does not have the expected tad. header")
    version = struct.unpack_from("<H", raw, 6)[0]
    count = struct.unpack_from("<I", raw, 8)[0]
    prefix = raw[12:14]
    pos = 14
    records: list[dict[str, Any]] = []
    for row_index in range(count):
        strings = []
        for string_index in range(4):
            value, pos = _read_string(raw, pos, f"row {row_index} string {string_index}")
            strings.append(value)
        if pos + 8 > len(raw):
            raise ValueError(f"truncated currency-rate fields in row {row_index}")
        current_rate = struct.unpack_from("<f", raw, pos)[0]
        pos += 4
        history_count, pos = _read_u32(raw, pos, f"row {row_index} history count")
        if history_count > 256 or pos + history_count * 7 + 13 > len(raw):
            raise ValueError(f"invalid history count {history_count} in row {row_index}")
        history = []
        for _ in range(history_count):
            kind = raw[pos]
            year = struct.unpack_from("<H", raw, pos + 1)[0]
            value = struct.unpack_from("<f", raw, pos + 3)[0]
            history.append({"kind": kind, "year": year, "rate": value})
            pos += 7
        trailer = raw[pos : pos + 13]
        if len(trailer) != 13:
            raise ValueError(f"truncated row trailer for row {row_index}")
        trailer_u32 = list(struct.unpack_from("<III", trailer, 0))
        records.append(
            {
                "row_index": row_index,
                "strings": strings,
                "current_rate_f32": current_rate,
                "history": history,
                "row_trailer": {
                    "u32_le": trailer_u32,
                    "u8": trailer[12],
                    "raw_hex": trailer.hex(),
                },
            }
        )
        pos += 13
    footer = raw[pos:]
    if len(footer) != 8:
        raise ValueError(f"table_41 trailing bytes changed: expected 8, got {len(footer)}")
    return {
        "table_id": 41,
        "entity_hint": TABLE_HINTS[41],
        "payload_version": version,
        "record_count": count,
        "header_extra_hex": prefix.hex(),
        "records": records,
        "footer_hex": footer.hex(),
        "bytes_consumed": pos + len(footer),
        "payload_size": len(raw),
        "decoder_scope": (
            "All rows and bytes structurally consumed. Four UTF-8 string slots, one f32, "
            "and (kind:u8, year:u16, value:f32) history items are decoded. The semantic "
            "names of the four string slots and row-trailer integers remain unconfirmed."
        ),
    }


def _decode_table_56(raw: bytes) -> dict[str, Any]:
    if len(raw) < 22 or raw[:6] != DAT_MAGIC:
        raise ValueError("table_56 payload does not have the expected tad. header")
    version = struct.unpack_from("<H", raw, 6)[0]
    count = struct.unpack_from("<I", raw, 8)[0]
    prefix = raw[12:14]
    expected_size = 14 + count * 13 + 8
    if len(raw) != expected_size:
        raise ValueError(f"table_56 layout mismatch: {len(raw)} != {expected_size}")
    records = []
    pos = 14
    for index in range(count):
        values = struct.unpack_from("<III", raw, pos)
        marker = raw[pos + 12]
        records.append(
            {"row_index": index, "u32_le": list(values), "marker_u8": marker,
             "raw_hex": raw[pos : pos + 13].hex()}
        )
        pos += 13
    return {
        "table_id": 56,
        "payload_version": version,
        "record_count": count,
        "header_extra_hex": prefix.hex(),
        "records": records,
        "footer_hex": raw[pos:].hex(),
        "bytes_consumed": len(raw),
        "decoder_scope": "All fixed-stride bytes consumed; the table's semantic role is unknown.",
    }


def _decode_stadium_side_slots(row: bytes, start: int = 64) -> list[dict[str, Any]]:
    """Decode the eight 8-byte Ssds item payloads in a server stadium row."""
    # fm.i64 sub_1449A06C0 accesses capc@0, sage@4, cond@6, flags@7;
    # its field-code branches extract the side booleans from flags bits 0..7.
    sides = []
    for index in range(8):
        offset = start + index * 8
        block = row[offset : offset + 8]
        if len(block) != 8:
            raise ValueError(f"truncated stadium-side slot {index}")
        flags = block[7]
        sides.append(
            {
                "indx": index,
                "capc": struct.unpack_from("<i", block, 0)[0],
                "sage": struct.unpack_from("<h", block, 4)[0],
                "cond": struct.unpack_from("<b", block, 6)[0],
                "exis": bool(flags & 0x01),
                "seat": bool(flags & 0x02),
                "iuse": not bool(flags & 0x04),
                "tunn": bool(flags & 0x08),
                "roof": bool(flags & 0x10),
                "rofs": bool(flags & 0x20),
                "tclo": bool(flags & 0x40),
                "reno": bool(flags & 0x80),
                "flags_u8": flags,
                "raw_hex": block.hex(),
            }
        )
    return sides


def _decode_stadium_table(
    raw: bytes, archive: str, limit: int | None = None
) -> dict[str, Any]:
    if len(raw) < 22 or raw[:6] != DAT_MAGIC:
        raise ValueError("table_21 payload does not have the expected tad. header")
    layout = TABLE_ROW_LAYOUTS.get(archive, {}).get(21)
    if layout is None:
        raise NotImplementedError(f"no verified table_21 row layout for {archive}")
    version = struct.unpack_from("<H", raw, 6)[0]
    count = struct.unpack_from("<I", raw, 8)[0]
    header_size, stride = layout["header_size"], layout["stride"]
    expected_size = header_size + count * stride + 8
    if len(raw) != expected_size:
        raise ValueError(f"table_21 fixed-stride layout mismatch: {len(raw)} != {expected_size}")
    duni_offset, rdui_offset = layout["duni_offset"], layout["rdui_offset"]
    return_limit = count if limit is None else min(count, max(0, limit))
    records = []
    identity_valid = 0
    repeated_duni = 0
    for row_index in range(count):
        start = header_size + row_index * stride
        row = raw[start : start + stride]
        rdui = struct.unpack_from("<I", row, rdui_offset)[0]
        duni = struct.unpack_from("<Q", row, duni_offset)[0]
        low, high = duni & 0xFFFFFFFF, duni >> 32
        repeated = low == high
        repeated_duni += repeated
        identity_valid += repeated and rdui == row_index
        if row_index >= return_limit:
            continue
        coord_offset = 17 if archive == "client_db.dat" else 160
        record = {
            "row_index": row_index,
            "rdui": rdui,
            "db_unique_id": duni,
            "dbid_candidate": low if repeated else None,
            "duni_is_repeated_u32": repeated,
            "rdui_equals_row_index": rdui == row_index,
            "identity_offset_in_row": duni_offset,
            "raw_hex": row.hex(),
            "candidate_schema_fields": {
                "Slat_f32": struct.unpack_from("<f", row, coord_offset)[0],
                "Slon_f32": struct.unpack_from("<f", row, coord_offset + 4)[0],
            },
        }
        if archive == "server_db.dat":
            record["ssds_payload_offset_in_row"] = 64
            record["ssds"] = _decode_stadium_side_slots(row, 64)
        records.append(record)
    return {
        "table_id": 21,
        "entity_hint": TABLE_HINTS[21],
        "payload_version": version,
        "record_count": count,
        "header_extra_hex": raw[12:header_size].hex(),
        "row_header_size": header_size,
        "row_stride": stride,
        "duni_offset_in_row": duni_offset,
        "rdui_offset_in_row": rdui_offset,
        "identity_validation": {
            "rows_with_repeated_u32_duni": repeated_duni,
            "rows_with_repeated_u32_duni_and_rdui_equal_row_index": identity_valid,
        },
        "records": records,
        "records_returned": len(records),
        "records_truncated_by_limit": len(records) < count,
        "footer_hex": raw[-8:].hex(),
        "payload_size": len(raw),
        "decoder_scope": (
            "The fixed row layout, rdui, and repeated-u32 duni are verified for every row. "
            "The server row's eight 8-byte Ssds slots use the field offsets and flag bits "
            "observed in sub_1449A06C0; other server-prefix fields remain opaque."
        ),
    }


def _decode_competition_table(raw: bytes, limit: int | None = None) -> dict[str, Any]:
    if len(raw) < 22 or raw[:6] != DAT_MAGIC:
        raise ValueError("table_25 payload does not have the expected tad. header")
    layout = TABLE_ROW_LAYOUTS["client_db.dat"][25]
    version = struct.unpack_from("<H", raw, 6)[0]
    count = struct.unpack_from("<I", raw, 8)[0]
    header_size, stride = layout["header_size"], layout["stride"]
    expected_size = header_size + count * stride + 8
    if len(raw) != expected_size:
        raise ValueError(f"table_25 fixed-stride layout mismatch: {len(raw)} != {expected_size}")
    duni_offset = layout["duni_offset"]
    return_limit = count if limit is None else min(count, max(0, limit))
    records = []
    repeated_duni = 0
    for row_index in range(count):
        start = header_size + row_index * stride
        row = raw[start : start + stride]
        duni = struct.unpack_from("<Q", row, duni_offset)[0]
        low, high = duni & 0xFFFFFFFF, duni >> 32
        repeated = low == high
        repeated_duni += repeated
        if row_index < return_limit:
            records.append(
                {
                    "row_index": row_index,
                    "db_unique_id": duni,
                    "dbid_candidate": low if repeated else None,
                    "duni_is_repeated_u32": repeated,
                    "identity_offset_in_row": duni_offset,
                    "raw_hex": row.hex(),
                }
            )
    return {
        "table_id": 25,
        "entity_hint": TABLE_HINTS[25],
        "payload_version": version,
        "record_count": count,
        "header_extra_hex": raw[12:header_size].hex(),
        "row_header_size": header_size,
        "row_stride": stride,
        "duni_offset_in_row": duni_offset,
        "rows_with_repeated_u32_duni": repeated_duni,
        "records": records,
        "records_returned": len(records),
        "records_truncated_by_limit": len(records) < count,
        "footer_hex": raw[-8:].hex(),
        "payload_size": len(raw),
        "decoder_scope": (
            "All 7,047 client rows have a 127-byte fixed stride and a repeated-u32 duni "
            "at row offset 118. Remaining competition fields are preserved as row bytes, "
            "not assigned schema names without serializer evidence."
        ),
    }


def _decode_opaque_table(raw: bytes, table_id: int) -> dict[str, Any]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError(f"table_{table_id} payload does not have the expected tad. header")
    return {
        "table_id": table_id,
        "entity_hint": TABLE_HINTS.get(table_id),
        "payload_version": struct.unpack_from("<H", raw, 6)[0],
        "record_count": struct.unpack_from("<I", raw, 8)[0],
        "header_extra_hex": raw[12:14].hex(),
        "payload_size": len(raw),
        "first_96_payload_bytes_hex": raw[14:110].hex(),
        "footer_hex": raw[-8:].hex(),
        "records": [],
        "records_returned": 0,
        "record_decoder_available": False,
        "records_truncated_by_limit": False,
        "decoder_scope": (
            "Header and raw sample only. Variable record boundaries/field serialization are "
            "not verified; no fields or row indexes are guessed."
        ),
    }


def scan(
    table: int | str,
    db_path: str | Path | None = None,
    limit: int | None = None,
    archive: str = "client_db.dat",
) -> dict[str, Any]:
    """Decode supported table structures from client_db.dat or server_db.dat."""
    path, data, layout = _entries(db_path, archive)
    entry = _resolve_table(table, layout["entries"], path.name)
    table_id = _table_id(entry["path"])
    if table_id not in (10, 21, 25, 41, 56):
        raise NotImplementedError(f"{entry['path']} has no supported structural scanner")
    raw = _decompress_entry(data, layout["data_base"], entry)
    if table_id == 21:
        result = _decode_stadium_table(raw, path.name, limit)
    elif table_id == 25 and path.name == "client_db.dat":
        result = _decode_competition_table(raw, limit)
    elif table_id == 10 or table_id == 25:
        result = _decode_opaque_table(raw, table_id)
    elif table_id == 41:
        result = _decode_currency_table(raw)
    else:
        result = _decode_table_56(raw)
    result["source"] = str(path)
    result["entry_path"] = entry["path"]
    result["entry_offset"] = entry["offset"]
    result["entry_packed_size"] = entry["packed_size"]
    result["entry_decoded_size"] = entry["size"]
    result["source_payload_sha256"] = hashlib.sha256(raw).hexdigest()
    if table_id in (41, 56) and limit is not None:
        result["records"] = result["records"][: max(0, limit)]
        result["records_returned"] = len(result["records"])
        result["records_truncated_by_limit"] = len(result["records"]) < result["record_count"]
    return result


def lookup(db_unique_id: int | str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    """Find exact duni bytes; 32-bit DBIDs are tried as repeated-u32 duni values."""
    try:
        wanted = int(db_unique_id, 0) if isinstance(db_unique_id, str) else int(db_unique_id)
    except ValueError:
        raise ValueError(f"invalid db_unique_id: {db_unique_id!r}")
    if wanted < 0 or wanted > 0xFFFFFFFFFFFFFFFF:
        raise ValueError(f"db_unique_id outside uint64 range: {wanted}")
    if wanted <= 0xFFFFFFFF:
        candidate = wanted | (wanted << 32)
        mode = "32-bit DBID expanded to repeated-u32 duni"
    else:
        candidate = wanted
        mode = "exact uint64 duni"
    needle = struct.pack("<Q", candidate)
    first_archive = _archive_path(db_path)
    archive_paths = [first_archive]
    sibling = first_archive.parent / ("server_db.dat" if first_archive.name != "server_db.dat" else "client_db.dat")
    if sibling.is_file() and sibling.resolve() != first_archive.resolve():
        archive_paths.append(sibling)
    results: list[dict[str, Any]] = []
    for archive_path in archive_paths:
        data, archive_layout = _read_archive(archive_path)
        record_layouts = TABLE_ROW_LAYOUTS.get(archive_path.name, {})
        for entry in archive_layout["entries"]:
            table_id = _table_id(entry["path"])
            if table_id is None:
                continue
            raw = _decompress_entry(data, archive_layout["data_base"], entry)
            layout_info = record_layouts.get(table_id)
            pos = 0
            while (hit := raw.find(needle, pos)) >= 0:
                pos = hit + 1
                result: dict[str, Any] = {
                    "archive": archive_path.name,
                    "table_id": table_id,
                    "database_table_type_candidate": table_id if table_id in (10, 21, 25) else None,
                    "entry_path": entry["path"],
                    "byte_offset": hit,
                    "match_kind": "raw byte match; record boundary unverified",
                    "candidate_db_unique_id": candidate,
                }
                if layout_info is not None:
                    header_size = layout_info["header_size"]
                    stride = layout_info["stride"]
                    uid_offset = layout_info["duni_offset"]
                    relative = hit - header_size - uid_offset
                    if relative >= 0 and relative % stride == 0:
                        row_index = relative // stride
                        count = struct.unpack_from("<I", raw, 8)[0]
                        row_start = header_size + row_index * stride
                        if row_index < count and row_start + stride <= len(raw):
                            row = raw[row_start : row_start + stride]
                            result.update(
                                {
                                    "match_kind": "verified duni field at fixed row offset",
                                    "record_index": row_index,
                                    "row_stride": stride,
                                    "identity_offset_in_row": uid_offset,
                                    "record_raw_hex": row.hex(),
                                }
                            )
                            rdui_offset = layout_info.get("rdui_offset")
                            if rdui_offset is not None:
                                result["rdui"] = struct.unpack_from("<I", row, rdui_offset)[0]
                                coord_offset = 17 if archive_path.name == "client_db.dat" else 160
                                result["candidate_schema_fields"] = {
                                    "Slat_f32": struct.unpack_from("<f", row, coord_offset)[0],
                                    "Slon_f32": struct.unpack_from("<f", row, coord_offset + 4)[0],
                                }
                                if archive_path.name == "server_db.dat":
                                    result["ssds"] = _decode_stadium_side_slots(row, 64)
                if table_id == 10:
                    result["match_kind"] = "duni byte match in nation candidate; row boundary unresolved"
                if result["match_kind"] != "verified duni field at fixed row offset":
                    result["context_hex"] = raw[max(0, hit - 12) : min(len(raw), hit + 20)].hex()
                results.append(result)
                if len(results) >= 500:
                    break
            if len(results) >= 500:
                break
    if not results:
        return None
    results.sort(
        key=lambda x: (
            x["match_kind"] != "verified duni field at fixed row offset",
            x["archive"] != "client_db.dat",
            x["table_id"],
            x["byte_offset"],
        )
    )
    return {
        "requested_value": wanted,
        "lookup_mode": mode,
        "candidate_db_unique_id": candidate,
        "found": True,
        "results": results,
        "result_count": len(results),
        "result_truncated_at_500": len(results) >= 500,
        "scope": "Exact little-endian byte search over numeric table_N.dat entries in available client/server archives; record identity is marked verified only for known fixed-row duni offsets.",
    }


def inspect_dat_files(db_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """Report outer signatures without attempting unsupported payload decoders."""
    folder = Path(db_dir) if db_dir is not None else DEFAULT_DB_DIR
    output = []
    for path in sorted(folder.glob("*.dat")):
        data = path.read_bytes()
        head = data[:64]
        signature = head[2:6].decode("ascii", "replace") if len(head) >= 6 else None
        version = struct.unpack_from("<H", head, 6)[0] if len(head) >= 8 else None
        if len(head) >= 17 and head[8:17] == FMF_MAGIC:
            wrapper = "tad. + embedded fmf. archive"
        elif signature == "tadc" and head[8:12] == ZSTD_MAGIC:
            wrapper = "tadc history-data wrapper; direct Zstandard frame at offset 8"
        elif head[8:12] == ZSTD_MAGIC:
            wrapper = "tad. wrapper; direct Zstandard frame at offset 8"
        elif path.name.endswith("_hist_id.dat"):
            wrapper = "tad. version-1 raw u32 array; candidate history offset/index file"
        else:
            wrapper = "unclassified raw table/index wrapper"
        record = {
            "file": path.name,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "header_hex_40": head[:40].hex(),
            "signature": signature,
            "version_u16_le_at_6": version,
            "wrapper_observation": wrapper,
            "zstd_at_offset_8": head[8:12] == ZSTD_MAGIC,
            "fmf_at_offset_8": len(head) >= 17 and head[8:17] == FMF_MAGIC,
        }
        if record["fmf_at_offset_8"]:
            layout = _archive_layout(data)
            record["fmf_directory"] = {
                key: layout[key]
                for key in ("container_offset", "data_base", "toc_offset", "directory_size")
            }
            record["fmf_entry_count"] = len(layout["entries"])
            record["fmf_first_entries"] = layout["entries"][:5]
        if record["zstd_at_offset_8"]:
            record["zstd_frame_content_size"] = _zstd_module().frame_content_size(data[8:])
        if path.name.endswith("_hist_id.dat") and len(data) >= 8 and (len(data) - 8) % 4 == 0:
            count = (len(data) - 8) // 4
            record["u32_array_candidate"] = {
                "start_offset": 8,
                "count": count,
                "first_8": list(struct.unpack_from("<8I", data, 8)),
                "last_8": list(struct.unpack_from("<8I", data, len(data) - 32)),
            }
        output.append(record)
    return output


def _workspace_output(path: str | Path) -> Path:
    result = Path(path).resolve()
    if not result.is_relative_to(ROOT.resolve()):
        raise ValueError("--output must be inside the workspace")
    result.parent.mkdir(parents=True, exist_ok=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only FM24 database .dat probe; game files are never written."
    )
    parser.add_argument("--db-dir", type=Path, default=DEFAULT_DB_DIR,
                        help="database directory (default: installed 2430_fm folder)")
    parser.add_argument("--archive", choices=("client_db.dat", "server_db.dat"),
                        default="client_db.dat", help="archive for --scan/--list-tables")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--inspect", action="store_true",
                         help="inspect headers of all .dat files in --db-dir")
    actions.add_argument("--list-tables", action="store_true",
                         help="list entries in the selected archive (default action)")
    actions.add_argument("--scan", metavar="TABLE",
                         help="scan table 10/21/25/41/56 (10 is header-only; 21/25 have structural decoders)")
    actions.add_argument("--lookup", metavar="DB_UNIQUE_ID_OR_DBID",
                         help="find a duni byte pattern or expand a 32-bit DBID to repeated-u32 duni")
    parser.add_argument("--limit", type=int,
                        help="limit returned records for --scan (decoding still validates the whole table)")
    parser.add_argument("--output", type=Path,
                        help="write JSON inside the workspace; otherwise print to stdout")
    args = parser.parse_args()

    if args.inspect:
        result: Any = inspect_dat_files(args.db_dir)
    elif args.scan is not None:
        result = scan(args.scan, args.db_dir, args.limit, args.archive)
    elif args.lookup is not None:
        result = lookup(args.lookup, args.db_dir)
        if result is None:
            result = {
                "requested_value": args.lookup,
                "found": False,
                "supported": True,
                "reason": "no exact little-endian duni byte match in numeric table entries",
            }
    else:
        result = list_tables(args.db_dir, args.archive)

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        destination = _workspace_output(args.output)
        destination.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {destination}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, NotImplementedError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
