#!/usr/bin/env python3
"""Synthesize a minimal, format-legal editor-data sample pair.

This script is part of the format documentation of this repository. It
generates, entirely synthetically (no game files, no user data, no real
database identifiers):

  1. sample_editor_data.dbc        a ``cbd.`` version-6 / mode-0 container
                                   holding a minimal ``chcd`` payload with
                                   two database-change records;
  2. sample_editor_data.fmf        an ``afe.`` archive that wraps the .dbc as
                                   its single member (40-byte envelope with a
                                   fixed, clearly synthetic key/IV and
                                   AES-128-CTR body encryption);
  3. sample_editor_data.records.json  the decoded view of the payload, as
                                   produced by this script's own mini reader;
  4. verification.json             self-check results and hashes.

The byte layout follows docs/DBC_FORMAT.md and docs/AFE_FORMAT.md. The script
self-verifies by re-parsing everything it writes with its own reader. The
samples demonstrate the *container and payload structure*; loading them with
the game or the official pre-game editor is NOT part of the claim.

Usage:
    python generate_samples.py [--outdir DIR]

Dependencies: Python 3.12+, zstandard, cryptography.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# ---------------------------------------------------------------------------
# Constants (see docs/AFE_FORMAT.md and docs/DBC_FORMAT.md)
# ---------------------------------------------------------------------------

AFE_MAGIC = bytes.fromhex("02016166652e080000")   # 02 01 "afe." 08 00 00
FMF_MAGIC = bytes.fromhex("0201666d662e080000")   # 02 01 "fmf." 08 00 00
DBC_MAGIC = b"cbd."
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
DATA_BASE = 26

# Fixed, obviously synthetic key/IV so the generated archive is reproducible.
# In the real format every member carries its key/IV in the envelope, so the
# choice of constants does not affect format legality.
SAMPLE_KEY = bytes(range(0x00, 0x10))
SAMPLE_IV = bytes(range(0x10, 0x20))
SAMPLE_TIME_FIELDS = (0, 0)          # directory time fields; synthetic

CHCD_MARKER = b"\x01\x18"
ROOT_COUNT_OR_VERSION_WORD = 6       # observed range in real payloads: 5-8

KNOWN_TYPES = {0x00, 0x01, 0x02, 0x03, 0x04, 0x0A, 0x0B, 0x0D,
               0x0F, 0x11, 0x12, 0x13, 0x15, 0x18, 0x19, 0x1A, 0x20}
TYPE_LABELS = {
    0x00: "null", 0x01: "int32", 0x02: "uint32", 0x03: "boolean",
    0x04: "opaque4_type04_unresolved", 0x0A: "record", 0x0B: "list",
    0x0D: "byte_type0d_unresolved", 0x0F: "uint64_large_candidate",
    0x11: "byte_enum_or_integer", 0x12: "uint16", 0x13: "byte_type13_unresolved",
    0x15: "uint32_large_candidate", 0x18: "uint64_type18_unresolved",
    0x19: "float32", 0x1A: "utf8_string", 0x20: "opaque4_type20_unresolved",
}

# ---------------------------------------------------------------------------
# Sample content. Every identifier below is FICTIONAL.
# ---------------------------------------------------------------------------

# duni = (dbid << 32) | dbid  (see docs/DBDAT_FORMAT.md section 3.1)
def repeated_u32(dbid: int) -> int:
    return (dbid << 32) | dbid

# property = 4-char field code packed big-endian into a u32 (docs/DBC_FORMAT.md 3.3)
def packed_property(text: str) -> int:
    raw = text.encode("ascii")
    if len(raw) != 4:
        raise ValueError(text)
    return int.from_bytes(raw, "big")

FICTIONAL_DBID_STADIUM = 1_000_001
FICTIONAL_DBID_RELATION_A = 777
FICTIONAL_DBID_RELATION_B = 888
FICTIONAL_DBID_COMP = 3_000_001

# ---------------------------------------------------------------------------
# Minimal writer (tree DSL -> bytes)
# ---------------------------------------------------------------------------

def f_null(code):        return ("field", code, 0x00, None)
def f_i32(code, v):      return ("field", code, 0x01, v)
def f_u32(code, v):      return ("field", code, 0x02, v)
def f_bool(code, v):     return ("field", code, 0x03, v)
def f_u64(code, v):      return ("field", code, 0x0F, v)
def f_byte(code, v):     return ("field", code, 0x11, v)
def f_u16(code, v):      return ("field", code, 0x12, v)
def f_str(code, v):      return ("field", code, 0x1A, v)
def f_op4(code, hexstr): return ("field", code, 0x20, hexstr)
def f_rec(code, *fields): return ("field", code, 0x0A, list(fields))
def f_lst(code, *items):  return ("field", code, 0x0B, list(items))
def v_rec(*fields):      return ("value", 0x0A, list(fields))
def prefix_u32(v):       return ("prefix", None, None, v)


def file_record_a() -> "tuple":
    """A 'file' record of the kind stored in the root ``self`` list (shape
    mirrors real archives; competition ids are fictional)."""
    return v_rec(
        f_byte("eytf", 6),
        f_lst("lrxf"),
        f_lst("lrsd"),
        f_lst("spmc",
              v_rec(
                  f_rec("pmoc",
                        f_u64("pmoc", repeated_u32(FICTIONAL_DBID_COMP)),
                        f_i32("DIBD", FICTIONAL_DBID_COMP)),
              )),
        f_u16("srev", 999),
        f_u16("raey", 2000),
        f_byte("narB", 0),
        f_rec("ydpu", f_byte("moyd", 1), f_byte("tnom", 1)),
    )


def file_record_b() -> "tuple":
    """A minimal second 'file' record (empty stage list)."""
    return v_rec(
        f_byte("eytf", 1),
        f_byte("narB", 0),
        f_byte("srev", 1),
        f_u16("raey", 2000),
        f_byte("pagy", 1),
        f_byte("epyt", 24),
        f_bool("cani", False),
        f_u16("rysb", 2000),
        f_rec("nrtd", f_byte("nmts", 4), f_byte("oyts", 0),
              f_byte("nmne", 7), f_byte("oyne", 0)),
        f_rec("pmoc", f_u64("pmoc", repeated_u32(FICTIONAL_DBID_COMP)),
              f_i32("DIBD", FICTIONAL_DBID_COMP)),
        f_lst("sgts"),
    )


ROOT_BEFORE_TOKENS = [
    f_str("csed", "Synthetic sample editor-data archive generated by "
                  "format-samples/generate_samples.py. Not real editor data; "
                  "all values are fictional."),
    f_str("htua", "format-samples"),
    f_u16("srev", 3569),
    f_bool("ateb", False),
    f_lst("frev"),
    prefix_u32(16),                      # observed 'index word' before some
                                         # root properties; semantics unknown
    f_lst("frev"),
    f_rec("lrni", f_lst("scpc"),
          f_rec("ydpu", f_byte("moyd", 1), f_byte("tnom", 1))),
    ("field", "self", 0x0B, [file_record_a(), file_record_b()]),
]

ROOT_AFTER_FIELDS = [
    f_null("csed"),
    f_null("htua"),
    f_null("svro"),
    f_str("svvs", "2430"),
    f_byte("bvDE", 1),
    f_null("bfDE"),
    f_byte("CvSX", 2),                   # mirrors the observed 'equals db
                                         # change count' pattern
    f_str("rBdE", "main"),
    f_op4("tDdE", "00000000"),
    f_u16("srev", 3569),
    f_u16("svGR", 1536),
    f_bool("ateb", False),
    f_lst("smoC"),
]

DB_CHANGE_RECORDS = [
    # Record 0: relation-style record; new_value is a nested record.
    [
        f_byte("yttd", 55),              # database_table_type (fictional use)
        f_u64("inud", repeated_u32(FICTIONAL_DBID_RELATION_A)),
        f_u32("ytrp", packed_property("ADDR")),
        f_rec("lvwn",
              f_byte("yttd", 25),
              f_byte("ytcd", 0),
              f_u64("inud", repeated_u32(FICTIONAL_DBID_RELATION_B))),
        f_u16("srev", 3569),
        f_i32("iudr", 123456789),
        f_bool("FCSI", True),
    ],
    # Record 1: single-property update; new_value is a UTF-8 string.
    [
        f_byte("yttd", 21),              # 21 = stadium table (docs/DBDAT_FORMAT.md)
        f_u64("inud", repeated_u32(FICTIONAL_DBID_STADIUM)),
        f_u32("ytrp", packed_property("Snam")),
        f_str("lvwn", "Synthetic Sample Stadium"),
        f_u16("srev", 3569),
        f_i32("iudr", 987654321),
        f_byte("lvdo", 0),
        f_bool("FCSI", True),
    ],
]


def encode_value(node) -> bytes:
    kind, type_code, payload = node
    out = bytearray((0x01, type_code))
    if type_code == 0x00:
        return bytes(out)
    if type_code == 0x01:
        out.extend(struct.pack("<i", int(payload)))
    elif type_code == 0x02:
        out.extend(struct.pack("<I", int(payload)))
    elif type_code == 0x03:
        out.append(1 if payload else 0)
    elif type_code == 0x04 or type_code == 0x20:
        out.extend(bytes.fromhex(payload))
    elif type_code == 0x0A:
        out.extend(struct.pack("<I", len(payload)))
        for field in payload:
            out.extend(encode_field(field))
    elif type_code == 0x0B:
        out.extend(struct.pack("<I", len(payload)))
        for item in payload:
            out.extend(encode_value(item))
    elif type_code in (0x0F, 0x18):
        out.extend(struct.pack("<Q", int(payload)))
    elif type_code == 0x11:
        out.append(int(payload) & 0xFF)
    elif type_code == 0x12:
        out.extend(struct.pack("<H", int(payload)))
    elif type_code == 0x1A:
        raw = payload.encode("utf-8")
        out.extend(struct.pack("<I", len(raw)))
        out.extend(raw)
    else:
        raise ValueError(f"sample writer does not implement type {type_code:#x}")
    return bytes(out)


def encode_field(node) -> bytes:
    kind, code, type_code, payload = node
    if kind != "field":
        raise ValueError(f"expected field node, got {kind!r}")
    code_bytes = code.encode("ascii")
    if len(code_bytes) != 4:
        raise ValueError(f"observed DBC field codes are four bytes: {code!r}")
    return code_bytes + encode_value(("value", type_code, payload))


def encode_payload(before_tokens, after_fields, db_records) -> bytes:
    change_count = len(db_records)
    out = bytearray(struct.pack("<I", ROOT_COUNT_OR_VERSION_WORD))
    out.extend(b"chcd")
    out.extend(CHCD_MARKER)
    out.extend(struct.pack("<II", change_count, 0))
    for token in before_tokens:
        if token[0] == "prefix":
            out.extend(struct.pack("<I", int(token[3])))
        else:
            out.extend(encode_field(token))
    for field in after_fields:
        out.extend(encode_field(field))
    out.extend(struct.pack("<I", change_count))
    for record in db_records:
        out.extend(struct.pack("<I", len(record)))
        for field in record:
            out.extend(encode_field(field))
    return bytes(out)


def build_dbc_container(payload: bytes, level: int = 10) -> bytes:
    frame = zstd.ZstdCompressor(level=level, write_content_size=False,
                                write_checksum=True).compress(payload)
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("zstd emitted an invalid frame")
    return bytes.fromhex("0301") + DBC_MAGIC + struct.pack("<H", 6) + bytes([0]) + frame


# ---------------------------------------------------------------------------
# Minimal reader (bytes -> decoded JSON), mirroring docs/DBC_FORMAT.md
# ---------------------------------------------------------------------------

class PayloadReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def take(self, size: int) -> bytes:
        if size < 0 or self.pos + size > len(self.data):
            raise ValueError(f"read outside payload at {self.pos:#x} (size={size})")
        value = self.data[self.pos:self.pos + size]
        self.pos += size
        return value

    def u8(self) -> int:
        return self.take(1)[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def field(self, depth: int = 0) -> dict:
        if depth > 64:
            raise ValueError("maximum record nesting exceeded")
        start = self.pos
        end_limit = min(start + 64, len(self.data) - 1)
        for pos in range(start, end_limit):
            if self.data[pos] == 0x01 and self.data[pos + 1] in KNOWN_TYPES:
                if pos == start:
                    raise ValueError(f"empty field code at {start:#x}")
                code = self.data[start:pos]
                self.pos = pos
                return {
                    "field_code_raw": code.decode("latin-1"),
                    "field_code_reversed_candidate": code[::-1].decode("latin-1").strip(),
                    "field_code_hex": code.hex(),
                    "offset": start,
                    "value": self.value(depth),
                }
        raise ValueError(f"no field-code terminator at {start:#x}")

    def value(self, depth: int = 0) -> dict:
        offset = self.pos
        marker, type_code = self.take(2)
        if marker != 0x01:
            raise ValueError(f"invalid value marker {marker:#x} at {offset:#x}")
        node = {"wire_type": f"0x{type_code:02x}",
                "type_name": TYPE_LABELS.get(type_code, f"unknown_0x{type_code:02x}"),
                "offset": offset}
        if type_code == 0x00:
            return node
        if type_code == 0x01:
            node["value"] = struct.unpack("<i", self.take(4))[0]
        elif type_code == 0x02:
            node["value"] = struct.unpack("<I", self.take(4))[0]
        elif type_code == 0x03:
            node["value"] = bool(self.u8())
        elif type_code == 0x04 or type_code == 0x20:
            node["raw_hex"] = self.take(4).hex()
        elif type_code in (0x0D, 0x11, 0x13):
            raw_byte = self.u8()
            node["value"] = raw_byte
            node["signed_value_candidate"] = raw_byte - 256 if raw_byte >= 128 else raw_byte
        elif type_code == 0x0A:
            count = self.u32()
            node["field_count"] = count
            node["fields"] = [self.field(depth + 1) for _ in range(count)]
        elif type_code == 0x0B:
            count = self.u32()
            node["item_count"] = count
            node["items"] = [self.value(depth + 1) for _ in range(count)]
        elif type_code in (0x0F, 0x18):
            node["value"] = int.from_bytes(self.take(8), "little")
        elif type_code == 0x12:
            node["value"] = struct.unpack("<H", self.take(2))[0]
        elif type_code == 0x15:
            node["value"] = struct.unpack("<I", self.take(4))[0]
        elif type_code == 0x19:
            node["value"] = struct.unpack("<f", self.take(4))[0]
        elif type_code == 0x1A:
            size = self.u32()
            node["value"] = self.take(size).decode("utf-8")
            node["byte_length"] = size
        else:
            raise ValueError(f"unimplemented value type {type_code:#x} at {offset:#x}")
        return node


def parse_chcd_payload(payload: bytes) -> dict:
    if payload[4:8] != b"chcd":
        raise ValueError("missing chcd magic")
    reader = PayloadReader(payload)
    header_word = struct.unpack_from("<I", payload, 0)[0]
    if payload[8:10] != CHCD_MARKER:
        raise ValueError(f"unsupported header marker: {payload[8:10].hex()}")
    announced = struct.unpack_from("<I", payload, 10)[0]
    reserved = struct.unpack_from("<I", payload, 14)[0]
    reader.pos = 18

    def is_ascii_start(pos: int) -> bool:
        return 32 <= payload[pos] <= 126

    leading_indices = []
    before_files = []
    while reader.pos < len(payload):
        if not is_ascii_start(reader.pos):
            leading_indices.append({"offset": reader.pos, "value": reader.u32()})
            continue
        item = reader.field()
        before_files.append(item)
        if item["field_code_raw"] == "self":
            break
        if len(before_files) > 128:
            raise ValueError("excessive root properties before files")
    else:
        raise ValueError("files/self list not found")

    files_node = before_files[-1]["value"]
    if files_node["type_name"] != "list":
        raise ValueError("self field is not a list")

    after_files = []
    table_count_offset = None
    while reader.pos + 4 <= len(payload):
        if struct.unpack_from("<I", payload, reader.pos)[0] == announced:
            table_count_offset = reader.pos
            reader.u32()
            break
        after_files.append(reader.field())
        if len(after_files) > 256:
            raise ValueError("excessive root metadata after files")
    if table_count_offset is None:
        raise ValueError("database-change count word not found")

    records = []
    for index in range(announced):
        record_offset = reader.pos
        field_count = reader.u32()
        records.append({"index": index, "offset": record_offset,
                        "field_count": field_count,
                        "fields": [reader.field() for _ in range(field_count)]})
    if reader.pos != len(payload):
        raise ValueError(f"trailing {len(payload) - reader.pos} bytes")

    return {
        "header": {
            "root_count_or_version_word": header_word,
            "magic": "chcd",
            "record_count_marker": "0x18",
            "announced_db_change_count": announced,
            "reserved_u32": reserved,
        },
        "root_prefix_indices": leading_indices,
        "root_properties_before_files": before_files,
        "file_records": files_node["items"],
        "root_properties_after_files": after_files,
        "db_changes_table": {
            "count_word_offset": table_count_offset,
            "record_count": announced,
            "records": records,
        },
        "parse_validation": {
            "fully_consumed": True,
            "consumed_bytes": reader.pos,
            "trailing_bytes": 0,
            "file_record_count": files_node["item_count"],
        },
    }


def reencode_from_reader_json(decoded: dict) -> bytes:
    """Re-encode a decoded tree (reader JSON schema) back to payload bytes.
    Used as a writer/reader symmetry check."""
    out = bytearray(struct.pack("<I", decoded["header"]["root_count_or_version_word"]))
    out.extend(b"chcd")
    out.extend(CHCD_MARKER)
    out.extend(struct.pack("<II", decoded["header"]["announced_db_change_count"],
                           decoded["header"]["reserved_u32"]))
    tokens = [(f["offset"], encode_field(_reader_field_node(f)))
              for f in decoded["root_properties_before_files"]]
    tokens += [(p["offset"], struct.pack("<I", p["value"]))
               for p in decoded["root_prefix_indices"]]
    tokens.sort(key=lambda item: item[0])
    for _, token in tokens:
        out.extend(token)
    for f in decoded["root_properties_after_files"]:
        out.extend(encode_field(_reader_field_node(f)))
    records = decoded["db_changes_table"]["records"]
    out.extend(struct.pack("<I", len(records)))
    for record in records:
        out.extend(struct.pack("<I", record["field_count"]))
        for f in record["fields"]:
            out.extend(encode_field(_reader_field_node(f)))
    return bytes(out)


def _reader_value_node(node: dict):
    type_code = int(node["wire_type"], 16)
    if type_code == 0x0A:
        payload = [_reader_field_node(f) for f in node["fields"]]
    elif type_code == 0x0B:
        payload = [_reader_value_node(item) for item in node["items"]]
    elif "raw_hex" in node:
        payload = node["raw_hex"]
    else:
        payload = node.get("value")
    return ("value", type_code, payload)


def _reader_field_node(field: dict):
    return ("field", field["field_code_raw"],
            int(field["value"]["wire_type"], 16),
            _reader_value_node(field["value"])[2])


# ---------------------------------------------------------------------------
# afe. archive writer + reader (see docs/AFE_FORMAT.md)
# ---------------------------------------------------------------------------

def build_afe_archive(root_name: str, members: list[tuple[str, bytes]],
                      level: int = 3) -> tuple[bytes, dict]:
    data_region = bytearray()
    offsets = {}
    for path, plaintext in members:
        envelope = struct.pack("<II", 16, 16) + SAMPLE_KEY + SAMPLE_IV
        encryptor = Cipher(algorithms.AES(SAMPLE_KEY), modes.CTR(SAMPLE_IV)).encryptor()
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()
        if len(ciphertext) != len(plaintext):
            raise ValueError("AES-CTR changed member length unexpectedly")
        packed = envelope + ciphertext
        offsets[path] = (len(data_region), len(packed), len(plaintext))
        data_region.extend(packed)

    def u32_string(value: str) -> bytes:
        encoded = value.encode("utf-8")
        return struct.pack("<I", len(encoded)) + encoded

    directory = bytearray()
    directory.extend(u32_string(root_name))
    directory.extend(struct.pack("<I", len(members)))
    for path, plaintext in members:
        name, ext = path.rsplit("/", 1)[1].rsplit(".", 1)
        offset, packed, size = offsets[path]
        directory.extend(u32_string(name))
        directory.extend(u32_string("." + ext))
        directory.extend(struct.pack("<5Q", offset, packed, size,
                                     SAMPLE_TIME_FIELDS[0], SAMPLE_TIME_FIELDS[1]))
    directory.extend(struct.pack("<I", 0))   # no subdirectories (minimal sample)
    directory_payload = bytes(directory)

    frame = zstd.ZstdCompressor(level=level, write_content_size=False).compress(directory_payload)
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("zstd emitted an invalid frame")
    if zstd.frame_content_size(frame) not in (-1, zstd.CONTENTSIZE_UNKNOWN):
        raise ValueError("directory frame unexpectedly declares content size")

    toc_offset = DATA_BASE + len(data_region)
    header = AFE_MAGIC + struct.pack("<QQ", toc_offset - 9, DATA_BASE - 9) + b"\x00"
    archive = header + bytes(data_region) + FMF_MAGIC + frame
    manifest = {"data_base": DATA_BASE, "toc_offset": toc_offset,
                "member_count": len(members),
                "members": [{"path": path, "offset": offsets[path][0],
                             "packed_size": offsets[path][1],
                             "size": offsets[path][2]} for path, _ in members]}
    return archive, manifest


def parse_afe_archive(archive: bytes) -> dict:
    if archive[:9] != AFE_MAGIC:
        raise ValueError("bad afe. magic")
    toc_offset = 9 + struct.unpack_from("<Q", archive, 9)[0]
    data_base = 9 + struct.unpack_from("<Q", archive, 17)[0]
    option_byte = archive[25]
    if archive[toc_offset:toc_offset + 9] != FMF_MAGIC:
        raise ValueError("toc offset does not point at the fmf. directory marker")
    frame = archive[toc_offset + 9:]
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("directory is not a zstd frame")
    with zstd.ZstdDecompressor().stream_reader(io.BytesIO(frame),
                                               read_across_frames=False) as reader:
        directory = reader.read()

    pos = 0

    def take(size: int) -> bytes:
        nonlocal pos
        if pos + size > len(directory):
            raise ValueError("truncated directory")
        value = directory[pos:pos + size]
        pos += size
        return value

    def u32_string() -> str:
        size = struct.unpack("<I", take(4))[0]
        return take(size).decode("utf-8")

    entries = []

    def walk() -> str:
        node_name = u32_string()
        file_count = struct.unpack("<I", take(4))[0]
        for _ in range(file_count):
            name = u32_string()
            ext = u32_string()
            offset, packed, size, t0, t1 = struct.unpack("<5Q", take(40))
            if packed != size + 40:
                raise ValueError(f"member {node_name}/{name}{ext}: packed != size + 40")
            absolute = data_base + offset
            if absolute + packed > toc_offset:
                raise ValueError(f"member {node_name}/{name}{ext} overlaps the directory")
            envelope = archive[absolute:absolute + 40]
            key_size, iv_size = struct.unpack_from("<II", envelope)
            if (key_size, iv_size) != (16, 16):
                raise ValueError(f"unsupported key/IV sizes {key_size}/{iv_size}")
            key, iv = envelope[8:24], envelope[24:40]
            ciphertext = archive[absolute + 40:absolute + packed]
            decryptor = Cipher(algorithms.AES(key), modes.CTR(iv)).decryptor()
            plaintext = decryptor.update(ciphertext) + decryptor.finalize()
            if len(plaintext) != size:
                raise ValueError(f"member {node_name}/{name}{ext}: size mismatch")
            entries.append({"path": f"{node_name}/{name}{ext}",
                            "plaintext": plaintext, "time_fields": [t0, t1]})
        subdir_count = struct.unpack("<I", take(4))[0]
        for _ in range(subdir_count):
            walk()
        return node_name

    root_name = walk()
    if pos != len(directory):
        raise ValueError("trailing bytes in directory payload")
    return {"root_name": root_name, "data_base": data_base,
            "toc_offset": toc_offset, "option_byte": option_byte,
            "entries": entries}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--outdir", default=str(Path(__file__).resolve().parent),
                        help="output directory (default: beside this script)")
    args = parser.parse_args()
    outdir = Path(args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    checks = []

    def check(name: str, ok: bool, detail=None) -> None:
        checks.append({"check": name, "passed": bool(ok), **({"detail": detail} if detail else {})})
        if not ok:
            raise SystemExit(f"self-check failed: {name} {detail or ''}")

    # 1. payload
    payload = encode_payload(ROOT_BEFORE_TOKENS, ROOT_AFTER_FIELDS, DB_CHANGE_RECORDS)
    decoded = parse_chcd_payload(payload)
    check("payload_fully_consumed", decoded["parse_validation"]["fully_consumed"]
          and decoded["parse_validation"]["trailing_bytes"] == 0)
    check("db_change_count_matches_header",
          decoded["header"]["announced_db_change_count"] == len(DB_CHANGE_RECORDS)
          == decoded["db_changes_table"]["record_count"])
    check("file_record_count", decoded["parse_validation"]["file_record_count"] == 2)
    reencoded = reencode_from_reader_json(decoded)
    check("reader_writer_symmetry", reencoded == payload,
          {"reader_json_bytes": len(json.dumps(decoded).encode("utf-8"))})

    # 2. dbc container
    dbc = build_dbc_container(payload)
    check("dbc_header", dbc[:9] == bytes.fromhex("03016362642e060000"))
    decompressed = zstd.ZstdDecompressor().stream_reader(
        io.BytesIO(dbc[9:]), read_across_frames=False).read()
    check("dbc_frame_roundtrip", decompressed == payload)

    # 3. afe archive
    members = [("sample_editor_data/sample_editor_data.dbc", dbc)]
    archive, manifest = build_afe_archive("sample_editor_data", members)
    parsed = parse_afe_archive(archive)
    check("afe_header_fields", parsed["data_base"] == DATA_BASE
          and parsed["option_byte"] == 0)
    check("afe_member_paths",
          [entry["path"] for entry in parsed["entries"]] == [path for path, _ in members])
    check("afe_member_bytes", parsed["entries"][0]["plaintext"] == dbc)

    # 4. write outputs
    dbc_path = outdir / "sample_editor_data.dbc"
    fmf_path = outdir / "sample_editor_data.fmf"
    records_path = outdir / "sample_editor_data.records.json"
    verification_path = outdir / "verification.json"
    dbc_path.write_bytes(dbc)
    fmf_path.write_bytes(archive)
    records_path.write_text(json.dumps(decoded, ensure_ascii=False, indent=2),
                            encoding="utf-8")
    verification = {
        "samples": "synthetic; generated by format-samples/generate_samples.py; "
                   "no game files or user data were used as input",
        "generator_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "outputs": {
            "sample_editor_data.dbc": {
                "size": len(dbc), "sha256": hashlib.sha256(dbc).hexdigest()},
            "sample_editor_data.fmf": {
                "size": len(archive), "sha256": hashlib.sha256(archive).hexdigest()},
            "sample_editor_data.records.json": {
                "size": records_path.stat().st_size,
                "sha256": hashlib.sha256(records_path.read_bytes()).hexdigest()},
        },
        "content_summary": {
            "db_change_records": len(DB_CHANGE_RECORDS),
            "file_records": 2,
            "root_prefix_indices": len(decoded["root_prefix_indices"]),
            "fictional_dbids": [FICTIONAL_DBID_STADIUM, FICTIONAL_DBID_RELATION_A,
                                FICTIONAL_DBID_RELATION_B, FICTIONAL_DBID_COMP],
            "archive_members": [path for path, _ in members],
            "note_real_archives": "real editor-data archives carry three members "
                                  "(.dbc + .jpg + _data/*.aom); this minimal sample "
                                  "ships only the .dbc member",
        },
        "self_check": checks,
        "loaded_by_game_or_editor": False,
        "warning": "Structural self-check only. Loading by FM24 or the Pre-Game "
                   "Editor is not claimed and must be tested by users on their "
                   "own installation.",
    }
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    print(json.dumps({
        "dbc": str(dbc_path), "fmf": str(fmf_path),
        "records_json": str(records_path), "verification": str(verification_path),
        "payload_size": len(payload), "dbc_size": len(dbc), "fmf_size": len(archive),
        "self_checks_passed": sum(c["passed"] for c in checks),
        "self_checks_total": len(checks),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
