#!/usr/bin/env python3
"""Evidence-based FM24 DBID/duni/rdui candidate provider.

The pure allocator accepts a per-table set of IDs and returns (duni, rdui).
The editor_gen adapter is ``provide_id(kind, context)`` and returns one scalar,
matching editor_gen.py's FILE.py:function hook contract.

No game/editor process is launched. DBDAT inputs are read-only. The optional
--audit command writes only inside the workspace.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import secrets
import struct
import sys
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
DBDAT_DIR = Path(r"<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm")
DECODED_DIR = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
EDITOR_DATA_DIR = ROOT / "reports" / "editor_data"
DBDAT_REPORT_DIR = ROOT / "reports" / "dbdat_decode"
DEFAULT_AUDIT = DBDAT_REPORT_DIR / "id_allocation_samples.json"
PROPERTY_MAP = ROOT / "reports" / "editor_gen" / "property_map.json"
UINT32_MAX = 0xFFFFFFFF
RDUi_MIN = 1
RDUi_MAX = 999_999_999
ADDR_VALUE = int.from_bytes(b"ADDR", "big")

TABLE_ALIASES = {
    "person": 1,
    "people": 1,
    "player": 1,
    "club": 3,
    "stadium": 21,
    "competition": 25,
    "comp": 25,
    "nation": 10,
    "nation_candidate": 10,
    "nation_name": 9,
    "city": 2,
    "award": 0,
    "currency": 41,
    "agreement": 56,
}

# Safe allocation is conditional on a complete, same-table identity set. These
# blocks are observed allocations, not free intervals; never reuse their IDs.
OBSERVED_NEW_ID_BLOCKS = {
    1: {"entity": "person", "ranges": [[2_002_250_001, 2_002_250_544]], "complete_base": False},
    3: {"entity": "club", "ranges": [[2_001_250_001, 2_001_250_032]], "complete_base": False},
    25: {"entity": "competition", "ranges": [[2_000_340_047, 2_000_340_047],
                                                [2_000_340_058, 2_000_340_058],
                                                [2_000_341_001, 2_000_341_002],
                                                [2_000_341_010, 2_000_341_019]],
         "complete_base": True},
}

TABLE_LABELS = {
    0: "award", 2: "city", 3: "club", 8: "language", 9: "nation-name",
    10: "nation", 21: "stadium", 24: "team/club-linked", 25: "competition",
    41: "currency", 56: "agreement-candidate",
}

# editor_gen.py invokes the provider once per generated XML scalar. Keep the
# per-process IDs issued by this adapter collision-free in addition to the
# caller's explicit seen sets.
_SESSION_DUNI: dict[int, set[int]] = {}
_SESSION_RDUI: set[int] = set()
_SESSION_ROW_RDUI: dict[int, set[int]] = {}
_DEFAULT_EVIDENCE: dict[str, Any] | None = None


def normalize_table_type(table_type: int | str) -> int:
    if isinstance(table_type, bool):
        raise ValueError("table_type must be an integer or entity name")
    text = str(table_type).strip()
    if text.isdecimal():
        value = int(text)
    else:
        key = text.casefold().replace(" ", "_").replace("-", "_")
        if key not in TABLE_ALIASES:
            raise ValueError(f"unknown table_type {table_type!r}; pass its numeric dbts code")
        value = TABLE_ALIASES[key]
    if not 0 <= value <= 255:
        raise ValueError(f"table_type outside byte range: {value}")
    return value


def _as_int(value: int | str) -> int:
    if isinstance(value, bool):
        raise ValueError("boolean is not an ID")
    try:
        if isinstance(value, str):
            try:
                return int(value, 0)
            except ValueError:
                return int(value, 10)
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid ID value {value!r}") from exc


def encode_duni(dbid: int | str) -> int:
    """Encode a 32-bit database ID as the observed repeated-u32 uint64 duni."""
    value = _as_int(dbid)
    if not 0 <= value <= UINT32_MAX:
        raise ValueError(f"DBID outside uint32 range: {value}")
    return (value << 32) | value


def split_duni(value: int | str) -> tuple[int, int, bool]:
    """Return (high_u32, low_u32, repeated) for a wire duni."""
    raw = _as_int(value)
    if not 0 <= raw <= 0xFFFFFFFFFFFFFFFF:
        raise ValueError(f"duni outside uint64 range: {raw}")
    return raw >> 32, raw & UINT32_MAX, (raw >> 32) == (raw & UINT32_MAX)


def _seen_values(values: Iterable[int | str] | None) -> set[int]:
    if values is None:
        return set()
    result = set()
    for value in values:
        number = _as_int(value)
        if number < 0 or number > 0xFFFFFFFFFFFFFFFF:
            raise ValueError(f"seen ID outside uint64 range: {number}")
        result.add(number)
    return result


def _dbids_from_duni(seen_duni: Iterable[int | str] | None) -> set[int]:
    """Extract low DBID candidates from raw DBIDs and all observed duni forms.

    Non-repeated legacy duni values are retained as exact collision keys and
    their low word is also reserved; the two observed ADDR exceptions use that
    low word as the DBID candidate but cannot be regenerated from DBID alone.
    """
    exact = _seen_values(seen_duni)
    result: set[int] = set()
    for value in exact:
        if value <= UINT32_MAX:
            result.add(value)
        else:
            result.add(value & UINT32_MAX)
    return result


def allocate_dbid(table_type: int | str,
                  seen_duni: Iterable[int | str]) -> int:
    """Return the next per-table DBID candidate: max(seen low-u32)+1.

    ``seen_duni`` may contain uint32 DBIDs or uint64 duni values. Callers must
    provide a complete set for the target table; no global/cross-table maximum
    is used. The corpus supports this append policy directly for competition
    IDs and shows contiguous person/club addition blocks, but does not reveal
    every table's high-water mark.
    """
    normalize_table_type(table_type)
    exact = _seen_values(seen_duni)
    used_dbids = _dbids_from_duni(exact)
    if not used_dbids:
        raise ValueError("seen_duni is empty; refusing to invent a starting DBID")
    candidate = max(used_dbids) + 1
    while candidate <= UINT32_MAX:
        wire = encode_duni(candidate)
        if candidate not in used_dbids and wire not in exact:
            return candidate
        candidate += 1
    raise OverflowError("no free uint32 DBID remains above the observed high-water mark")


def allocation_window(table_type: int | str,
                      seen_duni: Iterable[int | str],
                      *, complete: bool = False) -> dict[str, Any]:
    """Describe the append-only candidate interval for one table-local ID space.

    The interval starts above the observed high-water mark; gaps below that
    mark are intentionally never filled. It is a *conditional* safe window:
    ``complete`` must only be true when the caller supplied the full identity
    set for the target table/database build. The allocator still collision-
    checks every candidate against the supplied set.
    """
    table = normalize_table_type(table_type)
    used = _dbids_from_duni(seen_duni)
    if not used:
        raise ValueError("seen_duni is empty; no allocation interval can be derived")
    low, high = min(used), max(used)
    first = allocate_dbid(table, seen_duni)
    return {
        "table_type": table,
        "entity_candidate": TABLE_LABELS.get(table, f"table_{table}"),
        "observed_unique_dbid_count": len(used),
        "observed_min": low,
        "observed_max": high,
        "holes_between_observed_min_max": max(0, high - low + 1 - len(used)),
        "first_candidate_max_plus_one": first,
        "candidate_interval_inclusive": [first, UINT32_MAX],
        "interval_is_conditionally_safe": bool(complete),
        "complete_same_table_identity_set_required": True,
        "policy": "append above same-table high-water mark; preserve holes; reject any collision",
    }


def allocate_rdui(table_type: int | str,
                  seen_rdui: Iterable[int | str] | None = None,
                  *, seed: int | str | bytes | None = None) -> int:
    """Return a fresh random-like db_changes rdui in [1, 999,999,999].

    The editor's RNG/seed was not recovered. Without ``seed`` this uses
    SystemRandom; with ``seed`` it is deterministic for reproducible generation.
    Collision checks apply to the supplied per-file seen set.
    """
    table = normalize_table_type(table_type)
    used = {value & UINT32_MAX for value in _seen_values(seen_rdui)}
    if seed is None:
        for _ in range(10_000):
            candidate = secrets.randbelow(RDUi_MAX) + RDUi_MIN
            if candidate not in used:
                return candidate
        raise RuntimeError("unable to find a free rdui after 10,000 random attempts")
    if isinstance(seed, bytes):
        seed_text = seed.hex()
    else:
        seed_text = str(seed)
    for attempt in range(10_000):
        material = f"FM24-rdui-v1|{table}|{seed_text}|{attempt}".encode("utf-8")
        candidate = int.from_bytes(hashlib.sha256(material).digest()[:8], "little") % RDUi_MAX + RDUi_MIN
        if candidate not in used:
            return candidate
    raise RuntimeError("unable to find a free deterministic rdui after 10,000 attempts")


def allocate_ids(table_type: int | str,
                 seen_duni: Iterable[int | str],
                 seen_rdui: Iterable[int | str] | None = None,
                 *, seed: int | str | bytes | None = None,
                 rdui_scope: str = "change") -> tuple[int, int]:
    """Allocate a candidate ``(duni, rdui)`` pair for a table type.

    Default ``rdui_scope='change'`` creates the per-change random-like value
    seen on ADDR/db_changes records. For a physical row in table_21.dat, use
    ``rdui_scope='dbdat-row'``; that table's stored rdui is its row ordinal.
    That row-index rule is verified only for table type 21.
    """
    table = normalize_table_type(table_type)
    dbid = allocate_dbid(table, seen_duni)
    duni = encode_duni(dbid)
    scope = rdui_scope.casefold().replace("_", "-")
    if scope in {"change", "db-change", "db_changes"}:
        rdui = allocate_rdui(table, seen_rdui, seed=seed)
    elif scope in {"dbdat-row", "row", "row-index"}:
        if table != 21:
            raise ValueError("dbdat-row rdui is verified only for table_type=21")
        used = {value & UINT32_MAX for value in _seen_values(seen_rdui)}
        rdui = max(used) + 1 if used else 0
        while rdui in used:
            rdui += 1
        if rdui > UINT32_MAX:
            raise OverflowError("table row index exceeds uint32 range")
    else:
        raise ValueError("rdui_scope must be 'change' or 'dbdat-row'")
    return duni, rdui


def record_identity(table_type: int | str, dbid: int | str,
                    rdui: int | str) -> tuple[int, int]:
    """Re-encode a known record's identity, preserving its supplied rdui."""
    normalize_table_type(table_type)
    value = _as_int(rdui)
    if not -(1 << 31) <= value < (1 << 31):
        raise ValueError(f"rdui outside signed int32 range: {value}")
    return encode_duni(dbid), value


