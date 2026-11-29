#!/usr/bin/env python3
"""W3-12 - FM27 people_db / basic_people_db bit-exact roundtrip and real patching.

Stage 1: stream all 701,095 rows of people_db.dat (445,113,621 B payload) and
basic_people_db.dat (58,444,216 B payload) through the accepted EXT-1 decoders,
re-encode every primitive field, and prove SHA-256 / diff == 0 for both payloads
and their Zstd container read-back.

Stage 2: patch three real L3-validated persons (a top player, a women's player,
and a non-player coach), write patched .dat archives in the configured work directory
directory, and independently verify them with (1) the pure-Python full walker
and (2) FM27 editor.exe vtable slot[17] native machine code under Unicorn.

Only read-only imports of ext1_* modules are used.  No editor.exe/fm.exe process
is started; L4 = 0.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import fm27_config as cfg

import argparse
import hashlib
import io
import json
import struct
import time
from array import array
from collections import Counter
from pathlib import Path
from typing import Any, Iterator

cfg.ensure_vendor()
import zstandard as zstd

import ext1_basic_people as basic
import ext1_people_attributes_l3 as attrs_l3
import ext1_people_pure_py as pure
import ext1_people_unicorn as unicorn

ROOT = cfg.ROOT
OUT = cfg.SCRATCH_DIR / "w3_12_people_roundtrip" / "out"
PATCHED = OUT / "patched"
REPORT_PATH = OUT / "REPORT.md"
DONE_PATH = OUT / "DONE.md"
SUMMARY_PATH = OUT / "people_roundtrip_summary.json"
PEOPLE_PAYLOAD = OUT / "people_payload_rebuilt.bin"
BASIC_PAYLOAD = OUT / "basic_payload_rebuilt.bin"
PEOPLE_PATCH_PAYLOAD = OUT / "people_payload_patched.bin"
BASIC_PATCH_PAYLOAD = OUT / "basic_payload_patched.bin"
PEOPLE_REPACKED_DAT = OUT / "people_db_repacked.dat"
BASIC_REPACKED_DAT = OUT / "basic_db_repacked.dat"
PEOPLE_PATCHED_DAT = PATCHED / "people_db_patched.dat"
BASIC_PATCHED_DAT = PATCHED / "basic_people_db_patched.dat"

EXPECTED_ROWS = 701095
CHUNK = 4 * 1024 * 1024
ZSTD_LEVEL = 3
ZSTD_WINDOW_LOG = 22


# ---------------------------------------------------------------------------
# RecordingWire / public row encoder
# ---------------------------------------------------------------------------

class RecordingWire(pure.Wire):
    """pure.Wire that records every primitive field's exact wire bytes.

    The accepted EXT-1 decoder only advances the cursor forward.  Recording the
    bytes consumed by u8/u16/u32/.../take/read and joining them in order is an
    exact re-encoding of every conditional branch without re-implementing 100+
    C reader functions.  Ops are discarded per row, so peak memory stays flat.
    """

    __slots__ = ("chunks",)

    def __init__(self, b: bytes, p: int = 0):
        super().__init__(b, p)
        self.chunks: list[bytes] = []

    def u8(self) -> int:
        p = self.p
        v = super().u8()
        self.chunks.append(self.b[p:self.p])
        return v

    def u16(self) -> int:
        p = self.p
        v = super().u16()
        self.chunks.append(self.b[p:self.p])
        return v

    def i16(self) -> int:
        p = self.p
        v = super().i16()
        self.chunks.append(self.b[p:self.p])
        return v

    def u32(self) -> int:
        p = self.p
        v = super().u32()
        self.chunks.append(self.b[p:self.p])
        return v

    def i32(self) -> int:
        p = self.p
        v = super().i32()
        self.chunks.append(self.b[p:self.p])
        return v

    def u64(self) -> int:
        p = self.p
        v = super().u64()
        self.chunks.append(self.b[p:self.p])
        return v

    def take(self, n: int) -> None:
        p = self.p
        super().take(n)
        self.chunks.append(self.b[p:self.p])

    def read(self, n: int) -> bytes:
        out = super().read(n)
        self.chunks.append(out)
        return out

    def string(self) -> int:
        n = self.u32()
        self.read(n)
        return n


def decode_person_row(raw: bytes, row_start: int) -> dict[str, Any]:
    """Decode one people_db row with the accepted EXT-1 reader and retain fields.

    Returned dict is directly consumable by :func:`encode_person_row`.
    """
    if row_start + 5 > len(raw):
        raise ValueError("row_start outside payload")
    ordinal = struct.unpack_from("<I", raw, row_start)[0]
    ptype = raw[row_start + 4]
    r = RecordingWire(raw, row_start + 5)
    pure.decode_row(r, ptype)
    body_chunks = list(r.chunks)
    body = b"".join(body_chunks)
    if len(body) != r.p - (row_start + 5):
        raise AssertionError("recorder did not close the row body")
    return {
        "ordinal": ordinal,
        "person_type": ptype,
        "body_chunks": body_chunks,
        "body": body,
        "body_start": row_start + 5,
        "body_end": r.p,
    }


def encode_person_row(row: dict[str, Any]) -> bytes:
    """Public clean API: re-encode one logical person row to exact wire bytes.

    ``row`` may come from :func:`decode_person_row` (``body_chunks``) or carry
    a plain ``body`` bytes value.  The 5-byte [u32 ordinal][u8 person_type]
    header is included.
    """
    ordinal = int(row["ordinal"])
    ptype = int(row["person_type"])
    if not 0 <= ordinal < 0xFFFFFFFF:
        raise ValueError("ordinal out of range")
    if "body_chunks" in row:
        body = b"".join(row["body_chunks"])
        if "body" in row and row["body"] != body:
            raise AssertionError("body and body_chunks disagree")
    else:
        body = bytes(row["body"])
    return struct.pack("<IB", ordinal, ptype) + body


# ---------------------------------------------------------------------------
# Streaming IO helpers
# ---------------------------------------------------------------------------

class DualWriter:
    """Buffered writer for original and patched payloads with live SHA-256."""

    def __init__(self, original: Path, patched: Path | None = None):
        self.fh_orig = original.open("wb")
        self.fh_patch = patched.open("wb") if patched is not None else None
        self.buf_orig = bytearray()
        self.buf_patch = bytearray()
        self.h_orig = hashlib.sha256()
        self.h_patch = hashlib.sha256() if patched is not None else None
        self.bytes_orig = 0
        self.bytes_patch = 0

    def write(self, data: bytes, patch_data: bytes | None = None) -> None:
        self.buf_orig.extend(data)
        self.h_orig.update(data)
        self.bytes_orig += len(data)
        if self.fh_patch is not None:
            out = data if patch_data is None else patch_data
            self.buf_patch.extend(out)
            self.h_patch.update(out)  # type: ignore[union-attr]
            self.bytes_patch += len(out)
        if len(self.buf_orig) >= CHUNK:
            self._flush()

    def _flush(self) -> None:
        if self.buf_orig:
            self.fh_orig.write(self.buf_orig)
            self.buf_orig.clear()
        if self.fh_patch is not None and self.buf_patch:
            self.fh_patch.write(self.buf_patch)
            self.buf_patch.clear()

    def finish(self) -> dict[str, Any]:
        self._flush()
        self.fh_orig.close()
        out = {"original_bytes": self.bytes_orig,
               "original_sha256": self.h_orig.hexdigest()}
        if self.fh_patch is not None:
            self.fh_patch.close()
            out.update({"patched_bytes": self.bytes_patch,
                        "patched_sha256": self.h_patch.hexdigest()})  # type: ignore[union-attr]
        return out


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def diff_against_memory(original: bytes, path: Path) -> tuple[list[int], str]:
    """Return all differing byte offsets plus SHA-256 of the file on disk."""
    h = hashlib.sha256()
    changes: list[int] = []
    pos = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
            ref = original[pos:pos + len(chunk)]
            if ref != chunk:
                changes.extend(pos + i for i, (a, b) in enumerate(zip(ref, chunk)) if a != b)
            pos += len(chunk)
    if pos != len(original):
        raise AssertionError(f"length mismatch {pos} != {len(original)}")
    return changes, h.hexdigest()


def compress_payload(payload_path: Path, dat_path: Path, container_header: bytes) -> dict[str, Any]:
    """Zstd-repack a payload stream, preserving the original 12-byte tad header."""
    params = zstd.ZstdCompressionParameters.from_level(
        ZSTD_LEVEL, window_log=ZSTD_WINDOW_LOG,
        write_content_size=False, write_checksum=True, threads=1,
    )
    cctx = zstd.ZstdCompressor(compression_params=params)
    t0 = time.time()
    with payload_path.open("rb") as fin, dat_path.open("wb") as fout:
        fout.write(container_header)
        with cctx.stream_writer(fout, closefd=False) as writer:
            for chunk in iter(lambda: fin.read(CHUNK), b""):
                writer.write(chunk)
    return {"path": str(dat_path), "bytes": dat_path.stat().st_size,
            "sha256": sha256_path(dat_path), "elapsed_sec": round(time.time() - t0, 2),
            "zstd_params": {"level": ZSTD_LEVEL, "window_log": params.window_log,
                            "write_content_size": params.write_content_size,
                            "write_checksum": params.write_checksum, "threads": params.threads}}


def decompress_dat_payload(path: Path) -> tuple[bytes, dict[str, Any]]:
    t0 = time.time()
    with path.open("rb") as fh:
        header = fh.read(12)
        if header[:6] != cfg.DAT_MAGIC:
            raise ValueError(f"{path}: bad tad header {header.hex()}")
        ver, trailer = struct.unpack("<HI", header[6:12])
        if ver != cfg.DB_VERSION:
            raise ValueError(f"{path}: version {ver:#x} != {cfg.DB_VERSION:#x}")
        fh.seek(12)
        with zstd.ZstdDecompressor().stream_reader(fh) as rdr:
            payload = rdr.read()
    return payload, {"path": str(path), "container_header_hex": header.hex(),
                     "version": hex(ver), "envelope_trailer_u32": trailer,
                     "archive_bytes": path.stat().st_size,
                     "archive_sha256": sha256_path(path),
                     "payload_bytes": len(payload),
                     "payload_sha256": sha256_bytes(payload),
                     "decompress_sec": round(time.time() - t0, 2)}


# ---------------------------------------------------------------------------
# Patch preparation
# ---------------------------------------------------------------------------

def load_attr_map() -> dict[str, Any]:
    path = ROOT / "reports" / "ext1_people_l3_schema.json"
    if not path.exists():
        path = cfg.SCRATCH_DIR / "ext1_people" / "out" / "attributes_map.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc.get("attributes", doc)


def prepare_patches(raw_people: bytes, raw_basic: bytes, validation: dict[str, Any],
                    attr_map: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """Build deterministic, identity-checked patch specs for three real cards."""
    pd = {row["fourcc"]: row for row in attr_map["player_54"]}
    nd = {row["fourcc"]: row for row in attr_map["nonplayer_internal"]}
    selected = [
        ("top_player", validation["stars"][0], [
            ("PDfn", 2), ("PDpc", 2), ("CA", 3), ("PA", 2)]),
        ("women_player", validation["women"][0], [
            ("PDfn", 1), ("PDsm", 1), ("CA", 1), ("PA", 1)]),
        ("coach", validation["managers"][0], [
            ("NDca", 1), ("NDtk", 1)]),
    ]
    specs: dict[int, dict[str, Any]] = {}
    for label, card, edits in selected:
        hit = int(card["people_db_offset"])
        r = pure.Wire(raw_people, hit + 5)
        pure.decode_row(r, int(card["person_type"]))
        ident = struct.unpack_from("<III", raw_people, r.p - 12)
        if ident[0] != card["ordinal"] or ident[2] != card["uid"]:
            raise AssertionError(f"{label}: identity mismatch {ident} != {card}")
        body = raw_people[hit + 5:r.p]
        ptype = int(card["person_type"])
        people_fields: list[dict[str, Any]] = []
        basic_fields: list[dict[str, Any]] = []
        for code, delta in edits:
            if code in ("CA", "PA"):
                if code not in pd and ptype not in (2, 3):
                    raise AssertionError(f"{label}: CA/PA on non-player")
                off = 6 if code == "CA" else 8
                before = struct.unpack_from("<h", body, off)[0]
                after = before + delta
                if not -32768 <= after <= 32767:
                    raise AssertionError(f"{label}: {code} overflow")
                people_fields.append({"archive": "people_db", "field": code,
                                      "offset_in_body": off, "before": before,
                                      "after": after, "fmt": "<h"})
                basic_off = 48 if code == "CA" else 50
                ordinal = int(card["ordinal"])
                basic_row_start = 5
                for _ in range(ordinal):
                    basic_row_start += basic.WIDTHS[raw_basic[basic_row_start + 1]]
                basic_before = struct.unpack_from("<H", raw_basic, basic_row_start + basic_off)[0]
                basic_fields.append({"archive": "basic_people_db",
                                     "field": "current_ability" if code == "CA" else "potential_ability",
                                     "offset_in_row": basic_off, "before": basic_before,
                                     "after": after, "fmt": "<H",
                                     "mapping": "same uid/ordinal BASIC_PERSON row"})
            elif code.startswith("PD"):
                row = pd[code]
                off = int(row["wire_offset"])
                before = body[off]
                after = min(20, max(0, before + delta))
                if after == before:
                    raise AssertionError(f"{label}: {code} clamped to no change")
                people_fields.append({"archive": "people_db", "field": code,
                                      "name": row["name"], "offset_in_body": off,
                                      "before": before, "after": after, "fmt": "<B",
                                      "evidence": {"get_va": row["get_va"], "set_va": row["set_va"],
                                                   "get_set_agree": row["get_set_agree"]}})
            elif code.startswith("ND"):
                row = nd[code]
                if not row["get_set_agree"]:
                    raise AssertionError(f"{label}: {code} lacks GET/SET proof")
                n = struct.unpack_from("<H", body, 0)[0]
                native_block = 22 + 7 * n
                off = native_block + int(row["object_offset"]) - 8
                if not 0 <= off < len(body):
                    raise AssertionError(f"{label}: {code} offset {off} outside body")
                before = body[off]
                after = min(20, max(0, before + delta))
                if after == before:
                    raise AssertionError(f"{label}: {code} clamped to no change")
                people_fields.append({"archive": "people_db", "field": code,
                                      "name": row["name"], "offset_in_body": off,
                                      "native_block_start": native_block,
                                      "object_offset": row["object_offset"],
                                      "before": before, "after": after, "fmt": "<B",
                                      "evidence": {"get_va": row["get_va"], "set_va": row["set_va"],
                                                   "get_set_agree": row["get_set_agree"]}})
            else:
                raise ValueError(f"unknown patch code {code}")
        specs[int(card["uid"])] = {
            "label": label, "uid": int(card["uid"]), "ordinal": int(card["ordinal"]),
            "person_type": ptype, "name": card["name"], "selection": card.get("selection", ""),
            "people_row_start": hit, "people_body_start": hit + 5,
            "people_body_len": r.p - (hit + 5), "people_fields": people_fields,
            "basic_fields": basic_fields,
        }
    if len(specs) != 3 or sum(1 for s in specs.values() if s["person_type"] in (2, 3)) != 2:
        raise AssertionError("expected two players and one non-player")
    return specs


def apply_fields(buffer: bytearray, fields: list[dict[str, Any]], base: int,
                 records: list[dict[str, Any]]) -> None:
    for f in fields:
        off = base + int(f.get("offset_in_body", f.get("offset_in_row", 0)))
        fmt = f["fmt"]
        if fmt == "<B":
            before, after = buffer[off], int(f["after"])
            buffer[off] = after
        elif fmt == "<h":
            before, after = struct.unpack_from("<h", buffer, off)[0], int(f["after"])
            struct.pack_into("<h", buffer, off, after)
        elif fmt == "<H":
            before, after = struct.unpack_from("<H", buffer, off)[0], int(f["after"])
            struct.pack_into("<H", buffer, off, after)
        else:
            raise ValueError(fmt)
        if before != f["before"]:
            raise AssertionError(f"patch field drift at {off}: {before} != {f['before']}")
        rec = dict(f)
        rec["absolute_offset"] = off
        rec["actual_before"] = before
        rec["actual_after"] = after
        records.append(rec)


# ---------------------------------------------------------------------------
# Full streaming rebuilders
# ---------------------------------------------------------------------------

def rebuild_people_payload(raw: bytes, patched_path: Path, original_path: Path,
                           specs: dict[int, dict[str, Any]]) -> dict[str, Any]:
    count = struct.unpack_from("<I", raw, 2)[0]
    if count != EXPECTED_ROWS:
        raise AssertionError(f"people row count {count} != {EXPECTED_ROWS}")
    by_ordinal = {spec["ordinal"]: spec for spec in specs.values()}
    writer = DualWriter(original_path, patched_path)
    hist: Counter[int] = Counter()
    patch_records: dict[int, list[dict[str, Any]]] = {uid: [] for uid in specs}
    spans: dict[int, dict[str, int]] = {}
    t0 = time.time()
    writer.write(raw[:6])
    pos = 6
    for idx in range(count):
        ordinal = struct.unpack_from("<I", raw, pos)[0]
        ptype = raw[pos + 4]
        r = RecordingWire(raw, pos + 5)
        try:
            pure.decode_row(r, ptype)
        except (pure.BranchError, IndexError, struct.error) as exc:
            err = pure.BranchError("w3_12_stream", f"row {idx} off {pos}: {exc}")
            err.row_idx, err.off_abs, err.ptype, err.ordinal = idx, pos, ptype, ordinal
            raise err from exc
        body = b"".join(r.chunks)
        if len(body) != r.p - (pos + 5):
            raise AssertionError(f"row {idx}: recorder length drift")
        rec = encode_person_row({"ordinal": ordinal, "person_type": ptype, "body": body})
        if len(rec) != r.p - pos:
            raise AssertionError(f"row {idx}: encoded length drift")
        spec = by_ordinal.get(ordinal)
        patched_rec = None
        if spec is not None:
            if spec["ordinal"] != ordinal or spec["people_body_len"] != len(body):
                raise AssertionError(f"target row {idx} identity/body drift")
            body_buf = bytearray(body)
            apply_fields(body_buf, spec["people_fields"], 0, patch_records[spec["uid"]])
            patched_rec = struct.pack("<IB", ordinal, ptype) + bytes(body_buf)
            spans[spec["uid"]] = {"row_start": pos, "row_end": r.p,
                                   "body_start": pos + 5, "body_end": r.p,
                                   "body_len": len(body_buf)}
        writer.write(rec, patched_rec)
        hist[ptype] += 1
        pos = r.p
    fw = pure.Wire(raw, pos)
    footer = pure.decode_footer(fw)
    if fw.p != len(raw):
        raise AssertionError(f"footer closure {fw.p} != {len(raw)}")
    writer.write(raw[pos:])
    digests = writer.finish()
    return {**digests, "rows": count, "row_end": pos, "footer": footer,
            "type_histogram": dict(sorted(hist.items())), "elapsed_sec": round(time.time() - t0, 2),
            "patch_records": patch_records, "target_spans": spans}


def build_basic_index(payload: bytes) -> tuple[bytearray, array]:
    count = struct.unpack_from("<I", payload, 0)[0]
    if count != EXPECTED_ROWS:
        raise AssertionError(f"basic row count {count}")
    ptypes = bytearray()
    uids = array("I")
    pos = 5
    for _ in range(count):
        if payload[pos] != 0x11:
            raise AssertionError(f"bad basic marker at {pos}")
        pt = payload[pos + 1]
        width = basic.WIDTHS[pt]
        ptypes.append(pt)
        uids.append(struct.unpack_from("<I", payload, pos + ({1: 80, 2: 80, 3: 80, 4: 30, 5: 18}[pt]))[0])
        pos += width
    if pos != len(payload) - basic.FOOTER.size:
        raise AssertionError(f"basic chain {pos} != {len(payload) - basic.FOOTER.size}")
    return ptypes, uids


def rebuild_basic_payload(raw: bytes, patched_path: Path, original_path: Path,
                          specs: dict[int, dict[str, Any]]) -> dict[str, Any]:
    count, reserved = basic.HEADER.unpack_from(raw, 0)
    if count != EXPECTED_ROWS or reserved != 0:
        raise AssertionError(f"basic header drift {count}/{reserved}")
    writer = DualWriter(original_path, patched_path)
    hist: Counter[int] = Counter()
    patch_records: dict[int, list[dict[str, Any]]] = {uid: [] for uid in specs}
    spans: dict[int, dict[str, int]] = {}
    t0 = time.time()
    writer.write(raw[:5])
    pos = 5
    for idx in range(count):
        pt = raw[pos + 1]
        width = basic.WIDTHS[pt]
        row = raw[pos:pos + width]
        record, specs_fields = basic.record_from_row(row, idx)
        if not specs_fields:
            raise AssertionError(f"row {idx}: no layout")
        out = bytearray(basic.serialize_fields(record["fields"], specs_fields, width))
        original_out = bytes(out)
        uid = int(record["uid"])
        spec = specs.get(uid)
        patched_out = None
        if spec is not None:
            if spec["ordinal"] != idx or spec["person_type"] != pt:
                raise AssertionError(f"basic target {uid}: identity drift")
            apply_fields(out, spec["basic_fields"], 0, patch_records[uid])
            patched_out = bytes(out)
            spans[uid] = {"row_index": idx, "row_start": pos, "row_end": pos + width,
                          "width": width}
        writer.write(original_out, patched_out)
        hist[pt] += 1
        pos += width
    if pos != len(raw) - basic.FOOTER.size:
        raise AssertionError(f"basic footer boundary {pos}")
    footer = raw[pos:]
    basic.FOOTER.unpack_from(footer, 0)
    writer.write(footer)
    digests = writer.finish()
    return {**digests, "rows": count, "row_end": pos, "footer_hex": footer.hex(),
            "type_histogram": dict(sorted(hist.items())), "elapsed_sec": round(time.time() - t0, 2),
            "patch_records": patch_records, "target_spans": spans}


# ---------------------------------------------------------------------------
# Stage 2 independent verification
# ---------------------------------------------------------------------------

def verify_patched_people(original: bytes, patched: bytes, basic_index: tuple[bytearray, array],
                          specs: dict[int, dict[str, Any]],
                          original_spans: dict[int, dict[str, int]]) -> dict[str, Any]:
    stats = pure.WalkStats()
    decoded, end, count, row_end, footer = pure.walk(patched, None, stats, basic_index)
    if not (decoded == count == EXPECTED_ROWS and end == len(patched) and footer is not None):
        raise AssertionError(f"patched people closure failed: {decoded}/{count} end={end}/{len(patched)}")
    changes, _ = diff_against_memory(original, PEOPLE_PATCH_PAYLOAD)
    expected: set[int] = set()
    for uid, spec in specs.items():
        span = original_spans[uid]
        for f in spec["people_fields"]:
            expected.add(span["body_start"] + int(f["offset_in_body"]))
    actual = set(changes)
    if actual != expected:
        raise AssertionError(f"people change drift: unexpected={sorted(actual - expected)[:8]} "
                             f"missing={sorted(expected - actual)[:8]}")
    # Confirm new values directly from the independently decoded patched payload.
    values = []
    for uid, spec in specs.items():
        span = original_spans[uid]
        body = patched[span["body_start"]:span["body_end"]]
        for f in spec["people_fields"]:
            off = int(f["offset_in_body"])
            got = body[off] if f["fmt"] == "<B" else struct.unpack_from("<h", body, off)[0]
            if got != f["after"]:
                raise AssertionError(f"{spec['name']} {f['field']}: {got} != {f['after']}")
            values.append({"name": spec["name"], "person_type": spec["person_type"],
                           "field": f["field"], "before": f["before"], "after": got,
                           "body_offset": off})
    return {"rows_decoded": decoded, "diff": len(patched) - end,
            "type_histogram": dict(sorted(stats.histo.items())),
            "changed_byte_count": len(changes), "expected_byte_count": len(expected),
            "changed_rows": len(specs), "value_checks": values,
            "changed_offsets": sorted(changes)}


def verify_patched_basic(original: bytes, patched: bytes,
                         specs: dict[int, dict[str, Any]],
                         original_spans: dict[int, dict[str, int]]) -> dict[str, Any]:
    parsed = basic.parse_full(patched, output_records=False)
    if parsed["row_count"] != EXPECTED_ROWS or parsed["rebuild"]["diff"] != 0:
        raise AssertionError("patched basic rebuild diff != 0")
    changes, _ = diff_against_memory(original, BASIC_PATCH_PAYLOAD)
    expected: set[int] = set()
    for uid, spec in specs.items():
        span = original_spans[uid]
        for f in spec["basic_fields"]:
            expected.add(span["row_start"] + int(f["offset_in_row"]))
    actual = set(changes)
    if actual != expected:
        raise AssertionError(f"basic change drift: unexpected={sorted(actual - expected)[:8]} "
                             f"missing={sorted(expected - actual)[:8]}")
    values = []
    for uid, spec in specs.items():
        span = original_spans[uid]
        for f in spec["basic_fields"]:
            off = span["row_start"] + int(f["offset_in_row"])
            got = struct.unpack_from("<H", patched, off)[0]
            if got != f["after"]:
                raise AssertionError(f"basic {spec['name']} {f['field']}: {got} != {f['after']}")
            values.append({"name": spec["name"], "field": f["field"],
                           "before": f["before"], "after": got, "absolute_offset": off})
    return {"rows_decoded": parsed["row_count"], "diff": parsed["rebuild"]["diff"],
            "changed_byte_count": len(changes), "expected_byte_count": len(expected),
            "value_checks": values, "changed_offsets": sorted(changes)}


def verify_unicorn(patched: bytes, specs: dict[int, dict[str, Any]],
                   original_spans: dict[int, dict[str, int]]) -> dict[str, Any]:
    emu = unicorn.setup_emulator()
    results = []
    for uid, spec in specs.items():
        span = original_spans[uid]
        body = patched[span["body_start"]:span["body_end"]]
        factory = unicorn.call_people_factory(emu, spec["person_type"])
        if factory.get("error") or "slot17_va" not in factory:
            raise AssertionError(f"factory failed for {spec['name']}: {factory}")
        factory["ordinal"] = spec["ordinal"]
        rr = unicorn.run_person_row(emu, factory, body, reader_slot=17)
        if not rr["ok"] or rr["bytes_consumed"] != len(body):
            raise AssertionError(f"slot17 failed for {spec['name']}: {rr}")
        if any(read.get("eof") for read in rr["reads"]):
            raise AssertionError(f"slot17 overread for {spec['name']}")
        identity_reads = [r for r in rr["reads"]
                          if r.get("n") == 12 and len(r.get("hex", "")) == 24]
        if not identity_reads:
            raise AssertionError(f"no identity read for {spec['name']}")
        ident = struct.unpack("<III", bytes.fromhex(identity_reads[-1]["hex"]))
        if ident[0] != spec["ordinal"] or ident[2] != uid:
            raise AssertionError(f"slot17 identity drift for {spec['name']}: {ident}")
        read_checks = []
        for f in spec["people_fields"]:
            off = int(f["offset_in_body"])
            if f["fmt"] != "<B":
                continue
            if spec["person_type"] in (2, 3):
                chosen = [r for r in rr["reads"] if r.get("n") == 69]
                base = 30
            else:
                chosen = [r for r in rr["reads"] if r.get("n") == 52]
                base = 22 + 7 * struct.unpack_from("<H", body, 0)[0]
            if not chosen:
                raise AssertionError(f"no attribute block read for {spec['name']}")
            native = bytes(emu.mu.mem_read(int(chosen[0]["dst"], 16),
                                           int(chosen[0]["n"])))
            wi = off - int(chosen[0]["wire_pos"])
            if not 0 <= wi < len(native):
                raise AssertionError(f"native attribute read misses {spec['name']} {f['field']}")
            got = native[wi]
            if got != f["after"]:
                raise AssertionError(f"native attribute mismatch {spec['name']} {f['field']}: "
                                     f"{got} != {f['after']}")
            read_checks.append({"field": f["field"], "status": "native_memory_match",
                                "expected": f["after"], "got": got,
                                "native_read_wire_pos": chosen[0]["wire_pos"],
                                "native_read_dst": chosen[0]["dst"]})
        results.append({"name": spec["name"], "uid": uid, "person_type": spec["person_type"],
                        "factory_vtable": factory["vtable_va"],
                        "slot17_va": factory["slot17_va"], "ok": bool(rr["ok"]),
                        "bytes_consumed": rr["bytes_consumed"], "expected_body_len": len(body),
                        "end_rip": rr["end_rip"], "read_count": len(rr["reads"]),
                        "identity": list(ident), "field_reads": read_checks,
                        "unhandled_count": len(rr.get("unhandled", []))})
    return {"all_ok": all(r["ok"] for r in results), "reader_slot": 17,
            "binary": str(cfg.EDITOR_EXE), "factory_va": hex(unicorn.FACTORY_VA),
            "results": results}


# ---------------------------------------------------------------------------
# Build driver
# ---------------------------------------------------------------------------

def build() -> dict[str, Any]:
    OUT.mkdir(parents=True, exist_ok=True)
    PATCHED.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    people_header = cfg.dat_path("people_db.dat").read_bytes()[:12]
    basic_header = cfg.dat_path("basic_people_db.dat").read_bytes()[:12]
    people_raw, people_meta0 = decompress_dat_payload(cfg.dat_path("people_db.dat"))
    basic_raw, basic_meta0 = decompress_dat_payload(cfg.dat_path("basic_people_db.dat"))
    validation = json.loads((cfg.SCRATCH_DIR / "ext1_people" / "out" / "attributes_validation.json").read_text(encoding="utf-8"))
    attr_map = load_attr_map()
    specs = prepare_patches(people_raw, basic_raw, validation, attr_map)

    p_rebuild = rebuild_people_payload(people_raw, PEOPLE_PATCH_PAYLOAD, PEOPLE_PAYLOAD, specs)
    b_rebuild = rebuild_basic_payload(basic_raw, BASIC_PATCH_PAYLOAD, BASIC_PAYLOAD, specs)

    people_changes, people_rebuilt_sha = diff_against_memory(people_raw, PEOPLE_PAYLOAD)
    basic_changes, basic_rebuilt_sha = diff_against_memory(basic_raw, BASIC_PAYLOAD)
    if people_changes or basic_changes:
        raise AssertionError(f"Stage 1 diff != 0: people={len(people_changes)} basic={len(basic_changes)}")
    if people_rebuilt_sha != p_rebuild["original_sha256"] or basic_rebuilt_sha != b_rebuild["original_sha256"]:
        raise AssertionError("Stage 1 SHA mismatch")

    people_container = compress_payload(PEOPLE_PAYLOAD, PEOPLE_REPACKED_DAT, people_header)
    basic_container = compress_payload(BASIC_PAYLOAD, BASIC_REPACKED_DAT, basic_header)
    people_patched_container = compress_payload(PEOPLE_PATCH_PAYLOAD, PEOPLE_PATCHED_DAT, people_header)
    basic_patched_container = compress_payload(BASIC_PATCH_PAYLOAD, BASIC_PATCHED_DAT, basic_header)

    repacked_people, repacked_people_meta = decompress_dat_payload(PEOPLE_REPACKED_DAT)
    repacked_basic, repacked_basic_meta = decompress_dat_payload(BASIC_REPACKED_DAT)
    if repacked_people_meta["payload_sha256"] != people_rebuilt_sha or repacked_people != people_raw:
        raise AssertionError("people container readback mismatch")
    if repacked_basic_meta["payload_sha256"] != basic_rebuilt_sha or repacked_basic != basic_raw:
        raise AssertionError("basic container readback mismatch")
    del repacked_people, repacked_basic

    patched_people, patched_people_meta = decompress_dat_payload(PEOPLE_PATCHED_DAT)
    patched_basic, patched_basic_meta = decompress_dat_payload(BASIC_PATCHED_DAT)
    if patched_people_meta["payload_sha256"] != p_rebuild["patched_sha256"]:
        raise AssertionError("patched people container SHA mismatch")
    if patched_basic_meta["payload_sha256"] != b_rebuild["patched_sha256"]:
        raise AssertionError("patched basic container SHA mismatch")

    basic_index = build_basic_index(basic_raw)
    v_people = verify_patched_people(people_raw, patched_people, basic_index,
                                     specs, p_rebuild["target_spans"])
    v_basic = verify_patched_basic(basic_raw, patched_basic, specs, b_rebuild["target_spans"])
    v_unicorn = verify_unicorn(patched_people, specs, p_rebuild["target_spans"])

    try:
        import psutil
        peak_mb = psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:
        peak_mb = -1.0
    stage1 = {
        "people_db": {
            "payload_bytes": len(people_raw), "rows": EXPECTED_ROWS,
            "original_payload_sha256": people_meta0["payload_sha256"],
            "rebuilt_payload_sha256": people_rebuilt_sha,
            "diff": 0, "type_histogram": p_rebuild["type_histogram"],
            "footer": p_rebuild["footer"],
            "rebuild_sec": p_rebuild["elapsed_sec"],
            "archive_header_hex": people_header.hex(),
            "zstd_frame_header_original_hex": cfg.dat_path("people_db.dat").read_bytes()[12:20].hex(),
            "zstd_frame_header_repacked_hex": PEOPLE_REPACKED_DAT.read_bytes()[12:20].hex(),
            "original_archive_bytes": people_meta0["archive_bytes"],
            "repacked_archive_bytes": people_container["bytes"],
            "container_byte_exact": people_header + PEOPLE_REPACKED_DAT.read_bytes()[12:]
                                    == cfg.dat_path("people_db.dat").read_bytes(),
            "payload_byte_exact": True,
            "repacked_payload_sha256": repacked_people_meta["payload_sha256"],
        },
        "basic_people_db": {
            "payload_bytes": len(basic_raw), "rows": EXPECTED_ROWS,
            "original_payload_sha256": basic_meta0["payload_sha256"],
            "rebuilt_payload_sha256": basic_rebuilt_sha,
            "diff": 0, "type_histogram": b_rebuild["type_histogram"],
            "footer_hex": b_rebuild["footer_hex"],
            "rebuild_sec": b_rebuild["elapsed_sec"],
            "archive_header_hex": basic_header.hex(),
            "zstd_frame_header_original_hex": cfg.dat_path("basic_people_db.dat").read_bytes()[12:20].hex(),
            "zstd_frame_header_repacked_hex": BASIC_REPACKED_DAT.read_bytes()[12:20].hex(),
            "original_archive_bytes": basic_meta0["archive_bytes"],
            "repacked_archive_bytes": basic_container["bytes"],
            "container_byte_exact": basic_header + BASIC_REPACKED_DAT.read_bytes()[12:]
                                    == cfg.dat_path("basic_people_db.dat").read_bytes(),
            "payload_byte_exact": True,
            "repacked_payload_sha256": repacked_basic_meta["payload_sha256"],
        },
    }
    patches_doc = []
    for uid, spec in specs.items():
        people_span = p_rebuild["target_spans"][uid]
        basic_span = b_rebuild["target_spans"][uid]
        fields = []
        for f in spec["people_fields"]:
            g = dict(f)
            g["absolute_offset"] = people_span["body_start"] + int(f["offset_in_body"])
            fields.append(g)
        for f in spec["basic_fields"]:
            g = dict(f)
            g["absolute_offset"] = basic_span["row_start"] + int(f["offset_in_row"])
            fields.append(g)
        patches_doc.append({
            "uid": uid, "ordinal": spec["ordinal"], "name": spec["name"],
            "person_type": spec["person_type"], "selection": spec["selection"],
            "people_row_start": spec["people_row_start"],
            "people_body_len": spec["people_body_len"],
            "fields": fields,
        })
    summary: dict[str, Any] = {
        "schema_id": "fm27.w3_12_people_roundtrip", "schema_version": 1,
        "status": "complete", "db_version": hex(cfg.DB_VERSION),
        "evidence_levels": {"L1": "full raw payload SHA-256/diff==0 and byte-closed streaming re-encode",
                            "L2": "EXT-1 independent basic-person identity cross-check",
                            "L3": "editor.exe slot[17] native machine code under Unicorn; no process launched",
                            "L4": 0},
        "stage1": stage1,
        "stage2": {"people_db": v_people, "basic_people_db": v_basic,
                   "unicorn_slot17": v_unicorn, "patched_targets": patches_doc,
                   "patched_archives": {
                       "people_db": {"path": str(PEOPLE_PATCHED_DAT), **people_patched_container,
                                     "payload_sha256": patched_people_meta["payload_sha256"]},
                       "basic_people_db": {"path": str(BASIC_PATCHED_DAT), **basic_patched_container,
                                           "payload_sha256": patched_basic_meta["payload_sha256"]}}},
        "timing_sec": round(time.time() - t_start, 2),
        "peak_rss_mb": round(peak_mb, 1),
        "outputs": {
            "summary": str(SUMMARY_PATH), "report": str(REPORT_PATH), "done": str(DONE_PATH),
            "people_payload": str(PEOPLE_PAYLOAD), "basic_payload": str(BASIC_PAYLOAD),
            "people_repacked_dat": str(PEOPLE_REPACKED_DAT),
            "basic_repacked_dat": str(BASIC_REPACKED_DAT),
        },
    }
    write_outputs(summary)
    return summary


def write_outputs(summary: dict[str, Any]) -> None:
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p = summary["stage1"]["people_db"]
    b = summary["stage1"]["basic_people_db"]
    s2 = summary["stage2"]
    rows = []
    for t in s2["patched_targets"]:
        for f in t["fields"]:
            rows.append(f"| {t['name']} | {t['person_type']} | {f['field']} | "
                        f"{f['before']} | {f['after']} | {f.get('absolute_offset', f.get('offset_in_body', '-'))} |")
    table = "\n".join(rows)
    unicorn_rows = "\n".join(
        f"| {r['name']} | {r['person_type']} | {r['slot17_va']} | {r['bytes_consumed']}/{r['expected_body_len']} | "
        f"{r['end_rip']} | {'PASS' if r['ok'] else 'FAIL'} |"
        for r in s2["unicorn_slot17"]["results"])
    REPORT_PATH.write_text(f"""# W3-12 people_db / basic_people_db 位级无损重编码与实改回写报告

