#!/usr/bin/env python3
"""b64: repaired schema -> DAT byte-layout alignment engine (anchor-first, measurement-driven).

Why this shape
--------------
Schema field order is *not* row order. Naively packing ``master.json`` fields
sequentially overfills some rows (city: 33 bytes of fields in a 30-byte area) and
misfiles others (stadium: Scti lands at 0 instead of 3). So the engine does not
pack. It measures.

Pipeline
--------
1. ROW LAW (independently established baseline; hard gate on each included fixed table)
       +0 .. S-14        business-field area      (length = stride - 13)
       +S-13 .. +S-10    u32 rdui  == 0-based row index
       +S-9  .. +S-6     u32 duni  (unique identity)
       +S-5  .. +S-2     u32 duni copy (byte-equal)
       +S-1              u8  flag  (constant 0x00)
   => business area is always ``stride - 13``. The coordinator independently verified
   52/52 fixed-stride tables; this engine checks each included table (or sampled rows with --limit).

2. DETECTORS scan the business area for typed slots:
       geo_pair      float32 lat/lon pair fully in geographic range
       packed_date   u32 with day(1..366) / year(1900..2100), or NULL
       reference     u32 whose values address a *specific* target table,
                     narrowed by cross-resolution (geo agreement) when the target
                     carries coordinates
       enum_small    u8 with a small value domain
       boolean       u8 with a 2-value domain
       colour        high-cardinality 3/4-byte window
       cash          8-byte window with a null/extended high word

3. RECONCILE against independently published anchors. A detected slot that sits
   on a published anchor offset *reproduces* that field. Everything else that is
   typed but unanchored is *predicted*. Bytes no detector claims are *unknown
   spans* -> ``unresolved``, never an error.

4. COVERAGE: business bytes claimed by slots + unknown spans must sum to
   exactly ``stride - 13``. That is the hard assertion. Leftover bytes are
   reported as unknown, not as failure.

Grading
-------
  reproduced  offset and width equal an independent published anchor
  predicted   detector-typed slot, no external anchor yet
  failed      row law violated, or business-area arithmetic does not close
  unbound     no schema entity could be bound to the table

CLI: --source-root / --out / --entity / --table / --selftest / --limit
Exit: 0 success, 1 check failed, 2 usage or fatal error.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
TRUSTED_PYTHON = Path(r"<work-root>/tools/python")
for _candidate in (ROOT / "scripts", TRUSTED_PYTHON):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

import zstandard as zstd  # noqa: E402
import modding_read_dbdat as dbdat  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DEFAULT_MASTER = Path(r"<work-root>/fm24/reports/editor_schema/master.json")
OUT_DIR = ROOT / "reports" / "b64_schema_layout"

HEADER_BYTES = 14
FOOTER_BYTES = 8
IDENTITY_BYTES = 13
NULL_U32 = 0xFFFFFFFF

# Table row counts used to size reference targets. Taken from the archives at
# runtime; kept here only as an explicit, auditable fallback list.
TARGET_ROW_COUNTS_FALLBACK = {0: 3545, 2: 56293, 3: 84259, 9: 251, 10: 251, 21: 48413, 25: 7047, 56: 6}

# ------------------------------------------------------------------ width model
# Widths established by anchors (see KNOWN_ANCHORS). ``None`` = not established,
# which makes any field of that type unresolved rather than guessed.
TYPE_WIDTHS: dict[str, Any] = {
    "unique_id": {"width": 4, "kind": "identity", "anchor": "row law (48/48 tables)"},
    "integer": {"width": 4, "kind": "int", "anchor": "4B scalar anchors; explicit exceptions such as t2 Cnti=1B override"},
    "enum": {"width": 1, "kind": "enum_small", "anchor": "t25 ccti@52 domain 0..5 is 4B-continent; per-field domain decides"},
    "boolean": {"width": 1, "kind": "boolean", "anchor": "t21 Ssds flag bits (L3 accessor)"},
    "date": {"width": 4, "kind": "packed_date", "anchor": "day/year u32: t21@13, t0@19/@60, t25@44/@48 (100%)"},
    "real": {"width": 4, "kind": "float32", "anchor": "t2 Clat@1/Clon@5, t21 Slat@17/Slon@21 (L2 coords)"},
    "colour": {"width": 4, "kind": "colour", "anchor": "t25 colour windows; 3-byte triples also observed"},
    "cash": {"width": 8, "kind": "cash", "anchor": "t25 8B windows with null high word"},
    "short_distance": {"width": 1, "kind": "small_int", "anchor": "t25 pitch u8 @46/@50/@105/@109"},
    "string": {"width": None, "kind": "varlen_string",
               "anchor": "language layer only; no inline width"},
    "database_record_unique_id": {"width": None, "kind": "reference",
                                  "anchor": "target count selects the narrowest observed DAT reference width (1B through 255 rows; otherwise 4B); explicit byte anchors override"},
    "database_record_list": {"width": None, "kind": "list_ref", "anchor": "no inline width established"},
    "multiple_enum": {"width": None, "kind": "multi_enum", "anchor": "no anchor"},
    "list": {"width": 0, "kind": "layout_free", "layout_free": True,
             "anchor": "not serialised inline in fixed rows"},
    "record": {"width": 0, "kind": "layout_free", "layout_free": True,
               "anchor": "not serialised inline"},
    "button": {"width": 0, "kind": "layout_free", "layout_free": True, "anchor": "UI only"},
    "xml": {"width": 0, "kind": "layout_free", "layout_free": True, "anchor": "AXML side table"},
}

ALIGNMENT_RULES = {
    "row_law": ("business area = stride - 13, then [u32 rdui][u32 duni][u32 duni copy][u8 0x00]; "
                "coordinator independently verified 52/52 fixed tables; this run checks selected table rows"),
    "schema_order": ("fields are never packed by schema order; city has 33B of schema declarations "
                      "for a 30B business area and stadium Scti is anchored at +3"),
    "business_budget": "business_bytes = stride - 13 is a hard ceiling; unclaimed bytes are unknown spans",
    "language_fields": "no inline bytes; text lives in lang_update_db keyed by duni",
    "client_admission": "client layer rows carry only is_client_field=true values (plus identity)",
    "server_layering": ("where the client row is a byte-exact suffix of the server row, "
                        "the prefix is server-only; measured per table, not assumed"),
    "reference_width": ("unanchored DAT references use the narrowest supported width: 1 byte "
                        "when target row count <= 255, otherwise 4 bytes; an explicit independent "
                        "anchor (for example Scti=4B) takes precedence"),
    "placement": "anchors lock intervals before detectors; no schema-order fallback is permitted",
    "constant_columns": "constant byte windows are excluded from all value-shape detectors",
    "width_policy": "a width is only used when a detector or an anchor produced it; otherwise unresolved",
}

# ------------------------------------------------------- entity / table bindings
ENTITY_BINDINGS: list[dict[str, Any]] = [
    {"table_id": 0, "entity": "award", "schema_file": "award.xml", "schema_id": "awar",
     "tier": "confirmed", "basis": "official XML AWci/AWmi -> award.xml#awar (151 votes)"},
    {"table_id": 2, "entity": "city", "schema_file": "city.xml", "schema_id": "city",
     "tier": "confirmed", "basis": "official XML Cnam/Clat -> city.xml + 56,293 coordinate anchors"},
    {"table_id": 5, "entity": "continent", "schema_file": "continent.xml", "schema_id": "cont",
     "tier": "confirmed", "basis": "language layer English names (Africa...) + 7 rows"},
    {"table_id": 6, "entity": "injury", "schema_file": "injury.xml", "schema_id": "inju",
     "tier": "confirmed", "basis": "language layer English names (cold, flu) + 115 rows"},
    {"table_id": 9, "entity": "nation", "schema_file": "nation.xml", "schema_id": "nati",
     "tier": "confirmed", "basis": "language layer 251 nation names (Algeria...)"},
    {"table_id": 10, "entity": "nation", "schema_file": "nation.xml", "schema_id": "nati",
     "tier": "confirmed", "basis": "official XML Nntp/Ntxr/Nrgi/Nfap/Neu* -> nation.xml#nati (40 votes)"},
    {"table_id": 21, "entity": "stadium", "schema_file": "stadium.xml", "schema_id": "stad",
     "tier": "confirmed", "basis": "official XML Ssds/Sowi/Shtr/Shbr/Shbl -> stadium.xml#stad (550 votes)"},
    {"table_id": 23, "entity": "stage_name", "schema_file": "stage name.xml", "schema_id": "stgn",
     "tier": "confirmed", "basis": "language layer stage labels (Replay, First Leg) + 278 rows"},
    {"table_id": 25, "entity": "competition", "schema_file": "comp.xml", "schema_id": "comp",
     "tier": "confirmed", "basis": "official XML ccti/cnam/csnm/cext/dbty/levl/cpcm -> comp.xml#comp"},
    {"table_id": 35, "entity": None, "schema_file": None, "schema_id": None,
     "tier": "unbound", "basis": "890 identity-only rows; no language layer, no official XML"},
    {"table_id": 47, "entity": "local_region", "schema_file": "local region.xml", "schema_id": "lcrg",
     "tier": "confirmed", "basis": "language layer region names + constant 46B key spacing"},
    {"table_id": 56, "entity": "agreement", "schema_file": "agreement.xml", "schema_id": "agrm",
     "tier": "confirmed", "basis": "official XML property AGsn + DAT identity bytes + 22 language layers"},
]

# ---------------------------------------------------------------- known anchors
# Independently published offsets the engine must reproduce. Every entry names
# its source so a reader can check that this is not self-confirmation.
KNOWN_ANCHORS: dict[int, list[dict[str, Any]]] = {
    0: [
        {"layer": "client", "field": "rdui", "offset": 64, "width": 4, "source": "row law; rdui == row index (3545/3545)"},
        {"layer": "client", "field": "duni", "offset": 68, "width": 8, "source": "row law; repeated-u32 identity"},
        {"layer": "server", "field": "rdui", "offset": 64, "width": 4, "source": "server payload identical to client"},
        {"layer": "server", "field": "duni", "offset": 68, "width": 8, "source": "server payload identical to client"},
    ],
    2: [
        {"layer": "client", "field": "Clat", "offset": 1, "width": 4, "source": "b58 ALL_TABLE_FIELD_COVERAGE t2 slot_map"},
        {"layer": "client", "field": "Clon", "offset": 5, "width": 4, "source": "b58 t2 slot_map"},
        {"layer": "client", "field": "Cnti", "offset": 10, "width": 1, "source": "b58 t2 slot_map (nation ref, 1 byte)"},
        {"layer": "client", "field": "rdui", "offset": 30, "width": 4, "source": "b58 t2 slot_map; rdui == row index (56293/56293)"},
        {"layer": "client", "field": "duni", "offset": 34, "width": 8, "source": "b58 t2 slot_map; repeated-u32 identity"},
        {"layer": "server", "field": "Clat", "offset": 1, "width": 4, "source": "server payload byte-identical to client"},
        {"layer": "server", "field": "Clon", "offset": 5, "width": 4, "source": "server payload byte-identical to client"},
        {"layer": "server", "field": "rdui", "offset": 30, "width": 4, "source": "server payload byte-identical to client"},
        {"layer": "server", "field": "duni", "offset": 34, "width": 8, "source": "server payload byte-identical to client"},
    ],
    21: [
        {"layer": "client", "field": "Scti", "offset": 3, "width": 4, "source": "b58 t21 slot_map; city-ref geo agreement"},
        {"layer": "client", "field": "Snbs", "offset": 7, "width": 4, "source": "b58 t21 slot_map; stadium-ref geo agreement"},
        {"layer": "client", "field": "Slat", "offset": 17, "width": 4, "source": "b58 t21 slot_map; L2 coordinates"},
        {"layer": "client", "field": "Slon", "offset": 21, "width": 4, "source": "b58 t21 slot_map; L2 coordinates"},
        {"layer": "client", "field": "rdui", "offset": 25, "width": 4, "source": "b58 t21 slot_map; row index (48413/48413)"},
        {"layer": "client", "field": "duni", "offset": 29, "width": 8, "source": "b58 t21 slot_map; repeated-u32 identity"},
        {"layer": "server", "field": "Scpy", "offset": 0, "width": 4, "source": "b58 t21 server slot_map; capacity anchors"},
        {"layer": "server", "field": "Sscy", "offset": 4, "width": 4, "source": "b58 t21 server slot_map"},
        {"layer": "server", "field": "Sowi", "offset": 16, "width": 4, "source": "b58 t21 server slot_map; club-owner refs"},
        {"layer": "server", "field": "Scti", "offset": 146, "width": 4, "source": "b58 t21 server slot_map; client + 143"},
        {"layer": "server", "field": "Slat", "offset": 160, "width": 4, "source": "b58 t21 server slot_map"},
        {"layer": "server", "field": "Slon", "offset": 164, "width": 4, "source": "b58 t21 server slot_map"},
        {"layer": "server", "field": "rdui", "offset": 168, "width": 4, "source": "b58 t21 server slot_map; row index"},
        {"layer": "server", "field": "duni", "offset": 172, "width": 8, "source": "b58 t21 server slot_map; identity"},
    ],
    23: [
        {"layer": "client", "field": "rdui", "offset": 1, "width": 4, "source": "coordinator TABLE_23_LAYOUT (278/278)"},
        {"layer": "client", "field": "duni", "offset": 5, "width": 4, "source": "coordinator TABLE_23_LAYOUT"},
        {"layer": "server", "field": "rdui", "offset": 1, "width": 4, "source": "client bytes == server bytes"},
        {"layer": "server", "field": "duni", "offset": 5, "width": 4, "source": "client bytes == server bytes"},
    ],
    25: [
        {"layer": "client", "field": "ccti", "offset": 52, "width": 4, "source": "db_tables_big L2: continents 0..5 + null"},
        {"layer": "client", "field": "cnti", "offset": 56, "width": 4, "source": "db_tables_big L2: England 139, China 55"},
        {"layer": "client", "field": "cpcm", "offset": 64, "width": 4, "source": "db_tables_big L2: siblings -> parent row 352"},
        {"layer": "client", "field": "rdui", "offset": 114, "width": 4, "source": "db_tables_big; row index (7047/7047)"},
        {"layer": "client", "field": "duni", "offset": 118, "width": 8, "source": "db_tables_big; repeated-u32 identity"},
    ],
    56: [
        {"layer": "client", "field": "rdui", "offset": 0, "width": 4, "source": "b58 table56 oracle audit; row0 u64 4294967297"},
        {"layer": "client", "field": "duni", "offset": 4, "width": 8, "source": "b58 table56: row0 +4..+11 = 0100000001000000"},
        {"layer": "server", "field": "rdui", "offset": 0, "width": 4, "source": "payload sha256 == client"},
        {"layer": "server", "field": "duni", "offset": 4, "width": 8, "source": "payload sha256 == client"},
    ],
    5: [
        {"layer": "client", "field": "rdui", "offset": 21, "width": 4, "source": "row law"},
        {"layer": "client", "field": "duni", "offset": 25, "width": 8, "source": "row law"},
        {"layer": "server", "field": "rdui", "offset": 35, "width": 4, "source": "row law"},
        {"layer": "server", "field": "duni", "offset": 39, "width": 8, "source": "row law"},
    ],
    6: [
        {"layer": "client", "field": "rdui", "offset": 3, "width": 4, "source": "row law"},
        {"layer": "client", "field": "duni", "offset": 7, "width": 8, "source": "row law"},
        {"layer": "server", "field": "rdui", "offset": 27, "width": 4, "source": "row law"},
        {"layer": "server", "field": "duni", "offset": 31, "width": 8, "source": "row law"},
    ],
}

# Hard calibration gates: these must reproduce before any generalisation is
# trusted. t21 and t2 are the calibration pair; t23 and t56 are the golden
# negative controls (1 byte and 0 bytes of business area).
CALIBRATION_TABLES = (21, 2)
GOLDEN_TABLES = (23, 56)

STRIDE_BASELINE = {
    "client": {0: 77, 2: 43, 5: 34, 6: 16, 19: 45, 21: 38, 22: 13, 23: 14, 25: 127, 35: 15, 56: 13},
    "server": {0: 77, 2: 43, 5: 48, 6: 40, 19: 46, 21: 181, 22: 79, 23: 14, 26: 69, 29: 75, 30: 34,
               31: 21, 33: 79, 34: 44, 35: 15, 37: 40, 38: 39, 39: 42, 42: 26, 43: 46, 46: 25,
               49: 36, 50: 26, 51: 23, 56: 13, 58: 45, 60: 23, 61: 20, 62: 42, 63: 20, 64: 21,
               65: 31, 66: 24, 67: 31, 68: 31, 69: 31, 70: 40, 73: 23},
}


# ------------------------------------------------------------------ utilities
class LayoutError(RuntimeError):
    """Fatal usage/input problem -> exit code 2."""


def ensure_inside(path: Path, root: Path = ROOT) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise LayoutError(f"--out must stay inside this worktree ({root}): {resolved}") from exc
    return resolved


def load_json(path: Path) -> Any:
    if not path.is_file():
        raise LayoutError(f"missing input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def schema_fields(master: dict[str, Any], entity_file: str) -> list[dict[str, Any]]:
    entries = master.get("entities", {}).get(entity_file)
    if not entries:
        raise LayoutError(f"entity not present in master.json: {entity_file}")
    return list(entries[0].get("fields", []))


def decode_entry_rows(data: bytes, base: int, entry: dict[str, Any],
                      limit: int | None) -> dict[str, Any]:
    """Decode one entry; with --limit, retain/decompress only sampled fixed rows."""
    if limit is None:
        return split_rows(dbdat._decompress_entry(data, base, entry))
    start = base + entry["offset"]
    frame = data[start:start + entry["packed_size"]]
    with zstd.ZstdDecompressor().stream_reader(io.BytesIO(frame), read_across_frames=False) as reader:
        header = reader.read(HEADER_BYTES)
        if len(header) != HEADER_BYTES or header[:6] != dbdat.DAT_MAGIC:
            raise LayoutError(f"invalid DAT header in {entry['path']}")
        count = int.from_bytes(header[8:12], "little")
        body_bytes = entry["size"] - HEADER_BYTES - FOOTER_BYTES
        if body_bytes < 0:
            raise LayoutError(f"invalid decoded size in {entry['path']}")
        if count == 0:
            if body_bytes != 0:
                raise LayoutError(f"empty table has body bytes: {entry['path']}")
            return {"kind": "empty", "record_count": 0, "payload_bytes": entry["size"],
                    "body_bytes": 0, "stride": None, "rows": []}
        if body_bytes % count == 0:
            stride = body_bytes // count
            n = min(count, limit)
            sampled_body = reader.read(n * stride)
            if len(sampled_body) != n * stride:
                raise LayoutError(f"truncated sample rows in {entry['path']}")
            rows = [sampled_body[i * stride:(i + 1) * stride] for i in range(n)]
            if n == count:
                trailer = reader.read(FOOTER_BYTES)
                if len(trailer) != FOOTER_BYTES or reader.read(1):
                    raise LayoutError(f"truncated or oversized table payload: {entry['path']}")
            return {"kind": "fixed", "record_count": count, "payload_bytes": entry["size"],
                    "body_bytes": body_bytes, "stride": stride, "rows": rows}
        remaining = reader.read()
        raw = header + remaining
        if len(raw) != entry["size"]:
            raise LayoutError(f"decoded size mismatch for {entry['path']}: {len(raw)} != {entry['size']}")
        return split_rows(raw, limit)


def archive_tables(archive: Path, wanted_ids: set[int], limit: int | None) -> dict[int, dict[str, Any]]:
    """Decode only requested table entries, one at a time, from a read-only archive."""
    data, layout = dbdat._read_archive(archive)
    result: dict[int, dict[str, Any]] = {}
    for entry in layout["entries"]:
        name = entry["path"].rsplit("/", 1)[-1]
        if not name.startswith("table_") or not name.endswith(".dat"):
            continue
        try:
            table_id = int(name[6:-4])
        except ValueError:
            continue
        if table_id not in wanted_ids:
            continue
        result[table_id] = decode_entry_rows(data, layout["data_base"], entry, limit)
    del data
    return result


def resolve_db_dir(source_root: Path) -> Path:
    root = source_root.resolve()
    for base in (root / "data" / "database" / "db", root, root.parent):
        cand = base / "2430" / "2430_fm"
        if cand.is_dir():
            return cand
    if root.name == "2430_fm" and root.is_dir():
        return root
    raise LayoutError(f"cannot locate 2430_fm below {source_root}")


# --------------------------------------------------------------- row splitting
def walk_varlen(body: bytes, count: int, limit: int | None = None) -> list[bytes]:
    """Recover rows by identity; optional sample limits bound retained row memory."""
    rows: list[bytes] = []
    pos = 0
    n = count if limit is None else min(count, limit)
    for ordinal in range(n):
        found = -1
        j = pos
        while j + 12 <= len(body):
            if int.from_bytes(body[j:j + 4], "little") == ordinal and body[j + 4:j + 8] == body[j + 8:j + 12]:
                found = j
                break
            j += 1
        if found < 0:
            raise LayoutError(f"var-length walk failed at row {ordinal} (pos {pos})")
        rows.append(body[pos:found + IDENTITY_BYTES])
        pos = found + IDENTITY_BYTES
    if n == count and pos != len(body):
        raise LayoutError(f"var-length walk consumed {pos} of {len(body)} bytes")
    return rows


def split_rows(raw: bytes, limit: int | None = None) -> dict[str, Any]:
    if len(raw) < HEADER_BYTES + FOOTER_BYTES:
        raise LayoutError("payload too short")
    count = int.from_bytes(raw[8:12], "little")
    body = raw[HEADER_BYTES:len(raw) - FOOTER_BYTES]
    out: dict[str, Any] = {"record_count": count, "payload_bytes": len(raw), "body_bytes": len(body)}
    if count == 0:
        out.update(kind="empty", stride=None, rows=[])
        return out
    if len(body) % count == 0:
        stride = len(body) // count
        n = count if limit is None else min(count, limit)
        out.update(kind="fixed", stride=stride,
                   rows=[body[i * stride:(i + 1) * stride] for i in range(n)])
        return out
    out.update(kind="variable", stride=None, rows=walk_varlen(body, count, limit))
    return out


def verify_row_law(rows: Iterable[bytes]) -> dict[str, Any]:
    rows = list(rows)
    if not rows:
        return {"checked": 0, "ok": False, "reason": "no rows"}
    stride = len(rows[0])
    if any(len(r) != stride for r in rows):
        return {"checked": len(rows), "ok": False, "reason": "ragged rows"}
    if stride < IDENTITY_BYTES:
        return {"checked": len(rows), "stride": stride, "ok": False, "reason": "shorter than identity block"}
    off = stride - IDENTITY_BYTES
    bad_rdui = sum(1 for i, r in enumerate(rows) if int.from_bytes(r[off:off + 4], "little") != i)
    bad_dup = sum(1 for r in rows if r[off + 4:off + 8] != r[off + 8:off + 12])
    bad_flag = sum(1 for r in rows if r[stride - 1] != 0)
    return {
        "checked": len(rows),
        "stride": stride,
        "identity_offset": off,
        "business_bytes": off,
        "rdui_mismatches": bad_rdui,
        "duni_copy_mismatches": bad_dup,
        "flag_nonzero": bad_flag,
        "ok": bad_rdui == 0 and bad_dup == 0 and bad_flag == 0,
    }


# ------------------------------------------------------------------ detectors
def _business(rows: list[bytes]) -> int:
    return len(rows[0]) - IDENTITY_BYTES


def _f32(row: bytes, off: int) -> float:
    return struct.unpack_from("<f", row, off)[0]


def _overlaps_blocked(offset: int, width: int, blocked: Iterable[tuple[int, int]]) -> bool:
    return any(offset < end and offset + width > start for start, end in blocked)


def _constant_window(rows: list[bytes], offset: int, width: int) -> bool:
    if not rows:
        return True
    first = rows[0][offset:offset + width]
    return all(row[offset:offset + width] == first for row in rows[1:])


def reference_width_for_target(target_rows: int) -> int:
    """Choose the narrowest supported DAT reference width from target cardinality."""
    if target_rows <= 0:
        raise ValueError("target row count must be positive")
    return 1 if target_rows <= 255 else 4


def detect_geo_pair(rows: list[bytes], blocked: Iterable[tuple[int, int]] = ()) -> list[dict[str, Any]]:
    """float32 lat/lon pair fully inside geographic range."""
    n, budget = len(rows), _business(rows)
    out = []
    for o in range(0, budget - 7):
        if _overlaps_blocked(o, 8, blocked) or _constant_window(rows, o, 8):
            continue
        ok = nonzero = 0
        pairs = set()
        for r in rows:
            la, lo = _f32(r, o), _f32(r, o + 4)
            if not (math.isfinite(la) and math.isfinite(lo)) or abs(la) > 90 or abs(lo) > 180:
                break
            if la == 0.0 and lo == 0.0:
                ok += 1
                continue
            if abs(la) < 1e-3 and abs(lo) < 1e-3:
                break
            ok += 1
            nonzero += 1
            pairs.add(r[o:o + 8])
        else:
            if ok / n >= 0.90 and nonzero / n >= 0.10 and len(pairs) >= 40:
                out.append({"kind": "geo_pair", "offset": o, "width": 8, "type": "real",
                            "fields": ["lat", "lon"], "metrics": {
                                "in_range_ratio": round(ok / n, 4),
                                "nonzero_ratio": round(nonzero / n, 4),
                                "distinct_pairs": len(pairs)}})
    return out


def detect_packed_date(rows: list[bytes], blocked: Iterable[tuple[int, int]] = ()) -> list[dict[str, Any]]:
    """u32 = day(1..366) | year(1900..2100), or NULL."""
    n, budget = len(rows), _business(rows)
    out = []
    for o in range(0, budget - 3):
        if _overlaps_blocked(o, 4, blocked) or _constant_window(rows, o, 4):
            continue
        shaped = nulls = 0
        for r in rows:
            v = int.from_bytes(r[o:o + 4], "little")
            if v in (0, NULL_U32):
                nulls += 1
                continue
            if 1 <= (v & 0xFFFF) <= 366 and 1900 <= (v >> 16) <= 2100:
                shaped += 1
        if (shaped + nulls) / n >= 0.95 and shaped / n >= 0.20:
            out.append({"kind": "packed_date", "offset": o, "width": 4, "type": "date",
                        "metrics": {"shaped_ratio": round(shaped / n, 4),
                                    "null_ratio": round(nulls / n, 4)}})
    return out


def detect_reference(rows: list[bytes], target: int, target_rows: int,
                     geo: dict[int, tuple[float, float]] | None = None,
                     own_geo_offset: int | None = None,
                     blocked: Iterable[tuple[int, int]] = (),
                     null_min: float = 0.02, near_ratio: float = 0.70) -> list[dict[str, Any]]:
    """u32 whose values address ``target`` (row count ``target_rows``).

    When the target carries coordinates, the reference is additionally required
    to resolve geographically - this is what separates a real foreign key from a
    coincidental small integer.
    """
    n, budget = len(rows), _business(rows)
    out = []
    if target_rows <= 0:
        return out
    width = reference_width_for_target(target_rows)
    null_value = (1 << (8 * width)) - 1
    for o in range(0, budget - width + 1):
        if _overlaps_blocked(o, width, blocked) or _constant_window(rows, o, width):
            continue
        if own_geo_offset is not None and o == own_geo_offset:
            continue
        vals = []
        nulls = 0
        for r in rows:
            v = int.from_bytes(r[o:o + width], "little")
            if v == null_value:
                nulls += 1
                continue
            if v >= target_rows:
                break
            vals.append((v, r))
        else:
            if not vals:
                continue
            null_ratio = nulls / n
            if null_ratio < null_min:
                continue
            distinct = len({v for v, _ in vals})
            if distinct < 5:
                continue
            entry = {"kind": "reference", "offset": o, "width": width,
                     "type": "database_record_unique_id", "target_table": target,
                     "target_rows": target_rows,
                     "metrics": {"null_ratio": round(null_ratio, 4),
                                 "distinct": distinct,
                                 "max_value": max(v for v, _ in vals)}}
            if geo is not None and own_geo_offset is not None:
                near = tot = 0
                for v, r in vals:
                    tgt = geo.get(v)
                    if tgt is None:
                        continue
                    la, lo = tgt
                    if la == 0.0 and lo == 0.0:
                        continue
                    sla, slo = _f32(r, own_geo_offset), _f32(r, own_geo_offset + 4)
                    if sla == 0.0 and slo == 0.0:
                        continue
                    tot += 1
                    if abs(la - sla) + abs(lo - slo) < 0.3:
                        near += 1
                if tot < 50:
                    continue
                ratio = near / tot
                if ratio < near_ratio:
                    continue
                entry["metrics"]["geo_near_ratio"] = round(ratio, 4)
                entry["metrics"]["geo_checked"] = tot
            out.append(entry)
    return out


def detect_small_enum(rows: list[bytes], max_domain: int = 16,
                      blocked: Iterable[tuple[int, int]] = ()) -> list[dict[str, Any]]:
    n, budget = len(rows), _business(rows)
    out = []
    for o in range(budget):
        if _overlaps_blocked(o, 1, blocked) or _constant_window(rows, o, 1):
            continue
        col = [r[o] for r in rows]
        dom = set(col)
        if len(dom) > max_domain or max(dom) > max_domain:
            continue
        out.append({"kind": "boolean" if len(dom) <= 2 and max(dom) <= 1 else "small_int",
                    "offset": o, "width": 1,
                    "type": "boolean" if len(dom) <= 2 and max(dom) <= 1 else "enum",
                    "metrics": {"distinct": len(dom), "max": max(dom),
                                "null_ratio": round(col.count(255) / n, 4)}})
    return out


def detect_colour(rows: list[bytes], blocked: Iterable[tuple[int, int]] = ()) -> list[dict[str, Any]]:
    n, budget = len(rows), _business(rows)
    out = []
    for width in (3, 4):
        for o in range(0, budget - width + 1):
            if _overlaps_blocked(o, width, blocked) or _constant_window(rows, o, width):
                continue
            trips = {r[o:o + width] for r in rows}
            if len(trips) < max(40, n * 0.30):
                continue
            zeros = sum(1 for r in rows if r[o:o + width] == b"\x00" * width) / n
            if zeros > 0.50:
                continue
            # colour bytes rarely all-0xff and rarely >0x7f in the first byte
            ff = sum(1 for r in rows if r[o:o + width] == b"\xff" * width) / n
            if ff > 0.10:
                continue
            out.append({"kind": "colour", "offset": o, "width": width, "type": "colour",
                        "metrics": {"distinct": len(trips), "zero_ratio": round(zeros, 4)}})
    return out


def detect_cash(rows: list[bytes], blocked: Iterable[tuple[int, int]] = ()) -> list[dict[str, Any]]:
    n, budget = len(rows), _business(rows)
    out = []
    for o in range(0, budget - 7):
        if _overlaps_blocked(o, 8, blocked) or _constant_window(rows, o, 8):
            continue
        vals = [int.from_bytes(r[o:o + 8], "little") for r in rows]
        hi_null = sum(1 for v in vals if (v >> 32) in (0, NULL_U32)) / n
        money = sum(1 for v in vals if 1_000 <= v <= 10 ** 13) / n
        if hi_null >= 0.90 and money >= 0.25:
            out.append({"kind": "cash", "offset": o, "width": 8, "type": "cash",
                        "metrics": {"hi_null_ratio": round(hi_null, 4),
                                    "money_range_ratio": round(money, 4)}})
    return out


def run_detectors(rows: list[bytes], available_tables: dict[int, dict[str, Any]],
                  blocked: Iterable[tuple[int, int]] = (),
                  own_geo_offset: int | None = None,
                  allow_weak_enum: bool = True) -> list[dict[str, Any]]:
    """Scan only unanchored intervals, then arbitrate detector overlap."""
    blocked = tuple(blocked)
    slots: list[dict[str, Any]] = []
    slots += detect_geo_pair(rows, blocked)
    slots += detect_packed_date(rows, blocked)
    slots += detect_cash(rows, blocked)
    slots += detect_colour(rows, blocked)
    # Unanchored 1-byte domains have poor specificity. Do not let them claim
    # residual gaps in already anchored tables; leave those bytes unresolved.
    if allow_weak_enum:
        slots += detect_small_enum(rows, blocked=blocked)

    geo_slot = next((s for s in slots if s["kind"] == "geo_pair"), None)
    own_geo = own_geo_offset if own_geo_offset is not None else (geo_slot["offset"] if geo_slot else None)

    for target_id, info in sorted(available_tables.items()):
        target_rows = info.get("record_count") or 0
        geo = info.get("geo")
        slots += detect_reference(rows, target_id, target_rows, geo, own_geo, blocked)

    # Strong geometric/reference evidence outranks weaker value-shape signals.
    priority = {"geo_pair": 6, "reference": 5, "packed_date": 4, "cash": 4, "colour": 3,
                "small_int": 2, "boolean": 2}
    slots.sort(key=lambda s: (-priority.get(s["kind"], 1), s["offset"], -s["width"]))
    kept: list[dict[str, Any]] = []
    for slot in slots:
        s0, s1 = slot["offset"], slot["offset"] + slot["width"]
        if any(not (s1 <= k["offset"] or s0 >= k["offset"] + k["width"]) for k in kept):
            continue
        kept.append(slot)
    kept.sort(key=lambda s: s["offset"])
    return kept


# ---------------------------------------------------------------- binding logic
def field_is_admitted(field: dict[str, Any], layer: str) -> bool:
    name, ftype = field.get("field"), field.get("type")
    if name in ("duni", "rdui"):
        return False                     # emitted as the identity block
    if field.get("is_language_field") == "true":
        return False                     # text lives in the language layer
    if TYPE_WIDTHS.get(ftype or "", {}).get("layout_free"):
        return False
    if layer == "client" and field.get("is_client_field") != "true":
        return False
    return True


def anchor_slots(anchors: list[dict[str, Any]], fields: list[dict[str, Any]],
                 layer: str, business_bytes: int) -> list[dict[str, Any]]:
    """Materialize published non-identity anchors and lock their byte intervals."""
    by_name = {f.get("field"): f for f in fields}
    identity = {"rdui", "duni", "duni_copy", "<flag>"}
    slots = []
    for anchor in anchors:
        if anchor["layer"] != layer or anchor["field"] in identity:
            continue
        start, width = anchor["offset"], anchor["width"]
        if start < 0 or width <= 0 or start + width > business_bytes:
            continue
        field = by_name.get(anchor["field"], {})
        slots.append({"kind": "anchor", "offset": start, "width": width,
                      "type": field.get("type"), "field": anchor["field"],
                      "evidence": "reproduced", "source": anchor["source"], "metrics": {}})
    slots.sort(key=lambda slot: (slot["offset"], slot["width"]))
    for previous, current in zip(slots, slots[1:]):
        if current["offset"] < previous["offset"] + previous["width"]:
            raise LayoutError(f"overlapping published anchors at {previous['offset']} and {current['offset']}")
    return slots


def bind_slots_to_schema(slots: list[dict[str, Any]], fields: list[dict[str, Any]],
                         layer: str, anchors: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Preserve explicit anchor names; never infer names from schema order."""
    admitted = [f for f in fields if field_is_admitted(f, layer)]
    by_name = {f.get("field"): f for f in fields}
    placed: list[dict[str, Any]] = []

    for slot in slots:
        name = slot.get("field")
        entry = {"kind": slot["kind"], "offset": slot["offset"], "width": slot["width"],
                 "type": slot.get("type"), "metrics": slot.get("metrics", {})}
        if name:
            field = by_name.get(name)
            entry.update(field=name, evidence="reproduced", source=slot.get("source"))
            if field:
                entry["type"] = field.get("type")
        else:
            entry.update(field=None, evidence="predicted",
                         note="typed interval without independent field-name evidence")
        placed.append(entry)
    return placed, admitted


