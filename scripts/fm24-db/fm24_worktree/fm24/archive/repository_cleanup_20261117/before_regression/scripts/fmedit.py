#!/usr/bin/env python3
"""fmedit - unified FM24 editor-data CLI (总装 ⑩).

Single entry point wiring the existing research components by library import
(no subprocess fan-out):

  parse      full-field XML tree/fields dump           (modding_editor_xml)
  query      database .dat probe                       (modding_read_dbdat)
  presets    preset semantics index / spec conversion  (editor_preset_to_spec)
  gen        spec-driven XML generation/patching       (editor_gen)
  validate   schema validation                         (editor_validate)
  diff       semantic XML diff                         (editor_diff)
  encode     decoded DBC records -> cbd. container     (modding_encode_dbc)
  pack       member tree -> afe. FMF archive           (modding_editor_fmf_write)
  replicate  full-chain acceptance: user XML -> dbc ->
             fmf -> self decrypt/decode -> semantic diff (in-process codec)

The replicate codec (XML <-> chcd wire records) is implemented in-process on
top of modding_decode_dbc / modding_encode_dbc. Its empirical vocabulary
(field code <-> XML id, date packing) was established from the decoded
workspace containers; see reports/FMEDIT.md for the boundary notes.

Read-only inputs: game directory, user Documents editor data, existing
reports/. All writes stay inside the workspace (D:\\tmp\\fm24).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPT_DIR = Path(__file__).resolve().parent
WORKSPACE = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
_VENDOR = WORKSPACE / "tools" / "python"
if _VENDOR.is_dir() and str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FMF_ROOT = WORKSPACE / "reports" / "editor_fmf"
EDITOR_DATA_ROOT = WORKSPACE / "reports" / "editor_data"
DBC_DECODED_ROOT = FMF_ROOT / "dbc_decoded"
FMF_INDEX = FMF_ROOT / "index.json"
GEN_ROOT = WORKSPACE / "reports" / "editor_gen"
REPLICATE_ROOT = GEN_ROOT / "replicate"
PRESET_SPECS_DIR = GEN_ROOT / "preset_specs"
PRESETS_DIR = WORKSPACE / "reports" / "editor_presets" / "presets_semantics"
PRESETS_INDEX = PRESETS_DIR / "presets_semantics_index.json"
TABLES_PATH = REPLICATE_ROOT / "codec_tables.json"
DEFAULT_SCHEMA = WORKSPACE / "reports" / "editor_schema" / "master.json"

WIRE_TAG_BY_TYPE = {
    "0x0a": "record", "0x0b": "list", "0x00": "null", "0x03": "boolean",
    "0x1a": "string", "0x01": "integer", "0x02": "unsigned", "0x0f": "large",
    "0x15": "unsigned_large", "0x19": "float", "0x20": "date",
    # types only produced by the game's own encoder; best-effort tag mapping
    "0x12": "integer", "0x11": "integer", "0x0d": "integer", "0x13": "integer",
    "0x18": "large", "0x04": "string",
}


class FmeditError(Exception):
    """Fatal, user-facing error (exit code 2)."""


# ---------------------------------------------------------------------------
# empirical date codec (validated against all 2,187 date elements of the two
# acceptance containers; see reports/FMEDIT.md)
# ---------------------------------------------------------------------------

_CUM_DAYS = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]


def _is_leap(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or year % 400 == 0


def day_of_year(year: int, month: int, day: int) -> int:
    if not 1 <= month <= 12 or not 1 <= day <= 31:
        raise ValueError(f"month/day out of range: {month}/{day}")
    doy = _CUM_DAYS[month - 1] + day
    if _is_leap(year) and month > 2:
        doy += 1
    return doy


def month_day_of(year: int, doy: int) -> tuple[int, int]:
    if not 1 <= doy <= 366:
        raise ValueError(f"day-of-year out of range: {doy}")
    leap = _is_leap(year)
    for month in range(1, 13):
        start = _CUM_DAYS[month - 1] + (1 if leap and month > 2 else 0)
        if month < 12:
            end = _CUM_DAYS[month] + (1 if leap and month >= 2 else 0)
        else:
            end = 366 if leap else 365
        if start < doy <= end:
            return month, doy - start
    raise ValueError(f"day-of-year {doy} does not resolve for year {year}")


def date_to_u32(year: int, month: int, day: int, time_hhmm: int) -> int:
    """Editor XML date attrs -> the 4-byte opaque value used by cbd. wire."""
    if not 0 <= year <= 32767:
        raise ValueError(f"year out of range for wire encoding: {year}")
    doy = day_of_year(year, month, day)
    if time_hhmm == 0:
        time_code = 0
    else:
        minutes = (time_hhmm // 100) * 60 + time_hhmm % 100
        time_code = (minutes - 345) // 15  # empirical: fits all observed kicks
    if not 0 <= time_code <= 255:
        raise ValueError(f"time {time_hhmm} does not fit the empirical time byte")
    return (2 * year << 16) + (doy << 8) + time_code


def u32_to_date(value: int) -> tuple[int, int, int, int]:
    high = value >> 16
    year = high >> 1
    rest = ((high & 1) << 16) | (value & 0xFFFF)
    doy = rest >> 8
    time_code = rest & 0xFF
    month, day = month_day_of(year, doy)
    if time_code == 0:
        time_hhmm = 0
    else:
        minutes = time_code * 15 + 345
        time_hhmm = (minutes // 60) * 100 + minutes % 60
    return year, month, day, time_hhmm


# ---------------------------------------------------------------------------
# codec vocabulary tables (field code <-> XML id, real/float tag preference)
# ---------------------------------------------------------------------------

def _is_subseq(needle: str, haystack: str) -> bool:
    pos = 0
    for char in needle:
        pos = haystack.find(char, pos)
        if pos < 0:
            return False
        pos += 1
    return True


def _collect_from_pair(wnode: dict, xelem: dict, id2code: dict, id2tags: dict,
                       stats: dict) -> None:
    """Walk one wire/XML node pair, recording field-code vocabulary."""
    wtype = wnode.get("type_name")
    xtag = xelem.get("tag")
    xid = xelem.get("id")
    if xid is not None:
        if xtag in ("record", "list"):
            stats["container_nodes"] += 1
        else:
            id2tags.setdefault(xid, {})[xtag] = id2tags.get(xid, {}).get(xtag, 0) + 1
    if wtype == "record" and xtag == "record":
        fields = wnode.get("fields", [])
        children = xelem.get("children", [])
        if len(fields) != len(children):
            stats["structure_skips"] += 1
            return
        for field, child in zip(fields, children):
            code = field.get("field_code_raw")
            child_id = child.get("id")
            if code and child_id:
                prior = id2code.get(child_id)
                if prior is not None and prior != code:
                    stats["code_conflicts"].append(f"{child_id}: {prior} vs {code}")
                id2code.setdefault(child_id, code)
            _collect_from_pair(field["value"], child, id2code, id2tags, stats)
    elif wtype == "list" and xtag == "list":
        items = wnode.get("items", [])
        children = xelem.get("children", [])
        if len(items) != len(children):
            stats["structure_skips"] += 1
            return
        for item, child in zip(items, children):
            _collect_from_pair(item, child, id2code, id2tags, stats)
    else:
        stats["scalar_nodes"] += 1


def _align_root_props(props: list[dict], meta_children: list[dict],
                      id2code: dict, stats: dict) -> list[tuple[dict, dict]]:
    """Pair root wire properties with XML root children by reversed-code
    subsequence match (the game abbreviates ids into 4-char field codes).
    Returns the aligned (wire prop, XML child) pairs."""
    pairs: list[tuple[dict, dict]] = []
    used: set[int] = set()
    for prop in props:
        rev = prop["field_code_raw"][::-1].lower()
        candidates = []
        for index, child in enumerate(meta_children):
            if index in used:
                continue
            xid = child.get("id")
            if xid and _is_subseq(rev, xid.lower()):
                candidates.append(index)
        if len(candidates) == 1:
            index = candidates[0]
            used.add(index)
            code = prop["field_code_raw"]
            xid = meta_children[index].get("id")
            if xid:
                prior = id2code.get(xid)
                if prior is not None and prior != code:
                    stats["code_conflicts"].append(f"{xid}: {prior} vs {code}")
                id2code.setdefault(xid, code)
            stats["root_props_aligned"] += 1
            pairs.append((prop, meta_children[index]))
        else:
            stats["root_props_unaligned"] += 1
    return pairs


def build_codec_tables() -> dict:
    """Derive the field-code vocabulary from decoded containers + XML trees."""
    id2code: dict[str, str] = {}
    id2tags: dict[str, dict[str, int]] = {}
    stats = {"code_conflicts": [], "structure_skips": 0, "scalar_nodes": 0,
             "container_nodes": 0, "root_props_aligned": 0,
             "root_props_unaligned": 0, "stems": []}
    for decoded_path in sorted(DBC_DECODED_ROOT.glob("*.json")):
        if decoded_path.name == "index.json":
            continue
        stem = decoded_path.stem
        tree_path = EDITOR_DATA_ROOT / f"{stem}.tree.json"
        if not tree_path.exists():
            continue
        decoded = json.loads(decoded_path.read_text(encoding="utf-8"))
        tree = json.loads(tree_path.read_text(encoding="utf-8"))
        files_list = next((c for c in tree.get("children", [])
                           if c.get("tag") == "list" and c.get("id") == "files"), None)
        db_list = next((c for c in tree.get("children", [])
                        if c.get("tag") == "list" and c.get("id") == "db_changes"), None)
        for wire_record, xml_record in zip(decoded.get("file_records", []),
                                           (files_list or {}).get("children", [])):
            _collect_from_pair(wire_record, xml_record, id2code, id2tags, stats)
        for row in decoded.get("db_changes_table", {}).get("records", []):
            xml_rows = (db_list or {}).get("children", [])
            index = row.get("index", 0)
            if index < len(xml_rows):
                _collect_from_pair({"type_name": "record", "fields": row["fields"]},
                                   xml_rows[index], id2code, id2tags, stats)
        meta_children = [c for c in tree.get("children", [])
                         if c is not files_list and c is not db_list]
        for prop, child in _align_root_props(decoded.get("root_properties_after_files", []),
                                             meta_children, id2code, stats):
            # descend into aligned root properties: their nested ids (rule
            # groups etc.) often never appear in files/db_changes sections
            _collect_from_pair(prop["value"], child, id2code, id2tags, stats)
        _align_root_props([p for p in decoded.get("root_properties_before_files", [])
                           if p.get("field_code_raw") != "self"],
                          meta_children, id2code, stats)
        stats["stems"].append(stem)

    if stats["code_conflicts"]:
        raise FmeditError("field-code vocabulary conflicts: "
                          + "; ".join(sorted(set(stats["code_conflicts"]))[:8]))
    code2id: dict[str, str] = {}
    for xid, code in id2code.items():
        if code in code2id and code2id[code] != xid:
            raise FmeditError(f"field code {code!r} maps to both "
                              f"{code2id[code]!r} and {xid!r}")
        code2id[code] = xid
    real_ids = sorted(xid for xid, tags in id2tags.items()
                      if "real" in tags and "float" not in tags)
    ambiguous = sorted(xid for xid, tags in id2tags.items()
                       if "real" in tags and "float" in tags)
    return {
        "id_to_code": dict(sorted(id2code.items())),
        "code_to_id": dict(sorted(code2id.items())),
        "real_ids": real_ids,
        "ambiguous_real_float_ids": ambiguous,
        "provenance": {"stems": stats["stems"], "stats":
                       {k: v for k, v in stats.items()
                        if k not in ("code_conflicts", "stems")}},
    }


def load_codec_tables() -> dict:
    if TABLES_PATH.exists():
        try:
            return json.loads(TABLES_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if not DBC_DECODED_ROOT.is_dir():
        raise FmeditError(
            f"codec tables missing and no decoded containers at {DBC_DECODED_ROOT}")
    tables = build_codec_tables()
    TABLES_PATH.parent.mkdir(parents=True, exist_ok=True)
    TABLES_PATH.write_text(json.dumps(tables, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
    return tables


def save_codec_tables(tables: dict) -> None:
    TABLES_PATH.parent.mkdir(parents=True, exist_ok=True)
    TABLES_PATH.write_text(json.dumps(tables, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")


def fallback_code(xid: str, tables: dict) -> str:
    """Deterministic, collision-free 4-char code for ids outside the observed
    game vocabulary: reversed id prefix, then numeric suffixes on collision."""
    raw = xid.encode("utf-8")[:4]
    raw = raw + b"." * (4 - len(raw))
    base = bytearray(raw[::-1])
    for index, byte in enumerate(base):
        if byte == 0x01:
            base[index] = 0xFE
    candidates = [bytes(base)]
    for number in range(1, 300):
        candidates.append(bytes(base[:3]) + str(number % 10).encode())
        candidates.append(bytes(base[:2]) + f"{number % 100:02d}".encode())
    for code in candidates:
        if code == b"self":
            continue  # reserved for the files list
        text = code.decode("latin-1")
        owner = tables["code_to_id"].get(text)
        if owner is None or owner == xid:
            return text
    raise FmeditError(f"cannot derive a unique fallback code for id {xid!r}")


# ---------------------------------------------------------------------------
# XML -> chcd wire records (encode side)
# ---------------------------------------------------------------------------

def _xml_scalar_text(elem: ET.Element) -> str:
    value = elem.get("value")
    if value is not None:
        return value
    return (elem.text or "").strip()


def _wire_field(code: str, value: dict) -> dict:
    return {"field_code_raw": code, "field_code_hex": code.encode("latin-1").hex(),
            "value": value}


def _encode_scalar(elem: ET.Element, tables: dict, stats: dict) -> dict:
    tag = elem.tag
    text = _xml_scalar_text(elem)
    if tag == "boolean":
        low = text.lower()
        if low not in ("true", "false", "1", "0"):
            raise ValueError(f"boolean value {text!r} at <{tag} id={elem.get('id')!r}>")
        return {"wire_type": "0x03", "type_name": "boolean",
                "value": low in ("true", "1")}
    if tag == "integer":
        number = int(text)
        if not -(2 ** 31) <= number <= 2 ** 31 - 1:
            raise ValueError(f"integer {number} does not fit int32 "
                             f"(id={elem.get('id')!r})")
        return {"wire_type": "0x01", "type_name": "int32", "value": number}
    if tag == "unsigned":
        number = int(text)
        if not 0 <= number <= 0xFFFFFFFF:
            raise ValueError(f"unsigned {number} does not fit uint32 "
                             f"(id={elem.get('id')!r})")
        return {"wire_type": "0x02", "type_name": "uint32", "value": number}
    if tag == "large":
        number = int(text)
        if not 0 <= number <= 0xFFFFFFFFFFFFFFFF:
            raise ValueError(f"large {number} does not fit uint64 "
                             f"(id={elem.get('id')!r})")
        return {"wire_type": "0x0f", "type_name": "uint64_large_candidate",
                "value": number}
    if tag == "unsigned_large":
        number = int(text)
        if not 0 <= number <= 0xFFFFFFFF:
            raise ValueError(f"unsigned_large {number} does not fit uint32 "
                             f"(id={elem.get('id')!r})")
        return {"wire_type": "0x15", "type_name": "uint32_large_candidate",
                "value": number}
    if tag in ("real", "float"):
        return {"wire_type": "0x19", "type_name": "float32", "value": float(text)}
    if tag == "string":
        return {"wire_type": "0x1a", "type_name": "utf8_string", "value": text,
                "byte_length": len(text.encode("utf-8"))}
    if tag == "date":
        year = int(elem.get("year", "0"))
        month = int(elem.get("month", "0"))
        day = int(elem.get("day", "0"))
        time_hhmm = int(elem.get("time", "0") or 0)
        raw = date_to_u32(year, month, day, time_hhmm)
        return {"wire_type": "0x20", "type_name": "opaque4_type20_unresolved",
                "raw_hex": struct.pack("<I", raw).hex()}
    if tag == "null":
        return {"wire_type": "0x00", "type_name": "null"}
    raise ValueError(f"unsupported XML tag {tag!r} for wire encoding "
                     f"(id={elem.get('id')!r})")


def _encode_value(elem: ET.Element, tables: dict, stats: dict) -> dict:
    if elem.tag == "record":
        return {"wire_type": "0x0a", "type_name": "record",
                "field_count": len(elem),
                "fields": [_encode_field(child, tables, stats) for child in elem]}
    if elem.tag == "list":
        return {"wire_type": "0x0b", "type_name": "list",
                "item_count": len(elem),
                "items": [_encode_value(child, tables, stats) for child in elem]}
    return _encode_scalar(elem, tables, stats)


def _encode_field(elem: ET.Element, tables: dict, stats: dict) -> dict:
    xid = elem.get("id")
    if xid is None:
        raise ValueError(f"record child <{elem.tag}> without id cannot be a wire "
                         "field; only list items may omit ids")
    code = tables["id_to_code"].get(xid)
    if code is None:
        code = fallback_code(xid, tables)
        tables["id_to_code"][xid] = code
        tables["code_to_id"][code] = xid
        stats["fallback_codes"].append(xid)
    else:
        stats["table_codes"] += 1
    return _wire_field(code, _encode_value(elem, tables, stats))


def xml_to_wire(root: ET.Element, tables: dict, stats: dict) -> dict:
    """Build the decoded-DBC JSON shape from an editor-data XML root."""
    if root.tag != "record":
        raise ValueError("editor-data XML root must be <record>")
    files_list = next((c for c in root if c.tag == "list" and c.get("id") == "files"), None)
    if files_list is None:
        raise ValueError("no <list id=\"files\"> at XML root")
    db_list = next((c for c in root if c.tag == "list" and c.get("id") == "db_changes"), None)
    meta_children = [c for c in root if c is not files_list and c is not db_list]

    files_value = _encode_value(files_list, tables, stats)
    rows = []
    if db_list is not None:
        for index, row in enumerate(db_list):
            if row.tag != "record":
                raise ValueError(f"db_changes item {index} is <{row.tag}>, expected <record>")
            fields = [_encode_field(child, tables, stats) for child in row]
            rows.append({"index": index, "offset": 0, "field_count": len(fields),
                         "fields": fields})
    after_props = [_encode_field(child, tables, stats) for child in meta_children]
    for offset, prop in enumerate(after_props):
        prop["offset"] = offset

    return {
        "header": {
            "root_count_or_version_word": 1,
            "magic": "chcd",
            "record_count_marker": "0x18",
            "announced_db_change_count": len(rows),
            "reserved_u32": 0,
        },
        "root_prefix_indices": [],
        "root_properties_before_files": [
            {"field_code_raw": "self", "field_code_hex": b"self".hex(),
             "offset": 0, "value": files_value},
        ],
        "file_records": files_value["items"],
        "root_properties_after_files": after_props,
        "db_changes_table": {
            "count_word_offset": 0,
            "record_count": len(rows),
            "record_field_count_histogram": {},
            "records": rows,
        },
        "source": {},
    }


# ---------------------------------------------------------------------------
# chcd wire records -> XML (decode side)
# ---------------------------------------------------------------------------

def _format_wire_float(value: float) -> str:
    return f"{value:.6f}"


def _wire_value_to_elem(wnode: dict, xid: str | None, tables: dict,
                        stats: dict) -> ET.Element:
    wtype = wnode.get("wire_type")
    tag = WIRE_TAG_BY_TYPE.get(wtype)
    if tag is None:
        raise ValueError(f"unsupported wire type {wnode.get('wire_type')} "
                         f"while rebuilding XML (id={xid!r})")
    attributes = {"id": xid} if xid is not None else {}
    if tag == "record":
        elem = ET.Element("record", attributes)
        for field in wnode.get("fields", []):
            code = field.get("field_code_raw", "")
            child_id = tables["code_to_id"].get(code)
            if child_id is None:
                child_id = code[::-1].rstrip(".").replace("\xfe", "?")
                stats["unknown_codes"].append(code)
            elem.append(_wire_value_to_elem(field["value"], child_id, tables, stats))
        return elem
    if tag == "list":
        elem = ET.Element("list", attributes)
        for item in wnode.get("items", []):
            elem.append(_wire_value_to_elem(item, None, tables, stats))
        return elem
    elem = ET.Element(tag, attributes)
    if tag == "boolean":
        elem.set("value", "true" if wnode.get("value") else "false")
    elif tag == "integer":
        elem.set("value", str(int(wnode.get("value", 0))))
    elif tag == "unsigned":
        elem.set("value", str(int(wnode.get("value", 0))))
    elif tag == "large":
        elem.set("value", str(int(wnode.get("value", 0))))
    elif tag == "unsigned_large":
        elem.set("value", str(int(wnode.get("value", 0))))
    elif tag == "float":
        elem.set("value", _format_wire_float(float(wnode.get("value", 0.0))))
        if xid in tables.get("real_ids", []):
            elem.tag = "real"
    elif tag == "string":
        value = wnode.get("value")
        elem.set("value", value if isinstance(value, str) else "")
    elif tag == "date":
        raw = bytes.fromhex(wnode.get("raw_hex", "00000000"))
        year, month, day, time_hhmm = u32_to_date(struct.unpack("<I", raw)[0])
        elem.set("year", str(year))
        elem.set("month", str(month))
        elem.set("day", str(day))
        elem.set("time", str(time_hhmm))
    return elem


def wire_to_xml(decoded: dict, tables: dict, stats: dict) -> ET.Element:
    before = decoded.get("root_properties_before_files", [])
    if not before or before[-1].get("field_code_raw") != "self":
        raise ValueError("wire records lack the trailing 'self' files list")
    root = ET.Element("record")
    files_elem = ET.Element("list", {"id": "files"})
    for item in before[-1]["value"].get("items", []):
        files_elem.append(_wire_value_to_elem(item, None, tables, stats))
    root.append(files_elem)
    for prop in decoded.get("root_properties_after_files", []):
        code = prop.get("field_code_raw", "")
        xid = tables["code_to_id"].get(code)
        if xid is None:
            xid = code[::-1].rstrip(".")
            stats["unknown_codes"].append(code)
        root.append(_wire_value_to_elem(prop["value"], xid, tables, stats))
    rows = decoded.get("db_changes_table", {}).get("records", [])
    db_elem = ET.Element("list", {"id": "db_changes"})
    for row in rows:
        row_elem = ET.Element("record")
        for field in row.get("fields", []):
            code = field.get("field_code_raw", "")
            child_id = tables["code_to_id"].get(code)
            if child_id is None:
                child_id = code[::-1].rstrip(".")
                stats["unknown_codes"].append(code)
            row_elem.append(_wire_value_to_elem(field["value"], child_id, tables, stats))
        db_elem.append(row_elem)
    root.append(db_elem)
    return root


# ---------------------------------------------------------------------------
# wire-type fidelity comparison against the game's own container
# ---------------------------------------------------------------------------

def _type_agreement(mine: dict, original: dict, stats: dict) -> None:
    mtype = mine.get("wire_type") or mine.get("type_name")
    otype = original.get("wire_type") or original.get("type_name")
    stats["nodes"] += 1
    if mtype != otype:
        stats["type_differences"] += 1
        if len(stats["examples"]) < 10:
            stats["examples"].append({"fmedit": mtype, "game": otype})
        return
    if isinstance(mine, dict) and mine.get("type_name") == "record":
        for a, b in zip(mine.get("fields", []), original.get("fields", [])):
            _type_agreement(a.get("value", {}), b.get("value", {}), stats)
    elif isinstance(mine, dict) and mine.get("type_name") == "list":
        for a, b in zip(mine.get("items", []), original.get("items", [])):
            _type_agreement(a, b, stats)


# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------

def _ensure_workspace(path: str | Path) -> Path:
    result = Path(path).expanduser().resolve()
    try:
        result.relative_to(WORKSPACE.resolve())
    except ValueError as exc:
        raise FmeditError(f"output must stay inside workspace {WORKSPACE}: {result}") from exc
    return result


def _write_json(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    return path


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# subcommands
# ---------------------------------------------------------------------------

def cmd_parse(args) -> int:
    import modding_editor_xml

    if not args.inputs:
        raise FmeditError("parse requires at least one XML input")
    out_dir = _ensure_workspace(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    failed = False
    for raw in args.inputs:
        path = Path(raw).expanduser().resolve()
        if not path.is_file():
            print(f"[fail] {path.name}: file not found")
            failed = True
            continue
        result, err = modding_editor_xml.parse_file(path)
        if err:
            print(f"[fail] {path.name}: {err}")
            failed = True
            continue
        stem = path.stem
        tree_path = _write_json(out_dir / f"{stem}.tree.json", result["root"])
        fields_path = _write_json(out_dir / f"{stem}.fields.json", result["fields"])
        print(f"[ok] {path.name}: {result['stats']['field_rows']} fields, "
              f"depth {result['stats']['max_depth']}, "
              f"ids {len(result['stats']['distinct_ids'])}")
        print(f"     tree   -> {tree_path}")
        print(f"     fields -> {fields_path}")
    return 1 if failed else 0


def cmd_query(args) -> int:
    import modding_read_dbdat

    if args.inspect:
        result = modding_read_dbdat.inspect_dat_files(args.db_dir)
    elif args.scan is not None:
        result = modding_read_dbdat.scan(args.scan, args.db_dir, args.limit, args.archive)
    elif args.lookup is not None:
        result = modding_read_dbdat.lookup(args.lookup, args.db_dir)
        if result is None:
            result = {"requested_value": args.lookup, "found": False,
                      "supported": True,
                      "reason": "no exact little-endian duni byte match in numeric table entries"}
    else:
        result = modding_read_dbdat.list_tables(args.db_dir, args.archive)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        destination = modding_read_dbdat._workspace_output(args.output)
        destination.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {destination}")
    else:
        print(text)
    return 0


def cmd_presets(args) -> int:
    import editor_preset_to_spec
    import editor_data_common

    if not PRESETS_INDEX.exists():
        raise FmeditError(f"presets index missing: {PRESETS_INDEX}")
    index = json.loads(PRESETS_INDEX.read_text(encoding="utf-8"))
    members = index.get("members", [])

    if args.to_spec:
        matches = [m for m in members if Path(m.get("file", "")).stem == args.to_spec]
        if not matches:
            needle = args.to_spec.lower()
            matches = [m for m in members if needle in Path(m.get("file", "")).stem.lower()]
        if not matches:
            raise FmeditError(f"preset not found: {args.to_spec}")
        if len(matches) > 1:
            names = ", ".join(sorted(Path(m["file"]).stem for m in matches)[:8])
            raise FmeditError(f"preset name {args.to_spec!r} is ambiguous ({names}); "
                              "use the exact file stem")
        member = matches[0]
        preset_path = PRESETS_DIR / (Path(member["file"]).stem + ".json")
        if not preset_path.exists():
            raise FmeditError(f"preset semantics JSON missing: {preset_path}")
        preset = json.loads(preset_path.read_text(encoding="utf-8"))
        schema = json.loads(Path(args.schema).resolve().read_text(encoding="utf-8"))
        out_path = _ensure_workspace(args.out) if args.out else \
            PRESET_SPECS_DIR / f"{preset_path.stem}.spec.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        converter = editor_preset_to_spec.Converter(
            preset, schema, args.season_year, args.id_mode,
            branch=args.branch, version=args.version)
        spec = converter.convert()
        out_path.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n",
                            encoding="utf-8")
        provider_path = out_path.parent / f"{preset_path.stem}.id_provider.py"
        provider_path.write_text(converter.provider_source(out_path.name),
                                 encoding="utf-8")
        report = spec["conversion_report"]
        fidelity = report["fidelity"]
        print(f"preset  : {member['file']} (branch {member.get('comps_txt', {}).get('branch')})")
        print(f"spec    : {out_path}")
        print(f"provider: {provider_path}")
        print(f"stages  : {fidelity['source']['stages']}  "
              f"rounds/stage {fidelity['source']['rounds_per_stage']}  "
              f"rkli rows {fidelity['source']['rkli_rows']}")
        print(f"unknown : {report['unknown_occurrences']} occurrence(s) across "
              f"{report['unknown_code_count']} code(s); provider calls "
              f"{report['provider_calls']}")
        if args.season_year is not None:
            print(f"season  : parameterized start year {args.season_year}")
        return 0

    rows = []
    for member in members:
        info = member.get("comps_txt") or {}
        name = info.get("name") or Path(member.get("file", "")).stem
        row = {
            "name": name,
            "file": member.get("file"),
            "branch": info.get("branch"),
            "mode": member.get("mode"),
            "size": member.get("size"),
            "field_codes": member.get("field_code_occurrences"),
            "schema_coverage": member.get("schema_coverage"),
            "status": member.get("status"),
        }
        if args.search:
            needle = args.search.lower()
            if needle not in name.lower() and needle not in (member.get("file") or "").lower():
                continue
        rows.append(row)
    rows.sort(key=lambda r: (str(r["name"]), str(r["branch"])))
    print(f"presets: {len(rows)} member(s) of {len(members)} "
          f"(source: {PRESETS_INDEX.name})")
    header = f"{'name':<44} {'branch':>7} {'mode':>4} {'size':>8} {'codes':>6} {'coverage':>8}"
    print(header)
    print("-" * len(header))
    for row in rows:
        coverage = (f"{row['schema_coverage']:.3f}"
                    if isinstance(row["schema_coverage"], (int, float)) else "-")
        print(f"{str(row['name'])[:44]:<44} {str(row['branch']):>7} "
              f"{str(row['mode']):>4} {str(row['size']):>8} "
              f"{str(row['field_codes']):>6} {coverage:>8}")
    return 0


def cmd_gen(args) -> int:
    import editor_gen
    import editor_data_common
    import editor_validate

    spec_path = Path(args.spec).expanduser().resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    schema_path = Path(args.schema).expanduser().resolve()
    schema = editor_data_common.load_schema(schema_path)
    index = editor_data_common.schema_index(schema)
    output = _ensure_workspace(args.out)
    id_provider = editor_gen.load_id_provider(args.id_provider)
    mode = str(spec.get("mode", "patch" if args.base else "skeleton")).lower()
    if mode in ("patch", "incremental"):
        if not args.base:
            raise FmeditError("patch mode requires --base")
        base_path = Path(args.base).expanduser().resolve()
        root = ET.parse(base_path).getroot()
        if root.tag != "record":
            raise FmeditError("base XML root is not <record>")
        operations = editor_gen._apply_patch(root, spec, index, id_provider)
    elif mode in ("skeleton", "new"):
        if args.base:
            raise FmeditError("skeleton mode does not accept --base")
        root = editor_gen._build_skeleton(spec, index, id_provider)
        operations = len(spec.get("records", []))
    else:
        raise FmeditError(f"unsupported spec mode {mode!r}; use patch or skeleton")
    editor_gen._write_xml(root, output)

    validation_path = (_ensure_workspace(args.validation_out) if args.validation_out
                       else GEN_ROOT / "validation" / f"{output.stem}.generated.json")
    result = editor_validate.validate_file(output, schema, schema_path, tests="none")
    editor_validate.write_report(result, validation_path)
    summary = result["summary"]
    print(f"Generated {output} ({operations} operation(s)); "
          f"validation: {summary['errors']} error(s), {summary['warnings']} warning(s).")
    print(f"Validation JSON: {validation_path}")
    return 2 if summary["errors"] else 0


def cmd_validate(args) -> int:
    import editor_validate
    import editor_data_common

    schema_path = Path(args.schema).expanduser().resolve()
    schema = editor_data_common.load_schema(schema_path)
    out_dir = _ensure_workspace(args.out_dir or str(editor_data_common.GEN_ROOT / "validation"))
    failed = False
    for raw in args.inputs:
        source = Path(raw).expanduser().resolve()
        result = editor_validate.validate_file(source, schema, schema_path, tests=args.tests)
        destination = Path(args.output).expanduser() if args.output else \
            out_dir / f"{source.stem}.json"
        editor_validate.write_report(result, destination)
        summary = result["summary"]
        suffix = ""
        if args.tests == "db":
            db_summary = result["database_test_mirror"].get("static_check_summary", {})
            suffix = (f", db-static checks {db_summary.get('checks_with_applicable_rows', 0)}"
                      f" applicable/{db_summary.get('checks_not_applicable', 0)} N/A")
        print(f"[{result['status']}] {source.name}: {summary['errors']} error(s), "
              f"{summary['warnings']} warning(s){suffix} -> {destination}")
        failed = failed or summary["errors"] > 0
    return 1 if failed else 0


def cmd_diff(args) -> int:
    import editor_diff

    result = editor_diff.diff_files(args.left, args.right)
    out_dir = _ensure_workspace(args.out_dir)
    left = Path(args.left).resolve()
    right = Path(args.right).resolve()
    json_path = _ensure_workspace(args.json_out) if args.json_out else out_dir / \
        f"{editor_data_safe_stem(left.stem)}_vs_{editor_data_safe_stem(right.stem)}.json"
    markdown_path = _ensure_workspace(args.markdown_out) if args.markdown_out else \
        out_dir / f"{editor_data_safe_stem(left.stem)}_vs_{editor_data_safe_stem(right.stem)}.md"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    markdown_path.write_text(editor_diff.render_markdown(result), encoding="utf-8")
    summary = result["summary"]
    print(f"{summary['added_records']} added, {summary['removed_records']} removed, "
          f"{summary['changed_records']} changed records / {summary['changed_fields']} fields")
    print(f"JSON: {json_path}")
    print(f"Markdown: {markdown_path}")
    return 0


def editor_data_safe_stem(value: str) -> str:
    import editor_data_common
    return editor_data_common.safe_stem(value)


def cmd_encode(args) -> int:
    """Forward to modding_encode_dbc (records JSON -> cbd. container)."""
    from modding_decode_dbc import obtain_payload, parse_payload
    import modding_encode_dbc

    output_dir = Path(args.output_dir).resolve()
    if not modding_encode_dbc.under_fmf_root(output_dir):
        raise FmeditError("encode --output-dir must remain inside reports/editor_fmf/")
    if args.inputs:
        inputs = [Path(p) for p in args.inputs]
    else:
        inputs = sorted(path for path in DBC_DECODED_ROOT.glob("*.json")
                        if path.name != "index.json")
    if not inputs:
        raise FmeditError("no decoded record JSON inputs found")
    output_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for json_path in inputs:
        row = {"input": str(json_path)}
        try:
            decoded = json.loads(json_path.read_text(encoding="utf-8"))
            payload = modding_encode_dbc.encode_payload(decoded)
            payload_sha = _sha256(payload)
            source_payload_sha = decoded.get("payload_sha256")
            payload_matches = payload_sha == source_payload_sha
            original = decoded.get("source", {}).get("original_container")
            if args.reuse_source_frame and not payload_matches:
                raise ValueError("rebuilt payload differs from source payload; "
                                 "refusing to reuse the source frame")
            dbc_bytes, container_report = modding_encode_dbc.build_dbc(
                decoded, payload, args.reuse_source_frame, args.zstd_level)
            output_path = output_dir / f"{json_path.stem}.dbc"
            output_path.write_bytes(dbc_bytes)
            verified_payload, _ = obtain_payload(output_path)
            reparsed, _ = parse_payload(verified_payload, output_path.name)
            tree_equal = modding_encode_dbc.record_tree_equal(decoded, reparsed)
            if verified_payload != payload:
                raise ValueError("decode of emitted DBC returned a different payload")
            if not tree_equal:
                raise ValueError("decoded emitted DBC differs from input records JSON")
            original_sha = original.get("source_sha256") if original else None
            row.update({
                "status": "encoded_and_redecoded",
                "output": str(output_path),
                "output_size": len(dbc_bytes),
                "payload_size": len(payload),
                "payload_sha256": payload_sha,
                "payload_byte_exact_to_source": payload_matches,
                "record_tree_equal_after_decode": tree_equal,
                "whole_file_byte_exact_to_source": bool(
                    original_sha and _sha256(dbc_bytes) == original_sha),
                "container": container_report,
            })
            print(f"[ok] {json_path.name}: rows={decoded['db_changes_table']['record_count']} "
                  f"payload_exact={payload_matches} tree_equal={tree_equal}")
        except Exception as exc:
            row.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            print(f"[fail] {json_path.name}: {exc}")
        index.append(row)
    _write_json(output_dir / "index.json", index)
    succeeded = sum(1 for item in index if item.get("status") == "encoded_and_redecoded")
    print(f"index: {output_dir / 'index.json'} encoded={succeeded}/{len(index)}")
    return 0 if succeeded == len(index) else 1


def cmd_pack(args) -> int:
    """Forward to modding_editor_fmf_write (member tree -> afe. FMF archive)."""
    import modding_editor_fmf_write as fmf_write

    input_root = Path(args.input_dir)
    if not input_root.is_dir():
        raise FmeditError(f"input directory not found: {input_root}")
    root_name = args.root_name or input_root.name
    output_path = _ensure_workspace(args.output)
    if output_path.suffix.lower() != ".fmf":
        raise FmeditError("output filename must end in .fmf")
    if input_root.resolve() == output_path:
        raise FmeditError("output path cannot replace the input directory")
    source_index = Path(args.source_index) if args.source_index else FMF_INDEX
    times = fmf_write.source_times(source_index, args.source_archive_stem)
    tree, contents = fmf_write.collect_members(input_root, root_name, times)
    archive, build_manifest = fmf_write.build_archive(tree, contents, args.zstd_level)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(archive)
    try:
        verification = fmf_write.verify_roundtrip(output_path, contents)
    except Exception:
        output_path.unlink(missing_ok=True)
        raise
    result = {
        "output": str(output_path),
        "archive_size": len(archive),
        "archive_sha256": _sha256(archive),
        "format": ("afe. header + per-member 40-byte envelope/AES-128-CTR "
                   "+ fmf. zstd directory frame"),
        "build": build_manifest,
        "verification": verification,
        "game_or_editor_load_tested": False,
        "warning": ("Container and byte-exact member round-trip were verified with the "
                    "local reader/decryptor only; the archive has not been loaded by "
                    "FM24 or the Pre-Game Editor."),
    }
    manifest_path = output_path.with_suffix(output_path.suffix + ".verification.json")
    _write_json(manifest_path, result)
    print(json.dumps({
        "output": str(output_path),
        "size": len(archive),
        "sha256": result["archive_sha256"],
        "members": verification["reader_entry_count"],
        "byte_exact_member_content": True,
        "verification_manifest": str(manifest_path),
        "game_or_editor_load_tested": False,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_replicate(args) -> int:
    """Full-chain acceptance: user XML -> dbc -> fmf -> self decode -> diff 0."""
    from modding_decode_dbc import obtain_payload, parse_payload
    from modding_editor_fmf_crypto import parse_archive, decrypt_body
    import modding_encode_dbc
    import modding_editor_fmf_write as fmf_write
    import editor_diff

    xml_path = Path(args.xml).expanduser().resolve()
    if not xml_path.is_file():
        raise FmeditError(f"input XML not found: {xml_path}")
    stem = xml_path.stem
    out_dir = _ensure_workspace(args.out_dir or str(REPLICATE_ROOT))
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"tool": "scripts/fmedit.py replicate", "input_xml": str(xml_path),
              "stem": stem, "stages": {}, "boundaries": []}

    tables = load_codec_tables()
    stats = {"fallback_codes": [], "table_codes": 0, "unknown_codes": []}
    root = ET.parse(xml_path).getroot()
    wire = xml_to_wire(root, tables, stats)
    n_files = len(wire["file_records"])
    n_rows = wire["db_changes_table"]["record_count"]
    n_props = len(wire["root_properties_after_files"])
    print(f"[1/6] parsed XML: {n_files} file record(s), {n_props} root propert(ies), "
          f"{n_rows} db_changes row(s); codes from table={stats['table_codes']} "
          f"fallback={len(stats['fallback_codes'])}")
    report["records_extracted"] = {
        "file_records": n_files, "root_properties": n_props, "db_changes_rows": n_rows,
        "table_codes": stats["table_codes"],
        "fallback_codes": stats["fallback_codes"],
    }
    if stats["fallback_codes"]:
        save_codec_tables(tables)

    payload = modding_encode_dbc.encode_payload(wire)
    dbc_bytes, dbc_report = modding_encode_dbc.build_dbc(wire, payload, False, args.zstd_level)
    dbc_path = out_dir / f"{stem}-replicated.dbc"
    dbc_path.write_bytes(dbc_bytes)
    verified_payload, _ = obtain_payload(dbc_path)
    reparsed, _ = parse_payload(verified_payload, dbc_path.name)
    payload_ok = verified_payload == payload
    print(f"[2/6] encoded dbc: container={len(dbc_bytes)} bytes, payload={len(payload)} bytes, "
          f"self-decode {'ok' if payload_ok else 'FAILED'}")
    report["stages"]["encode_dbc"] = {
        "dbc_path": str(dbc_path), "container_bytes": len(dbc_bytes),
        "payload_bytes": len(payload), "payload_sha256": _sha256(payload),
        "container_sha256": _sha256(dbc_bytes), "self_decode_ok": payload_ok,
        "header": dbc_report,
    }

    members_dir = Path(args.members_dir).expanduser() if args.members_dir \
        else FMF_ROOT / "decrypted" / stem
    template_root = None
    if members_dir.is_dir():
        subdirs = [p for p in members_dir.iterdir() if p.is_dir()]
        if len(subdirs) == 1:
            template_root = subdirs[0]
    if template_root is None:
        raise FmeditError(
            f"member template not found under {members_dir}; "
            "expected decrypted/<stem>/<archive-root>/ with a .dbc member "
            "(jpg/aom originals)")
    dbc_members = sorted(template_root.rglob("*.dbc"))
    if not dbc_members:
        raise FmeditError(f"no .dbc member inside {template_root}")
    assembled = out_dir / f"{stem}-members"
    if assembled.exists():
        shutil.rmtree(assembled)
    assembled.mkdir(parents=True)
    for source in sorted(template_root.rglob("*")):
        if source.is_dir():
            continue
        target = assembled / source.relative_to(template_root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for member in dbc_members:
        target = assembled / member.relative_to(template_root)
        target.write_bytes(dbc_bytes)
    member_paths = sorted(str(p.relative_to(template_root)).replace("\\", "/")
                          for p in template_root.rglob("*") if p.is_file())
    print(f"[3/6] assembled member tree: {len(member_paths)} member(s) from "
          f"{template_root} (dbc replaced, jpg/aom kept byte-identical)")

    times = fmf_write.source_times(FMF_INDEX, stem)
    tree, contents = fmf_write.collect_members(assembled, stem, times)
    archive, build_manifest = fmf_write.build_archive(tree, contents, args.zstd_level)
    fmf_path = out_dir / f"{stem}-replicated.fmf"
    fmf_path.write_bytes(archive)
    verification = fmf_write.verify_roundtrip(fmf_path, contents)
    print(f"[4/6] packed fmf: {len(archive)} bytes, "
          f"{verification['reader_entry_count']} member(s), byte-exact member round trip")
    report["stages"]["pack_fmf"] = {
        "fmf_path": str(fmf_path), "archive_bytes": len(archive),
        "archive_sha256": _sha256(archive), "members": member_paths,
        "time_fields_preserved": bool(times),
        "build": build_manifest,
        "verification": {"reader_entry_count": verification["reader_entry_count"],
                         "byte_exact_member_content": verification["byte_exact_member_content"]},
    }

    parsed = parse_archive(fmf_path)
    dbc_member = next(((rec, env, body) for rec, env, body in parsed["entries"]
                       if rec["path"].endswith(".dbc")), None)
    if dbc_member is None:
        raise FmeditError("packed fmf has no .dbc member")
    dbc_plain = decrypt_body(dbc_member[1], dbc_member[2])
    if dbc_plain != dbc_bytes:
        raise ValueError("decrypted dbc member differs from the encoded container")
    plain_path = out_dir / f"{stem}-replicated.dbc"
    plain_path.write_bytes(dbc_plain)
    payload2, _ = obtain_payload(plain_path)
    decoded2, _ = parse_payload(payload2, plain_path.name)
    rebuilt_root = wire_to_xml(decoded2, tables, stats)
    rebuilt_path = out_dir / f"{stem}-replicated.xml"
    ET.indent(rebuilt_root, space="  ")
    ET.ElementTree(rebuilt_root).write(rebuilt_path, encoding="utf-8",
                                       xml_declaration=True, short_empty_elements=True)
    print(f"[5/6] decrypted + decoded own fmf back to XML: {rebuilt_path}")
    report["stages"]["unpack_decode"] = {
        "rebuilt_xml": str(rebuilt_path),
        "dbc_member": dbc_member[0]["path"],
        "decrypted_dbc_matches_encoded": True,
    }

    diff = editor_diff.diff_files(xml_path, rebuilt_path)
    diff_summary = diff["summary"]
    diff_json = out_dir / f"{stem}-replicate-diff.json"
    diff_json.write_text(json.dumps(diff, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    (out_dir / f"{stem}-replicate-diff.md").write_text(
        editor_diff.render_markdown(diff), encoding="utf-8")
    zero = (diff_summary["added_records"] == 0 and diff_summary["removed_records"] == 0
            and diff_summary["changed_records"] == 0 and diff_summary["changed_fields"] == 0)
    print(f"[6/6] semantic diff vs original: {diff_summary['added_records']} added, "
          f"{diff_summary['removed_records']} removed, "
          f"{diff_summary['changed_records']} changed records / "
          f"{diff_summary['changed_fields']} fields -> {'ZERO DIFFERENCES' if zero else 'DIFFERENCES FOUND'}")
    report["semantic_diff"] = {
        "json": str(diff_json), "zero_differences": zero, "summary": diff_summary,
    }

    original_path = DBC_DECODED_ROOT / f"{stem}.json"
    fidelity = {"original_decoded_available": original_path.exists()}
    if original_path.exists():
        original = json.loads(original_path.read_text(encoding="utf-8"))
        fidelity["original_payload_sha256"] = original.get("payload_sha256")
        fidelity["fmedit_payload_sha256"] = _sha256(payload)
        fidelity["payload_byte_identical_to_game"] = \
            fidelity["fmedit_payload_sha256"] == fidelity["original_payload_sha256"]
        type_stats = {"nodes": 0, "type_differences": 0, "examples": []}
        for mine_rec, orig_rec in zip(decoded2["file_records"], original["file_records"]):
            _type_agreement(mine_rec, orig_rec, type_stats)
        for mine_row, orig_row in zip(decoded2["db_changes_table"]["records"],
                                      original["db_changes_table"]["records"]):
            _type_agreement({"type_name": "record", "fields": mine_row["fields"]},
                            {"type_name": "record", "fields": orig_row["fields"]}, type_stats)
        fidelity["wire_type_agreement_files_db"] = {
            "nodes": type_stats["nodes"],
            "identical_wire_types": type_stats["nodes"] - type_stats["type_differences"],
            "type_differences": type_stats["type_differences"],
            "examples": type_stats["examples"],
        }
        report["boundaries"].append(
            "fmedit encodes from XML alone: enum strings stay utf8 strings, integer "
            "fields stay int32, so wire types are normalized where the game used "
            "byte-enums/uint16; payload is structurally equal but not byte-identical "
            "to the game container when those types differ")
    report["fidelity"] = fidelity
    report["codec_tables"] = {
        "path": str(TABLES_PATH), "entries": len(tables["id_to_code"]),
        "real_ids": tables["real_ids"],
    }
    report["status"] = "PASS" if zero and payload_ok else "FAIL"
    report_path = out_dir / f"{stem}-replicate-report.json"
    _write_json(report_path, report)
    print(f"report: {report_path}")
    print(f"STATUS: {report['status']}")
    return 0 if report["status"] == "PASS" else 1


# ---------------------------------------------------------------------------
# argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fmedit",
        description="Unified FM24 editor-data CLI: parse, query, presets, gen, "
                    "validate, diff, encode, pack, replicate. "
                    "Read-only inputs; writes stay inside the workspace.")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    p = sub.add_parser("parse", help="dump full-field tree/fields JSON from editor XML")
    p.add_argument("inputs", nargs="*", help="editor-data XML files")
    p.add_argument("--out-dir", default=str(GEN_ROOT / "parse"),
                   help="workspace output directory (default reports/editor_gen/parse)")
    p.set_defaults(func=cmd_parse)

    p = sub.add_parser("query", help="read-only database .dat probe (tables, scan, lookup)")
    p.add_argument("--db-dir", default=None,
                   help="database directory (default: installed 2430_fm folder)")
    p.add_argument("--archive", choices=("client_db.dat", "server_db.dat"),
                   default="client_db.dat", help="archive for --scan/--list-tables")
    actions = p.add_mutually_exclusive_group()
    actions.add_argument("--inspect", action="store_true",
                         help="inspect headers of all .dat files in --db-dir")
    actions.add_argument("--list-tables", action="store_true",
                         help="list entries in the selected archive (default)")
    actions.add_argument("--scan", metavar="TABLE",
                         help="scan table 10/21/25/41/56")
    actions.add_argument("--lookup", metavar="DB_UNIQUE_ID_OR_DBID",
                         help="find a duni byte pattern / expand a 32-bit DBID")
    p.add_argument("--limit", type=int, help="limit records returned by --scan")
    p.add_argument("--output", help="write JSON inside the workspace instead of stdout")
    p.set_defaults(func=cmd_query, db_dir=None)

    p = sub.add_parser("presets", help="browse the preset semantics index or build a gen spec")
    p.add_argument("--search", help="substring filter on preset name/file")
    p.add_argument("--to-spec", metavar="PRESET",
                   help="convert a preset to an editor_gen skeleton spec")
    p.add_argument("--season-year", type=int, default=None,
                   help="parameterize the competition start season year")
    p.add_argument("--branch", type=int, default=None, help="override the branch stamp")
    p.add_argument("--version", type=int, default=None, help="override the version field")
    p.add_argument("--id-mode", choices=("faithful", "placeholder"), default="faithful",
                   help="id provider contract recorded in the spec")
    p.add_argument("--out", help="output spec JSON (default preset_specs/<stem>.spec.json)")
    p.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="schema master.json")
    p.set_defaults(func=cmd_presets)

    p = sub.add_parser("gen", help="generate/patch editor XML from a JSON spec")
    p.add_argument("--spec", required=True, help="JSON patch/skeleton specification")
    p.add_argument("--base", help="existing XML to copy and patch (read-only)")
    p.add_argument("--out", required=True, help="generated XML output inside the workspace")
    p.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="schema master.json")
    p.add_argument("--validation-out", help="validation JSON path (workspace only)")
    p.add_argument("--id-provider", help="explicit ID hook FILE.py:function or module:function")
    p.set_defaults(func=cmd_gen)

    p = sub.add_parser("validate", help="validate editor XML against the extracted schema")
    p.add_argument("inputs", nargs="+", help="XML files to validate")
    p.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="schema master.json")
    p.add_argument("--out-dir", default=str(GEN_ROOT / "validation"),
                   help="workspace directory for per-file JSON reports")
    p.add_argument("--output", help="single JSON output path (single input only)")
    p.add_argument("--tests", choices=("none", "db"), default="none",
                   help="also run the static database-test mirror")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("diff", help="semantic diff of two editor-data XML files")
    p.add_argument("left", help="baseline XML")
    p.add_argument("right", help="modified XML")
    p.add_argument("--out-dir", default=str(GEN_ROOT / "diffs"),
                   help="workspace directory for default JSON/Markdown outputs")
    p.add_argument("--json-out", help="workspace JSON output path")
    p.add_argument("--markdown-out", help="workspace Markdown output path")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("encode", help="encode decoded DBC records JSON into cbd. containers")
    p.add_argument("inputs", nargs="*",
                   help="decoded DBC JSON files (default: reports/editor_fmf/dbc_decoded)")
    p.add_argument("--output-dir", default=str(FMF_ROOT / "dbc_encoded"),
                   help="output directory under reports/editor_fmf/")
    p.add_argument("--reuse-source-frame", action="store_true",
                   help="reuse the verified original Zstd frame for byte-exact round trips")
    p.add_argument("--zstd-level", type=int, default=10)
    p.set_defaults(func=cmd_encode)

    p = sub.add_parser("pack", help="pack a member tree (dbc+jpg+aom) into an afe. FMF")
    p.add_argument("--input-dir", required=True, help="plaintext member tree directory")
    p.add_argument("--output", required=True, help="output .fmf path inside the workspace")
    p.add_argument("--root-name", help="root directory name in the FMF (default: input dir name)")
    p.add_argument("--source-index", default=str(FMF_INDEX),
                   help="decrypted-archive index for preserving directory time fields")
    p.add_argument("--source-archive-stem",
                   help="source archive stem in the index, e.g. 世界0.3.2")
    p.add_argument("--zstd-level", type=int, default=3)
    p.set_defaults(func=cmd_pack)

    p = sub.add_parser("replicate", help="full-chain acceptance: XML -> dbc -> fmf -> decode -> diff 0")
    p.add_argument("xml", help="user editor-data XML (read-only), e.g. the 世界0.3.2.xml "
                               "from the Documents editor data folder")
    p.add_argument("--members-dir",
                   help="template member tree (default reports/editor_fmf/decrypted/<stem>)")
    p.add_argument("--out-dir", default=str(REPLICATE_ROOT),
                   help="workspace output directory (default reports/editor_gen/replicate)")
    p.add_argument("--zstd-level", type=int, default=10)
    p.set_defaults(func=cmd_replicate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    try:
        return args.func(args)
    except FmeditError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, ET.ParseError, json.JSONDecodeError, KeyError,
            NotImplementedError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