def _load_default_evidence() -> dict[str, Any]:
    global _DEFAULT_EVIDENCE
    if _DEFAULT_EVIDENCE is not None:
        return _DEFAULT_EVIDENCE
    candidate = Path(__import__("os").environ.get("FM24_ID_CONTEXT_JSON", str(DEFAULT_AUDIT)))
    if not candidate.is_absolute():
        candidate = (ROOT / candidate).resolve()
    if not candidate.is_file() or not candidate.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError(
            "ID context is unavailable; pass seen_duni/seen_rdui in context or run "
            "python -I scripts/editor_id_provider.py --audit first"
        )
    _DEFAULT_EVIDENCE = json.loads(candidate.read_text(encoding="utf-8"))
    return _DEFAULT_EVIDENCE


def _context_table_type(kind: str, context: dict[str, Any]) -> int:
    for key in ("table_type", "database_table_type", "dtty"):
        if context.get(key) is not None:
            return normalize_table_type(context[key])
    file_type = context.get("file_type")
    if file_type is not None:
        try:
            return normalize_table_type(str(file_type))
        except ValueError:
            pass
    try:
        return normalize_table_type(kind.split(":", 1)[1])
    except (ValueError, IndexError):
        raise ValueError(
            f"ID provider needs table_type (or a recognized file_type); context keys={sorted(context)}"
        )


def _default_seen(table_type: int) -> tuple[set[int], set[int], bool]:
    evidence = _load_default_evidence()
    entry = evidence.get("allocator_defaults", {}).get("table_types", {}).get(str(table_type))
    if not entry:
        raise ValueError(f"no observed default ID set for table_type={table_type}; pass seen_duni")
    duni = _seen_values(entry.get("seen_duni", []))
    rdui = _seen_values(evidence.get("allocator_defaults", {}).get("seen_change_rdui", []))
    return duni, rdui, bool(entry.get("complete_for_analyzed_corpus"))


def provide_id(kind: str, context: dict[str, Any]) -> int:
    """editor_gen.py-compatible scalar hook (FILE.py:provide_id).

    Supported kinds: ``dbid`` (uint32), ``duni``/``unique_id`` (repeated-u32
    uint64), ``rdui``/``db_random_id`` (fresh change identifier), and entity
    names such as ``competition`` or ``stadium`` (treated as a DBID request). For
    table_type 1/person and 3/club the checked-in evidence only contains user
    additions, not a complete installed DB table; callers must provide a full
    ``seen_duni`` set in context rather than using a partial default.
    """
    if not isinstance(context, dict):
        raise TypeError("editor_gen ID provider context must be a dictionary")
    token = str(kind).split(":", 1)[0].casefold()
    aliases = {
        "database_record_unique_id": "duni", "unique_id": "duni",
        "db_unique_id": "duni", "database_id": "dbid",
        "db_random_id": "rdui", "random_id": "rdui",
    }
    token = aliases.get(token, token)
    if token in TABLE_ALIASES:
        explicit_type = next((context[key] for key in ("table_type", "database_table_type", "dtty")
                              if context.get(key) is not None), None)
        table = normalize_table_type(explicit_type) if explicit_type is not None else normalize_table_type(token)
        token = "dbid"
    else:
        table = _context_table_type(str(kind), context)
    if token not in {"dbid", "duni", "rdui"}:
        raise ValueError(f"unsupported ID kind {kind!r}; use dbid, duni, rdui, or a known entity name")

    explicit_duni = context.get("seen_duni")
    explicit_rdui = context.get("seen_rdui")
    requested_rdui_scope = str(context.get("rdui_scope", "change")).casefold().replace("_", "-")
    if explicit_rdui is None and requested_rdui_scope in {"dbdat-row", "row", "row-index"}:
        if table != 21:
            raise ValueError("dbdat-row rdui is verified only for table_type=21")
        row_defaults = _load_default_evidence().get("allocator_defaults", {}).get("table_types", {}).get("21", {})
        row_count = row_defaults.get("dbdat_row_count")
        if row_count is None:
            raise ValueError("table_21 row count unavailable; pass seen_rdui explicitly")
        explicit_rdui = range(int(row_count))
    if explicit_duni is None or explicit_rdui is None:
        default_duni, default_rdui, complete = _default_seen(table)
        if explicit_duni is None:
            if token in {"dbid", "duni"} and not complete:
                raise ValueError(
                    f"table_type={table} default IDs are incomplete; pass complete seen_duni"
                )
            explicit_duni = default_duni
        if explicit_rdui is None:
            explicit_rdui = default_rdui
    else:
        complete = True

    # Merge caller IDs with IDs already issued by this hook in the same process.
    seen_duni = _seen_values(explicit_duni)
    seen_duni.update(_SESSION_DUNI.setdefault(table, set()))
    seen_rdui = _seen_values(explicit_rdui)
    row_scope = requested_rdui_scope in {"dbdat-row", "row", "row-index"}
    if row_scope:
        seen_rdui.update(_SESSION_ROW_RDUI.setdefault(table, set()))
    else:
        seen_rdui.update(_SESSION_RDUI)

    if token == "rdui":
        if row_scope:
            if table != 21:
                raise ValueError("dbdat-row rdui is verified only for table_type=21")
            used = {value & UINT32_MAX for value in seen_rdui}
            candidate = max(used) + 1 if used else 0
            while candidate in used:
                candidate += 1
            if candidate > UINT32_MAX:
                raise OverflowError("table row index exceeds uint32 range")
            _SESSION_ROW_RDUI[table].add(candidate)
        else:
            candidate = allocate_rdui(table, seen_rdui, seed=context.get("seed"))
            _SESSION_RDUI.add(candidate)
        return candidate

    explicit_dbid = context.get("dbid")
    if explicit_dbid is not None and token == "duni":
        dbid = _as_int(explicit_dbid)
        duni = encode_duni(dbid)
        if dbid in _dbids_from_duni(seen_duni) or duni in seen_duni:
            raise ValueError(f"explicit DBID {dbid} is already present in table_type={table}")
        _SESSION_DUNI[table].add(duni)
        return duni
    dbid = allocate_dbid(table, seen_duni)
    duni = encode_duni(dbid)
    _SESSION_DUNI[table].add(duni)
    return dbid if token == "dbid" else duni


# ---------- Read-only evidence collection ----------


def _field_map(row: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(field.get("field_code_reversed_candidate")): field.get("value", {})
        for field in row.get("fields", [])
    }


def _node_scalar(node: dict[str, Any] | None) -> Any:
    if not isinstance(node, dict):
        return None
    return node.get("value")


def _fourcc(value: Any) -> str | None:
    if not isinstance(value, int) or not 0 <= value <= UINT32_MAX:
        return None
    try:
        return value.to_bytes(4, "big").decode("ascii")
    except UnicodeDecodeError:
        return None


def _quantile(sorted_values: list[int], fraction: float) -> int | None:
    if not sorted_values:
        return None
    return sorted_values[min(len(sorted_values) - 1, int((len(sorted_values) - 1) * fraction))]