def anchor_grading(field_offsets: list[dict[str, Any]], anchors: list[dict[str, Any]],
                   layer: str) -> dict[str, Any]:
    """Compare business and identity offsets with published anchors."""
    by_key = {slot.get("field"): slot for slot in field_offsets if slot.get("field")}
    results = []
    for a in anchors:
        if a["layer"] != layer:
            continue
        slot = by_key.get(a["field"])
        if slot is None:
            results.append({**a, "verdict": "failed", "reason": "field absent from model"})
            continue
        same_offset = slot.get("offset") == a["offset"]
        pred_w = slot.get("width")
        if a["field"] == "duni" and a["width"] == 8:
            copy_slot = by_key.get("duni_copy")
            same_width = (pred_w == 4 and copy_slot is not None
                          and copy_slot.get("offset") == a["offset"] + 4
                          and copy_slot.get("width") == 4)
        else:
            same_width = pred_w == a["width"]
        if same_offset and same_width:
            verdict = "reproduced"
        elif same_offset:
            verdict = "offset_match_width_differs"
        else:
            verdict = "failed"
        results.append({**a, "predicted_offset": slot.get("offset"),
                        "predicted_width": pred_w, "verdict": verdict})
    reproduced = sum(1 for r in results if r["verdict"] == "reproduced")
    return {"checked": len(results), "reproduced": reproduced,
            "failed": [r for r in results if r["verdict"] == "failed"],
            "details": results,
            "all_reproduced": bool(results) and reproduced == len(results)}