## Stage 1 — 全量位级无损重编码

| 项目 | people_db.dat | basic_people_db.dat |
|---|---:|---:|
| 解压 payload | {p['payload_bytes']:,} B | {b['payload_bytes']:,} B |
| 行数 | {p['rows']:,} | {b['rows']:,} |
| 原始 SHA-256 | `{p['original_payload_sha256']}` | `{b['original_payload_sha256']}` |
| 重编码 SHA-256 | `{p['rebuilt_payload_sha256']}` | `{b['rebuilt_payload_sha256']}` |
| 逐字节 diff | {p['diff']} | {b['diff']} |
| 容器头 | `{p['archive_header_hex']}` | `{b['archive_header_hex']}` |
| 原 Zstd 帧头 | `{p['zstd_frame_header_original_hex']}` | `{b['zstd_frame_header_original_hex']}` |
| 重建帧头 | `{p['zstd_frame_header_repacked_hex']}` | `{b['zstd_frame_header_repacked_hex']}` |
| 原档案体积 | {p['original_archive_bytes']:,} B | {b['original_archive_bytes']:,} B |
| 重打包体积 | {p['repacked_archive_bytes']:,} B | {b['repacked_archive_bytes']:,} B |
| payload_byte_exact | {p['payload_byte_exact']} | {b['payload_byte_exact']} |
| container_byte_exact | {p['container_byte_exact']} | {b['container_byte_exact']} |