def _stats(values: Iterable[int]) -> dict[str, Any]:
    vals = [int(v) for v in values if v is not None]
    ordered = sorted(vals)
    return {
        "count": len(vals),
        "unique": len(set(vals)),
        "duplicates": len(vals) - len(set(vals)),
        "min": min(vals) if vals else None,
        "max": max(vals) if vals else None,
        "negative_count": sum(v < 0 for v in vals),
        "quantiles": {
            "p01": _quantile(ordered, .01), "p10": _quantile(ordered, .10),
            "p25": _quantile(ordered, .25), "p50": _quantile(ordered, .50),
            "p75": _quantile(ordered, .75), "p90": _quantile(ordered, .90),
            "p99": _quantile(ordered, .99),
        },
        "decile_bins_0_to_999999999": [
            sum(0 <= value < RDUi_MAX + 1 and bucket * 100_000_000 <= value < (bucket + 1) * 100_000_000
                for value in vals)
            for bucket in range(10)
        ],
    }


def _read_tree_addr_counts() -> dict[str, Any]:
    result: dict[str, Any] = {}

    def walk(node: Any):
        if isinstance(node, dict):
            yield node
            for child in node.get("children", []):
                yield from walk(child)

    for path in sorted(EDITOR_DATA_DIR.glob("*.tree.json")):
        try:
            tree = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        changes = next((node for node in walk(tree)
                        if node.get("tag") == "list" and node.get("id") == "db_changes"), None)
        if changes is None:
            continue
        addr = 0
        for row in changes.get("children", []):
            if row.get("tag") != "record":
                continue
            prop = next((child for child in row.get("children", [])
                         if child.get("id") == "property"), None)
            try:
                value = int(prop.get("value", "")) if prop else None
            except (TypeError, ValueError):
                value = None
            addr += value == ADDR_VALUE
        result[path.name] = {"db_change_count": len(changes.get("children", [])), "ADDR": addr}
    return result