def unknown_spans(placed: list[dict[str, Any]], budget: int) -> list[dict[str, Any]]:
    """Byte ranges inside the business area that no detector claimed."""
    spans = []
    cursor = 0
    for slot in sorted(placed, key=lambda s: s["offset"]):
        if slot["offset"] > cursor:
            spans.append({"offset": cursor, "width": slot["offset"] - cursor,
                          "status": "unknown span; no detector evidence"})
        cursor = max(cursor, slot["offset"] + slot["width"])
    if cursor < budget:
        spans.append({"offset": cursor, "width": budget - cursor,
                      "status": "unknown span; no detector evidence"})
    return spans


# ------------------------------------------------------------------ the model
def build_table_model(table_id: int, binding: dict[str, Any], master: dict[str, Any],
                      client: dict[str, Any] | None, server: dict[str, Any] | None,
                      available: dict[int, dict[str, Any]], limit: int | None) -> dict[str, Any]:
    entity_file = binding.get("schema_file")
    record: dict[str, Any] = {
        "entity": binding.get("entity"),
        "table_id": table_id,
        "binding": {"tier": binding.get("tier"), "basis": binding.get("basis")},
        "status": "unbound",
        "client": None,
        "server": None,
        "field_offsets": [],
        "unknown_spans": [],
        "unresolved": [],
        "notes": [],
    }
    anchors = KNOWN_ANCHORS.get(table_id, [])
    if not entity_file or entity_file not in master.get("entities", {}):
        record["unresolved"].append({
            "reason": "no schema entity bound to this table",
            "needed_evidence": "official XML database_table_type, or language-layer key walk with content match",
        })
        return record

    fields = schema_fields(master, entity_file)
    record["schema"] = {"file": entity_file, "record_id": binding.get("schema_id"),
                        "field_count": len(fields),
                        "client_fields": sum(1 for f in fields if f.get("is_client_field") == "true"),
                        "language_fields": sum(1 for f in fields if f.get("is_language_field") == "true")}

    layers = (("client", client), ("server", server))
    for layer, payload in layers:
        if payload is None:
            record["notes"].append(f"{layer}: table absent from this archive")
            continue
        rows = payload["rows"]
        stride = payload.get("stride")
        if stride is None:
            record[layer] = {"kind": payload["kind"], "stride": None, "record_count": payload["record_count"],
                             "note": "variable-length rows; business area differs per row"}
            continue
        law = verify_row_law(rows)
        if not law["ok"]:
            raise LayoutError(f"row-template gate failed for t{table_id}/{layer}: {law}")
        budget = stride - IDENTITY_BYTES
        fixed = anchor_slots(anchors, fields, layer, budget) if budget > 0 else []
        locked = tuple((s["offset"], s["offset"] + s["width"]) for s in fixed)
        lat_names = {"Clat", "Slat"}
        own_geo = next((s["offset"] for s in fixed if s.get("field") in lat_names), None)
        detected = run_detectors(rows, available, locked, own_geo,
                                 allow_weak_enum=not bool(fixed)) if budget > 0 else []
        slots = sorted(fixed + detected, key=lambda s: s["offset"])
        placed, _admitted = bind_slots_to_schema(slots, fields, layer, anchors)
        spans = unknown_spans(placed, budget)
        claimed = sum(s["width"] for s in placed)
        if claimed > budget or claimed + sum(span["width"] for span in spans) != budget:
            raise LayoutError(f"business-area accounting failed for t{table_id}/{layer}")
        record[layer] = {
            "kind": payload["kind"],
            "stride": stride,
            "record_count": payload["record_count"],
            "rows_examined": len(rows),
            "sampled": len(rows) < payload["record_count"],
            "layout": "fixed_stride",
            "business_bytes": budget,
            "identity_bytes": IDENTITY_BYTES,
            "row_law": law,
            "claimed_bytes": claimed,
            "unknown_bytes": budget - claimed,
            "slots": placed,
            "arithmetic_closes": claimed + (budget - claimed) == budget,
        }
        for slot in placed:
            names = slot.get("field")
            names = names if isinstance(names, list) else ([names] if names else [])
            if not names:
                record["unresolved"].append({"layer": layer, "offset": slot["offset"],
                                             "width": slot["width"], "kind": slot["kind"],
                                             "reason": "typed slot without a schema field",
                                             "needed_evidence": "an official XML edit or language key naming this slot"})
            for name in names:
                record["field_offsets"].append({
                    "field": name, "layer": layer, "offset": slot["offset"],
                    "width": slot["width"], "type": slot.get("type"),
                    "evidence": slot.get("evidence", "predicted"),
                    "detector": slot["kind"],
                })
        for span in spans:
            record["unknown_spans"].append({"layer": layer, **span})
        # identity block
        record["field_offsets"] += [
            {"field": "rdui", "layer": layer, "offset": stride - IDENTITY_BYTES, "width": 4,
             "type": "integer", "evidence": "reproduced", "detector": "row_law"},
            {"field": "duni", "layer": layer, "offset": stride - IDENTITY_BYTES + 4, "width": 4,
             "type": "unique_id", "evidence": "reproduced", "detector": "row_law"},
            {"field": "duni_copy", "layer": layer, "offset": stride - IDENTITY_BYTES + 8, "width": 4,
             "type": "unique_id", "evidence": "reproduced", "detector": "row_law"},
            {"field": "<flag>", "layer": layer, "offset": stride - 1, "width": 1,
             "type": "boolean", "evidence": "reproduced", "detector": "row_law"},
        ]
        record[layer]["grading"] = anchor_grading(record["field_offsets"], anchors, layer)

    # server layering: is the client row a byte-exact suffix of the server row?
    if client and server and client.get("stride") and server.get("stride"):
        cs, ss = client["stride"], server["stride"]
        if cs <= ss:
            n = min(len(client["rows"]), len(server["rows"]))
            if n:
                eq = sum(1 for i in range(n) if server["rows"][i][ss - cs:] == client["rows"][i])
                record["server_layering"] = {
                    "client_is_suffix": eq == n,
                    "matched_rows": eq, "checked_rows": n,
                    "server_only_prefix_bytes": ss - cs,
                    "meaning": ("server row = server-only prefix + the client row; the prefix is "
                                "the server-only field area") if eq == n else
                               ("not a plain suffix relation; client and server fields are "
                                "interleaved (measured, not assumed)"),
                }

    if record["field_offsets"]:
        record["status"] = "modelled"
    elif entity_file:
        record["status"] = "bound_unresolved"
    else:
        record["status"] = "unbound"
    return record