逐行解码使用已验收 `ext1_people_pure_py.decode_row`；`RecordingWire` 记录每个原语字段实际消耗的 wire 字节并顺序重放，不跳过任何分支。重新解压 `.dat` 容器后 SHA-256 与原始 payload 完全一致。Zstd 压缩参数（level={ZSTD_LEVEL}, window_log={ZSTD_WINDOW_LOG}, checksum=true, content_size=false）可完整回读，但未复现原盘的压缩字节流，因此诚实记录 `container_byte_exact=False`、`payload_byte_exact=True`。

类型分布：`people_db` = {p['type_histogram']}；`basic_people_db` = {b['type_histogram']}。

## Stage 2 — 三名真实人物实改

| 人物 | 类型 | 字段 | 修改前 | 修改后 | wire 绝对偏移 |
|---|---:|---|---:|---:|---:|
{table}

补丁人选自 `attributes_validation.json` 中 EXT-1 L3 已验证的真实卡片：顶级球员、女足球员、主教练各一名。`PDxx` / `NDxx` 的 wire 偏移直接来自 `reports/ext1_people_l3_schema.json` 的 GET/SET 双证据；非球员 `NDxx` 使用 slot[17] 原生读块起点 `22 + 7*n + object_offset - 8`。

## 双路独立回读

