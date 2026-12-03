"""Offline structural reader for FM27 sianim AMD/CAT assets.

Only byte-level structures supported by repeatable observations are assigned
field names. Unknown CAT internals and ambiguous AMD payload semantics remain
opaque by design.
"""
from __future__ import annotations

import math
import struct
from collections import Counter
from typing import Any


AMD_HEADER_SIZE = 3
AMD_RECORD_SIZE = 11
AMD_TRAILER_SIZE = 6
CAT_HEADER_SIZE = 8
CAT_MAGIC = b"CAT\x00"
CAT_VERSION = 0x26

# The path catalog at the end of pack.cat contains only these top-level roots.
_PATH_PREFIXES = (b"STABcutscene/", b"cutscene/", b"female/", b"male/", b"game/")


class SianimFormatError(ValueError):
    """Raised when a byte sequence contradicts a supported structural rule."""


def _u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def parse_amd(data: bytes, filename: str = "") -> dict[str, Any]:
    """Parse the observed AMD table and report the remaining payload verbatim.

    AMD row fields are exposed as raw ``start``, ``end``, ``tag`` and
    ``flags`` because their application-level meanings are not established.
    A too-short 5-byte file is returned as a short/opaque variant rather than
    misinterpreting its bytes as an enormous row count.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    raw = bytes(data)
    result: dict[str, Any] = {
        "filename": filename,
        "file_size": len(raw),
        "byte0": raw[0] if raw else None,
        "byte0_hex": f"{raw[0]:02x}" if raw else None,
        "header_hex": raw[:min(16, len(raw))].hex(" "),
        "status": "unrecognized_or_short",
        "candidate_count_u16_at_1": _u16(raw, 1) if len(raw) >= 3 else None,
        "table_offset": AMD_HEADER_SIZE,
        "record_size": AMD_RECORD_SIZE,
        "records": [],
    }
    if len(raw) < AMD_HEADER_SIZE:
        return result

    count = _u16(raw, 1)
    table_end = AMD_HEADER_SIZE + count * AMD_RECORD_SIZE
    result["candidate_table_count"] = count
    result["table_end"] = table_end
    required_end = table_end + AMD_TRAILER_SIZE
    if required_end > len(raw):
        # The 5-byte locomotion.amd is not structurally long enough to contain
        # a table. Its apparent u16 value is therefore not treated as a count.
        result["status"] = "short_opaque_stub"
        result["required_size_for_candidate_table"] = required_end
        return result

    rows: list[dict[str, int]] = []
    for index in range(count):
        off = AMD_HEADER_SIZE + index * AMD_RECORD_SIZE
        start, end, tag, flags = struct.unpack_from("<IIHB", raw, off)
        if start > end:
            raise SianimFormatError(
                f"{filename}: AMD row {index} has reversed range {start}>{end}"
            )
        rows.append({
            "index": index,
            "file_offset": off,
            "start": start,
            "end": end,
            "tag": tag,
            "flags": flags,
        })

    echoed_count = _u16(raw, table_end)
    scalar = struct.unpack_from("<f", raw, table_end + 2)[0]
    payload_offset = table_end + AMD_TRAILER_SIZE
    payload = raw[payload_offset:]
    full_f32_count = len(payload) // 4
    finite_count = nan_count = inf_count = 0
    finite_min = math.inf
    finite_max = -math.inf
    # Decode as a projection for counts only; values are not claimed to be
    # semantic floats. Struct.iter_unpack avoids an additional giant tuple.
    for (value,) in struct.iter_unpack("<f", payload[:full_f32_count * 4]):
        if math.isnan(value):
            nan_count += 1
        elif math.isinf(value):
            inf_count += 1
        else:
            finite_count += 1
            finite_min = min(finite_min, value)
            finite_max = max(finite_max, value)

    starts = [r["start"] for r in rows]
    ends = [r["end"] for r in rows]
    tags = Counter(r["tag"] for r in rows)
    result.update({
        "status": "parsed",
        "candidate_table_count": count,
        "echoed_count_offset": table_end,
        "echoed_count": echoed_count,
        "echo_matches_table_count": echoed_count == count,
        "trailing_f32_offset": table_end + 2,
        "trailing_f32": scalar,
        "payload_offset": payload_offset,
        "payload_size": len(payload),
        "payload_f32_word_count": full_f32_count,
        "payload_non_f32_tail_bytes": len(payload) % 4,
        "payload_f32_projection": {
            "finite_count": finite_count,
            "nan_count": nan_count,
            "infinity_count": inf_count,
            "finite_min": finite_min if finite_count else None,
            "finite_max": finite_max if finite_count else None,
        },
        "row_summary": {
            "count": len(rows),
            "start_min": min(starts) if starts else None,
            "start_max": max(starts) if starts else None,
            "end_min": min(ends) if ends else None,
            "end_max": max(ends) if ends else None,
            "sum_end_minus_start": sum(r["end"] - r["start"] for r in rows),
            "start_order_breaks": sum(starts[i] > starts[i + 1] for i in range(len(starts) - 1)),
            "tag_counts": {str(k): tags[k] for k in sorted(tags)},
            "flag_counts": {str(k): v for k, v in sorted(Counter(r["flags"] for r in rows).items())},
        },
        "records": rows,
    })
    return result


def _valid_path_token(token: bytes) -> bool:
    if not token or b"/" not in token or len(token) < 12:
        return False
    if any(byte < 0x20 or byte > 0x7e for byte in token):
        return False
    return token.startswith(_PATH_PREFIXES)


def find_path_catalog(data: bytes) -> dict[str, Any] | None:
    """Find a contiguous NUL-delimited path list with known sianim roots.

    This intentionally accepts only full printable path tokens beginning at
    one of the observed roots, avoiding false positives from packed bytes that
    merely happen to be printable.
    """
    raw = bytes(data)
    candidates: list[tuple[int, int, bytes]] = []
    for prefix in _PATH_PREFIXES:
        pos = 0
        while True:
            start = raw.find(prefix, pos)
            if start < 0:
                break
            pos = start + 1
            if start and raw[start - 1] != 0:
                continue
            end = raw.find(b"\x00", start)
            if end < 0:
                continue
            token = raw[start:end]
            if _valid_path_token(token):
                candidates.append((start, end, token))
    if not candidates:
        return None
    candidates.sort()

    # Keep only the longest contiguous NUL-separated run of valid path names.
    best: list[tuple[int, int, bytes]] = []
    run: list[tuple[int, int, bytes]] = []
    for item in candidates:
        if run and item[0] != run[-1][1] + 1:
            if len(run) > len(best):
                best = run
            run = []
        # Duplicate candidates can be generated only if prefixes overlap; do
        # not allow them to corrupt the run.
        if run and item[0] == run[-1][0]:
            continue
        run.append(item)
    if len(run) > len(best):
        best = run
    if not best:
        return None

    names = [token.decode("ascii") for _, _, token in best]
    roots = Counter(name.split("/", 1)[0] for name in names)
    return {
        "byte_start": best[0][0],
        "byte_end_exclusive": best[-1][1] + 1,
        "name_count": len(names),
        "duplicate_name_count": len(names) - len(set(names)),
        "byte_length_including_nuls": best[-1][1] + 1 - best[0][0],
        "root_counts": {key: roots[key] for key in sorted(roots)},
        "names": names,
    }


def parse_cat(data: bytes, filename: str = "") -> dict[str, Any]:
    """Parse the CAT file header and any confidently recognized path list."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    raw = bytes(data)
    result: dict[str, Any] = {
        "filename": filename,
        "file_size": len(raw),
        "magic_hex": raw[:4].hex(" "),
        "magic_matches_CAT_NUL": raw[:4] == CAT_MAGIC,
        "status": "short_or_unrecognized",
        "version": None,
        "body_offset": CAT_HEADER_SIZE if len(raw) >= CAT_HEADER_SIZE else None,
        "body_size": max(0, len(raw) - CAT_HEADER_SIZE),
        "decoded_clip_count": None,
        "entry_table": None,
    }
    if len(raw) >= CAT_HEADER_SIZE and raw[:4] == CAT_MAGIC:
        result["status"] = "header_parsed_body_opaque"
        result["version"] = _u32(raw, 4)
        catalog = find_path_catalog(raw)
        result["path_catalog"] = catalog
        if catalog and catalog["byte_end_exclusive"] + 4 == len(raw):
            trailer_offset = catalog["byte_end_exclusive"]
            result["path_catalog_trailer"] = {
                "offset": trailer_offset,
                "u32_le": _u32(raw, trailer_offset),
                "distance_from_name_block_bytes": _u32(raw, trailer_offset) - catalog["byte_length_including_nuls"],
            }
    return result