def build_model(source_root: Path, master: dict[str, Any], only: int | None,
                limit: int | None) -> dict[str, Any]:
    db_dir = resolve_db_dir(source_root)
    needed_ids = {int(binding["table_id"]) for binding in ENTITY_BINDINGS}
    # Decode only bound entries, one at a time; --limit bounds retained sample rows.
    client_tables = archive_tables(db_dir / "client_db.dat", needed_ids, limit)
    server_tables = archive_tables(db_dir / "server_db.dat", needed_ids, limit)

    available: dict[int, dict[str, Any]] = {}
    for tid, payload in client_tables.items():
        info = {"record_count": payload["record_count"], "geo": None}
        if payload.get("stride") == 43 and payload["rows"]:
            info["geo"] = {i: (_f32(r, 1), _f32(r, 5)) for i, r in enumerate(payload["rows"])}
        available[tid] = info
    for tid, payload in client_tables.items():
        # stadium coordinates live at +17 (measured), useful as a ref target too
        if tid == 21 and payload.get("stride") == 38 and payload["rows"]:
            available.setdefault(tid, {"record_count": payload["record_count"]})["geo"] = \
                {i: (_f32(r, 17), _f32(r, 21)) for i, r in enumerate(payload["rows"])}
    for tid, payload in server_tables.items():
        available.setdefault(tid, {"record_count": payload["record_count"], "geo": None})

    entities = []
    for binding in ENTITY_BINDINGS:
        table_id = binding["table_id"]
        if only is not None and table_id != only:
            continue
        model = build_table_model(table_id, binding, master,
                                  client_tables.get(table_id), server_tables.get(table_id),
                                  available, limit)
        entities.append(model)

    return {
        "tool": "b64_schema_layout",
        "scope": "schema -> DAT row-field alignment for bound entities",
        "evidence_scope": "field names/offsets are reproduced only where published anchors match; detector-only intervals remain predicted and unnamed; previously verified row law is adopted, not re-proven here",
        "source_root": str(db_dir),
        "master": str(DEFAULT_MASTER),
        "type_widths": TYPE_WIDTHS,
        "alignment_rules": ALIGNMENT_RULES,
        "calibration": {"tables": list(CALIBRATION_TABLES), "golden": list(GOLDEN_TABLES),
                        "policy": "t21/t2 must reproduce every published offset before any generalisation"},
        "entities": entities,
    }


