#!/usr/bin/env python3
"""Decode FM24 comps.dbc preset members (DBC v4 member-level field streams).

Members live (already decompressed) in reports/editor_presets/comps_fmf/comps/.
Each member starts with 03 01 "cbd." ver=4 mode=N. Modes 1/2/3/5/8/10/11/12
carry a field-code record tree ("field stream"); mode 9 (fixtures_*.dbc) is a
separate fixed-25-byte fixture-calendar format decoded by scan_fixtures.

Grammar established empirically (see reports/editor_presets/PRESET_SEMANTICS.md):
  payload = flags(3 bytes) + root value + [u32 field count + fields]
  field   = ASCII code bytes + 0x01 + value        (0x01 is both terminator and marker)
  value   = 0x01 marker + type byte + payload
  code    = stored bytes reversed (= big-endian ASCII of the little-endian u32);
            short codes are space-padded on the right ("id  " -> "id").

Outputs reports/editor_presets/presets_semantics/*.json + presets_semantics_index.json.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMPS_DIR = ROOT / "reports" / "editor_presets" / "comps_fmf"
OUT_DIR = ROOT / "reports" / "editor_presets" / "presets_semantics"
sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------- value types

TYPE_LABELS = {
    0x00: "null", 0x01: "int32", 0x02: "uint32", 0x03: "boolean",
    0x04: "raw4", 0x05: "float64", 0x0A: "record", 0x0B: "list", 0x0C: "path_string",
    0x0D: "int8", 0x0F: "uint48_id", 0x11: "int8", 0x12: "uint16", 0x13: "int8",
    0x15: "uint32", 0x18: "uint64", 0x19: "float32", 0x1A: "string",
    0x20: "raw4",
}


def be4(raw: bytes) -> str:
    """Interpret a little-endian stored u32 as its big-endian ASCII code."""
    return struct.pack(">I", struct.unpack("<I", raw)[0]).decode("latin-1")


def decode_code(raw: bytes) -> str:
    text = raw[::-1].decode("latin-1")
    return text.rstrip(" ")


class ParseError(Exception):
    pass


class Reader:
    def __init__(self, data: bytes, base: int = 0):
        self.data = data
        self.pos = base
        self.type_counts: collections.Counter[int] = collections.Counter()
        self.max_depth = 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise ParseError(f"read past end at {self.pos:#x} (+{n})")
        raw = self.data[self.pos:self.pos + n]
        self.pos += n
        return raw

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def u16(self) -> int:
        return struct.unpack("<H", self.take(2))[0]

    # ---- value grammar ----
    def value(self, depth: int = 0) -> dict[str, Any]:
        if depth > 200:
            raise ParseError("nesting too deep")
        self.max_depth = max(self.max_depth, depth)
        start = self.pos
        marker = self.take(1)[0]
        if marker != 0x01:
            raise ParseError(f"bad value marker {marker:#x} at {start:#x}")
        type_code = self.take(1)[0]
        self.type_counts[type_code] += 1
        node: dict[str, Any] = {"t": TYPE_LABELS.get(type_code, f"unk_{type_code:#04x}")}
        if type_code == 0x00:
            return node
        if type_code in (0x01, 0x02, 0x15):
            raw = self.take(4)
            node["v"] = struct.unpack("<I", raw)[0]
            if type_code != 0x15 and all(32 <= b <= 126 for b in raw):
                node["tag"] = be4(raw)
            if type_code == 0x01:
                node["s"] = struct.unpack("<i", raw)[0]
            return node
        if type_code in (0x0D, 0x11, 0x13):
            node["v"] = self.take(1)[0]
            return node
        if type_code == 0x12:
            node["v"] = self.u16()
            return node
        if type_code == 0x03:
            node["v"] = bool(self.take(1)[0])
            return node
        if type_code in (0x04, 0x20):
            node["raw"] = self.take(4).hex()
            return node
        if type_code in (0x0F, 0x18):
            node["v"] = int.from_bytes(self.take(8), "little")
            return node
        if type_code == 0x19:
            node["v"] = struct.unpack("<f", self.take(4))[0]
            return node
        if type_code == 0x05:
            node["v"] = struct.unpack("<d", self.take(8))[0]
            return node
        if type_code in (0x1A, 0x0C):
            size = self.u32()
            raw = self.take(size)
            try:
                node["v"] = raw.decode("utf-8")
            except UnicodeDecodeError:
                node["v"] = raw.decode("latin-1")
                node["bad_utf8"] = True
            return node
        if type_code == 0x0A:
            count = self.u32()
            if count > 100_000:
                raise ParseError(f"record field count {count} at {start:#x}")
            node["n"] = count
            node["f"] = [self.field(depth + 1) for _ in range(count)]
            return node
        if type_code == 0x0B:
            count = self.u32()
            if count > 1_000_000:
                raise ParseError(f"list item count {count} at {start:#x}")
            node["n"] = count
            node["items"] = [self.value(depth + 1) for _ in range(count)]
            return node
        raise ParseError(f"unknown type {type_code:#04x} at {start:#x}")

    # ---- field grammar ----
    def field(self, depth: int = 0) -> dict[str, Any]:
        start = self.pos
        end = self.data.find(0x01, start)
        if end < 0:
            raise ParseError(f"no field terminator from {start:#x}")
        raw_code = self.data[start:end]
        self.pos = end
        if not raw_code:
            raise ParseError(f"empty field code at {start:#x}")
        if len(raw_code) > 64:
            raise ParseError(f"field code too long ({len(raw_code)}) at {start:#x}")
        node = {"c": decode_code(raw_code)}
        value = self.value(depth)
        # flatten trivial wrappers to keep the JSON small and readable
        node.update(value)
        return node


def parse_field_stream(data: bytes, flags_pos: int = 9) -> dict[str, Any]:
    reader = Reader(data, flags_pos)
    flags = data[flags_pos:flags_pos + 3]
    reader.pos = flags_pos + 3
    root = reader.value(0)
    result: dict[str, Any] = {
        "flags": flags.hex(),
        "root": root,
    }
    if reader.pos + 4 <= len(data) and root.get("t") in ("int32", "uint32", "uint16", "int8", "float32", "null", "raw4", "uint64", "uint48_id"):
        count = reader.u32()
        if count > 100_000:
            raise ParseError(f"root field count {count} at {reader.pos - 4:#x}")
        result["root_fields"] = [reader.field(0) for _ in range(count)]
        result["root_field_count"] = count
    elif root.get("t") in ("record", "list"):
        # root is already a container; check whether a scalar root value
        # precedes a root record (some modes put a scalar first)
        pass
    # scalar-root members are followed by root fields; container-root members
    # may also be followed by more fields (nation presets: root record then
    # a field count). Accept both uniformly below.
    if "root_fields" not in result and reader.pos + 4 <= len(data):
        count = reader.u32()
        if 0 < count <= 100_000:
            fields = []
            try:
                fields = [reader.field(0) for _ in range(count)]
            except ParseError:
                reader.pos -= 4
            else:
                result["root_fields"] = fields
                result["root_field_count"] = count
    result["consumed"] = reader.pos
    result["size"] = len(data)
    result["fully_consumed"] = reader.pos == len(data)
    result["trailing_bytes"] = len(data) - reader.pos
    result["max_depth"] = reader.max_depth
    result["wire_type_counts"] = {f"0x{k:02x}": v for k, v in sorted(reader.type_counts.items())}
    return result


# ------------------------------------------------------------------- fixtures

FIXTURE_RECORD_SIZE = 25


def scan_fixtures(data: bytes) -> dict[str, Any]:
    """Decode mode-9 schedule-calendar records (distinct from field streams)."""
    if len(data) < 17:
        raise ParseError("mode-9 fixture member is shorter than header")
    index, count = struct.unpack_from("<II", data, 9)
    body = data[17:]
    expected = count * FIXTURE_RECORD_SIZE
    if len(body) != expected:
        raise ParseError(f"fixture block size mismatch: {len(body)} != {count}*{FIXTURE_RECORD_SIZE}")

    rows: list[dict[str, Any]] = []
    years: collections.Counter[int] = collections.Counter()
    times: collections.Counter[int] = collections.Counter()
    round_groups: dict[int, list[tuple[int, int]]] = collections.defaultdict(list)
    pair_counts: collections.Counter[tuple[int, int]] = collections.Counter()
    directed_counts: collections.Counter[tuple[int, int]] = collections.Counter()
    participant_ids: set[int] = set()
    date_values: list[datetime.date] = []
    bad_dates: list[dict[str, Any]] = []
    time_invalid = 0
    byte12_counts: collections.Counter[int] = collections.Counter()
    byte20_counts: collections.Counter[int] = collections.Counter()
    byte22_counts: collections.Counter[int] = collections.Counter()

    for row_index in range(count):
        offset = 17 + row_index * FIXTURE_RECORD_SIZE
        raw = data[offset:offset + FIXTURE_RECORD_SIZE]
        a_id, b_id = struct.unpack_from("<II", raw, 0)
        year, time_hhmm = struct.unpack_from("<HH", raw, 8)
        day, month = raw[13], raw[14]
        round_byte = raw[21]
        try:
            calendar_date = datetime.date(year, month, day)
            date_text: str | None = calendar_date.isoformat()
            date_values.append(calendar_date)
        except ValueError:
            date_text = None
            bad_dates.append({"record_index": row_index, "year": year, "month": month, "day": day})
        if time_hhmm == 0:
            time_text = None
        else:
            hour, minute = divmod(time_hhmm, 100)
            time_text = f"{hour:02d}:{minute:02d}"
            if hour > 23 or minute > 59:
                time_invalid += 1
        row = {
            "record_index": row_index,
            "payload_offset": offset,
            "participant_a_id": a_id,
            "participant_b_id": b_id,
            "year": year,
            "time_hhmm": time_hhmm,
            "time": time_text,
            "field_12": raw[12],
            "day_of_month": day,
            "month": month,
            "date": date_text,
            "opaque_15_19_hex": raw[15:20].hex(),
            "field_20": raw[20],
            "round_byte": round_byte,
            "round_index": None if round_byte == 0xFF else round_byte,
            "field_22": raw[22],
            "trailing_23_24_hex": raw[23:25].hex(),
            "raw_hex": raw.hex(),
        }
        rows.append(row)
        participant_ids.update((a_id, b_id))
        years[year] += 1
        times[time_hhmm] += 1
        byte12_counts[raw[12]] += 1
        byte20_counts[raw[20]] += 1
        byte22_counts[raw[22]] += 1
        if round_byte != 0xFF:
            round_groups[round_byte].append((a_id, b_id))
        if a_id != b_id:
            pair = tuple(sorted((a_id, b_id)))
            pair_counts[pair] += 1
            directed_counts[(a_id, b_id)] += 1

    meeting_histogram = collections.Counter(pair_counts.values())
    reciprocal_pairs = sum(
        1 for (a_id, b_id), n in pair_counts.items()
        if n == 2 and directed_counts[(a_id, b_id)] == 1 and directed_counts[(b_id, a_id)] == 1
    )
    per_round = collections.Counter(len(items) for items in round_groups.values())
    round_without_duplicate_participant = sum(
        len({participant for pair in items for participant in pair}) == 2 * len(items)
        for items in round_groups.values()
    )
    out: dict[str, Any] = {
        "format": "mode9_fixture_calendar",
        "fixture_index": index,
        "announced_count": count,
        "record_size": FIXTURE_RECORD_SIZE,
        "records_bytes": len(body),
        "records_byte_exact": len(body) == count * FIXTURE_RECORD_SIZE,
        "record_layout": [
            {"offset": 0, "size": 4, "field": "participant_a_id", "wire": "u32le"},
            {"offset": 4, "size": 4, "field": "participant_b_id", "wire": "u32le"},
            {"offset": 8, "size": 2, "field": "year", "wire": "u16le"},
            {"offset": 10, "size": 2, "field": "time_hhmm", "wire": "u16le"},
            {"offset": 12, "size": 1, "field": "field_12", "meaning": "unresolved"},
            {"offset": 13, "size": 1, "field": "day_of_month", "observed": "1..31"},
            {"offset": 14, "size": 1, "field": "month", "observed": "1..12"},
            {"offset": 15, "size": 5, "field": "opaque_15_19", "observed": "usually ff*5"},
            {"offset": 20, "size": 1, "field": "field_20", "meaning": "unresolved"},
            {"offset": 21, "size": 1, "field": "round_byte", "observed": "round index; ff sentinel in one member"},
            {"offset": 22, "size": 1, "field": "field_22", "observed": "01"},
            {"offset": 23, "size": 2, "field": "trailing_23_24", "observed": "ffff"},
        ],
        "statistics": {
            "participant_count": len(participant_ids),
            "year_counts": {str(k): v for k, v in sorted(years.items())},
            "date_range": [min(date_values).isoformat(), max(date_values).isoformat()] if date_values else None,
            "valid_calendar_dates": len(date_values),
            "invalid_calendar_dates": bad_dates,
            "invalid_hhmm_values": time_invalid,
            "distinct_times_hhmm": len(times),
            "time_hhmm_counts": {str(k): v for k, v in sorted(times.items())},
            "round_index_range": [min(round_groups), max(round_groups)] if round_groups else None,
            "round_count": len(round_groups),
            "matches_per_round_histogram": {str(k): v for k, v in sorted(per_round.items())},
            "rounds_without_repeated_participant": round_without_duplicate_participant,
            "unique_unordered_pairs": len(pair_counts),
            "meetings_per_pair_histogram": {str(k): v for k, v in sorted(meeting_histogram.items())},
            "reciprocal_home_away_pairs": reciprocal_pairs,
            "field_12_values": {str(k): v for k, v in sorted(byte12_counts.items())},
            "field_20_values": {str(k): v for k, v in sorted(byte20_counts.items())},
            "field_22_values": {str(k): v for k, v in sorted(byte22_counts.items())},
        },
        "records": rows,
        "interpretation": "Concrete participant-pair schedule rows with absolute calendar date/time and a round-index candidate; participant IDs and several flag/sentinel bytes are not resolved to game database names/semantics.",
    }
    return out


# ------------------------------------------------------------------- semantics

def collect_codes(node: Any, counter: collections.Counter) -> None:
    if isinstance(node, dict):
        if "c" in node:
            counter[node["c"]] += 1
        for key, value in node.items():
            if key in ("f", "items"):
                for item in value:
                    collect_codes(item, counter)
            elif key not in ("c",):
                collect_codes(value, counter)
    elif isinstance(node, list):
        for item in node:
            collect_codes(item, counter)


def semantic_enrich(node: Any, field_map: dict[str, dict], stats: dict[str, Any],
                    inferred: dict[str, dict]) -> Any:
    """Attach schema names to fields (non-destructive: adds '_sem' keys)."""
    if isinstance(node, dict):
        if "c" in node:
            code = node["c"]
            if code == "id" and node.get("tag"):
                # record type tag, not a schema data field
                node["_sem"] = "record type tag"
                node["_sem_type"] = f"tag:{node['tag']}"
                stats["tag_fields"] += 1
            else:
                info = CONTEXT_OVERRIDES.get(code) or field_map.get(code) or inferred.get(code)
                if info:
                    node["_sem"] = info.get("name")
                    node["_sem_type"] = info.get("type")
                    if code in inferred or code in CONTEXT_OVERRIDES:
                        node["_inferred"] = True
                        stats["inferred"] += 1
                    else:
                        stats["mapped"] += 1
                else:
                    stats["unknown_codes"].add(code)
                    stats["unmapped"] += 1
        for key in ("f", "items"):
            if key in node:
                node[key] = [semantic_enrich(item, field_map, stats, inferred) for item in node[key]]
        return node
    if isinstance(node, list):
        return [semantic_enrich(item, field_map, stats, inferred) for item in node]
    return node


def simplify(node: dict[str, Any]) -> dict[str, Any]:
    """Compact a decoded value node for JSON output."""
    out = {"t": node.get("t")}
    if "v" in node:
        out["v"] = node["v"]
    if "s" in node:
        out["s"] = node["s"]
    if "tag" in node:
        out["tag"] = node["tag"]
    if "raw" in node:
        out["raw"] = node["raw"]
    if "bad_utf8" in node:
        out["bad_utf8"] = True
    if "n" in node:
        out["n"] = node["n"]
    if "f" in node:
        out["f"] = [simplify_field(f) for f in node["f"]]
    if "items" in node:
        out["items"] = [simplify(i) for i in node["items"]]
    return out


def simplify_field(field: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"c": field["c"]}
    for key in ("_sem", "_sem_type"):
        if key in field:
            out[key] = field[key]
    value = simplify(field)
    out.update({k: v for k, v in value.items() if k != "t"} | {"t": value.get("t")})
    return out


def walk_values(node: Any):
    if isinstance(node, dict):
        yield node
        for key in ("f", "items"):
            for item in node.get(key, []):
                yield from walk_values(item)
    elif isinstance(node, list):
        for item in node:
            yield from walk_values(item)


def record_tag(rec: dict[str, Any]) -> str | None:
    for field in rec.get("f", []):
        if field.get("c") == "id" and field.get("tag"):
            return field["tag"]
    return None


def load_schema_field_map() -> dict[str, dict]:
    master = json.loads((ROOT / "reports" / "editor_schema" / "master.json").read_text(encoding="utf-8"))
    raw_map = master["field_codes"]
    field_map: dict[str, dict] = {}
    for code, info in raw_map.items():
        if info is None:
            continue
        field_map[code] = {"name": info.get("name"), "type": info.get("type"),
                           "locations": len(info.get("locations", []))}
    return field_map


# Codes absent from the editor schema but given a meaning here from static
# value evidence across the corpus; every entry is flagged "inferred" so
# consumers can distinguish schema-anchored semantics from interpretation.
INFERRED_CODES = {
    "vers": {"name": "preset format version", "type": "inferred:int8"},
    "ygap": {"name": "year gap (seasons spanned minus 1)", "type": "inferred:int8"},
    "bsyr": {"name": "base season year for relative date templates", "type": "inferred:uint16"},
    "styr": {"name": "start year of represented season", "type": "inferred:uint16"},
    "styo": {"name": "season start month/year-offset component", "type": "inferred:int8"},
    "enyo": {"name": "season end year-offset component", "type": "inferred:int8"},
    "stmn": {"name": "season start month component", "type": "inferred:int8"},
    "enmn": {"name": "season end month component", "type": "inferred:int8"},
    "dyom": {"name": "day of month", "type": "inferred:int8"},
    "dyow": {"name": "day of week", "type": "inferred:int8"},
    "dtrn": {"name": "season date-range record", "type": "inferred:record_tag"},
    "hssd": {"name": "half-season split date record", "type": "inferred:record_tag"},
    "drdt": {"name": "draw date record", "type": "inferred:record_tag"},
    "stdt": {"name": "stage start date record", "type": "inferred:record_tag"},
    "endt": {"name": "stage end date record", "type": "inferred:record_tag"},
    "wrnk": {"name": "rank/rank-window record", "type": "inferred:record_tag"},
    "stnm": {"name": "stage name record", "type": "inferred:record_tag"},
    "nati": {"name": "nation reference record", "type": "inferred:record_tag"},
    "date": {"name": "date fields record", "type": "inferred:record_tag"},
    "SqSl": {"name": "squad/league rule record tag", "type": "inferred:record_tag"},
    "file": {"name": "preset source file stem", "type": "inferred:string"},
    "EdBr": {"name": "editor branch stamp", "type": "inferred:string"},
    "EdDt": {"name": "editor date stamp (raw4)", "type": "inferred:raw4"},
    "SubF": {"name": "subfolder path of preset", "type": "inferred:string"},
    "Bran": {"name": "branch/stamp code", "type": "inferred:int8"},
    "DBID": {"name": "database unique id of referenced record", "type": "inferred:uint16"},
    "Nnat": {"name": "nation unique id (u64 composite)", "type": "inferred:uint48_id"},
    "comp": {"name": "competition name reference (translation id or small id)", "type": "inferred:int32"},
    # evidence: value distribution equals the member mode distribution 1:1
    # (1:845, 3:107, 2:53, 12:57, 10:56, 11:56, 8:3, 5:1)
    "ftye": {"name": "preset file kind (mirrors the DBC mode byte)", "type": "inferred:int8"},
    # evidence: value == comps.txt numeric column for all 1178 named members
    "XSvC": {"name": "listed count (equals comps.txt third column)", "type": "inferred:int8"},
}

# Codes whose preset-context meaning demonstrably differs from the same code
# in the editor schema (collision); the preset meaning wins and is labelled.
CONTEXT_OVERRIDES = {
    "indx": {"name": "index (position within parent list)", "type": "inferred:int8"},
    "cash": {"name": "prize money amount", "type": "inferred:int32"},
    "curr": {"name": "currency reference id", "type": "inferred:uint32"},
    "date": {"name": "date record (typed)", "type": "inferred:record_tag"},
}

CMTY_ENUM = {
    1: "Domestic Division", 2: "Domestic Main Cup", 3: "Domestic League Cup",
    4: "Cup", 5: "Super Cup", 6: "International Finals", 7: "International Qualifiers",
    8: "Reserve Division", 10: "Main Continental International Finals",
    11: "Main Continental International Qualifiers", 12: "Club Finals",
    13: "Friendly Comp", 14: "Domestic Other Division", 15: "U21 International Finals",
    16: "U21 International Qualifiers", 17: "U19 International Finals",
    18: "U19 International Qualifiers", 19: "U23 International Finals",
    20: "U23 International Qualifiers", 21: "Club Champions Cup",
    22: "Cup Winners Cup", 23: "Reserve Cup", 24: "International Friendly",
    25: "U20 International Finals", 26: "All Stars Cup", 27: "U20 International Qualifiers",
    28: "Rivalry Cup", 29: "U18 International Qualifiers", 100: "Other International",
    101: "Other International (Finals)", 102: "U22 International Finals",
    103: "U22 International Qualifiers", 104: "International Friendly Finals",
    105: "U23 Division", 106: "U22 Division", 107: "U21 Division", 108: "U20 Division",
    109: "U19 Division", 110: "U18 Division", 111: "U23 Cup", 112: "U22 Cup",
    113: "U21 Cup", 114: "U20 Cup", 115: "U19 Cup", 116: "U18 Cup",
    117: "U18 Club Finals", 118: "U19 Club Finals", 119: "U20 Club Finals",
    120: "U21 Club Finals", 121: "U22 Club Finals", 122: "U23 Club Finals",
}


def load_comps_txt_index() -> dict[str, dict]:
    idx = json.loads((COMPS_DIR / ".." / "comps_fmf_index.json").resolve().read_text(encoding="utf-8"))
    return {m["path"]: m for m in idx["members"]}


def decode_member(path: Path, meta: dict[str, Any] | None, field_map: dict[str, dict],
                  inferred: dict[str, dict]) -> dict[str, Any]:
    raw = path.read_bytes()
    doc: dict[str, Any] = {
        "file": path.name,
        "size": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    if raw[:2] != b"\x03\x01" or raw[2:6] != b"cbd.":
        doc["status"] = "not_dbc_v4"
        return doc
    version = struct.unpack_from("<H", raw, 6)[0]
    mode = raw[8]
    doc["dbc_version"] = version
    doc["mode"] = mode
    if meta:
        ct = meta.get("comps_txt") or {}
        doc["comps_txt"] = {"name": ct.get("name"), "branch": ct.get("branch"),
                            "listed_count": ct.get("listed_count")}
    stats: dict[str, Any] = {"mapped": 0, "unmapped": 0, "unknown_codes": set(),
                             "inferred": 0, "tag_fields": 0}
    if mode == 9:
        doc.update(scan_fixtures(raw))
        if path.stem.startswith("fixtures_"):
            try:
                expected_index = int(path.stem.removeprefix("fixtures_"))
            except ValueError:
                expected_index = None
            if expected_index is not None and doc.get("fixture_index") != expected_index:
                raise ParseError(f"fixture header index {doc.get('fixture_index')} != filename index {expected_index}")
        doc["status"] = "fixture_raw"
        return doc
    try:
        parsed = parse_field_stream(raw)
    except ParseError as exc:
        doc["status"] = "parse_failed"
        doc["error"] = str(exc)
        return doc
    doc["status"] = "decoded"
    doc["flags"] = parsed["flags"]
    doc["root"] = simplify(parsed["root"])
    if "root_fields" in parsed:
        enriched = [semantic_enrich(f, field_map, stats, inferred) for f in parsed["root_fields"]]
        doc["root_field_count"] = parsed["root_field_count"]
        doc["root_fields"] = [simplify_field(f) for f in enriched]
    doc["fully_consumed"] = parsed["fully_consumed"]
    doc["trailing_bytes"] = parsed["trailing_bytes"]
    doc["max_depth"] = parsed["max_depth"]
    doc["wire_type_counts"] = parsed["wire_type_counts"]
    # coverage over all field occurrences
    counter: collections.Counter = collections.Counter()
    for field in parsed.get("root_fields", []):
        collect_codes(field, counter)
    doc["field_code_occurrences"] = sum(counter.values())
    doc["distinct_field_codes"] = len(counter)
    doc["code_frequency"] = dict(counter.most_common())
    doc["schema_mapped_occurrences"] = stats["mapped"]
    doc["inferred_occurrences"] = stats["inferred"]
    doc["tag_field_occurrences"] = stats["tag_fields"]
    doc["schema_unknown_occurrences"] = stats["unmapped"]
    total = stats["mapped"] + stats["unmapped"]
    doc["schema_coverage"] = round(stats["mapped"] / total, 4) if total else None
    doc["unknown_codes"] = sorted(stats["unknown_codes"])
    doc["record_tags"] = sorted(
        {t for node in walk_values(parsed.get("root"))
         if isinstance(node, dict) and (t := record_tag(node))} |
        {t for field in parsed.get("root_fields", [])
         for node in walk_values(field)
         if isinstance(node, dict) and (t := record_tag(node))})
    # root type decode against the cmty enum when present
    for field in doc.get("root_fields", []):
        if field.get("c") == "type" and isinstance(field.get("v"), int):
            field["_cmty"] = CMTY_ENUM.get(field["v"])
            break
    return doc


# ----------------------------------------------------------- tree rendering

def render_value(node: dict[str, Any], lines: list[str], depth: int) -> None:
    pad = "  " * depth
    t = node.get("t")
    if t == "record":
        lines.append(f"{pad}record[{node.get('n', len(node.get('f', [])))}]")
        for field in node.get("f", []):
            render_field(field, lines, depth + 1)
    elif t == "list":
        lines.append(f"{pad}list[{node.get('n', len(node.get('items', [])))}]")
        for item in node.get("items", []):
            render_value(item, lines, depth + 1)
    elif t == "string":
        lines.append(f'{pad}"{node.get("v", "")}"')
    else:
        value = node.get("v", node.get("raw"))
        extra = f" ({node['tag']})" if node.get("tag") else ""
        lines.append(f"{pad}{t} = {value}{extra}")


def render_field(field: dict[str, Any], lines: list[str], depth: int) -> None:
    pad = "  " * depth
    sem = ""
    if field.get("_sem"):
        mark = "~" if field.get("_inferred") else ""
        sem = f"  <- {mark}{field['_sem']}"
        if field.get("_cmty"):
            sem += f" [{field['_cmty']}]"
    lines.append(f"{pad}{field['c']}{sem}")
    value = {k: v for k, v in field.items() if k not in ("c", "_sem", "_sem_type", "_inferred", "_cmty")}
    render_value(value, lines, depth + 1)


def render_tree(doc: dict[str, Any]) -> str:
    lines: list[str] = [f"== {doc['file']} (mode {doc.get('mode')}, {doc['size']} bytes)",
                        f"root value:", ""]
    if doc.get("root"):
        lines.pop()
        render_value(doc["root"], lines, 0)
    for field in doc.get("root_fields", []):
        render_field(field, lines, 0)
    lines.append("")
    lines.append(f"(fields: X = schema-mapped name, ~X = inferred name, "
                 f"[tag:...] = typed record id)")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Decode FM24 comps.dbc preset members")
    parser.add_argument("--members", nargs="*",
                        help="specific member file names under comps_fmf/comps; default: all")
    parser.add_argument("--output-dir", default=str(OUT_DIR))
    parser.add_argument("--tree", nargs="*",
                        help="also render these members as human-readable .txt trees under trees/")
    args = parser.parse_args()
    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    members_dir = COMPS_DIR / "comps"
    meta_by_path = load_comps_txt_index()
    field_map = load_schema_field_map()
    names = args.members if args.members else sorted(p.name for p in members_dir.glob("*.dbc"))
    index: list[dict[str, Any]] = []
    failed = 0
    for name in names:
        path = members_dir / name
        meta = meta_by_path.get("comps/" + name)
        doc = decode_member(path, meta, field_map, INFERRED_CODES)
        if doc["status"] not in ("decoded", "fixture_raw"):
            failed += 1
        out_path = out_dir / (path.stem + ".json")
        out_path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if args.tree and name in args.tree:
            tree_dir = out_dir / "trees"
            tree_dir.mkdir(exist_ok=True)
            (tree_dir / (path.stem + ".txt")).write_text(render_tree(doc), encoding="utf-8")
        index.append({
            "file": name,
            "status": doc["status"],
            "mode": doc.get("mode"),
            "flags": doc.get("flags"),
            "comps_txt": doc.get("comps_txt"),
            "size": doc.get("size"),
            "fixture_index": doc.get("fixture_index"),
            "announced_count": doc.get("announced_count"),
            "root_field_count": doc.get("root_field_count"),
            "field_code_occurrences": doc.get("field_code_occurrences"),
            "distinct_field_codes": doc.get("distinct_field_codes"),
            "schema_coverage": doc.get("schema_coverage"),
            "schema_mapped_occurrences": doc.get("schema_mapped_occurrences"),
            "schema_unknown_occurrences": doc.get("schema_unknown_occurrences"),
            "inferred_occurrences": doc.get("inferred_occurrences"),
            "tag_field_occurrences": doc.get("tag_field_occurrences"),
            "unknown_codes": doc.get("unknown_codes"),
            "record_tags": doc.get("record_tags"),
            "fully_consumed": doc.get("fully_consumed"),
            "output": str(out_path.relative_to(ROOT)),
        })
    index_path = out_dir / "presets_semantics_index.json"
    decoded = sum(1 for i in index if i["status"] == "decoded")
    fixtures = sum(1 for i in index if i["status"] == "fixture_raw")
    coverage = [i["schema_coverage"] for i in index if i.get("schema_coverage") is not None]
    mode_counts: dict[str, int] = {}
    for item in index:
        if item["status"] == "decoded":
            key = f"mode_{item.get('mode')}"
            mode_counts[key] = mode_counts.get(key, 0) + 1
    summary = {
        "generated_by": "scripts/modding_decode_presets.py",
        "members_total": len(index),
        "decoded_field_stream": decoded,
        "fixture_raw": fixtures,
        "failed": failed,
        "fully_consumed": sum(1 for i in index if i.get("fully_consumed")),
        "decoded_mode_counts": mode_counts,
        "schema_coverage_mean": round(sum(coverage) / len(coverage), 4) if coverage else None,
        "schema_coverage_median": sorted(coverage)[len(coverage) // 2] if coverage else None,
        "schema_coverage_min": min(coverage) if coverage else None,
        "schema_coverage_max": max(coverage) if coverage else None,
    }
    # corpus-wide unknown code frequency
    corpus_unknown: collections.Counter = collections.Counter()
    for item in index:
        for code in item.get("unknown_codes") or []:
            corpus_unknown[code] += 1
    summary["members_per_unknown_code_top40"] = dict(corpus_unknown.most_common(40))
    payload = {"summary": summary, "members": index}
    index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"members={len(index)} decoded={decoded} fixtures={fixtures} failed={failed} "
          f"fully_consumed={summary['fully_consumed']} coverage_mean={summary['schema_coverage_mean']}")
    print(f"WROTE {index_path}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