def _load_db_changes(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    return document, document.get("db_changes_table", {}).get("records", [])


def _extract_addr(path: Path, row_index: int, row: dict[str, Any]) -> dict[str, Any] | None:
    fields = _field_map(row)
    prop = _node_scalar(fields.get("prty"))
    if prop != ADDR_VALUE:
        return None
    new_value = fields.get("nwvl", {})
    children = _field_map(new_value) if new_value.get("type_name") == "record" else {}
    duni = _node_scalar(children.get("duni"))
    table_type = _node_scalar(children.get("dtty"))
    outer_duni = _node_scalar(fields.get("duni"))
    outer_rdui = _node_scalar(fields.get("rdui"))
    high, low, repeated = split_duni(duni) if isinstance(duni, int) else (None, None, False)
    return {
        "source": path.name,
        "row_index": row_index,
        "table_type": table_type,
        "nested_duni": duni,
        "nested_duni_hex": f"0x{duni:016x}" if isinstance(duni, int) else None,
        "dbid_low_u32": low,
        "duni_high_u32": high,
        "nested_duni_repeated_u32": repeated,
        "outer_duni": outer_duni,
        "outer_rdui": outer_rdui,
        "vers": _node_scalar(fields.get("vers")),
        "nested_dcty": _node_scalar(children.get("dcty")),
        "nested_id_value": _node_scalar(children.get("id")),
    }


def _compact_lookup(result: dict[str, Any] | None, table_type: int,
                    requested_duni: int) -> dict[str, Any]:
    verified = []
    for item in (result or {}).get("results", []):
        if item.get("match_kind") == "verified duni field at fixed row offset":
            verified.append({
                "archive": item.get("archive"), "table_id": item.get("table_id"),
                "record_index": item.get("record_index"), "rdui": item.get("rdui"),
                "identity_offset_in_row": item.get("identity_offset_in_row"),
                "row_stride": item.get("row_stride"),
            })
    return {
        "requested_table_type": table_type,
        "requested_duni": requested_duni,
        "requested_duni_hex": f"0x{requested_duni:016x}",
        "lookup_found": result is not None,
        "verified_matches": verified,
    }


def _dat_table_raw(reader_module, db_dir: Path, archive: str, table_id: int) -> tuple[bytes, dict[str, Any]]:
    archive_path, data, layout = reader_module._entries(db_dir, archive)
    entry = reader_module._resolve_table(table_id, layout["entries"], archive_path.name)
    raw = reader_module._decompress_entry(data, layout["data_base"], entry)
    return raw, entry


def _fixed_table_identity(raw: bytes, table_id: int, archive: str, np) -> dict[str, Any]:
    """Find exact row-index + repeated-u32 duni layouts without guessing fields."""
    count = struct.unpack_from("<I", raw, 8)[0] if len(raw) >= 12 else 0
    result: dict[str, Any] = {
        "table_id": table_id,
        "archive": archive,
        "record_count": count,
        "payload_size": len(raw),
        "row_index_sequence_verified": False,
        "duni_field_verified": False,
        "identity_status": "unresolved",
    }
    if count < 2 or len(raw) < 22 or raw[:6] != b"\x03\x01tad.":
        return result
    body_size = len(raw) - 22  # candidate 14-byte header + 8-byte footer
    if body_size <= 0 or body_size % count:
        return result
    stride = body_size // count
    if stride < 8 or stride > 2048:
        return result
    result["fixed_stride_candidate"] = stride
    serial = np.arange(count, dtype=np.uint32)
    serial_offsets: list[int] = []
    for offset in range(stride - 3):
        values = np.ndarray((count,), dtype="<u4", buffer=raw,
                            offset=14 + offset, strides=(stride,))
        if np.array_equal(values, serial):
            serial_offsets.append(offset)
    result["row_index_sequence_offsets"] = serial_offsets
    result["row_index_sequence_verified"] = bool(serial_offsets)
    if not serial_offsets:
        return result

    candidates = []
    for serial_offset in serial_offsets:
        duni_offset = serial_offset + 4
        if duni_offset + 8 > stride:
            continue
        values = np.ndarray((count,), dtype="<u8", buffer=raw,
                            offset=14 + duni_offset, strides=(stride,))
        lows = values & UINT32_MAX
        highs = values >> 32
        if not bool(np.all(lows == highs)):
            continue
        if bool(np.any((lows == 0) | (lows == UINT32_MAX))):
            continue
        unique_count = int(np.unique(values).size)
        if unique_count != count:
            continue
        dbids = [int(value) for value in lows]
        candidates.append({
            "serial_offset": serial_offset,
            "duni_offset": duni_offset,
            "unique_duni_count": unique_count,
            "dbid_min": min(dbids),
            "dbid_max": max(dbids),
            "holes_between_min_max": max(dbids) - min(dbids) + 1 - unique_count,
            "duni_values": [int(value) for value in values],
        })
    if candidates:
        chosen = candidates[0]
        result.update({
            "identity_status": "full-row serial + unique repeated-u32 duni",
            "duni_field_verified": True,
            "row_index_sequence_offsets": [item["serial_offset"] for item in candidates],
            "serial_offset_in_row": chosen["serial_offset"],
            "duni_offset_in_row": chosen["duni_offset"],
            "unique_duni_count": chosen["unique_duni_count"],
            "dbid_min": chosen["dbid_min"],
            "dbid_max": chosen["dbid_max"],
            "holes_between_min_max": chosen["holes_between_min_max"],
            "duni_values": chosen["duni_values"],
        })
    elif serial_offsets:
        result["identity_status"] = "row-index sequence found; duni field not verified"
    return result


def _scan_id_literals(raw: bytes, duni_targets, dbid_targets, np) -> tuple[set[int], set[int]]:
    """Return exact target duni and low-u32 literals at any byte alignment."""
    found_duni: set[int] = set()
    found_dbid: set[int] = set()
    if len(raw) >= 8 and len(duni_targets):
        windows = np.ndarray((len(raw) - 7,), dtype="<u8", buffer=raw, strides=(1,))
        mask = np.isin(windows, duni_targets, assume_unique=False)
        found_duni = set(map(int, windows[mask]))
    if len(raw) >= 4 and len(dbid_targets):
        windows = np.ndarray((len(raw) - 3,), dtype="<u4", buffer=raw, strides=(1,))
        mask = np.isin(windows, dbid_targets, assume_unique=False)
        found_dbid = set(map(int, windows[mask]))
    return found_duni, found_dbid


def _cross_table_id_evidence(db_dir: Path, added_records: list[dict[str, Any]],
                             official_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Census every numeric client/server table and scan identity collisions.

    The DBDAT reader and variable-row probe are imported as read-only modules;
    this function never patches either parser or writes into the game folder.
    """
    sys.path.insert(0, str(SCRIPTS))
    import numpy as np
    import modding_read_dbdat as dbdat
    import modding_varlen_rows as varrows
    from modding_db_names import DatabaseNameIndex

    added_by_type: dict[int, set[int]] = collections.defaultdict(set)
    added_duni_by_type: dict[int, set[int]] = collections.defaultdict(set)
    for item in added_records:
        table = int(item["table_type"])
        added_by_type[table].add(int(item["dbid_low_u32"]))
        added_duni_by_type[table].add(int(item["duni"]))
    all_added_duni = sorted({value for values in added_duni_by_type.values() for value in values})
    all_added_dbid = sorted({value for values in added_by_type.values() for value in values})
    duni_targets = np.asarray(all_added_duni, dtype="<u8")
    dbid_targets = np.asarray(all_added_dbid, dtype="<u4")
    dbid_types: dict[int, list[int]] = collections.defaultdict(list)
    for table, values in added_by_type.items():
        for value in values:
            dbid_types[value].append(table)

    catalog: dict[str, Any] = {}
    all_models: dict[tuple[str, int], dict[str, Any]] = {}
    dat_duni_hits: set[int] = set()
    dat_dbid_hits: set[int] = set()
    literal_hit_details: list[dict[str, Any]] = []
    for archive in ("client_db.dat", "server_db.dat"):
        path, container, layout = dbdat._entries(db_dir, archive)
        entries = layout["entries"]
        tables = []
        for entry in entries:
            name = Path(entry["path"]).name
            table_id = dbdat._table_id(name)
            raw = dbdat._decompress_entry(container, layout["data_base"], entry)
            header_count = (struct.unpack_from("<I", raw, 8)[0]
                            if len(raw) >= 12 and raw[:6] == dbdat.DAT_MAGIC else None)
            row: dict[str, Any] = {
                "entry": name,
                "table_id": table_id,
                "record_count_header": header_count,
                "payload_size": len(raw),
                "entry_kind": "numeric table" if table_id is not None else "auxiliary/index",
            }
            if table_id is not None:
                model = _fixed_table_identity(raw, table_id, archive, np)
                all_models[(archive, table_id)] = model
                row.update({k: v for k, v in model.items()
                            if k not in {"duni_values", "archive", "table_id", "record_count", "payload_size"}})
            found_duni, found_dbid = _scan_id_literals(raw, duni_targets, dbid_targets, np)
            if found_duni or found_dbid:
                dat_duni_hits.update(found_duni)
                dat_dbid_hits.update(found_dbid)
                positions = []
                for dbid in sorted(found_dbid):
                    pattern = struct.pack("<I", dbid)
                    pos = 0
                    while len(positions) < 80:
                        hit = raw.find(pattern, pos)
                        if hit < 0:
                            break
                        positions.append({
                            "dbid": dbid,
                            "target_table_types": dbid_types.get(dbid, []),
                            "byte_offset": hit,
                            "entry": name,
                            "archive": archive,
                            "row_index_candidate": (
                                (hit - 14) // int(row.get("fixed_stride_candidate"))
                                if row.get("fixed_stride_candidate") and hit >= 14 else None
                            ),
                            "row_offset_candidate": (
                                (hit - 14) % int(row.get("fixed_stride_candidate"))
                                if row.get("fixed_stride_candidate") and hit >= 14 else None
                            ),
                        })
                        pos = hit + 1
                literal_hit_details.extend(positions)
                row["added_id_literal_hits"] = {
                    "exact_duni_values": sorted(found_duni),
                    "low_u32_values": sorted(found_dbid),
                }
            tables.append(row)
        catalog[archive] = {
            "entry_count": len(entries),
            "numeric_table_count": sum(dbdat._table_id(e["path"]) is not None for e in entries),
            "entries": tables,
        }

    # Cross-archive table identity sets: client is preferred where present;
    # server-only tables contribute their independently verified DUNI set.
    models_by_type: dict[int, dict[str, Any]] = {}
    archive_equivalence: dict[str, Any] = {}
    for table_id in sorted({table for _, table in all_models}):
        client = all_models.get(("client_db.dat", table_id))
        server = all_models.get(("server_db.dat", table_id))
        client_ok = bool(client and client.get("duni_field_verified"))
        server_ok = bool(server and server.get("duni_field_verified"))
        if client_ok:
            chosen = client
        elif server_ok:
            chosen = server
        else:
            continue
        chosen_ids = set(chosen["duni_values"])
        models_by_type[table_id] = {"summary": chosen, "ids": chosen_ids}
        if client_ok and server_ok:
            same = set(client["duni_values"]) == set(server["duni_values"])
            archive_equivalence[str(table_id)] = {
                "client_server_identity_sets_equal": same,
                "client_count": client["unique_duni_count"],
                "server_count": server["unique_duni_count"],
            }

    pairwise_overlaps = []
    table_ids = sorted(models_by_type)
    for index, left in enumerate(table_ids):
        left_ids = models_by_type[left]["ids"]
        for right in table_ids[index + 1:]:
            overlap = left_ids & models_by_type[right]["ids"]
            if overlap:
                pairwise_overlaps.append({
                    "table_types": [left, right],
                    "overlap_count": len(overlap),
                    "sample_dbids": sorted(value & UINT32_MAX for value in overlap)[:10],
                })

    # b22's generic Club row finder remains candidate-only (the known b14
    # one-byte-shift errors prohibit using its DBID output as a safe high-water).
    club_anchor_summary: dict[str, Any]
    table24_candidate_summary: dict[str, Any]
    try:
        anchor = varrows.candidate_club_rows(db_dir)
        anchor_rows = anchor.get("rows", [])
        anchor_ids = {int(item["dbid_candidate"]) for item in anchor_rows}
        club_anchor_summary = {
            "table_id": 3,
            "archive": "server_db.dat",
            "header_rows": anchor.get("record_count_header"),
            "anchor_rows_emitted": anchor.get("rows_emitted"),
            "distinct_candidate_ids": len(anchor_ids),
            "uncovered_header_rows": anchor.get("uncovered_header_rows"),
            "row_boundaries_verified_for_all_rows": anchor.get("row_boundaries_verified_for_all_rows"),
            "candidate_id_min": min(anchor_ids) if anchor_ids else None,
            "candidate_id_max": max(anchor_ids) if anchor_ids else None,
            "allocator_use": "not safe: candidate anchors include known shifted-ID failure modes",
        }
        team_raw = varrows._payload(db_dir, "server_db.dat", "table_24.dat")
        team_values = varrows._team_duni_values(team_raw)
        team_ids = {value & UINT32_MAX for value in team_values}
        table24_candidate_summary = {
            "table_id": 24,
            "archive": "server_db.dat",
            "header_rows": struct.unpack_from("<I", team_raw, 8)[0],
            "payload_size": len(team_raw),
            "repeated_u32_candidates_anywhere": len(team_values),
            "candidate_low_dbid_min": min(team_ids) if team_ids else None,
            "candidate_low_dbid_max": max(team_ids) if team_ids else None,
            "row_boundary_status": "not recovered; candidate values are not a complete identity set",
        }
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        club_anchor_summary = {"status": "unavailable", "error": repr(exc)}
        table24_candidate_summary = {"status": "unavailable", "error": repr(exc)}

    # Language keys provide a strong independent club-key sample, but they do
    # not cover exactly one row per table_3 record; therefore they stay partial.
    club_language_keys: set[int] = set()
    club_language_info: dict[str, Any] = {"status": "unavailable"}
    try:
        base_lang = ROOT / "input" / "lang_db_2400.dat"
        names = DatabaseNameIndex(db_dir, base_lang if base_lang.is_file() else None)
        club_language_keys = set(names.entity_name_map("club"))
        inline_names = names.update_layer.client_table3_names()
        client3_raw = names.update_layer._client_payload(3)
        table3_count = struct.unpack_from("<I", client3_raw, 8)[0]
        keys = sorted(club_language_keys)
        club_language_info = {
            "language_layer_club_key_count": len(keys),
            "language_layer_key_min": keys[0] if keys else None,
            "language_layer_key_max": keys[-1] if keys else None,
            "client_table3_inline_name_ids": len(inline_names),
            "client_table3_header_rows": table3_count,
            "language_keys_match_table3_row_count": len(keys) == table3_count,
            "complete_installed_table3_identity_set": False,
            "reason_incomplete": "language key union count differs from table_3 count and localized-name presence is not a row identity decoder",
        }
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        club_language_info = {"status": "unavailable", "error": repr(exc)}

    # Official DBC collision check is type-scoped: DUNI spaces are not global.
    official_by_type: dict[int, set[int]] = collections.defaultdict(set)
    official_rdui: list[int] = []
    official_ssds_rows = 0
    for row in official_rows:
        fields = _field_map(row)
        table = _node_scalar(fields.get("dtty"))
        duni = _node_scalar(fields.get("duni"))
        rdui = _node_scalar(fields.get("rdui"))
        prop = _node_scalar(fields.get("prty"))
        if isinstance(table, int) and isinstance(duni, int):
            official_by_type[table].add(duni)
        if isinstance(rdui, int):
            official_rdui.append(rdui)
        official_ssds_rows += prop == int.from_bytes(b"Ssds", "big")
    official_type_summary = {
        str(table): {"unique_duni_count": len(values),
                     "dbid_min": min(value & UINT32_MAX for value in values) if values else None,
                     "dbid_max": max(value & UINT32_MAX for value in values) if values else None}
        for table, values in sorted(official_by_type.items())
    }
    official_conflicts = {}
    for table, values in added_duni_by_type.items():
        overlap = values & official_by_type.get(table, set())
        official_conflicts[str(table)] = {
            "added_identity_count": len(values),
            "same_type_official_duni_conflicts": len(overlap),
            "conflict_duni_hex": [f"0x{value:016x}" for value in sorted(overlap)],
        }

    # Scan every DBDAT archive entry, including auxiliary tables, for literal
    # occurrences of the 590 added DBIDs/duni values. Raw u32-only hits are
    # deliberately reported as ambiguous references, not identity conflicts.
    all_entry_count = sum(item["entry_count"] for item in catalog.values())
    zstd = dbdat._zstd_module()
    people_file_scan = []
    for filename in ("people_db.dat", "basic_people_db.dat"):
        source = db_dir / filename
        if not source.is_file():
            people_file_scan.append({"file": filename, "status": "missing"})
            continue
        source_bytes = source.read_bytes()
        with zstd.ZstdDecompressor().stream_reader(
                io.BytesIO(source_bytes[8:]), read_across_frames=True) as reader:
            decoded = reader.read()
        found_duni, found_dbid = _scan_id_literals(decoded, duni_targets, dbid_targets, np)
        people_file_scan.append({
            "file": filename,
            "compressed_bytes": len(source_bytes),
            "decompressed_bytes": len(decoded),
            "exact_added_duni_values_found": len(found_duni),
            "added_low_u32_literals_found": len(found_dbid),
            "found_low_u32_values": sorted(found_dbid),
        })
        del decoded, source_bytes

    # The high-confidence model is deliberately separate from raw literals.
    table25_ids = models_by_type.get(25, {}).get("ids", set())
    table25_add = added_duni_by_type.get(25, set())
    table25_server_crosscheck: dict[str, Any] = {"status": "unavailable"}
    if table25_ids:
        try:
            server_path, server_container, server_layout = dbdat._entries(db_dir, "server_db.dat")
            server_entry = dbdat._resolve_table(25, server_layout["entries"], server_path.name)
            server_raw = dbdat._decompress_entry(
                server_container, server_layout["data_base"], server_entry
            )
            server_windows = np.ndarray(
                (len(server_raw) - 7,), dtype="<u8", buffer=server_raw, strides=(1,)
            )
            server_matches = np.isin(
                server_windows, np.asarray(sorted(table25_ids), dtype="<u8"), assume_unique=False
            )
            server_hit_ids = set(map(int, server_windows[server_matches]))
            table25_server_crosscheck = {
                "server_header_rows": struct.unpack_from("<I", server_raw, 8)[0],
                "client_verified_unique_duni_count": len(table25_ids),
                "client_duni_values_found_in_server_payload": len(server_hit_ids),
                "all_client_duni_literals_present": server_hit_ids == table25_ids,
                "server_payload_occurrence_windows": int(server_matches.sum()),
                "server_row_boundaries_verified": False,
            }
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            table25_server_crosscheck = {"status": "unavailable", "error": repr(exc)}
    known_fixed_conflicts = {
        str(table): {
            "added_count": len(added_duni_by_type.get(table, set())),
            "same_type_verified_duni_conflicts": len(
                added_duni_by_type.get(table, set()) & models_by_type.get(table, {}).get("ids", set())
            ),
        }
        for table in sorted(added_duni_by_type)
    }
    safe_windows: dict[str, Any] = {}
    for table, model in sorted(models_by_type.items()):
        values = set(model["ids"])
        if table == 25:
            values |= table25_add
        safe_windows[str(table)] = allocation_window(
            table, values, complete=True
        )
    if club_language_keys:
        club_seen = {encode_duni(value) for value in club_language_keys}
        club_seen |= added_duni_by_type.get(3, set())
        safe_windows["3"] = allocation_window(3, club_seen, complete=False)
        safe_windows["3"]["interval_is_conditionally_safe"] = False
        safe_windows["3"]["status"] = "candidate only; complete table_3 DUNI set not recovered"
    person_seen = added_duni_by_type.get(1, set())
    if person_seen:
        safe_windows["1"] = allocation_window(1, person_seen, complete=False)
        safe_windows["1"]["interval_is_conditionally_safe"] = False
        safe_windows["1"]["status"] = "no verified installed person-table identity set; provider must refuse defaults"
    safe_windows["25"]["status"] = "conditional append interval; full client table_25 DUNI set plus analyzed ADDR IDs"
    safe_windows["25"]["same_type_base_collision_count"] = known_fixed_conflicts.get("25", {}).get("same_type_verified_duni_conflicts", 0)
    safe_windows["25"]["server_raw_duni_crosscheck"] = table25_server_crosscheck
    safe_windows["25"]["ambiguous_raw_u32_literals"] = [
        item for item in literal_hit_details if 25 in item.get("target_table_types", [])
    ]
    if "21" in safe_windows:
        safe_windows["21"]["status"] = "conditional append interval; complete client table_21 identity set"

    table_model_summaries = []
    for table in sorted({tid for _, tid in all_models}):
        for archive in ("client_db.dat", "server_db.dat"):
            model = all_models.get((archive, table))
            if model is None:
                continue
            summary = {key: value for key, value in model.items() if key != "duni_values"}
            summary["entity_candidate"] = TABLE_LABELS.get(table, f"table_{table}")
            table_model_summaries.append(summary)

    return {
        "scope": {
            "read_only_sources": True,
            "archives": {name: {"directory_entries": item["entry_count"],
                                 "numeric_tables": item["numeric_table_count"]}
                         for name, item in catalog.items()},
            "all_archive_entries_scanned_for_added_id_literals": all_entry_count,
            "modding_varlen_rows_imported_without_modification": True,
            "game_or_editor_launched": False,
        },
        "table_catalog": catalog,
        "fixed_identity_models": table_model_summaries,
        "verified_table_type_count": len(models_by_type),
        "client_server_same_table_identity_sets": archive_equivalence,
        "table25_client_server_duni_literal_crosscheck": table25_server_crosscheck,
        "pairwise_cross_table_duni_overlaps": pairwise_overlaps,
        "global_duni_is_unique": not bool(pairwise_overlaps),
        "club_table3_candidate_anchors": club_anchor_summary,
        "team_table24_candidate_scan": table24_candidate_summary,
        "club_language_key_crosscheck": club_language_info,
        "added_identity_collision_checks": {
            "added_unique_identity_count": len(all_added_duni),
            "verified_fixed_table_same_type_conflicts": known_fixed_conflicts,
            "official_15319_ssds_change_rows": official_ssds_rows,
            "official_unique_entity_duni_by_type": official_type_summary,
            "same_type_official_duni_conflicts": official_conflicts,
            "official_all_db_change_rdui_count": len(official_rdui),
            "official_all_db_change_rdui_unique_count": len(set(official_rdui)),
            "official_all_db_change_rdui_min_max": [min(official_rdui), max(official_rdui)] if official_rdui else None,
            "installed_dbdats_literal_scan": {
                "archive_entry_count": all_entry_count,
                "added_duni_exact_values_found": len(dat_duni_hits),
                "added_low_u32_values_found": len(dat_dbid_hits),
                "ambiguous_low_u32_hit_details": literal_hit_details,
            },
            "people_database_literal_scan": people_file_scan,
            "interpretation": (
                "No exact added duni occurs in any client/server DBDAT entry or decompressed people_db/basic_people_db. "
                "Two low-u32 literals (2,000,341,017 and 2,000,341,018) occur at server table_49 row offset 4; "
                "they are not exact duni or verified table_25 identities and remain ambiguous reference/scalar hits. "
                "No same-table DUNI collision was found against the official archive."
            ),
        },
        "safe_candidate_intervals": safe_windows,
        "observed_new_id_blocks_are_occupied": OBSERVED_NEW_ID_BLOCKS,
        "unresolved_numeric_tables": [
            {"archive": row["archive"], "table_id": row["table_id"],
             "record_count": row["record_count"], "payload_size": row["payload_size"],
             "identity_status": row["identity_status"]}
            for row in table_model_summaries if not row["duni_field_verified"]
        ],
    }


def collect_evidence() -> dict[str, Any]:
    """Build a corpus audit and lookup samples; all source access is read-only."""
    sys.path.insert(0, str(SCRIPTS))
    import modding_read_dbdat as dbdat

    user_files = sorted(
        path for path in DECODED_DIR.glob("*.json")
        if path.name not in {"index.json", "Stadium improvements.json", "大庆-边角看台-proto.json"}
    )
    official_path = DECODED_DIR / "Stadium improvements.json"
    if len(user_files) != 12 or not official_path.is_file():
        raise RuntimeError(f"expected 12 user DBCs and the official DBC under {DECODED_DIR}; got {len(user_files)}")

    user_versions: collections.Counter[int | None] = collections.Counter()
    official_versions: collections.Counter[int | None] = collections.Counter()
    user_rows_total = 0
    user_addr: list[dict[str, Any]] = []
    user_rdui_by_file: dict[str, list[int]] = {}
    per_file: dict[str, Any] = {}
    user_rdui_all: list[int] = []
    for path in user_files:
        _, rows = _load_db_changes(path)
        addr_count = 0
        versions: collections.Counter[int | None] = collections.Counter()
        rduis: list[int] = []
        for index, row in enumerate(rows):
            fields = _field_map(row)
            version = _node_scalar(fields.get("vers"))
            rdui = _node_scalar(fields.get("rdui"))
            user_versions[version] += 1
            versions[version] += 1
            if isinstance(rdui, int):
                rduis.append(rdui)
                user_rdui_all.append(rdui)
            record = _extract_addr(path, index, row)
            if record:
                user_addr.append(record)
                addr_count += 1
        user_rows_total += len(rows)
        user_rdui_by_file[path.name] = rduis
        per_file[path.name] = {
            "db_change_count": len(rows), "ADDR_count": addr_count,
            "rdui_count": len(rduis), "rdui_unique": len(set(rduis)),
            "rdui_min": min(rduis) if rduis else None,
            "rdui_max": max(rduis) if rduis else None,
            "vers_histogram": {str(k): v for k, v in sorted(versions.items(), key=lambda x: (x[0] is None, x[0] or -1))},
        }

    official_doc, official_rows = _load_db_changes(official_path)
    official_rdui: list[int] = []
    official_stadium: list[dict[str, Any]] = []
    for index, row in enumerate(official_rows):
        fields = _field_map(row)
        version = _node_scalar(fields.get("vers"))
        official_versions[version] += 1
        rdui = _node_scalar(fields.get("rdui"))
        if isinstance(rdui, int):
            official_rdui.append(rdui)
        if _node_scalar(fields.get("dtty")) == 21:
            official_stadium.append({
                "row_index": index,
                "duni": _node_scalar(fields.get("duni")),
                "rdui": rdui,
                "property_fourcc": _fourcc(_node_scalar(fields.get("prty"))),
                "vers": version,
            })

    addr_by_identity: dict[tuple[int, int], list[dict[str, Any]]] = collections.defaultdict(list)
    addr_by_file_type: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for record in user_addr:
        identity = (int(record["table_type"]), int(record["nested_duni"]))
        addr_by_identity[identity].append(record)
        addr_by_file_type[record["source"]].append(record)
    addr_unique: list[dict[str, Any]] = []
    for (table_type, duni), occurrences in sorted(addr_by_identity.items()):
        high, low, repeated = split_duni(duni)
        addr_unique.append({
            "table_type": table_type,
            "entity_candidate": {1: "person", 3: "club", 25: "competition"}.get(table_type, "unknown"),
            "duni": duni,
            "duni_hex": f"0x{duni:016x}",
            "dbid_low_u32": low,
            "duni_high_u32": high,
            "repeated_u32": repeated,
            "occurrence_count": len(occurrences),
            "source_files": sorted({x["source"] for x in occurrences}),
            "rdui_unique_count_across_occurrences": len({x["outer_rdui"] for x in occurrences}),
            "rdui_values_across_occurrences": sorted({x["outer_rdui"] for x in occurrences}),
            "first_occurrence": {k: occurrences[0][k] for k in ("source", "row_index", "outer_rdui", "vers")},
        })

    per_table_addr: dict[str, Any] = {}
    for table_type in sorted({int(x["table_type"]) for x in user_addr}):
        rows = [x for x in user_addr if int(x["table_type"]) == table_type]
        ids = sorted({int(x["dbid_low_u32"]) for x in rows})
        unique_duni = [x for x in addr_unique if x["table_type"] == table_type]
        first_file = user_files[0].name
        first_order = [int(x["dbid_low_u32"]) for x in addr_by_file_type.get(first_file, [])
                       if int(x["table_type"]) == table_type]
        per_table_addr[str(table_type)] = {
            "entity_candidate": {1: "person", 3: "club", 25: "competition"}.get(table_type),
            "record_occurrences": len(rows), "unique_record_ids": len(unique_duni),
            "dbid_min": min(ids), "dbid_max": max(ids),
            "all_unique_duni_repeated_u32": all(x["repeated_u32"] for x in unique_duni),
            "ordered_ids_in_first_archive": first_order,
            "ordered_ids_are_contiguous_in_first_archive": bool(first_order) and all(
                b == a + 1 for a, b in zip(first_order, first_order[1:])
            ),
        }

    # Scan the installed DBDAT tables via the already verified read-only reader.
    client21_summary = dbdat.scan(21, DBDAT_DIR, limit=0, archive="client_db.dat")
    server21_summary = dbdat.scan(21, DBDAT_DIR, limit=0, archive="server_db.dat")
    table25_scan = dbdat.scan(25, DBDAT_DIR, limit=None, archive="client_db.dat")
    table25_ids = [int(row["db_unique_id"]) for row in table25_scan["records"]]
    table25_dbids = sorted({value & UINT32_MAX for value in table25_ids})
    table21_raw, _ = _dat_table_raw(dbdat, DBDAT_DIR, "client_db.dat", 21)
    table21_layout = dbdat.TABLE_ROW_LAYOUTS["client_db.dat"][21]
    table21_count = struct.unpack_from("<I", table21_raw, 8)[0]
    table21_samples_indices = [0, 1, 2, 10, 100, 1_000, 2_500, 5_000, 7_500, 10_000,
                               12_500, 15_000, 18_795, 20_000, 25_000, 30_000,
                               35_000, 40_000, 45_000, 48_000, table21_count - 1]
    table21_lookup_samples = []
    table21_known_pair_replay = []
    for row_index in table21_samples_indices:
        row_start = table21_layout["header_size"] + row_index * table21_layout["stride"]
        rdui = struct.unpack_from("<I", table21_raw, row_start + table21_layout["rdui_offset"])[0]
        duni = struct.unpack_from("<Q", table21_raw, row_start + table21_layout["duni_offset"])[0]
        dbid = duni & UINT32_MAX
        lookup = dbdat.lookup(dbid, DBDAT_DIR)
        sample = _compact_lookup(lookup, 21, duni)
        sample.update({"row_index_requested": row_index, "dbid": dbid,
                       "stored_rdui": rdui, "rdui_equals_row_index": rdui == row_index})
        table21_lookup_samples.append(sample)
        encoded = record_identity(21, dbid, rdui)
        table21_known_pair_replay.append({
            "row_index": row_index, "dbid": dbid,
            "actual_duni": duni, "recomputed_duni": encoded[0],
            "actual_rdui": rdui, "recomputed_rdui": encoded[1],
            "duni_match": encoded[0] == duni,
            "rdui_match": encoded[1] == rdui,
            "pair_match": encoded == (duni, rdui),
        })

    table25_indices = [0, 2, 3, 10, 100, 500, 1_000, 2_000, 3_500, 5_000, len(table25_scan["records"]) - 1]
    table25_lookup_samples = []
    for row_index in table25_indices:
        row = table25_scan["records"][row_index]
        duni = int(row["db_unique_id"])
        dbid = duni & UINT32_MAX
        lookup = dbdat.lookup(dbid, DBDAT_DIR)
        sample = _compact_lookup(lookup, 25, duni)
        sample.update({"row_index_requested": row_index, "dbid": dbid,
                       "rdui_stored_by_current_decoder": None,
                       "note": "The verified table_25 layout has duni but no identified rdui field."})
        table25_lookup_samples.append(sample)

    official_join_samples = []
    if official_stadium:
        positions = sorted({round(i * (len(official_stadium) - 1) / 9) for i in range(10)})
        for position in positions:
            item = official_stadium[position]
            duni = int(item["duni"])
            lookup = dbdat.lookup(duni, DBDAT_DIR)
            verified = [hit for hit in (lookup or {}).get("results", [])
                        if hit.get("archive") == "client_db.dat" and hit.get("table_id") == 21
                        and hit.get("match_kind") == "verified duni field at fixed row offset"]
            table_row = verified[0] if verified else None
            official_join_samples.append({
                "official_change_row_index": item["row_index"],
                "property_fourcc": item["property_fourcc"],
                "duni": duni, "duni_hex": f"0x{duni:016x}",
                "dbc_change_rdui": item["rdui"], "vers": item["vers"],
                "dbdat_table_id": 21,
                "dbdat_row_index": table_row.get("record_index") if table_row else None,
                "dbdat_row_rdui": table_row.get("rdui") if table_row else None,
                "dbc_rdui_equals_dbdat_row_index": (
                    item["rdui"] == table_row.get("record_index") if table_row else None
                ),
                "lookup_found_table21": table_row is not None,
            })

    # Check the source-level duplicate count that produced property_map.json's
    # 7,069 ADDR occurrence total.
    tree_addr = _read_tree_addr_counts()
    tree_addr_total = sum(item["ADDR"] for item in tree_addr.values())
    map_addr = None
    if PROPERTY_MAP.is_file():
        try:
            map_addr = json.loads(PROPERTY_MAP.read_text(encoding="utf-8"))\
                .get("property_operations", {}).get("ADDR", {}).get("record_count")
        except (OSError, json.JSONDecodeError):
            pass

    all_rdui = sorted(set(user_rdui_all) | set(official_rdui))
    addr_rdui = [int(row["outer_rdui"]) for row in user_addr if row["outer_rdui"] is not None]
    first3000_versions = collections.Counter()
    for row in official_rows[:3_000]:
        first3000_versions[_node_scalar(_field_map(row).get("vers"))] += 1
    user_unique_duni = len(addr_by_identity)
    repeated_rows = sum(bool(x["nested_duni_repeated_u32"]) for x in user_addr)
    outer_duni_counts = collections.Counter(int(x["outer_duni"]) for x in user_addr if x["outer_duni"] is not None)

    # Current installed DBDAT outer version and local game manifest.
    headers_path = DBDAT_REPORT_DIR / "dat_headers.json"
    dat_headers = json.loads(headers_path.read_text(encoding="utf-8")) if headers_path.is_file() else []
    header_versions = collections.Counter(
        item.get("version_u16_le_at_6") for item in dat_headers
        if item.get("version_u16_le_at_6") is not None
    )
    manifest_path = ROOT / "reports" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}

    # Full identity census, same-type collision check, and IDA-derived RNG verdict.
    cross_table = _cross_table_id_evidence(DBDAT_DIR, addr_unique, official_rows)
    rng_entropy = {
        "editor_binary": "input/editor.exe",
        "editor_sha256": "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4",
        "ida_route": "scripts/ida_focus.py --db input/editor.exe --pe input/editor.exe",
        "lcg_function_va": "0x1415F7F50",
        "initial_entropy_thunk_va": "0x141758450",
        "indirect_iat_slot_va": "0x1419478E8",
        "indirect_iat_import": "MSVCP140.dll!?_Random_device@std@@YAIXZ",
        "thunk_instruction": "0x141758450: FF 25 92 F4 1E 00; jmp qword ptr [rip+0x1ef492] -> IAT 0x1419478E8",
        "bundled_msvcp140": {
            "source": "<FM24 install>\\msvcp140.dll",
            "export": "?_Random_device@std@@YAIXZ",
            "export_rva": "0x39770",
            "call_va": "0x180039779",
            "call_target_iat_va": "0x180056690",
            "call_target_import": "api-ms-win-crt-utility-l1-1-0.dll!rand_s",
            "result": "returns rand_s output on success; throws on failure",
        },
        "seed_mix_expression": "state0 = (0xA4E7735A4C957F2D * uint32(_Random_device()) + 0x5851F42D4C957F2E) mod 2^64",
        "subsequent_state": "state[n+1] = (0x5851F42D4C957F2D * state[n] + 1) mod 2^64; rotate/xorshift byte output",
        "callers_of_lcg": ["0x144067AA7 (AFE read path)", "0x14408E3D4 (AFE write path)"],
        "xrefs_to_entropy_thunk": ["0x1415F7F67 (sub_1415F7F50 only)"],
        "classification": "OS secure-random source via MSVC std::random_device -> rand_s; not a fixed seed, wall clock, QPC, or TEB-derived seed",
        "predictability": "unpredictable per call/session for the AFE key/IV stream",
        "scope_boundary": "sub_1415F7F50 has only AFE reader/writer callers; this does not prove db_changes.rdui uses the same RNG",
        "db_changes_rdui_producer": "not recovered / no static call-chain link to this LCG",
        "official_rdui_replay": {
            "attempted": False,
            "hits": None,
            "denominator": 15319,
            "reason": "the resolved LCG is AFE key/IV generation, not a proven db_changes.rdui producer; replay would be an unsupported attribution",
        },
    }

    # Build table-specific defaults for the editor_gen adapter. Person/club
    # DBDAT record IDs are not decoded here, so those sets are explicitly partial.
    # Read complete table_21 duni values from its fixed verified row layout.
    table21_seen = []
    for row_index in range(table21_count):
        row_start = table21_layout["header_size"] + row_index * table21_layout["stride"]
        table21_seen.append(struct.unpack_from("<Q", table21_raw, row_start + table21_layout["duni_offset"])[0])
    table25_seen = list(table25_ids)
    table25_seen.extend(int(x["duni"]) for x in addr_unique if x["table_type"] == 25)
    per_type_addr_ids: dict[str, list[int]] = {}
    for table_type in (1, 3, 25):
        per_type_addr_ids[str(table_type)] = sorted({
            int(x["duni"]) for x in addr_unique if x["table_type"] == table_type
        })
    table_type_defaults = {
        "1": {
            "entity_candidate": "person", "seen_duni": per_type_addr_ids["1"],
            "complete_for_analyzed_corpus": False,
            "source_note": "Only ADDR IDs from analyzed user DBCs; person database table IDs were not decoded.",
        },
        "3": {
            "entity_candidate": "club", "seen_duni": per_type_addr_ids["3"],
            "complete_for_analyzed_corpus": False,
            "source_note": "Only ADDR IDs from analyzed user DBCs; club row IDs were not recovered from table_3.dat.",
        },
        "21": {
            "entity_candidate": "stadium", "seen_duni": table21_seen,
            "dbdat_row_count": table21_count,
            "complete_for_analyzed_corpus": True,
            "source_note": "All 48,413 client table_21 row duni values; user corpus has no table_type=21 ADDR.",
        },
        "25": {
            "entity_candidate": "competition", "seen_duni": sorted(set(table25_seen)),
            "complete_for_analyzed_corpus": True,
            "source_note": "All 7,047 client table_25 row duni values plus all unique table_type=25 ADDR duni in the analyzed user corpus.",
        },
    }

    # Match ID blocks using the same pure allocator. Person/club baselines are
    # inferred from the contiguous observed ranges; competition has a measured
    # installed-table maximum and an exact first max+1 match.
    replay: dict[str, Any] = {}
    for table_type, first_id, expected_count in ((1, 2_002_250_001, 544), (3, 2_001_250_001, 32)):
        observed = sorted({int(x["dbid_low_u32"]) for x in addr_unique if x["table_type"] == table_type})
        seen = {encode_duni(first_id - 1)}
        used_rdui: set[int] = set()
        generated = []
        for sequence_index in range(expected_count):
            duni, rdui = allocate_ids(table_type, seen, used_rdui,
                                      seed=f"audit-replay-{table_type}-{sequence_index}")
            generated.append(duni & UINT32_MAX)
            seen.add(duni)
            used_rdui.add(rdui)
        replay[str(table_type)] = {
            "entity_candidate": {1: "person", 3: "club"}[table_type],
            "inferred_preallocation_high_watermark": first_id - 1,
            "observed_dbid_count": len(observed), "observed_first_last": [min(observed), max(observed)],
            "observed_is_contiguous": observed == list(range(first_id, first_id + expected_count)),
            "allocator_replay_count": len(generated),
            "allocator_dbid_exact_matches": sum(a == b for a, b in zip(generated, observed)),
            "allocator_replay_dbids": generated,
            "baseline_status": "inferred from the observed block; not independently decoded from the installed entity table",
        }
    comp_existing_max = max(table25_dbids)
    comp_added_dbids = sorted({int(x["dbid_low_u32"]) for x in addr_unique if x["table_type"] == 25})
    comp_first_candidate = allocate_dbid(25, table25_ids)
    comp_gap_values = [
        value for value in range(comp_existing_max + 1, max(comp_added_dbids) + 1)
        if value not in set(comp_added_dbids)
    ]
    comp_gap_ranges = []
    for value in comp_gap_values:
        if not comp_gap_ranges or value != comp_gap_ranges[-1][1] + 1:
            comp_gap_ranges.append([value, value])
        else:
            comp_gap_ranges[-1][1] = value
    replay["25"] = {
        "entity_candidate": "competition",
        "installed_table25_row_count": len(table25_ids),
        "installed_table25_dbid_max": comp_existing_max,
        "observed_addr_unique_dbids": comp_added_dbids,
        "first_candidate_from_installed_max_plus_one": comp_first_candidate,
        "first_candidate_low_dbid_observed": comp_first_candidate in comp_added_dbids,
        "first_candidate_wire_duni_exact_observed": any(
            int(x["duni"]) == encode_duni(comp_first_candidate)
            for x in addr_unique if x["table_type"] == 25
        ),
        "missing_dbid_count_before_observed_max": len(comp_gap_values),
        "gaps_after_installed_max_as_ranges": comp_gap_ranges,
        "full_order_replay_status": "not exact: ADDR IDs contain gaps and two non-repeated-u32 duni values; the source corpus does not expose the intervening allocator reservations",
    }

    known_replay_indices = {0, 100, 1_000, 5_000, 10_000, 15_000, 18_795, 25_000, 35_000, table21_count - 1}
    table21_known_replay10 = [item for item in table21_known_pair_replay
                              if item["row_index"] in known_replay_indices]
    table21_summary = {
        "client": {
            "record_count": client21_summary["record_count"],
            "identity_validation": client21_summary["identity_validation"],
            "payload_version": client21_summary["payload_version"],
            "rdui_offset_in_row": client21_summary["rdui_offset_in_row"],
            "duni_offset_in_row": client21_summary["duni_offset_in_row"],
        },
        "server": {
            "record_count": server21_summary["record_count"],
            "identity_validation": server21_summary["identity_validation"],
            "payload_version": server21_summary["payload_version"],
            "rdui_offset_in_row": server21_summary["rdui_offset_in_row"],
            "duni_offset_in_row": server21_summary["duni_offset_in_row"],
        },
        "sample_rows": table21_lookup_samples,
        "lookup_samples_table25": table25_lookup_samples,
        "official_stadium_change_joins": official_join_samples,
        "known_row_pair_replay_10": table21_known_replay10,
    }

    return {
        "generated_by": "python -I scripts/editor_id_provider.py --audit --output reports/editor_gen/id_allocation_v2_audit.json",
        "rng_entropy": rng_entropy,
        "cross_table_id_models": cross_table,
        "scope": {
            "workspace": str(ROOT),
            "user_dbc_decoded_files": [path.name for path in user_files],
            "official_reference_file": official_path.name,
            "dbdat_source_directory": str(DBDAT_DIR),
            "read_only_sources": True,
            "game_or_editor_launched": False,
        },
        "corpus_counts": {
            "user_dbc_file_count": len(user_files),
            "user_db_changes": user_rows_total,
            "user_addr_rows_in_12_dbc_files": len(user_addr),
            "official_db_changes": len(official_rows),
            "user_plus_official_db_changes": user_rows_total + len(official_rows),
            "property_map_aggregate_addr_count": map_addr,
            "editor_data_tree_sources": tree_addr,
            "editor_data_tree_addr_occurrences": tree_addr_total,
            "dbc_addr_plus_tree_occurrences": len(user_addr) + tree_addr_total,
            "addr_occurrence_count_matches_property_map": (map_addr == len(user_addr) + tree_addr_total) if map_addr is not None else None,
            "unique_nested_addr_duni_ids_across_user_dbcs": user_unique_duni,
        },
        "vers": {
            "user_dbc_all_rows_histogram": {str(k): v for k, v in sorted(user_versions.items(), key=lambda x: (x[0] is None, x[0] or -1))},
            "user_dbc_per_file": per_file,
            "official_full_histogram": {str(k): v for k, v in sorted(official_versions.items(), key=lambda x: (x[0] is None, x[0] or -1))},
            "official_first_3000_histogram": {str(k): v for k, v in sorted(first3000_versions.items(), key=lambda x: (x[0] is None, x[0] or -1))},
            "official_rows_count": len(official_rows),
            "dat_header_versions": {str(k): v for k, v in sorted(header_versions.items(), key=lambda x: (x[0] is None, x[0] or -1))},
            "client_db_dat_version": 3569,
            "server_db_dat_version": 3569,
            "manifest": {key: manifest.get(key) for key in ("FileVersion", "ProductVersion", "Source")},
            "interpretation": "Per-db_change row 16-bit stamp, not DBC v6 format version. 3569 equals current installed tad. DBDAT header version and dominates user archives. The official file's first 3,000 rows are mostly 3507, but all 16,024 rows are modal 3569; older stamps coexist in order. Evidence supports a retained per-change source/database-build stamp, but does not map every value to a named release or prove editor validation behavior.",
        },
        "rdui": {
            "official_all_changes": _stats(official_rdui),
            "user_all_changes": _stats(user_rdui_all),
            "user_addr_change_rows": _stats(addr_rdui),
            "official_all_rdui_unique": len(set(official_rdui)) == len(official_rdui),
            "user_each_archive_all_rdui_unique": all(len(set(v)) == len(v) for v in user_rdui_by_file.values()),
            "semantic_distinction": "DBC db_changes.rdui is a random-like per-change value; table_21.dat rdui is the row ordinal. Same field code, different enclosing structures.",
        },
        "addr": {
            "property_fourcc": "ADDR",
            "outer_database_table_type": 55,
            "outer_duni_histogram": {str(k): v for k, v in outer_duni_counts.items()},
            "outer_duni_note": "This is ADDR operation-envelope identity, not the identity of the newly added database record.",
            "nested_record_identity_path": "db_changes/ADDR/new_value/record/duni",
            "nested_table_type_histogram": {str(k): v for k, v in sorted(collections.Counter(int(x['table_type']) for x in user_addr).items())},
            "nested_duni_total_rows": len(user_addr),
            "nested_duni_repeated_u32_rows": repeated_rows,
            "nested_duni_nonrepeated_u32_rows": len(user_addr) - repeated_rows,
            "nested_duni_unique_ids": user_unique_duni,
            "per_table_type": per_table_addr,
            "unique_new_record_ids": addr_unique,
            "per_archive": {
                name: {"ADDR_rows": len(rows), "unique_nested_duni": len({x['nested_duni'] for x in rows}),
                      "rdui_unique": len({x['outer_rdui'] for x in rows})}
                for name, rows in sorted(addr_by_file_type.items())
            },
            "replay": replay,
            "rdui_values_for_unique_duni": {
                "unique_duni_count": len(addr_unique),
                "distinct_rdui_count_across_snapshots_histogram": {
                    str(k): v for k, v in sorted(collections.Counter(x['rdui_unique_count_across_occurrences'] for x in addr_unique).items())
                },
            },
        },
        "dbdat_identity_checks": {
            "table21": table21_summary,
            "table25": {
                "record_count": len(table25_ids),
                "dbid_min": min(table25_dbids), "dbid_max": max(table25_dbids),
                "all_duni_repeated_u32": all((value >> 32) == (value & UINT32_MAX) for value in table25_ids),
                "rdui_field": None,
                "rdui_note": "Current verified table_25 row decoder identifies duni at offset 118 but has not identified an rdui field.",
            },
            "lookup_sample_count": len(table21_lookup_samples) + len(table25_lookup_samples),
            "known_row_pair_replay_count": len(table21_known_replay10),
            "known_row_pair_replay_all_match": all(row["pair_match"] for row in table21_known_replay10),
        },
        "allocator_defaults": {
            "table_types": table_type_defaults,
            "seen_change_rdui": all_rdui,
            "caveat": "Defaults are specific to this read-only corpus. Supply complete per-table seen_duni/seen_rdui for another base DB; type 1/person has no verified installed identity set and type 3/club has only partial language/row-anchor evidence. Both remain fail-closed.",
        },
        "limitations": [
            "The recovered std::random_device -> rand_s chain belongs to AFE key/IV generation only; the db_changes.rdui producer is not linked to it and historical rdui replay was therefore not attempted.",
            "Person installed DBID high-water marks remain unknown. Club table_3 has shifted/candidate anchors and a language-key row-count mismatch; neither type is enabled for incomplete defaults.",
            "Competition ADDR IDs contain gaps and two 64-bit duni exceptions; intervening ID reservations are absent from the sampled corpus.",
            "The editor's load-time validation of vers/rdui was not executed; no game/editor was launched.",
        ],
    }


def _workspace_path(path: str | Path) -> Path:
    result = Path(path).expanduser()
    if not result.is_absolute():
        result = ROOT / result
    result = result.resolve()
    if not result.is_relative_to(ROOT.resolve()):
        raise ValueError("audit output must be inside the workspace")
    result.parent.mkdir(parents=True, exist_ok=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="FM24 DBID/duni/rdui candidate allocator and read-only audit")
    parser.add_argument("--audit", action="store_true", help="audit DBDAT tables, ID collisions, 12 user DBCs, and official DBC data")
    parser.add_argument("--output", type=Path, default=DEFAULT_AUDIT, help="workspace JSON output for --audit")
    args = parser.parse_args()
    if not args.audit:
        parser.print_help()
        return 0
    output = _workspace_path(args.output)
    evidence = collect_evidence()
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}")
    print(f"DBDAT lookups: {evidence['dbdat_identity_checks']['lookup_sample_count']} sample rows; "
          f"known row-pair replay: {evidence['dbdat_identity_checks']['known_row_pair_replay_all_match']}")
    print(f"ADDR: {evidence['corpus_counts']['user_addr_rows_in_12_dbc_files']} DBC rows / "
          f"{evidence['addr']['nested_duni_unique_ids']} unique new-record IDs; "
          f"source-overlap count: {evidence['corpus_counts']['property_map_aggregate_addr_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