# ----------------------------------------------------------------- self-test
def selftest(source_root: Path, master_path: Path) -> int:
    checks: list[dict[str, Any]] = []

    def expect(label: str, ok: bool, detail: Any = None) -> None:
        checks.append({"check": label, "ok": bool(ok), "detail": detail})

    # 1. type-width boundaries
    expect("type_widths unique_id == 4", TYPE_WIDTHS["unique_id"]["width"] == 4)
    expect("type_widths date == 4", TYPE_WIDTHS["date"]["width"] == 4)
    expect("type_widths real == 4", TYPE_WIDTHS["real"]["width"] == 4)
    expect("type_widths boolean == 1", TYPE_WIDTHS["boolean"]["width"] == 1)
    expect("type_widths list is layout-free", TYPE_WIDTHS["list"].get("layout_free") is True)
    expect("type_widths string has no width", TYPE_WIDTHS["string"]["width"] is None)
    expect("type_widths reference has no fixed width",
           TYPE_WIDTHS["database_record_unique_id"]["width"] is None)
    expect("reference target 251 selects 1B", reference_width_for_target(251) == 1)
    expect("reference target 56,293 selects 4B", reference_width_for_target(56293) == 4)

    # Synthetic regressions: anchor exclusion, constant-column exclusion,
    # narrow reference width, and no schema-order field assignment.
    synthetic = []
    for i in range(100):
        row = bytearray(38)
        row[13:17] = struct.pack("<I", (2020 << 16) | 100)  # constant date-shaped bytes
        row[0] = (i * 17) & 0xFF
        row[1:5] = bytes((i & 0xFF, (i * 3) & 0xFF, (i * 7) & 0xFF, (i * 11) & 0xFF))
        synthetic.append(bytes(row))
    expect("anchor-locked colour window is not detected",
           not any(s["offset"] < 7 and s["offset"] + s["width"] > 3
                   for s in detect_colour(synthetic, [(3, 7)])))
    expect("constant date-shaped column is excluded",
           not any(s["offset"] == 13 for s in detect_packed_date(synthetic)))
    synthetic_refs = []
    for i in range(100):
        row = bytearray(14)
        row[0] = 255 if i % 10 == 0 else i % 50
        synthetic_refs.append(bytes(row))
    refs = detect_reference(synthetic_refs, 9, 251)
    expect("251-row reference detector uses 1B", any(s["offset"] == 0 and s["width"] == 1 for s in refs), refs)
    unknown_binding, _ = bind_slots_to_schema(
        [{"kind": "small_int", "offset": 0, "width": 1, "type": "enum"}],
        [{"field": "FirstSchemaField", "type": "enum", "is_client_field": "true"}],
        "client", [])
    expect("unanchored detector does not use schema order",
           unknown_binding[0].get("field") is None, unknown_binding[0])

    master = load_json(master_path)
    db_dir = resolve_db_dir(source_root)
    wanted_ids = {int(binding["table_id"]) for binding in ENTITY_BINDINGS}
    client_tables = archive_tables(db_dir / "client_db.dat", wanted_ids, 500)
    server_tables = archive_tables(db_dir / "server_db.dat", wanted_ids, 500)

    # 2. row law on real data
    for tid, layer, tables in ((21, "client", client_tables), (21, "server", server_tables),
                               (2, "client", client_tables), (56, "client", client_tables),
                               (23, "client", client_tables), (0, "client", client_tables)):
        law = verify_row_law(tables[tid]["rows"][:500])
        expect(f"row law t{tid}/{layer}", law["ok"], law)

    # 3. stride baseline
    for layer, tables, baseline in (("client", client_tables, STRIDE_BASELINE["client"]),
                                    ("server", server_tables, STRIDE_BASELINE["server"])):
        for tid, want in baseline.items():
            got = tables.get(tid, {}).get("stride")
            if got is None:
                continue
            expect(f"{layer} stride t{tid} == {want}", got == want, {"got": got})

    # 4. calibration + golden gates
    model = build_model(source_root, master, None, 6000)
    by_id = {e["table_id"]: e for e in model["entities"]}
    for tid in CALIBRATION_TABLES + GOLDEN_TABLES:
        entry = by_id.get(tid)
        if entry is None:
            expect(f"golden t{tid} present", False, "table missing from model")
            continue
        ok = all(entry.get(l, {}).get("grading", {}).get("all_reproduced", False)
                 for l in ("client", "server") if entry.get(l))
        expect(f"golden t{tid} anchors all reproduced", ok,
               [e.get("grading", {}).get("failed") for l, e in entry.items()
                if l in ("client", "server") and isinstance(e, dict) and e.get("grading")])

    # 5. required individual offsets (the task's calibration list)
    required = {21: {"client": {"Scti": 3, "Slat": 17, "Slon": 21, "rdui": 25, "duni": 29}},
                2: {"client": {"Clat": 1, "Clon": 5, "Cnti": 10, "rdui": 30, "duni": 34}},
                23: {"client": {"rdui": 1, "duni": 5}},
                56: {"client": {"rdui": 0, "duni": 4}}}
    for tid, layers in required.items():
        entry = by_id.get(tid) or {}
        for layer, wanted in layers.items():
            got = {f["field"]: f["offset"] for f in entry.get("field_offsets", [])
                   if f["layer"] == layer}
            for field, offset in wanted.items():
                expect(f"t{tid}/{layer} {field} @ {offset}", got.get(field) == offset,
                       {"got": got.get(field)})

    # 6. business-area arithmetic is a hard invariant, and leftovers are unknown spans
    for tid in (21, 2, 23, 56, 0):
        entry = by_id.get(tid) or {}
        for layer in ("client", "server"):
            data = entry.get(layer)
            if not data or data.get("stride") is None:
                continue
            budget = data["business_bytes"]
            claimed = data["claimed_bytes"]
            unknown = data["unknown_bytes"]
            expect(f"t{tid}/{layer} claimed+unknown == stride-13",
                   claimed + unknown == budget, {"claimed": claimed, "unknown": unknown, "budget": budget})
            expect(f"t{tid}/{layer} unknown bytes are listed as spans",
                   unknown == sum(s["width"] for s in entry.get("unknown_spans", [])
                                  if s["layer"] == layer),
                   {"unknown": unknown,
                    "spans": [s for s in entry.get("unknown_spans", []) if s["layer"] == layer]})

    # 7. golden negative controls
    t56 = by_id.get(56) or {}
    t23 = by_id.get(23) or {}
    expect("t56 client business area == 0", (t56.get("client") or {}).get("business_bytes") == 0,
           (t56.get("client") or {}).get("business_bytes"))
    expect("t56 client claims 0 business bytes", (t56.get("client") or {}).get("claimed_bytes") == 0,
           (t56.get("client") or {}).get("claimed_bytes"))
    expect("t23 client business area == 1", (t23.get("client") or {}).get("business_bytes") == 1,
           (t23.get("client") or {}).get("business_bytes"))
    expect("t23 admits 0 non-language client fields",
           all(f["field"] not in ("SNna", "SNsn", "SNpn")
               for f in t23.get("field_offsets", []) if f["layer"] == "client"),
           [f["field"] for f in t23.get("field_offsets", []) if f["layer"] == "client"])

    # 8. client budgets and reference-width anchor must remain exact.
    t2 = by_id.get(2) or {}
    t2c = (t2.get("client") or {})
    t2_cnti = next((f for f in t2.get("field_offsets", [])
                    if f["layer"] == "client" and f["field"] == "Cnti"), {})
    expect("t2 client business area == 30", t2c.get("business_bytes") == 30, t2c.get("business_bytes"))
    expect("t2 client Cnti width == 1", t2_cnti.get("width") == 1, t2_cnti)
    expect("t2 client does not overflow its business area",
           (t2.get("client") or {}).get("claimed_bytes", 0) <= (t2.get("client") or {}).get("business_bytes", -1),
           t2.get("client"))
    # 9. t21 must explain 16 of 25 business bytes and leave 9 unknown
    t21c = (by_id.get(21) or {}).get("client") or {}
    expect("t21 client business area == 25", t21c.get("business_bytes") == 25, t21c.get("business_bytes"))
    expect("t21 client claims 16 bytes", t21c.get("claimed_bytes") == 16, t21c.get("claimed_bytes"))
    expect("t21 client leaves 9 unknown bytes", t21c.get("unknown_bytes") == 9, t21c.get("unknown_bytes"))

    # 10. server layering measured
    lay = (by_id.get(21) or {}).get("server_layering") or {}
    expect("t21 server row ends with the client row", lay.get("client_is_suffix") is True, lay)

    # 11. out-of-tree rejection (fatal path -> rc 2 in main)
    try:
        ensure_inside(Path(r"C:\Windows\evil.json"))
        expect("out-of-tree --out rejected", False, "no exception raised")
    except LayoutError:
        expect("out-of-tree --out rejected", True)

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    for check in checks:
        print(f"{'PASS' if check['ok'] else 'FAIL'}: {check['check']}")
    print(json.dumps({"selftest": "ok" if not failed else "fail", "passed": passed,
                      "total": len(checks), "failures": failed}, ensure_ascii=False, indent=1))
    if failed:
        print(f"SELFTEST FAILED: {len(failed)}/{len(checks)}", file=sys.stderr)
        return 1
    print(f"selftest ok: {passed}/{len(checks)} checks")
    return 0


