#!/usr/bin/env python3
"""Lossless offline codec for the observed FM27 .tac/.stra wire envelopes.

The TAC payload is exposed as D\0-delimited records with every payload byte
represented as an explicit u8 atom. This is deliberately not presented as a
semantic player/role schema: those meanings are not established by the files.
STRA has a length-prefixed ASCII label trailer and an explicit u8 preamble.
"""
from __future__ import annotations

import struct

TAC_MAGIC = b"\x03\x01cat."
STRA_MAGIC = b"\x03\x01rts."
RECORD_MARKER = b"D\x00"


class TacFormatError(ValueError):
    """Raised for unsupported or malformed TAC/STRA wire data."""


def _u8s(data: bytes) -> list[int]:
    return list(data)


def _bytes(values, label: str) -> bytes:
    if not isinstance(values, list) or any(type(x) is not int or not 0 <= x <= 255 for x in values):
        raise TacFormatError(f"{label} must be a list of u8 integers")
    return bytes(values)


def _decode_tac(data: bytes) -> dict:
    if not data.startswith(TAC_MAGIC):
        raise TacFormatError("not an observed 03 01 cat. TAC stream")
    # All 90 observed TACs have a 9-byte fixed prologue followed by D\0
    # record markers. No byte is discarded: every inter-marker byte is a u8.
    starts = []
    pos = 0
    while True:
        pos = data.find(RECORD_MARKER, pos)
        if pos < 0:
            break
        starts.append(pos)
        pos += len(RECORD_MARKER)
    if not starts or starts[0] != 9:
        raise TacFormatError("TAC record stream does not begin at observed offset 0x9")
    records = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(data)
        if end < start + 2:
            raise TacFormatError(f"empty/overlapping TAC record at 0x{start:x}")
        records.append({"payload_u8": _u8s(data[start + 2:end])})
    return {"format": "tac", "prologue_u8": _u8s(data[:9]), "records": records}


def _decode_stra(data: bytes) -> dict:
    if not data.startswith(STRA_MAGIC):
        raise TacFormatError("not an observed 03 01 rts. STRA stream")
    # In the observed STRA family, FF + u32le byte length + ASCII label +
    # four-byte trailer closes the stream. Preserve the prefix bytewise.
    marks = [i for i, b in enumerate(data) if b == 0xFF]
    if len(marks) != 1:
        raise TacFormatError(f"expected one STRA 0xff trailer marker, found {len(marks)}")
    mark = marks[0]
    if mark < len(STRA_MAGIC) or mark + 5 > len(data):
        raise TacFormatError("truncated STRA trailer")
    size = struct.unpack_from("<I", data, mark + 1)[0]
    text_start = mark + 5
    text_end = text_start + size
    if text_end + 4 != len(data):
        raise TacFormatError("STRA trailer length does not close the file")
    try:
        text = data[text_start:text_end].decode("ascii")
    except UnicodeDecodeError as exc:
        raise TacFormatError("STRA trailer label is not ASCII") from exc
    return {
        "format": "stra",
        "signature_hex": STRA_MAGIC.hex(),
        "preamble_u8": _u8s(data[len(STRA_MAGIC):mark]),
        "trailer": {
            "marker_u8": 0xFF,
            "length_u32le": size,
            "label_ascii": text,
            "fourcc_hex": data[text_end:].hex(),
        },
    }


def decode_tac(data: bytes) -> dict:
    """Decode a .tac or .stra resource into a fully byte-accounted AST."""
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")
    if data.startswith(TAC_MAGIC):
        return _decode_tac(data)
    if data.startswith(STRA_MAGIC):
        return _decode_stra(data)
    raise TacFormatError("unknown TAC/STRA signature")


def decode_stra(data: bytes) -> dict:
    """Decode a .stra resource (alias kept explicit for callers)."""
    ast = _decode_stra(data)
    return ast


def encode_tac(ast: dict) -> bytes:
    """Encode an AST returned by :func:`decode_tac` without normalization."""
    if not isinstance(ast, dict):
        raise TypeError("ast must be a dict")
    if ast.get("format") == "tac":
        prologue = _bytes(ast.get("prologue_u8"), "prologue_u8")
        if len(prologue) != 9 or not prologue.startswith(TAC_MAGIC):
            raise TacFormatError("TAC prologue must be the observed 9-byte prefix")
        records = ast.get("records")
        if not isinstance(records, list) or not records:
            raise TacFormatError("TAC records must be a non-empty list")
        out = bytearray(prologue)
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                raise TacFormatError(f"TAC record {index} must be a dict")
            out.extend(RECORD_MARKER)
            out.extend(_bytes(record.get("payload_u8"), f"records[{index}].payload_u8"))
        return bytes(out)
    if ast.get("format") == "stra":
        if ast.get("signature_hex") != STRA_MAGIC.hex():
            raise TacFormatError("invalid STRA signature")
        preamble = _bytes(ast.get("preamble_u8"), "preamble_u8")
        trailer = ast.get("trailer")
        if not isinstance(trailer, dict) or trailer.get("marker_u8") != 0xFF:
            raise TacFormatError("invalid STRA trailer")
        text = trailer.get("label_ascii")
        if not isinstance(text, str):
            raise TacFormatError("STRA label_ascii must be text")
        try:
            encoded = text.encode("ascii")
        except UnicodeEncodeError as exc:
            raise TacFormatError("STRA label_ascii must be ASCII") from exc
        size = trailer.get("length_u32le")
        if type(size) is not int or size != len(encoded):
            raise TacFormatError("STRA length_u32le does not match the label")
        try:
            fourcc = bytes.fromhex(trailer.get("fourcc_hex", ""))
        except ValueError as exc:
            raise TacFormatError("invalid STRA fourcc_hex") from exc
        if len(fourcc) != 4:
            raise TacFormatError("STRA fourcc must be four bytes")
        return STRA_MAGIC + preamble + b"\xff" + struct.pack("<I", size) + encoded + fourcc
    raise TacFormatError("AST format must be 'tac' or 'stra'")


def encode_stra(ast: dict) -> bytes:
    """Encode a STRA AST."""
    if ast.get("format") != "stra":
        raise TacFormatError("AST format must be 'stra'")
    return encode_tac(ast)