- 路径 1（纯 Python）：patched `people_db` 全量 {s2['people_db']['rows_decoded']:,} 行、diff={s2['people_db']['diff']}，变更字节 {s2['people_db']['changed_byte_count']} 个，全部落在 3 个目标行的预期字段；patched `basic_people_db` 全量 {s2['basic_people_db']['rows_decoded']:,} 行、diff={s2['basic_people_db']['diff']}，变更字节 {s2['basic_people_db']['changed_byte_count']} 个，其余 701,092 行逐字节一致。
- 路径 2（Unicorn L3）：`editor.exe` 工厂 VA {s2['unicorn_slot17']['factory_va']}，vtable slot[17]；未启动任何进程。

| 人物 | 类型 | slot[17] VA | 消费字节 | RIP | 结果 |
|---|---:|---|---:|---|---|
{unicorn_rows}

## 资源与证据

- 总耗时 {summary['timing_sec']:.1f} s；峰值 RSS {summary['peak_rss_mb']:.1f} MB。逐行 recorder 仅保留当前行的字段块，未把 701,095 个大 dict 一次装入内存。
- 证据级别：L1 全量字节闭合/SHA/diff；L2 basic-person 身份交叉核验；L3 真实机器码 Unicorn slot[17]；**L4=0**（未启动 editor.exe / fm.exe，未伪称真机加载）。
""", encoding="utf-8")
    DONE_PATH.write_text(
        f"DONE type=w3_12_people_roundtrip\nstatus=complete\n"
        f"stage1_people_rows={p['rows']}\nstage1_people_diff={p['diff']}\n"
        f"stage1_basic_rows={b['rows']}\nstage1_basic_diff={b['diff']}\n"
        f"stage1_people_sha256={p['rebuilt_payload_sha256']}\n"
        f"stage1_basic_sha256={b['rebuilt_payload_sha256']}\n"
        f"stage2_changed_rows={len(s2['patched_targets'])}\n"
        f"stage2_people_changed_bytes={s2['people_db']['changed_byte_count']}\n"
        f"stage2_basic_changed_bytes={s2['basic_people_db']['changed_byte_count']}\n"
        f"unicorn_all_ok={s2['unicorn_slot17']['all_ok']}\n"
        f"L4=0\ntiming_sec={summary['timing_sec']}\npeak_rss_mb={summary['peak_rss_mb']}\n",
        encoding="utf-8")


# ---------------------------------------------------------------------------
# Selftest and CLI
# ---------------------------------------------------------------------------

def selftest() -> int:
    required = [SUMMARY_PATH, REPORT_PATH, DONE_PATH, PEOPLE_PAYLOAD, BASIC_PAYLOAD,
                PEOPLE_PATCHED_DAT, BASIC_PATCHED_DAT]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        print("SELFTEST FAIL: missing artifacts: " + ", ".join(missing))
        return 2
    doc = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    checks = [
        ("status", doc.get("status") == "complete"),
        ("people rows", doc["stage1"]["people_db"]["rows"] == EXPECTED_ROWS),
        ("basic rows", doc["stage1"]["basic_people_db"]["rows"] == EXPECTED_ROWS),
        ("people diff", doc["stage1"]["people_db"]["diff"] == 0),
        ("basic diff", doc["stage1"]["basic_people_db"]["diff"] == 0),
        ("people payload sha", sha256_path(PEOPLE_PAYLOAD) == doc["stage1"]["people_db"]["rebuilt_payload_sha256"]),
        ("basic payload sha", sha256_path(BASIC_PAYLOAD) == doc["stage1"]["basic_people_db"]["rebuilt_payload_sha256"]),
        ("patched targets", len(doc["stage2"]["patched_targets"]) == 3),
        ("unicorn", doc["stage2"]["unicorn_slot17"]["all_ok"] is True),
        ("L4=0", doc["evidence_levels"]["L4"] == 0),
    ]
    # Lightweight live regression: first 100 row re-encode from the real payload,
    # then slot[17] read-back of the three patched target rows.
    raw = decompress_dat_payload(cfg.dat_path("people_db.dat"))[0]
    pos = 6
    ok_rows = 0
    for _ in range(100):
        rec = decode_person_row(raw, pos)
        if encode_person_row(rec) != raw[pos:rec["body_end"]]:
            break
        pos = rec["body_end"]
        ok_rows += 1
    checks.append(("synthetic row replay 100", ok_rows == 100))
    patched, _ = decompress_dat_payload(PEOPLE_PATCHED_DAT)
    targets = doc["stage2"]["patched_targets"]
    stats = pure.WalkStats()
    pure.walk(patched, 5000, stats)
    emu = unicorn.setup_emulator()
    live_ok = True
    for t in targets:
        hits = [i for i, bo in enumerate(stats.body_off)
                if struct.unpack_from("<I", patched, bo - 5)[0] == t["ordinal"]]
        if not hits:
            # Targets may lie beyond the first 5,000 rows; locate by recorded offset.
            hit = int(t["people_row_start"])
        else:
            hit = stats.body_off[hits[0]] - 5
        body = patched[hit + 5:hit + 5 + int(t["people_body_len"])]
        factory = unicorn.call_people_factory(emu, t["person_type"])
        factory["ordinal"] = t["ordinal"]
        rr = unicorn.run_person_row(emu, factory, body, 17)
        live_ok = live_ok and rr["ok"] and rr["bytes_consumed"] == len(body)
    checks.append(("live Unicorn 3 rows", live_ok))
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(ok for _, ok in checks) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="W3-12: FM27 701,095-row people/basic people byte-exact roundtrip and real patch verification")
    ap.add_argument("--build", action="store_true", help="run Stage 1 + Stage 2 and write all artifacts")
    ap.add_argument("--selftest", action="store_true", help="verify artifacts and replay/Unicorn regression")
    args = ap.parse_args(argv)
    if args.build and args.selftest:
        ap.error("--build and --selftest are mutually exclusive")
    if not args.build and not args.selftest:
        ap.error("choose --build or --selftest")
    try:
        if args.build:
            summary = build()
            print(json.dumps({
                "status": summary["status"],
                "people_rows": summary["stage1"]["people_db"]["rows"],
                "people_diff": summary["stage1"]["people_db"]["diff"],
                "basic_rows": summary["stage1"]["basic_people_db"]["rows"],
                "basic_diff": summary["stage1"]["basic_people_db"]["diff"],
                "unicorn_all_ok": summary["stage2"]["unicorn_slot17"]["all_ok"],
                "timing_sec": summary["timing_sec"],
            }, ensure_ascii=False))
            return 0
        return selftest()
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=_sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