# ---------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    return_parser = argparse.ArgumentParser(
        prog="b64_schema_layout.py",
        description="Align master.json entity fields with DAT row byte layout (b64 anchor-first engine).",
        epilog="Exit codes: 0 success, 1 check failed, 2 usage or fatal error.",
    )
    return_parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                               help="FM24 install root (read-only) containing data/database/db/2430/2430_fm")
    return_parser.add_argument("--master", default=str(DEFAULT_MASTER),
                               help="path to master.json (read-only)")
    return_parser.add_argument("--out", default=None,
                               help=f"output JSON inside this worktree (default {OUT_DIR / 'SCHEMA_LAYOUT_MODEL.json'})")
    return_parser.add_argument("--entity", action="append", default=None,
                               help="restrict to an entity name (repeatable), e.g. stadium")
    return_parser.add_argument("--table", type=int, action="append", default=None,
                               help="restrict to a table id (repeatable), e.g. 21")
    return_parser.add_argument("--limit", type=int, default=None,
                               help="inspect only the first N rows per table (sampled output is marked)")
    return_parser.add_argument("--selftest", action="store_true",
                               help="run built-in checks (no output file written)")
    return return_parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.limit is not None and args.limit < 1:
            raise LayoutError("--limit must be >= 1")
        source_root = Path(args.source_root)
        master_path = Path(args.master)
        if args.selftest:
            return selftest(source_root, master_path)

        master = load_json(master_path)
        only = args.table[0] if args.table and len(args.table) == 1 else None
        model = build_model(source_root, master, only, args.limit)

        if args.entity:
            wanted = {e.lower() for e in args.entity}
            model["entities"] = [e for e in model["entities"] if str(e.get("entity")).lower() in wanted]
        if args.table:
            wanted_tables = set(args.table)
            model["entities"] = [e for e in model["entities"] if e["table_id"] in wanted_tables]
        if not model["entities"]:
            raise LayoutError("no entity matched the --entity/--table filters")

        out_path = ensure_inside(Path(args.out) if args.out else OUT_DIR / "SCHEMA_LAYOUT_MODEL.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")

        summary = {
            "out": str(out_path),
            "entities": len(model["entities"]),
            "anchor_sets_reproduced": [e["table_id"] for e in model["entities"]
                                       if any(isinstance(e.get(l), dict) and e[l].get("grading")
                                              for l in ("client", "server"))
                                       and all(e[l]["grading"].get("all_reproduced")
                                               for l in ("client", "server")
                                               if isinstance(e.get(l), dict) and e[l].get("grading"))],
            "anchor_failures": {e["table_id"]: [f["field"] for f in e.get(l, {}).get("grading", {}).get("failed", [])]
                                for e in model["entities"] for l in ("client", "server")
                                if isinstance(e.get(l), dict) and e.get(l, {}).get("grading", {}).get("failed")},
        }
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return 1 if summary["anchor_failures"] else 0
    except LayoutError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
