from __future__ import annotations
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports" / "save_decode" / "extracted_dalian" / "1 1-大连人" / "person_db_changes.cmt"
SCHEMA = ROOT / "references" / "schema" / "master.json"
OUT_JSONL = ROOT / "reports" / "cmt_decoded.jsonl"
OUT_SUMMARY = ROOT / "reports" / "cmt_summary.json"
KNOWN_TYPES = {0x00, 0x01, 0x02, 0x03, 0x04, 0x0A, 0x0B, 0x0D,
               0x0F, 0x11, 0x12, 0x13, 0x15, 0x18, 0x19, 0x1A, 0x20}

class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.type_counts = collections.Counter()
        self.max_depth = 0

    def take(self, n: int) -> bytes:
        if n < 0 or n > 64 * 1024 * 1024 or self.pos + n > len(self.data):
            raise ValueError(f"read out of range at {self.pos:#x}, n={n}")
        out = self.data[self.pos:self.pos+n]
        self.pos += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def field(self, depth: int = 0) -> dict:
        start = self.pos
        limit = min(start + 64, len(self.data) - 1)
        marker_pos = None
        for p in range(start, limit):
            if self.data[p] == 0x01 and self.data[p+1] in KNOWN_TYPES:
                marker_pos = p
                break
        if marker_pos is None or marker_pos == start:
            raise ValueError(f"field key not found at {start:#x}: {self.data[start:start+48].hex()}")
        code = self.data[start:marker_pos]
        self.pos = marker_pos
        value = self.value(depth)
        try:
            raw = code.decode("latin-1")
        except Exception:
            raw = code.hex()
        return {"code_raw": raw, "code_reversed_candidate": raw[::-1].strip(),
                "code_hex": code.hex(), "offset": start, "value": value}

    def value(self, depth: int = 0) -> dict:
        if depth > 160:
            raise ValueError("max nesting depth exceeded")
        self.max_depth = max(self.max_depth, depth)
        offset = self.pos
        marker, typ = self.take(2)
        if marker != 1 or typ not in KNOWN_TYPES:
            raise ValueError(f"bad value marker/type at {offset:#x}: {marker:02x} {typ:02x}")
        self.type_counts[typ] += 1
        out = {"wire_type": f"0x{typ:02x}", "offset": offset}
        if typ == 0x00:
            out["kind"] = "null"
        elif typ == 0x01:
            out["kind"] = "int32"
            out["value"] = struct.unpack("<i", self.take(4))[0]
        elif typ == 0x02:
            out["kind"] = "uint32"
            out["value"] = struct.unpack("<I", self.take(4))[0]
        elif typ == 0x03:
            out["kind"] = "boolean"
            out["value"] = bool(self.u8())
        elif typ in (0x04, 0x20):
            out["kind"] = "opaque4"
            out["raw_hex"] = self.take(4).hex()
        elif typ in (0x0D, 0x11, 0x13):
            b = self.u8()
            out["kind"] = "byte"
            out["value"] = b
            out["signed_candidate"] = b - 256 if b >= 128 else b
        elif typ == 0x0A:
            count = self.u32()
            if count > 100000:
                raise ValueError(f"record field count too large at {offset:#x}: {count}")
            out["kind"] = "record"
            out["field_count"] = count
            out["fields"] = [self.field(depth + 1) for _ in range(count)]
        elif typ == 0x0B:
            count = self.u32()
            if count > 2000000:
                raise ValueError(f"list count too large at {offset:#x}: {count}")
            out["kind"] = "list"
            out["item_count"] = count
            out["items"] = [self.value(depth + 1) for _ in range(count)]
        elif typ in (0x0F, 0x18):
            out["kind"] = "uint64_candidate"
            out["value"] = int.from_bytes(self.take(8), "little")
        elif typ == 0x12:
            out["kind"] = "uint16"
            out["value"] = struct.unpack("<H", self.take(2))[0]
        elif typ == 0x15:
            out["kind"] = "uint32_candidate"
            out["value"] = struct.unpack("<I", self.take(4))[0]
        elif typ == 0x19:
            out["kind"] = "float32"
            out["value"] = struct.unpack("<f", self.take(4))[0]
        elif typ == 0x1A:
            size = self.u32()
            if size > 32 * 1024 * 1024:
                raise ValueError(f"string length too large at {offset:#x}: {size}")
            raw = self.take(size)
            out["kind"] = "utf8_string"
            try:
                out["value"] = raw.decode("utf-8")
            except UnicodeDecodeError:
                out["raw_hex"] = raw.hex()
            out["byte_length"] = size
        else:
            raise ValueError(f"unhandled wire type {typ:#x}")
        return out


def field_map(record: dict) -> dict:
    return {f["code_reversed_candidate"]: f["value"] for f in record.get("fields", [])}

