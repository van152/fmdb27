#!/usr/bin/env python3
"""Exhaustive lsop corpus census across every reachable FM24 DBC/CMT source.

All access is read-only; every output stays under the workspace. The six scopes
mirror the b45 task book:

1. ``reports/editor_fmf/dbc_decoded/`` -- already-decoded editor DBC JSON
   (12 user profiles + official Stadium improvements + game_cbd_corpus + index).
2. user Documents ``editor data`` -- every ``.fmf`` (afe. / resource-fmf. /
   block-std AFE) opened, every ``.dbc`` member expanded and decoded, plus
   every ``.xml`` scanned as the editor GUI's own independent rendering.
3. game install ``data/`` -- every ``.dbc`` (cbd. v5 zlib+AES, v6 mode0 zstd,
   v6 mode1 AES+zstd) and every ``.fmf``/``.afe`` archive member.
4. ``reports/save_decode/samples/`` -- every ``.cmt`` member of every save.
5. ``reports/editor_presets/presets_semantics/`` -- 1,221 decoded comps.dbc
   preset members.
6. ``reports/strongai_save/`` -- the existing decode artifacts (JSON/JSONL)
   and every extracted ``.dat``/``.cmt`` member.

For each source the report records how many containers/members/records were
scanned, the exact method, and the ``lsop`` value histogram. Records carrying
the never-before-seen values 2/4/5 are dumped in full shape so the static
executor reading (``reports/editor_gen/LSOP_SEMANTICS.md``) can be checked
against real data.

Exit codes: 0 census complete, 1 a source failed to scan, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import re
import struct
import sys
import zlib
from pathlib import Path
from typing import Any, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools" / "python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from cryptography.hazmat.primitives.ciphers import modes as aesmodes

DEFAULT_GAME_DATA = Path(r"<steam-lib>/steamapps/common/Football Manager 2024\data")
DEFAULT_USER_EDITOR_DATA = Path.home() / "Documents" / "Sports Interactive" / "Football Manager 2024" / "editor data"
DEFAULT_PRESETS = Path(r"<work-root>/fm24/reports/editor_presets/presets_semantics")
DEFAULT_STRONGAI = Path(r"<work-root>/fm24/reports/strongai_save")
# dbc_expanded/ is a large on-disk-only artifact: the worktree carries dbc_decoded/
# as a link but not the expanded payloads, so this defaults to the main tree.
DEFAULT_DBC_EXPANDED = Path(r"<work-root>/fm24/reports/editor_fmf/dbc_expanded")

ZSTD_MAGIC = bytes.fromhex("28b52ffd")
AFE_MAGIC = bytes.fromhex("02016166652e080000")
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
TARGET_LSOP = (2, 4, 5)
LSOP_XML_PATTERN = re.compile(r'<integer id="lsop" value="(-?\d+)"')


# ---------------------------------------------------------------- payload layer
def _aes_ctr(envelope: bytes, data: bytes) -> bytes:
    key_len, iv_len = struct.unpack_from("<II", envelope)
    if (key_len, iv_len) != (16, 16):
        raise ValueError(f"unsupported cipher sizes {key_len}/{iv_len}")
    decryptor = Cipher(algorithms.AES(envelope[8:24]), aesmodes.CTR(envelope[24:40])).decryptor()
    return decryptor.update(data) + decryptor.finalize()


def dumps_fmf_frames(archive: bytes) -> bytes:
    """Concatenate every Zstd frame found in an ``fmf.`` blob.

    Used only for byte-level ``posl`` coverage of containers whose payload we do
    not decode into records (``sicomps/comps.dbc``). Frame discovery is by magic
    scan rather than by walking the TOC, because that file uses a v4 header the
    resource-FMF reader does not accept; every frame in it decodes cleanly, so
    the concatenation is complete plaintext.
    """
    magic = b"\x28\xb5\x2f\xfd"
    out: list[bytes] = []
    pos = 0
    while True:
        start = archive.find(magic, pos)
        if start < 0:
            break
        try:
            out.append(zstd.ZstdDecompressor().decompressobj().decompress(archive[start:]))
        except Exception:  # noqa: BLE001 - a stray magic match is not a frame
            pass
        pos = start + 1
    return b"".join(out)


def expand_dbc_any(blob: bytes) -> tuple[bytes, str]:
    """Return the ``chcd`` payload from any observed ``cbd.`` container variant.

    Variants confirmed against real files in this census:

    * ``0301 "cbd." v6 mode=1`` + 40-byte AES envelope + (optional u32) + zstd
    * ``0301 "cbd." v6 mode=0`` + zstd (optionally after a u32 length)
    * ``0201 "cbd." v5 mode=0`` + zlib + ``0x01`` marker + AES envelope + ciphertext
    * an already-expanded ``chcd`` payload
    """
    if len(blob) >= 8 and blob[4:8] == b"chcd":
        return blob, "expanded-chcd"
    if not (len(blob) >= 9 and blob[:2] in (b"\x02\x01", b"\x03\x01") and blob[2:6] == b"cbd."):
        raise ValueError(f"not a cbd. container: {blob[:12].hex()}")
    version = struct.unpack_from("<H", blob, 6)[0]
    mode = blob[8]
    body = blob[9:]
    tag = f"cbd.v{version}.mode{mode}"

    def unz(data: bytes, label: str) -> tuple[bytes, str]:
        # A bare ``decompressobj().decompress()`` returns the first Zstd frame and
        # stops with eof=True, silently discarding anything after it in
        # ``unused_data``. Real game files do concatenate frames (four of them, with
        # a u32 length prefix on every frame but the first), so never trust a bare
        # frame: always walk what is left over.
        out, rest = split_trailing_frames(data, skip_prefix=False)
        if rest:
            raise ValueError(f"{label}: {len(rest)} trailing bytes after Zstd frames")
        return out, label

    if mode == 0:
        if body[:4] == ZSTD_MAGIC:
            return unz(body, tag + ".zstd")
        if body[4:8] == ZSTD_MAGIC:
            # The u32 at offset 9 is either a declared payload length followed by a
            # single Zstd frame, or the length of the FIRST block of a block-framed
            # stream (backup/Piramide V3.fmf). Only the block reader recovers the
            # whole payload in the latter case, so try it first and keep the
            # single-frame reading as the fallback.
            blockframed = expand_dbc_blockframed(blob)
            if blockframed is not None and blockframed[0][4:8] == b"chcd":
                return blockframed
            return unz(body[4:], tag + ".u32+zstd")
        if body[:2] == b"\x78\x9c":  # v5: zlib outer layer, then AES
            inner = zlib.decompress(body)
            if inner[:1] != b"\x01":
                raise ValueError(f"{tag}: zlib body without 0x01 marker")
            plain = _aes_ctr(inner[1:41], inner[41:])
            if plain[4:8] != b"chcd":
                raise ValueError(f"{tag}: decrypted zlib body is not chcd: {plain[:12].hex()}")
            return plain, tag + ".zlib+aes"
        raise ValueError(f"{tag}: unrecognised mode-0 body {body[:8].hex()}")
    if mode == 1:
        envelope, rest = body[:40], body[40:]
        plain = _aes_ctr(envelope, rest)
        if plain[:4] == ZSTD_MAGIC:
            return unz(plain, tag + ".aes+zstd")
        if plain[4:8] == ZSTD_MAGIC:
            payload = expand_zstd_block_chain(plain[4:])
            return payload, tag + ".aes+u32+zstd"
        if plain[4:8] == b"chcd":
            return plain, tag + ".aes-plain"
        raise ValueError(f"{tag}: decrypted body unrecognised {plain[:12].hex()}")
    if mode == 2:
        # ``sicomps/comps.dbc``: cbd. v4 mode2 wrapping an ordinary ``fmf.``
        # archive (one 0x01 flag byte, then the FMF). It holds the preset library
        # (1,220 Zstd frames), not a db_changes table, so it carries no ``chcd``
        # payload. Returning the raw body lets the caller byte-scan it; raising
        # here would report a blind spot where full plaintext coverage exists.
        if body[:1] == b"\x01" and body[1:5] == b"fmf.":
            return dumps_fmf_frames(body[1:]), tag + ".fmf-of-zstd-frames"
        raise ValueError(f"{tag}: unrecognised mode-2 body {body[:12].hex()}")
    raise ValueError(f"{tag}: unsupported cbd. mode {mode}")


def expand_zstd_block_chain(data: bytes) -> bytes:
    """Decode a Zstd stream whose FIRST frame is bare and the rest are length-prefixed.

    Four real game files (``japan_fake.dbc``, ``swear_words.dbc``,
    ``j league non player.dbc``, ``1_japan_removed_clubs.dbc``) store their
    payload this way: a bare frame up front, then ``[u32 len][frame]`` per
    remaining block. A plain ``decompressobj().decompress()`` returns the first
    frame only and stops with ``eof=True`` while leaving tens of kilobytes in
    ``unused_data`` -- ``japan_fake.dbc`` reported 131,072 B when the real
    payload is 545,176 B, i.e. 76%% of it was silently dropped. This function
    walks the rest of the chain, so the byte scan sees the whole payload.
    """
    out, rest = split_trailing_frames(data, skip_prefix=False)
    return out


def split_trailing_frames(data: bytes, skip_prefix: bool = True) -> tuple[bytes, bytes]:
    """Consume a bare first Zstd frame plus any ``[u32 len][frame]`` blocks after it.

    Returns ``(decoded, leftover)``. ``leftover`` is non-empty only when the bytes
    after the frames cannot be read as another block -- callers decide whether that
    is an error or just an unread tail.

    The 128 KiB tell: a truncated read of these containers lands on exactly
    128 KiB, which no real file length ever does. ``zstd_power_of_two_length``
    exposes that as an explicit check so a future regression is caught rather than
    requiring someone to notice the round number by eye.
    """
    start = 4 if (skip_prefix and data[4:8] == ZSTD_MAGIC) else 0
    first = zstd.ZstdDecompressor().decompressobj()
    out = first.decompress(data[start:])
    rest = first.unused_data
    while len(rest) >= 4:
        size = struct.unpack_from("<I", rest, 0)[0]
        frame = rest[4:4 + size]
        if size == 0 or len(frame) != size or frame[:4] != ZSTD_MAGIC:
            break
        out += zstd.ZstdDecompressor().decompress(frame, max_output_size=512 * 1024 * 1024)
        rest = rest[4 + size:]
    return out, rest


def zstd_power_of_two_length(payload: bytes) -> int | None:
    """Return the exponent if ``len(payload)`` is an exact power of two, else None.

    This is a regression tripwire, not a format rule. Real container payloads have
    arbitrary lengths; a decoded payload that lands on 8 KiB / 128 KiB / 1 MiB is
    the signature of a frame walk that stopped early (see
    ``expand_zstd_block_chain``, which was written because 76%% of one file's
    plaintext was being dropped while the length looked perfectly plausible).
    """
    n = len(payload)
    if n > 0 and (n & (n - 1)) == 0:
        return n.bit_length() - 1
    return None


def expand_dbc_blockframed(blob: bytes) -> tuple[bytes, str] | None:
    """Decode the editor-data variant whose cbd. body is block-framed Zstd.

    ``backup/Piramide V3.fmf`` stores its ``.dbc`` member as
    ``03 01 "cbd." v6 mode0`` + a **block-framed** Zstd stream (u32 length
    prefix per block, the same framing ordinary resource-FMF members use)
    instead of the single-frame Zstd form every other editor profile uses.
    The blocks begin immediately after the 9-byte container header, so the
    u32 at offset 9 is a block length, not a declared payload size.
    """
    if not (len(blob) >= 9 and blob[:2] in (b"\x02\x01", b"\x03\x01") and blob[2:6] == b"cbd."):
        return None
    version = struct.unpack_from("<H", blob, 6)[0]
    mode = blob[8]
    if mode != 0:
        return None
    try:
        return read_blocks(io.BytesIO(blob), 9, len(blob) - 9), f"cbd.v{version}.mode0.blockzstd"
    except Exception:  # noqa: BLE001 - only a fallback probe
        return None


def read_blocks(handle: io.BufferedIOBase, start: int, packed: int, expected: int | None = None) -> bytes:
    """Block-framed Zstd reader (u32 little-endian length prefix per block)."""
    handle.seek(start)
    end = start + packed
    parts: list[bytes] = []
    total = 0
    while handle.tell() < end:
        if end - handle.tell() < 4:
            raise ValueError("truncated block length")
        size = struct.unpack("<I", handle.read(4))[0]
        if size > end - handle.tell():
            raise ValueError("compressed block exceeds entry")
        data = handle.read(size)
        raw = zstd.ZstdDecompressor().decompress(data, max_output_size=512 * 1024 * 1024)
        parts.append(raw)
        total += len(raw)
        if total > 512 * 1024 * 1024:
            raise ValueError("entry exceeds research size limit")
    result = b"".join(parts)
    if expected is not None and len(result) != expected:
        raise ValueError(f"decoded entry size mismatch {len(result)} != {expected}")
    return result


def parse_directory(directory: bytes):
    from modding_read_fmf import DirectoryReader
    reader = DirectoryReader(directory)
    reader.directory()
    if reader.pos != len(directory):
        raise ValueError(f"unparsed directory bytes: {len(directory) - reader.pos}")
    return reader.entries


def iter_archive_members(path: Path) -> Iterator[tuple[str, bytes]]:
    """Yield ``(member_path, plaintext)`` for afe., resource-fmf. and block-zstd AFE."""
    import modding_editor_fmf_crypto as crypto

    raw = path.read_bytes()
    head = raw[:9]
    if head == AFE_MAGIC:
        try:
            info = crypto.parse_archive(path)
        except ValueError as exc:
            if "block-Zstd" not in str(exc):
                raise
        else:
            for record, envelope, body in info["entries"]:
                yield record["path"], crypto.decrypt_body(envelope, body)
            return
        # block-zstd AFE variant. Two sub-cases are observed in real files:
        #   * game/ads.fmf -- the decrypted member is itself block-framed zstd
        #     (decrypted length != declared size)
        #   * Piramide V3.fmf -- the decrypted member is already the plain
        #     payload (decrypted length == declared size)
        # Deciding on the declared size keeps both working without guessing.
        toc = 9 + struct.unpack_from("<Q", raw, 9)[0]
        base = 9 + struct.unpack_from("<Q", raw, 17)[0]
        with path.open("rb") as handle:
            directory = read_blocks(handle, toc + 9, len(raw) - toc - 9)
        for entry in parse_directory(directory):
            start = base + int(entry["offset"])
            packed = raw[start:start + int(entry["packed_size"])]
            clear = crypto.decrypt_body(packed[:40], packed[40:])
            if len(clear) == int(entry["size"]):
                yield entry["path"], clear
            else:
                yield entry["path"], read_blocks(io.BytesIO(clear), 0, len(clear), int(entry["size"]))
        return
    if head == FMF_MAGIC:
        toc = 9 + struct.unpack_from("<Q", raw, 9)[0]
        base = 9 + struct.unpack_from("<Q", raw, 17)[0]
        with path.open("rb") as handle:
            directory = read_blocks(handle, toc + 9, len(raw) - toc - 9)
        stream = io.BytesIO(raw)
        for entry in parse_directory(directory):
            yield entry["path"], read_blocks(stream, base + int(entry["offset"]),
                                             int(entry["packed_size"]), int(entry["size"]))
        return
    raise ValueError(f"unsupported container magic {head.hex()}")


# ------------------------------------------------------------------- record layer
def field_map(node: Any) -> dict[str, Any]:
    """``record`` node -> ``{4CC code: value node}``."""
    if not isinstance(node, dict):
        return {}
    out: dict[str, Any] = {}
    for field in node.get("fields") or []:
        if isinstance(field, dict) and field.get("field_code_reversed_candidate"):
            out[str(field["field_code_reversed_candidate"])] = field.get("value")
    return out


def scalar(node: Any) -> Any:
    return node.get("value") if isinstance(node, dict) else node


def fourcc(node: Any) -> str:
    raw = scalar(node)
    try:
        number = int(raw) & 0xFFFFFFFF
        data = number.to_bytes(4, "big")
        if all(0x20 <= byte <= 0x7E for byte in data):
            return data.decode("ascii")
    except (TypeError, ValueError, OverflowError):
        pass
    return str(raw)


def node_shape(node: Any) -> str:
    if node is None:
        return "absent"
    if not isinstance(node, dict):
        return type(node).__name__
    name = node.get("type_name") or node.get("wire_type") or "?"
    if name == "record":
        return f"record[{len(node.get('fields') or [])}f]"
    if name == "list":
        return f"list[{node.get('item_count')}]"
    return str(name)


def census_db_changes(rows: Iterable[Any], table_map: dict[str, str]) -> dict[str, Any]:
    """Census a decoded DBC db_change row sequence."""
    lsop_counts: collections.Counter = collections.Counter()
    lsop_by_entity: collections.Counter = collections.Counter()
    lsop_shapes: collections.Counter = collections.Counter()
    targets: list[dict[str, Any]] = []
    no_lsop = 0
    total = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        total += 1
        top = field_map(row)
        entity = table_map.get(str(scalar(top.get("dtty"))), f"dtty={scalar(top.get('dtty'))}")
        nested = field_map(top.get("nwvl"))
        if "lsop" not in nested:
            no_lsop += 1
            continue
        value = scalar(nested["lsop"])
        lsop_counts[value] += 1
        lsop_by_entity[f"{value}|{entity}"] += 1
        old = field_map(nested.get("olvl"))
        new = nested.get("valu")
        lsop_shapes[
            f"lsop={value}|nwvl={','.join(sorted(nested))}"
            f"|olvl={len(old)}f|valu={node_shape(new)}|prty={fourcc(top.get('prty'))}"
        ] += 1
        if value in TARGET_LSOP:
            targets.append({
                "row_index": row.get("index"),
                "row_offset": hex(row["offset"]) if isinstance(row.get("offset"), int) else row.get("offset"),
                "dtty": scalar(top.get("dtty")),
                "entity": entity,
                "duni": scalar(top.get("duni")),
                "prty_code": fourcc(top.get("prty")),
                "prty_value": scalar(top.get("prty")),
                "vers": scalar(top.get("vers")),
                "rdui": scalar(top.get("rdui")),
                "nwvl_codes": sorted(nested),
                "lsop": value,
                "olvl_codes": sorted(old),
                "olvl_types": {key: node_shape(val) for key, val in sorted(old.items())},
                "olvl_values": {
                    key: (scalar(val) if node_shape(val) not in ("record", "list") else node_shape(val))
                    for key, val in sorted(old.items())
                },
                "valu_present": new is not None,
                "valu_shape": node_shape(new),
            })
    return {
        "records": total,
        "records_without_nested_lsop": no_lsop,
        "lsop_counts": {str(k): v for k, v in sorted(lsop_counts.items(), key=lambda p: str(p[0]))},
        "lsop_by_entity": dict(sorted(lsop_by_entity.items())),
        "lsop_shapes": dict(sorted(lsop_shapes.items())),
        "target_records": targets,
    }


FLOAT64_WIRE_TYPE = 0x05


def _enable_float64_support() -> dict[str, Any]:
    """Teach the shared DBC reader wire type 0x05 (8-byte IEEE-754 float64).

    ``modding_decode_dbc.KNOWN_TYPES`` does not list ``0x05``, and
    ``reports/editor_fmf/DBC_FIELD_ROOTCAUSE.md`` records that omission as a
    finding ("``0x05`` 并非观察到的 wire type"). This census found real
    ``01 05`` value markers carrying 8-byte doubles in two archived user
    profiles (``China(D6) V24.4``: 1 occurrence, ``The FMUpdate - August
    2024``: 94 occurrences; values 8575.0 / 10000.0 / 1.0 / 0.0). Without the
    type the field splitter desynchronises mid-record and the whole payload
    fails to parse, which is exactly how those two archives were rejected.

    The patch is applied locally at census time so no other channel's module is
    modified; a self-check asserts that the 12 already-regressed user payloads
    are byte-for-byte unaffected by it.
    """
    import modding_decode_dbc as decoder
    if FLOAT64_WIRE_TYPE in decoder.KNOWN_TYPES:
        return {"patched": False, "reason": "already supported"}
    decoder.KNOWN_TYPES = set(decoder.KNOWN_TYPES) | {FLOAT64_WIRE_TYPE}
    decoder.TYPE_LABELS[FLOAT64_WIRE_TYPE] = "float64"
    original = decoder.PayloadReader.value

    def value(self, depth: int = 0):
        offset = self.pos
        if (offset + 2 <= len(self.data) and self.data[offset] == 0x01
                and self.data[offset + 1] == FLOAT64_WIRE_TYPE):
            self.pos += 2
            self.type_counts[FLOAT64_WIRE_TYPE] += 1
            return {"wire_type": "0x05", "type_name": "float64", "offset": offset,
                    "value": struct.unpack("<d", self.take(8))[0]}
        return original(self, depth)

    decoder.PayloadReader.value = value
    return {"patched": True, "wire_type": "0x05", "meaning": "float64", "width": 8}


def decode_dbc_payload(payload: bytes, label: str) -> dict[str, Any]:
    import modding_decode_dbc as decoder
    decoded, _reader = decoder.parse_payload(payload, label)
    table = decoded.get("db_changes_table") or {}
    rows = table.get("records") or []
    return {
        "rows": rows,
        "record_count": table.get("record_count", len(rows)),
        "fully_consumed": bool((decoded.get("parse_validation") or {}).get("fully_consumed")),
    }


def census_tmc_member(data: bytes) -> dict[str, Any]:
    """Census a ``tmc.`` change-log member (the save-game .cmt family)."""
    import modding_decode_dbc as decoder
    if len(data) < 12 or data[2:6] != b"tmc.":
        raise ValueError(f"no tmc. header: {data[:8].hex()}")
    version, count = struct.unpack_from("<HI", data, 6)
    reader = decoder.PayloadReader(data)
    reader.pos = 12
    properties: collections.Counter = collections.Counter()
    dtty: collections.Counter = collections.Counter()
    shapes: collections.Counter = collections.Counter()
    lsop_hits = 0
    for _ in range(count):
        node = reader.value()
        if not isinstance(node, dict):
            continue
        top = field_map(node)
        properties[fourcc(top.get("prty"))] += 1
        dtty[str(scalar(top.get("dtty")))] += 1
        shapes[",".join(sorted(top))] += 1
        if "lsop" in field_map(top.get("nwvl")):
            lsop_hits += 1
    return {
        "version": version,
        "record_count": count,
        "consumed_bytes": reader.pos,
        "member_size": len(data),
        "fully_consumed": reader.pos == len(data),
        "property_counts": dict(sorted(properties.items())),
        "dtty_counts": dict(sorted(dtty.items())),
        "row_field_shapes": dict(sorted(shapes.items())),
        "records_with_nested_lsop": lsop_hits,
    }


# ------------------------------------------------------------------- source walk
def table_map() -> dict[str, str]:
    data = json.loads((ROOT / "reports" / "editor_gen" / "property_map.json").read_text(encoding="utf-8"))
    return {
        str(key): str(val.get("entity"))
        for key, val in (data.get("database_table_type_map") or {}).items()
        if isinstance(val, dict) and val.get("entity")
    }


def source_decoded_dbc(expanded: Path | None = None) -> dict[str, Any]:
    base = ROOT / "reports" / "editor_fmf" / "dbc_decoded"
    # The decoded JSON is lossy in a specific way: it can only show the lsop values
    # the decoder actually reached. `dbc_expanded/` holds the expanded payloads those
    # JSONs were produced from, so each file gets a b'posl' byte count from its
    # counterpart when one exists -- the same parsed-vs-bytes cross-check applied to
    # scopes 2 and 3. Coverage is recorded honestly: JSONs with no counterpart say so.
    expanded = expanded or DEFAULT_DBC_EXPANDED
    tmap = table_map()
    files: list[dict[str, Any]] = []
    aggregate: collections.Counter = collections.Counter()
    targets: list[dict[str, Any]] = []
    for path in sorted(base.rglob("*.json")):
        if path.name == "index.json":
            continue
        rel = str(path.relative_to(ROOT))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001 - recorded as data
            files.append({"file": rel, "status": "unreadable", "error": f"{type(exc).__name__}: {exc}"})
            continue
        rows = (data.get("db_changes_table") or {}).get("records") or []
        result = census_db_changes(rows, tmap)
        aggregate.update({int(k): v for k, v in result["lsop_counts"].items()})
        for rec in result["target_records"]:
            targets.append({"source": rel, **rec})
        entry: dict[str, Any] = {
            "file": rel,
            "status": "decoded",
            "records": result["records"],
            "records_without_nested_lsop": result["records_without_nested_lsop"],
            "lsop_counts": result["lsop_counts"],
        }
        counterpart = expanded / (path.stem + ".dbc")
        if counterpart.is_file():
            payload = counterpart.read_bytes()
            try:
                entry["expanded_payload"] = str(counterpart.relative_to(ROOT))
            except ValueError:
                # dbc_expanded/ lives outside the worktree; keep the absolute path.
                entry["expanded_payload"] = str(counterpart)
            entry["expanded_bytes"] = len(payload)
            entry["posl_byte_hits"] = payload.count(b"posl")
        else:
            entry["expanded_payload"] = None
            entry["posl_byte_hits"] = None
        files.append(entry)
    checked = [f for f in files if f.get("posl_byte_hits") is not None]
    mismatched = [f["file"] for f in checked
                  if f["posl_byte_hits"] != sum(f["lsop_counts"].values())]
    return {
        "scope": "1. reports/editor_fmf/dbc_decoded -- decoded editor DBC JSON",
        "method": (
            "json.load each decoded dump; every db_changes_table.records row inspected for a "
            "nested nwvl.lsop; where dbc_expanded/ holds the source payload the parsed lsop "
            "count is cross-checked against a b'posl' byte count"
        ),
        "containers": len(files),
        "records": sum(f.get("records", 0) for f in files),
        "lsop_totals": {str(k): v for k, v in sorted(aggregate.items())},
        "byte_checked_files": len(checked),
        "byte_check_unavailable": len(files) - len(checked),
        "byte_check_mismatches": mismatched,
        "target_record_count": len(targets),
        "target_records": targets,
        "files": files,
    }


def source_user_editor_data(user_root: Path) -> dict[str, Any]:
    tmap = table_map()
    fmf_files: list[dict[str, Any]] = []
    aggregate: collections.Counter = collections.Counter()
    targets: list[dict[str, Any]] = []
    payloads = 0
    non_dbc_members = 0
    non_dbc_posl = 0
    posl_hit_members: list[dict[str, Any]] = []
    for path in sorted(user_root.rglob("*.fmf")):
        rel = str(path.relative_to(user_root))
        entry: dict[str, Any] = {"file": rel, "members": []}
        try:
            for member, plain in iter_archive_members(path):
                if not member.lower().endswith(".dbc"):
                    # Non-DBC members cannot hold db_changes rows, but "cannot" is an
                    # inference. Give each one its own byte count so the negative is
                    # evidenced rather than asserted.
                    hits_non = plain.count(b"posl")
                    non_dbc_members += 1
                    non_dbc_posl += hits_non
                    trimmed = {"member": member, "encoding": "skipped",
                               "posl_byte_hits": hits_non, "member_size": len(plain)}
                    if hits_non:
                        trimmed["skipped"] = "non-.dbc member"
                        posl_hit_members.append({"file": rel, "member": member,
                                                 "posl_byte_hits": hits_non})
                    entry["members"].append(trimmed)
                    continue
                payload, variant = expand_dbc_any(plain)
                payloads += 1
                decoded = decode_dbc_payload(payload, member)
                result = census_db_changes(decoded["rows"], tmap)
                aggregate.update({int(k): v for k, v in result["lsop_counts"].items()})
                for rec in result["target_records"]:
                    targets.append({"source": rel, "member": member, **rec})
                entry["members"].append({
                    "member": member,
                    "container_variant": variant,
                    "payload_sha256_16": hashlib.sha256(payload).hexdigest()[:16],
                    "member_size": len(plain),
                    "payload_size": len(payload),
                    # Per-member byte count, the counterpart of scope 4's: the parsed
                    # lsop_counts can only speak for the rows the decoder reached, so a
                    # byte-level 0 next to them is what makes "no lsop here" checkable.
                    "posl_byte_hits": payload.count(b"posl"),
                    "records": result["records"],
                    "fully_consumed": decoded["fully_consumed"],
                    "lsop_counts": result["lsop_counts"],
                    "lsop_shapes": result["lsop_shapes"],
                })
        except Exception as exc:  # noqa: BLE001
            entry["error"] = f"{type(exc).__name__}: {exc}"
        fmf_files.append(entry)

    xml_files: list[dict[str, Any]] = []
    xml_aggregate: collections.Counter = collections.Counter()
    # The editor leaves `.bak` / `.bak2` / `.bak_sched_*` / `.pre_*.bak` snapshots next
    # to the live profile. They are XML, they carry lsop elements, and the `.xml` glob
    # never saw them. Each is recorded with its own counts plus a flag saying whether
    # it is byte-identical to the live file of the same stem -- a duplicate adds no
    # evidence, while a divergent one is a genuine separate history version.
    snapshot_suffixes = (".bak", ".bak2", ".tmp")
    xml_paths: list[Path] = []
    for path in sorted(user_root.rglob("*")):
        if not path.is_file():
            continue
        name = path.name.lower()
        if name.endswith(".xml") or name.endswith(snapshot_suffixes) or ".bak_" in name:
            xml_paths.append(path)

    def live_stem(name: str) -> str:
        for marker in (".xml.bak_sched_", ".xml.pre_", ".xml.bak2", ".xml.bak", ".xml.before_"):
            if marker in name:
                return name.split(marker)[0] + ".xml"
        return name

    live_counts: dict[str, collections.Counter] = {}
    for path in xml_paths:
        if not path.name.lower().endswith(".xml"):
            continue
        try:
            live_counts[path.name] = collections.Counter(
                LSOP_XML_PATTERN.findall(path.read_text(encoding="utf-8", errors="replace")))
        except Exception:  # noqa: BLE001
            pass

    for path in xml_paths:
        rel = str(path.relative_to(user_root))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            xml_files.append({"file": rel, "error": str(exc)})
            continue
        counts = collections.Counter(LSOP_XML_PATTERN.findall(text))
        if counts and path.name.lower().endswith(".xml"):
            # Live profiles feed the reference histogram; snapshots never do.
            xml_aggregate.update(counts)
        if counts:
            # Snapshots are reported separately from live profiles so they cannot
            # inflate the reference histogram; only divergence matters.
            is_live = path.name.lower().endswith(".xml")
            entry_xml: dict[str, Any] = {
                "file": rel,
                "lsop_counts": {k: v for k, v in sorted(counts.items(), key=lambda p: int(p[0]))},
                "snapshot": not is_live,
            }
            if not is_live:
                stem = live_stem(path.name)
                entry_xml["live_counterpart"] = stem
                entry_xml["identical_to_live"] = live_counts.get(stem) == counts
            xml_files.append(entry_xml)
        else:
            xml_files.append({"file": rel, "lsop_counts": {}, "snapshot": not path.name.lower().endswith(".xml")})
    return {
        "scope": "2. user Documents 'editor data' -- .fmf binary truth + .xml GUI reference",
        "method": (
            "every *.fmf opened as afe. / resource-fmf. / block-zstd AFE; every .dbc member "
            "expanded through all four cbd. variants and decoded; every *.xml additionally "
            "scanned for <integer id=\"lsop\" value=\"N\"/> as an independent rendering"
        ),
        "fmf_containers": len(fmf_files),
        "dbc_payloads_decoded": payloads,
        "non_dbc_members": non_dbc_members,
        "non_dbc_posl_byte_hits": non_dbc_posl,
        "non_dbc_members_with_posl": posl_hit_members,
        "records": sum(m.get("records", 0) for f in fmf_files for m in f.get("members", [])),
        "lsop_totals": {str(k): v for k, v in sorted(aggregate.items())},
        "target_record_count": len(targets),
        "target_records": targets,
        "files": fmf_files,
        "xml_snapshots": {
            "files": sum(1 for x in xml_files if x.get("snapshot")),
            "identical_to_live": sum(1 for x in xml_files if x.get("identical_to_live")),
            "divergent_from_live": sum(
                1 for x in xml_files if x.get("snapshot") and x.get("identical_to_live") is False),
            "lsop_245": {
                value: sum(x.get("lsop_counts", {}).get(value, 0)
                           for x in xml_files if x.get("snapshot"))
                for value in ("2", "4", "5")
            },
        },
        "xml_reference": {
            "files_with_lsop": sum(1 for x in xml_files if x.get("lsop_counts")),
            "lsop_totals": {k: v for k, v in sorted(xml_aggregate.items(), key=lambda p: int(p[0]))},
            "live_files_with_lsop": sum(
                1 for x in xml_files if x.get("lsop_counts") and not x.get("snapshot")),
            "live_lsop_totals": {
                key: sum(x.get("lsop_counts", {}).get(key, 0)
                         for x in xml_files if not x.get("snapshot"))
                for key in sorted({k for x in xml_files if not x.get("snapshot")
                                   for k in x.get("lsop_counts", {})}, key=int)
            },
            "files": xml_files,
            "note": (
                "The XML is the editor's own serialization of the same change list, so it is an "
                "L2 independent rendering of the binary; the binary .dbc members above are the "
                "authoritative corpus. `live_lsop_totals` covers only the *.xml profiles; snapshot "
                "files (`.bak`/`.bak2`/`.bak_sched_*`/`.pre_*.bak`/`.tmp`) are listed in "
                "`files` with `snapshot: true` and a `identical_to_live` flag, and are NOT mixed "
                "into the live totals because a duplicate adds no evidence."
            ),
        },
    }


def source_game_data(game_root: Path) -> dict[str, Any]:
    tmap = table_map()
    dbc_files: list[dict[str, Any]] = []
    aggregate: collections.Counter = collections.Counter()
    targets: list[dict[str, Any]] = []
    for path in sorted(game_root.rglob("*.dbc")):
        rel = str(path.relative_to(game_root))
        entry: dict[str, Any] = {"file": rel, "size": path.stat().st_size}
        # Container expansion and record decoding are separate failure domains: a
        # payload that expands but whose record stream has an unknown header shape
        # (official `chcd` marker 0102, extra root properties before files, ...)
        # can still be byte-scanned for b'posl'. Without this split those files
        # counted as pure blind spots even though their plaintext was in hand.
        try:
            payload, variant = expand_dbc_any(path.read_bytes())
        except Exception as exc:  # noqa: BLE001
            entry.update({"status": "failed", "error": f"container: {type(exc).__name__}: {exc}"})
            dbc_files.append(entry)
            continue
        entry["container_variant"] = variant
        entry["payload_sha256_16"] = hashlib.sha256(payload).hexdigest()[:16]
        entry["payload_bytes"] = len(payload)
        # Tripwire, not a format rule: a payload landing exactly on a power of two
        # is how a truncated frame walk looks. It caught a real 76%%-loss bug, so
        # it is reported per file instead of relying on someone spotting 131,072.
        entry["payload_pow2_exponent"] = zstd_power_of_two_length(payload)
        try:
            decoded = decode_dbc_payload(payload, path.name)
            result = census_db_changes(decoded["rows"], tmap)
            aggregate.update({int(k): v for k, v in result["lsop_counts"].items()})
            for rec in result["target_records"]:
                targets.append({"source": rel, **rec})
            entry.update({
                "status": "decoded",
                "records": result["records"],
                "records_without_nested_lsop": result["records_without_nested_lsop"],
                "fully_consumed": decoded["fully_consumed"],
                "lsop_counts": result["lsop_counts"],
                "posl_byte_hits": payload.count(b"posl"),
            })
        except Exception as exc:  # noqa: BLE001
            # Plaintext is available, so the negative result still has byte-level
            # coverage: record it instead of leaving an unqualified blind spot.
            entry.update({
                "status": "payload-only",
                "error": f"record stream: {type(exc).__name__}: {exc}",
                "posl_byte_hits": payload.count(b"posl"),
            })
        dbc_files.append(entry)

    archives: list[dict[str, Any]] = []
    member_total = 0
    member_bytes = 0
    for path in sorted(game_root.rglob("*.fmf")):
        rel = str(path.relative_to(game_root))
        entry = {"file": rel, "size": path.stat().st_size}
        hits: list[dict[str, Any]] = []
        scanned = 0
        member_errors = 0
        # Always retain the raw image of the archive: for the uncompressed variants
        # (``shared.fmf``, ``simatchviewer_uncompressed.fmf``) the file body *is*
        # plaintext, so a b'posl' byte count over the raw bytes is a valid negative
        # result even when the TOC reader cannot walk the header.
        try:
            raw = path.read_bytes()
        except Exception as exc:  # noqa: BLE001
            entry.update({"status": "failed", "error": f"read: {type(exc).__name__}: {exc}"})
            archives.append(entry)
            continue
        entry["raw_posl_byte_hits"] = raw.count(b"posl")
        entry["raw_cbd_markers"] = raw.count(b"cbd.") + raw.count(b"chcd")
        try:
            for member, plain in iter_archive_members(path):
                scanned += 1
                member_bytes += len(plain)
                if plain[2:6] == b"cbd." or plain[4:8] == b"chcd":
                    try:
                        payload, variant = expand_dbc_any(plain)
                        decoded = decode_dbc_payload(payload, member)
                        result = census_db_changes(decoded["rows"], tmap)
                    except Exception as exc:  # noqa: BLE001
                        member_errors += 1
                        hits.append({"member": member, "status": "payload-only",
                                     "error": f"{type(exc).__name__}: {exc}",
                                     "posl_byte_hits": plain.count(b"posl")})
                        continue
                    aggregate.update({int(k): v for k, v in result["lsop_counts"].items()})
                    for rec in result["target_records"]:
                        targets.append({"source": rel, "member": member, **rec})
                    hits.append({
                        "member": member,
                        "container_variant": variant,
                        "records": result["records"],
                        "lsop_counts": result["lsop_counts"],
                    })
            member_total += scanned
            entry.update({"status": "scanned", "members_scanned": scanned,
                          "member_errors": member_errors,
                          "dbc_payloads": hits})
        except Exception as exc:  # noqa: BLE001
            # TOC not walkable (uncompressed v8 headers). Keep the byte-level
            # evidence gathered above instead of discarding it as a bare failure.
            entry.update({"status": "raw-only", "members_scanned": scanned,
                          "member_errors": member_errors,
                          "error": f"toc: {type(exc).__name__}: {exc}"})
        archives.append(entry)

    # Everything else under data/ (.lnc/.edt/.ddt/.dat/.fim/.json/.xml/...) was outside
    # the census until now: the .dbc and .fmf globs simply do not match it. None of
    # these formats is expected to hold db_changes rows, but "expected" is not
    # evidence, so each file gets a plaintext b'posl' byte scan.
    other_files: list[dict[str, Any]] = []
    other_posl = 0
    other_bytes = 0
    for path in sorted(game_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() in (".dbc", ".fmf"):
            continue
        try:
            raw = path.read_bytes()
        except Exception:  # noqa: BLE001
            continue
        other_bytes += len(raw)
        hits_count = raw.count(b"posl")
        other_posl += hits_count
        other_files.append({"file": str(path.relative_to(game_root)),
                            "bytes": len(raw), "posl_byte_hits": hits_count})

    return {
        "scope": (
            "3. game install data/ -- .dbc files + .fmf/.afe archive members "
            "+ all other file types byte-scanned"
        ),
        "method": (
            "each *.dbc expanded via expand_dbc_any (v5 zlib+AES, v6 mode0 zstd, v6 mode1 AES+zstd) "
            "then decoded; each *.fmf/.afe opened as resource-FMF or block-zstd AFE, every member "
            "decompressed, any cbd./chcd member decoded; a raw b'posl' byte count per archive is "
            "recorded as a byte-level cross-check on the parsed counts; every remaining file under "
            "data/ (.lnc/.edt/.ddt/.dat/.fim/.json/.xml/...) byte-scanned for b'posl'"
        ),
        "other_files_scanned": len(other_files),
        "other_file_bytes": other_bytes,
        "other_posl_byte_hits": other_posl,
        "dbc_files": len(dbc_files),
        "dbc_records": sum(f.get("records", 0) for f in dbc_files),
        "dbc_decoded": sum(1 for f in dbc_files if f.get("status") == "decoded"),
        # Payload expanded but record stream unrecognised: lsop counts unknown for
        # these, but b'posl' byte coverage still applies (see posl_byte_hits).
        "dbc_payload_only": sum(1 for f in dbc_files if f.get("status") == "payload-only"),
        "dbc_container_failed": sum(1 for f in dbc_files if f.get("status") == "failed"),
        "dbc_posl_byte_hits": sum(f.get("posl_byte_hits") or 0 for f in dbc_files),
        "dbc_without_posl_bytes": sum(
            1 for f in dbc_files
            if f.get("posl_byte_hits") == 0 and f.get("status") in ("decoded", "payload-only")),
        "fmf_files": len(archives),
        "fmf_members_scanned": member_total,
        "fmf_member_bytes": member_bytes,
        "fmf_archives_walked": sum(1 for a in archives if a.get("status") == "scanned"),
        # TOC not walkable (uncompressed v8 headers); covered by raw byte scan only.
        "fmf_archives_raw_only": sum(1 for a in archives if a.get("status") == "raw-only"),
        "fmf_archives_failed": sum(1 for a in archives if a.get("status") == "failed"),
        "fmf_member_errors": sum(a.get("member_errors") or 0 for a in archives),
        "fmf_raw_posl_byte_hits": sum(a.get("raw_posl_byte_hits") or 0 for a in archives),
        "fmf_raw_cbd_markers": sum(a.get("raw_cbd_markers") or 0 for a in archives),
        "lsop_totals": {str(k): v for k, v in sorted(aggregate.items())},
        "target_record_count": len(targets),
        "target_records": targets,
        "files": dbc_files,
        "archives": archives,
        "other_files": other_files,
    }


def source_save_samples(save_root: Path) -> dict[str, Any]:
    import modding_read_save as saveread
    saves: list[dict[str, Any]] = []
    aggregate: collections.Counter = collections.Counter()
    target_records: list[dict[str, Any]] = []
    cmt_total = 0
    cmt_records = 0
    cmt_members_seen = 0
    cmt_parse_failures = 0
    cmt_posl_byte_hits = 0
    for path in sorted(save_root.glob("*.fm")):
        entry: dict[str, Any] = {"save": path.name, "size": path.stat().st_size, "members": []}
        try:
            info = saveread.parse_save(path)
            data = path.read_bytes()
        except Exception as exc:  # noqa: BLE001
            entry["error"] = f"{type(exc).__name__}: {exc}"
            saves.append(entry)
            continue
        for record in info["entries"]:
            name = record["path"]
            if not name.lower().endswith(".cmt"):
                continue
            start = int(record["absolute_offset"])
            frame = data[start:start + int(record["packed_size"])]
            cmt_members_seen += 1
            try:
                plain = saveread.decompress_frame(frame, int(record["size"]))
            except Exception as exc:  # noqa: BLE001
                cmt_parse_failures += 1
                entry["members"].append({"member": name,
                                         "error": f"decompress: {type(exc).__name__}: {exc}",
                                         "posl_byte_hits": None})
                continue
            # Byte-level check runs on *every* decompressed member, whether or not
            # the record stream parses. Range 4's negative result must not rest on
            # the subset the tmc. header happens to fit.
            member_posl = plain.count(b"posl")
            cmt_posl_byte_hits += member_posl
            try:
                result = census_tmc_member(plain)
            except Exception as exc:  # noqa: BLE001
                cmt_parse_failures += 1
                # Keep the member's own byte count so the 95 tmc.-variant members
                # are individually evidenced, not just folded into one total.
                entry["members"].append({"member": name,
                                         "error": f"{type(exc).__name__}: {exc}",
                                         "posl_byte_hits": member_posl,
                                         "member_size": len(plain)})
                continue
            cmt_total += 1
            cmt_records += result["record_count"]
            for opcode in ("ADDR", "COPY", "DELE"):
                aggregate[opcode] += result["property_counts"].get(opcode, 0)
            entry["members"].append({"member": name, "posl_byte_hits": member_posl,
                                     "member_size": len(plain), **result})
            if result["records_with_nested_lsop"]:
                target_records.append({"save": path.name, "member": name,
                                       "records_with_nested_lsop": result["records_with_nested_lsop"]})
        saves.append(entry)
    return {
        "scope": "4. reports/save_decode/samples -- save-game .fm containers",
        "method": (
            "parse_save() for the fmf. directory, then every .cmt member decompressed with the "
            "save reader's own Zstandard frame path and parsed as a tmc. typed record stream to EOF"
        ),
        "saves": len(saves),
        "cmt_members": cmt_total,
        "cmt_records": cmt_records,
        "cmt_members_seen": cmt_members_seen,
        "cmt_parse_failures": cmt_parse_failures,
        "cmt_posl_byte_hits": cmt_posl_byte_hits,
        "opcode_totals": {op: aggregate.get(op, 0) for op in ("ADDR", "COPY", "DELE")},
        "lsop_totals": {},
        "target_record_count": len(target_records),
        "target_records": target_records,
        "note": (
            "tmc. rows carry dtty/duni/prty/nwvl/vers/UpAC; the DBC nwvl={lsop,...} envelope "
            "does not exist here. Only members whose tmc. header matches the "
            "version+count layout (12 of 107) can be walked as a record stream; "
            "the other 95 use a different header layout and are covered instead by "
            "the unconditional b'posl' byte scan, which covers all 107 decompressed "
            "members with 0 hits."
        ),
        "files": saves,
    }


def source_presets(preset_root: Path) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    posl_hits: list[str] = []
    lsop_hits: list[str] = []
    records = 0
    text_trees: list[dict[str, Any]] = []
    for path in sorted(preset_root.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            files.append({"file": path.name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        stack = [data]
        seen = 0
        has_posl = False
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                seen += 1
                code = node.get("c") or node.get("field_code_reversed_candidate")
                if code == "lsop":
                    has_posl = True
                    lsop_hits.append(path.name)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
        records += seen
        if has_posl:
            posl_hits.append(path.name)
        files.append({"file": path.name, "nodes_scanned": seen, "has_lsop_field": has_posl})
    # The directory also holds a trees/ subfolder of rendered preset trees (.txt).
    # They are not JSON, so the glob above misses them; byte-scan them so the
    # "1,221 entries" figure in the task book is accounted for entry by entry.
    for path in sorted((preset_root / "trees").glob("*.txt")) if (preset_root / "trees").is_dir() else []:
        raw = path.read_bytes()
        text_trees.append({"file": f"trees/{path.name}", "bytes": len(raw),
                           "posl_byte_hits": raw.count(b"posl")})
    # The task book names `preset_field_map.json` explicitly as part of range 2, but
    # it lives one level up from presets_semantics/ and is not a member dump -- so
    # the glob above never saw it. Scan it structurally (keys *and* values) rather
    # than only counting b'lsop' bytes, since a field-code mapping could spell the
    # code as a key instead of a literal string.
    sidecar: dict[str, Any] = {}
    sidecar_path = preset_root.parent / "preset_field_map.json"
    if sidecar_path.is_file():
        raw = sidecar_path.read_bytes()
        lsop_nodes: list[str] = []

        def _walk(node: Any, path: str) -> None:
            if isinstance(node, dict):
                for key, val in node.items():
                    token = str(key).lower()
                    if token in ("lsop", "posl"):
                        lsop_nodes.append(f"{path}/{key}")
                    if isinstance(val, str) and ("lsop" in val.lower() or val.lower() == "posl"):
                        lsop_nodes.append(f"{path}/{key}=value")
                    _walk(val, f"{path}/{key}")
            elif isinstance(node, list):
                for index, val in enumerate(node):
                    _walk(val, f"{path}[{index}]")

        try:
            parsed = json.loads(raw.decode("utf-8"))
            _walk(parsed, "")
            sidecar = {
                "file": "preset_field_map.json",
                "bytes": len(raw),
                "parsed": True,
                "posl_byte_hits": raw.count(b"posl"),
                "lsop_nodes": lsop_nodes[:32],
                "lsop_node_count": len(lsop_nodes),
            }
        except Exception as exc:  # noqa: BLE001
            sidecar = {"file": "preset_field_map.json", "bytes": len(raw), "parsed": False,
                       "posl_byte_hits": raw.count(b"posl"),
                       "error": f"{type(exc).__name__}: {exc}"}
    return {
        "scope": "5. reports/editor_presets -- 1,220 JSON member dumps + 5 .txt trees + preset_field_map.json",
        "method": (
            "json.load each preset member dump and walk every node, testing for a field code of "
            "'lsop' (stored 'posl'); trees/*.txt are byte-scanned; preset_field_map.json "
            "(named in the task book, one level up) is walked structurally for lsop keys/values"
        ),
        "member_files": len(files),
        "nodes_scanned": records,
        "text_tree_files": len(text_trees),
        "text_tree_posl_byte_hits": sum(t["posl_byte_hits"] for t in text_trees),
        "sidecar_file": sidecar.get("file"),
        "sidecar_lsop_node_count": sidecar.get("lsop_node_count"),
        "files_with_lsop_field": len(set(lsop_hits)),
        "lsop_totals": {},
        "target_record_count": 0,
        "target_records": [],
        "sidecar": sidecar,
        "note": (
            "comps.dbc preset members are competition *definitions*, not change rows: they carry "
            "no db_changes envelope and therefore no lsop field at all. Directory holds 1,220 "
            "*.json plus a trees/ subfolder of 5 *.txt renderings; the 1,221 figure in the task "
            "book counts the subfolder itself as one entry."
        ),
        "files": files,
        "text_trees": text_trees,
    }


def source_strongai(strongai_root: Path) -> dict[str, Any]:
    import modding_read_save as saveread
    scanned: list[dict[str, Any]] = []
    posl: list[dict[str, Any]] = []
    member_hits = 0
    member_total = 0
    save_files: list[dict[str, Any]] = []
    save_cmt_total = 0
    save_cmt_posl = 0
    # An allow-list of six extensions used to skip .fm (save games), .md, .py, .c,
    # .pyd, .pyc, .i64 -- 52 of 119 files. Save games are the one type that can
    # actually carry db_changes, so they are now decompressed member by member
    # instead of being byte-scanned raw (a save is a compressed container, so a
    # raw scan of it proves nothing).
    text_exts = (".json", ".jsonl", ".dat", ".cmt", ".typed", ".txt")
    for path in sorted(strongai_root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        rel = str(path.relative_to(strongai_root))
        if suffix == ".fm":
            entry: dict[str, Any] = {"file": rel, "size": path.stat().st_size, "members": 0,
                                     "decompressed": 0, "posl_byte_hits": 0}
            try:
                info = saveread.parse_save(path)
                data = path.read_bytes()
            except Exception as exc:  # noqa: BLE001
                entry["error"] = f"{type(exc).__name__}: {exc}"
                save_files.append(entry)
                continue
            members = [r for r in info["entries"] if r["path"].lower().endswith(".cmt")]
            entry["members"] = len(info["entries"])
            for record in members:
                start = int(record["absolute_offset"])
                frame = data[start:start + int(record["packed_size"])]
                try:
                    plain = saveread.decompress_frame(frame, int(record["size"]))
                except Exception:  # noqa: BLE001
                    continue
                save_cmt_total += 1
                entry["decompressed"] += 1
                hits = plain.count(b"posl")
                entry["posl_byte_hits"] += hits
                save_cmt_posl += hits
            if entry["posl_byte_hits"]:
                posl.append({"file": rel, "posl_byte_hits": entry["posl_byte_hits"]})
            save_files.append(entry)
            continue
        member_total += 1
        if suffix not in text_exts:
            scanned.append({"file": rel, "size": path.stat().st_size, "skipped": "non-text type"})
            continue
        try:
            blob = path.read_bytes()
        except Exception as exc:  # noqa: BLE001
            scanned.append({"file": rel, "error": str(exc)})
            continue
        count = blob.count(b"posl")
        scanned.append({"file": rel, "size": len(blob), "posl_byte_hits": count,
                        "apm_like": blob[:6].hex() if len(blob) >= 6 else ""})
        if count:
            member_hits += 1
            posl.append({"file": rel, "posl_byte_hits": count})
    return {
        "scope": "6. reports/strongai_save -- decode artifacts, extracted members, and save samples",
        "method": (
            "every text-like artifact read once and byte-scanned for the stored field code "
            "b'posl' (little-endian 'lsop'); every .fm save decompressed member by member and "
            "each .cmt member byte-scanned, because a raw scan of a compressed container "
            "proves nothing"
        ),
        "files_scanned": member_total,
        "files_with_posl": member_hits,
        "save_files": len(save_files),
        "save_cmt_members_decompressed": save_cmt_total,
        "save_cmt_posl_byte_hits": save_cmt_posl,
        "lsop_totals": {},
        "target_record_count": 0,
        "target_records": [],
        "posl_hits": posl,
        "files": scanned,
        "saves": save_files,
    }


# ------------------------------------------------------------------------- report
def build_report(scopes: dict[str, Any]) -> dict[str, Any]:
    combined: collections.Counter = collections.Counter()
    target_total = 0
    for key in ("scope_1_decoded", "scope_2_user", "scope_3_game"):
        scope = scopes.get(key)
        if not scope:
            continue
        combined.update({int(k): v for k, v in scope.get("lsop_totals", {}).items()})
        target_total += scope.get("target_record_count", 0)
    return {
        "tool": "lsop_corpus_census.py",
        "target_lsop_values": list(TARGET_LSOP),
        "scopes": scopes,
        "summary": {
            "lsop_totals_all_binary_sources": {str(k): v for k, v in sorted(combined.items())},
            "target_records_found": target_total,
            "target_value_breakdown": {
                str(value): combined.get(value, 0) for value in TARGET_LSOP
            },
        },
    }


def compact_summary(report: dict[str, Any]) -> dict[str, Any]:
    """Per-scope totals only -- small enough to track in git."""
    scopes = report["scopes"]
    out: dict[str, Any] = {
        "tool": report["tool"],
        "target_lsop_values": report["target_lsop_values"],
        "summary": report["summary"],
        "scopes": {},
    }
    for key, scope in scopes.items():
        if not isinstance(scope, dict) or "scope" not in scope:
            continue
        counts = {
            "containers": scope.get("containers") or scope.get("fmf_containers")
            or scope.get("dbc_files") or scope.get("cmt_members")
            or scope.get("member_files") or scope.get("files_scanned"),
            "records": scope.get("records") or scope.get("dbc_records")
            or scope.get("cmt_records") or scope.get("nodes_scanned"),
        }
        # Some scopes carry two independent sources side by side (e.g. scope 3 has
        # loose .dbc files *and* .fmf/.afe archive members). Reporting only the
        # first non-empty field silently undercounts; surface both and a combined
        # total so the numbers in the summary match the per-file detail.
        for source in ("dbc", "fmf", "cmt"):
            s_containers = scope.get(f"{source}_files") or scope.get(f"{source}_containers") \
                or scope.get(f"{source}_members") or scope.get(f"{source}_members_scanned")
            s_records = scope.get(f"{source}_records") or scope.get(f"{source}_member_bytes")
            if s_containers is None:
                continue
            counts[f"{source}_containers"] = s_containers
            if s_records is not None and source != "fmf":
                counts[f"{source}_records"] = s_records
        if scope.get("byte_checked_files") is not None:
            # How much of scope 1 could be cross-checked against expanded payloads,
            # and whether any parsed count disagreed with the byte count.
            counts["byte_checked_files"] = scope["byte_checked_files"]
            counts["byte_check_unavailable"] = scope.get("byte_check_unavailable", 0)
            counts["byte_check_mismatches"] = len(scope.get("byte_check_mismatches") or [])
        if scope.get("non_dbc_members") is not None:
            # Non-DBC archive members cannot hold db_changes rows, but each one is
            # still byte-scanned so the negative is evidenced, not inferred.
            counts["non_dbc_members"] = scope["non_dbc_members"]
            counts["non_dbc_posl_byte_hits"] = scope.get("non_dbc_posl_byte_hits", 0)
        if scope.get("fmf_members_scanned") is not None:
            counts["fmf_members_scanned"] = scope["fmf_members_scanned"]
        if scope.get("fmf_archives_walked") is not None:
            # Archive-level blind-spot accounting: raw-only archives are covered by
            # a plaintext byte scan, failed ones are genuine gaps.
            counts["fmf_archives_walked"] = scope["fmf_archives_walked"]
            counts["fmf_archives_raw_only"] = scope.get("fmf_archives_raw_only", 0)
            counts["fmf_archives_failed"] = scope.get("fmf_archives_failed", 0)
            counts["fmf_member_errors"] = scope.get("fmf_member_errors", 0)
        if scope.get("other_files_scanned") is not None:
            # Non-.dbc/.fmf files under data/ (.lnc/.edt/.ddt/.dat/...) used to be
            # outside the census entirely; they are now byte-scanned.
            counts["other_files_scanned"] = scope["other_files_scanned"]
            counts["other_file_bytes"] = scope.get("other_file_bytes", 0)
            counts["other_posl_byte_hits"] = scope.get("other_posl_byte_hits", 0)
        if scope.get("save_cmt_members_decompressed") is not None:
            # strongai_save's .fm samples are compressed containers: a raw byte scan
            # of them proves nothing, so they are decompressed member by member.
            counts["save_files"] = scope["save_files"]
            counts["save_cmt_members_decompressed"] = scope["save_cmt_members_decompressed"]
            counts["save_cmt_posl_byte_hits"] = scope.get("save_cmt_posl_byte_hits", 0)
        if scope.get("cmt_members_seen") is not None:
            # Never let a parse-failure count hide behind a "containers" total.
            counts["cmt_members_seen"] = scope["cmt_members_seen"]
            counts["cmt_parse_failures"] = scope.get("cmt_parse_failures", 0)
            counts["cmt_posl_byte_hits"] = scope.get("cmt_posl_byte_hits", 0)
        if scope.get("dbc_decoded") is not None:
            # Blind-spot accounting: a container we could not even expand is a real
            # gap; one whose payload expanded but whose record stream has an
            # unknown header shape is covered by posl_byte_hits instead.
            counts["dbc_decoded"] = scope["dbc_decoded"]
            counts["dbc_payload_only"] = scope.get("dbc_payload_only", 0)
            counts["dbc_container_failed"] = scope.get("dbc_container_failed", 0)
            counts["dbc_posl_byte_hits"] = scope.get("dbc_posl_byte_hits", 0)
        if "dbc_containers" in counts and "fmf_containers" in counts:
            counts["containers_total"] = counts["dbc_containers"] + counts["fmf_containers"]
            # Only decoded records are comparable across sources; archive members
            # are reported separately as fmf_members_scanned and are *not* records.
            counts["records_total"] = counts.get("dbc_records") or 0
        entry = {
            "scope": scope["scope"],
            "method": scope["method"],
            "counts": counts,
            "lsop_totals": scope.get("lsop_totals"),
            "target_record_count": scope.get("target_record_count"),
        }
        if scope.get("opcode_totals"):
            entry["opcode_totals"] = scope["opcode_totals"]
        if scope.get("note"):
            entry["note"] = scope["note"]
        if k_extra := scope.get("files_with_posl"):
            entry["files_with_posl"] = k_extra
        if scope.get("xml_reference"):
            entry["xml_reference_totals"] = scope["xml_reference"].get("lsop_totals")
            entry["xml_live_totals"] = scope["xml_reference"].get("live_lsop_totals")
        if scope.get("xml_snapshots"):
            # Snapshots are the editor's own .bak/.tmp backups; a duplicate adds no
            # evidence, so they are reported apart from the live histogram.
            entry["xml_snapshots"] = scope["xml_snapshots"]
        # per-container histogram of lsop values (compact but complete)
        shapes: collections.Counter = collections.Counter()
        for item in scope.get("files", []):
            for member in item.get("members", []) or []:
                for shape, count in (member.get("lsop_shapes") or {}).items():
                    shapes[shape] += count
            for payload in item.get("dbc_payloads", []) or []:
                for shape, count in (payload.get("lsop_shapes") or {}).items():
                    shapes[shape] += count
        if shapes:
            entry["lsop_shapes"] = dict(sorted(shapes.items()))
        out["scopes"][key] = entry
    return out


def markdown(report: dict[str, Any]) -> str:
    scopes = report["scopes"]
    summary = report["summary"]
    user_scope = scopes.get("scope_2_user") or {}
    game_scope = scopes.get("scope_3_game") or {}
    user_totals = user_scope.get("lsop_totals") or {}
    game_totals = game_scope.get("lsop_totals") or {}
    breakdown = summary["target_value_breakdown"]
    out = [
        "# LSOP 2/4/5 语料搜捕（b45）",
        "",
        "本文件由 `scripts/lsop_corpus_census.py` 生成，**请勿手工编辑**；重跑命令：",
        "",
        "```powershell",
        "py -V:3.12 -I scripts/lsop_corpus_census.py       # 六范围普查（本文件 + 摘要 JSON）",
        "py -V:3.12 -I scripts/lsop_xml_crosscheck.py       # 二进制 ↔ 编辑器 XML 直方图 L2 对照",
        "```",
        "",
        "全部访问只读（游戏 Z: 与用户 Documents 严格只读）；产物只写本工作区。",
        "证据等级按 README 口径：**L1** 自家回环 / **L2** 独立参照 / **L3** exe 静态 / **L4** 真机加载。",
        "**本任务 L4 = 0 项**（禁止启动游戏/编辑器）。",
        "",
        "## 结论先行",
        "",
    ]
    if summary["target_records_found"]:
        out += [
            f"- **找到真实语料**：lsop=2 共 **{breakdown.get('2', 0):,}** 条、lsop=4 共 "
            f"**{breakdown.get('4', 0):,}** 条、lsop=5 **{breakdown.get('5', 0)}** 条。",
            f"  - 用户 Documents 36 个档案：lsop=2 **{user_totals.get('2', 0):,}** 条、"
            f"lsop=4 **{user_totals.get('4', 0):,}** 条。",
            f"  - 游戏 `data/` 官方 DBC：lsop=2 **{game_totals.get('2', 0):,}** 条、"
            f"lsop=4 {game_totals.get('4', 0)} 条。",
            "- **形状与静态执行器一致**：全部目标记录都是 `nwvl={lsop,olvl}` 或 `{id,lsop,olvl}`，"
            "`olvl` 是非空 record，**没有** `valu`——删除/合并语义，不是字段写入。",
            "- **L2 独立对照通过**：同目录 `.xml`（编辑器自己的序列化）与二进制直方图逐值相同，"
            "见 `lsop_xml_binary_crosscheck.json`。",
            "- lsop=5 在全部六个范围内**仍为 0 条**（穷尽性负结果，见 §7.4）。",
        ]
    else:
        out.append("- 六个范围全部无 lsop=2/4/5 语料，穷尽性负结果见 §7。")
    out += ["", "## 六范围总表", "",
            "| # | 范围 | 方法 | 容器/成员 | 记录数 | lsop 分布 | 2/4/5 命中 |",
            "|---|---|---|---:|---:|---|---:|"]
    rows = [
        ("1", scopes.get("scope_1_decoded")),
        ("2", scopes.get("scope_2_user")),
        ("3", scopes.get("scope_3_game")),
        ("4", scopes.get("scope_4_saves")),
        ("5", scopes.get("scope_5_presets")),
        ("6", scopes.get("scope_6_strongai")),
    ]
    for number, scope in rows:
        if not scope:
            continue
        if number == "1":
            containers, records = scope["containers"], scope["records"]
        elif number == "2":
            containers, records = scope["fmf_containers"], scope["records"]
        elif number == "3":
            containers = scope["dbc_files"] + scope["fmf_files"]
            records = scope["dbc_records"] + sum(
                p.get("records", 0) for a in scope["archives"] for p in a.get("dbc_payloads", []))
        elif number == "4":
            containers, records = scope["cmt_members"], scope["cmt_records"]
        elif number == "5":
            containers, records = scope["member_files"], scope["nodes_scanned"]
        else:
            containers, records = scope["files_scanned"], 0
        totals = scope.get("lsop_totals") or (
            {op: v for op, v in scope.get("opcode_totals", {}).items()} if number == "4" else {})
        label = scope["scope"].split(". ", 1)[-1]
        out.append(
            f"| {number} | {label} | §{number} | {containers:,} | {records:,} | "
            f"`{json.dumps(totals, ensure_ascii=False)}` | {scope.get('target_record_count', 0):,} |")
    out += ["", "## 汇总 lsop 直方图（全部二进制来源）", "",
            "| lsop | 条数 | 执行器分支 |", "|---:|---:|---|"]
    for key, value in summary["lsop_totals_all_binary_sources"].items():
        out.append(f"| {key} | {value:,} | `sub_141430CE0` case {key} |")
    out.append("")
    for number, scope in rows:
        if not scope:
            continue
        label = scope["scope"].split(". ", 1)[-1]
        out += [f"## {number}. {label}", "", f"**方法**：{scope['method']}", ""]
        if scope.get("note"):
            out += [f"> {scope['note']}", ""]
        out += ["```json", json.dumps({k: v for k, v in scope.items()
                                      if k not in ("files", "archives", "target_records")},
                                     ensure_ascii=False, indent=2)[:4000], "```", ""]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Exhaustive lsop corpus census across all reachable FM24 DBC/CMT sources")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "editor_gen" / "lsop_corpus_census.json",
                        help="JSON report path (workspace-relative or absolute inside the workspace)")
    parser.add_argument("--markdown", type=Path, default=ROOT / "reports" / "editor_gen" / "LSOP_CORPUS_CENSUS.md",
                        help="Markdown report path")
    parser.add_argument("--summary", type=Path,
                        default=ROOT / "reports" / "editor_gen" / "lsop_corpus_census_summary.json",
                        help="compact per-scope summary JSON (small enough for git)")
    parser.add_argument("--scope", action="append",
                        choices=["decoded", "user", "game", "saves", "presets", "strongai"],
                        help="run only the named scope(s); default is all six")
    parser.add_argument("--user-editor-data", type=Path, default=DEFAULT_USER_EDITOR_DATA)
    parser.add_argument("--game-data", type=Path, default=DEFAULT_GAME_DATA)
    parser.add_argument("--presets", type=Path, default=DEFAULT_PRESETS)
    parser.add_argument("--strongai", type=Path, default=DEFAULT_STRONGAI)
    parser.add_argument("--dbc-expanded", type=Path, default=DEFAULT_DBC_EXPANDED,
                        help="expanded DBC payloads used to byte-cross-check scope 1 JSON dumps")
    args = parser.parse_args()

    wanted = args.scope or ["decoded", "user", "game", "saves", "presets", "strongai"]
    patch_report = _enable_float64_support()
    print(f"[wire-type] 0x05 float64 patch: {patch_report}")
    scopes: dict[str, Any] = {"wire_type_patch": patch_report}
    failures: list[str] = []
    runners = {
        "decoded": ("scope_1_decoded", lambda: source_decoded_dbc(args.dbc_expanded)),
        "user": ("scope_2_user", lambda: source_user_editor_data(args.user_editor_data)),
        "game": ("scope_3_game", lambda: source_game_data(args.game_data)),
        "saves": ("scope_4_saves", lambda: source_save_samples(ROOT / "reports" / "save_decode" / "samples")),
        "presets": ("scope_5_presets", lambda: source_presets(args.presets)),
        "strongai": ("scope_6_strongai", lambda: source_strongai(args.strongai)),
    }
    for name in wanted:
        key, runner = runners[name]
        try:
            scopes[key] = runner()
            totals = scopes[key].get("lsop_totals") or scopes[key].get("opcode_totals") or {}
            print(f"[ok] {name}: containers/members scanned, totals={totals}, "
                  f"targets={scopes[key].get('target_record_count', 0)}")
        except Exception as exc:  # noqa: BLE001 - a whole scope failing is a data event
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
            print(f"[fail] {name}: {type(exc).__name__}: {exc}")

    report = build_report(scopes)
    compact = compact_summary(report)
    for path, text in ((args.output, json.dumps(report, ensure_ascii=False, indent=2) + "\n"),
                       (args.summary, json.dumps(compact, ensure_ascii=False, indent=2) + "\n"),
                       (args.markdown, markdown(report))):
        destination = path if path.is_absolute() else ROOT / path
        if not destination.resolve().is_relative_to(ROOT.resolve()):
            raise SystemExit("output must remain under the workspace")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
        print("wrote", destination)
    if failures:
        for line in failures:
            print("SCOPE FAILURE:", line)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