def fourcc(value):
    if not isinstance(value, int) or not 0 <= value <= 0xffffffff:
        return None
    raw = value.to_bytes(4, "big")
    if all(32 <= b <= 126 for b in raw):
        return raw.decode("ascii")
    return None

def main() -> int:
    data = INPUT.read_bytes()
    if data[:2] != b"\x03\x01" or data[2:6] != b"tmc.":
        raise ValueError("unexpected CMT header")
    version = struct.unpack_from("<H", data, 6)[0]
    announced = struct.unpack_from("<I", data, 8)[0]
    reader = Reader(data)
    reader.pos = 12
    property_counts = collections.Counter()
    table_counts = collections.Counter()
    value_types = collections.Counter()
    upac_counts = collections.Counter()
    version_counts = collections.Counter()
    field_sequences = collections.Counter()
    unique_ids = set()
    duplicate_ids = 0
    property_examples = collections.defaultdict(list)
    parsed = 0
    with OUT_JSONL.open("w", encoding="utf-8", newline="\n") as out:
        for idx in range(announced):
            start = reader.pos
            node = reader.value()
            if node.get("kind") != "record":
                raise ValueError(f"record {idx} at {start:#x} is not a record: {node.get('kind')}")
            fields = field_map(node)
            seq = tuple(f["code_reversed_candidate"] for f in node.get("fields", []))
            field_sequences["/".join(seq)] += 1
            dtty = fields.get("dtty", {}).get("value")
            duni = fields.get("duni", {}).get("value")
            prty = fields.get("prty", {}).get("value")
            nwvl = fields.get("nwvl", {})
            vers = fields.get("vers", {}).get("value")
            upac = fields.get("UpAC", {}).get("value")
            table_counts[str(dtty)] += 1
            if isinstance(duni, int):
                if duni in unique_ids:
                    duplicate_ids += 1
                unique_ids.add(duni)
            prop = fourcc(prty) or str(prty)
            property_counts[prop] += 1
            value_types[nwvl.get("kind", "missing")] += 1
            upac_counts[str(upac)] += 1
            version_counts[str(vers)] += 1
            if len(property_examples[prop]) < 5:
                property_examples[prop].append({
                    "duni": duni, "dtty": dtty, "property_numeric": prty,
                    "new_value": nwvl, "vers": vers, "UpAC": upac,
                })
            record_out = {
                "index": idx, "offset": start, "end_offset": reader.pos,
                "field_count": node.get("field_count"), "fields": node.get("fields", []),
                "logical_fields": {k: v for k, v in fields.items()},
                "property_fourcc_candidate": fourcc(prty),
            }
            out.write(json.dumps(record_out, ensure_ascii=False, separators=(",", ":")) + "\n")
            parsed += 1
    if reader.pos != len(data):
        raise ValueError(f"trailing bytes after records: pos={reader.pos} len={len(data)} tail={data[reader.pos:reader.pos+32].hex()}")

    schema = json.loads(SCHEMA.read_text(encoding="utf-8-sig"))
    field_codes = schema.get("field_codes", {})
    prop_schema = {}
    for code in property_counts:
        if code in field_codes:
            prop_schema[code] = field_codes[code]

    summary = {
        "input": str(INPUT), "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "magic": "tmc.", "version": version, "announced_records": announced,
        "parsed_records": parsed, "fully_consumed": reader.pos == len(data),
        "consumed_bytes": reader.pos, "trailing_bytes": len(data) - reader.pos,
        "max_nesting_depth": reader.max_depth,
        "wire_type_counts": {f"0x{k:02x}": v for k, v in sorted(reader.type_counts.items())},
        "field_sequence_histogram": dict(field_sequences),
        "dtty_counts": dict(table_counts), "property_counts": dict(property_counts),
        "property_schema_matches": prop_schema,
        "nwvl_value_kind_counts": dict(value_types), "UpAC_counts": dict(upac_counts),
        "vers_counts": dict(version_counts), "unique_duni_count": len(unique_ids),
        "duplicate_duni_count": duplicate_ids, "property_examples": dict(property_examples),
        "cross_save_sha256_note": "See toc_corpus_summary.json: the decoded person_db_changes.cmt SHA-256 matches across all four staged save samples.",
    }
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in (
        "size", "sha256", "version", "announced_records", "parsed_records",
        "fully_consumed", "consumed_bytes", "wire_type_counts", "field_sequence_histogram",
        "dtty_counts", "property_counts", "property_schema_matches", "nwvl_value_kind_counts",
        "UpAC_counts", "vers_counts", "unique_duni_count", "duplicate_duni_count")}, ensure_ascii=False, indent=2))
    print("jsonl:", OUT_JSONL)
    print("summary:", OUT_SUMMARY)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())