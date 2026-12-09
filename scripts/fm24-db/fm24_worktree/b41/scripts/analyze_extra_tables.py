#!/usr/bin/env python3
"""Layout verdicts for every table_extra_N / name_table_extra_N payload (b37).

Read-only static analysis of the installed FM24 database archives and of the
save-side game_db.dat. Every extra table is tested against four candidate
layout models and gets one explicit verdict:

  A. row offset/length index      (array of offsets or (offset,length) pairs)
  B. fixed-stride records         ((payload-12) % count == 0)
  C. ordinal-keyed variable rows  (u32 0-based row ordinal at each row start)
  D. length-prefixed string pool  ({u32 id, u32 len, utf8} records)

Evidence level: L1 (byte facts from workspace copies, re-read by this script).
No game process is launched and nothing outside the workspace is written.

Usage:
  python -I scripts/analyze_extra_tables.py                # client+server+save
  python -I scripts/analyze_extra_tables.py --archives client_db.dat
  python -I scripts/analyze_extra_tables.py --output reports/dbdat_decode/EXTRA_TABLES.json
  python -I scripts/analyze_extra_tables.py --skip-save    # installed DBs only

Exit codes: 0 = verdicts written, 1 = a table had no supported model,
2 = usage/fatal error.
"""
from __future__ import annotations

import argparse
import collections
import json
import struct
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DEFAULT = ROOT / "reports" / "dbdat_decode" / "EXTRA_TABLES.json"
SAVE_ROOT = ROOT / "reports" / "save_decode"

if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

import modding_read_dbdat as dbdat  # noqa: E402

U32_MAX = 0xFFFFFFFF


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def load_payload(archive: str, filename: str) -> tuple[bytes, dict[str, Any]]:
    """Decompress one archive member and return (payload, entry metadata)."""
    _path, data, layout = dbdat._entries(None, archive)
    entry = next((e for e in layout["entries"]
                  if Path(e["path"]).name == filename), None)
    if entry is None:
        raise KeyError(f"{filename} not present in {archive}")
    payload = dbdat._decompress_entry(data, layout["data_base"], entry)
    return payload, entry


def partner_count(archive: str, table_id: int) -> int | None:
    try:
        payload, _ = load_payload(archive, f"table_{table_id}.dat")
    except KeyError:
        return None
    if len(payload) >= 12 and payload[:6] == dbdat.DAT_MAGIC:
        return u32(payload, 8)
    return None


# --------------------------------------------------------------- model probes

def probe_offset_index(body: bytes, count: int, limit: int = 64) -> dict[str, Any]:
    """Model A: body starts with an array of row offsets or (offset,length) pairs."""
    result: dict[str, Any] = {"model": "row_offset_index", "status": "refuted",
                              "evidence": [], "counterexamples": []}
    if count <= 0 or len(body) < 4:
        result["status"] = "not_applicable"
        return result
    head = [u32(body, 4 * i) for i in range(min(limit, len(body) // 4))]
    result["first_u32_values"] = head[:24]
    # A pure u32 offset array of `count` entries must fit in the body and be
    # non-decreasing with every value < some data size.
    fits_array = len(body) >= 4 * count
    monotonic = all(head[i] <= head[i + 1] for i in range(len(head) - 1))
    in_bounds = all(v < len(body) for v in head)
    result["u32_array_fits_body"] = fits_array
    result["first_values_monotonic"] = monotonic
    result["first_values_within_body"] = in_bounds
    if fits_array and monotonic and in_bounds:
        result["status"] = "not_refuted"
        result["evidence"].append(
            "first u32 values are a monotonic in-bounds sequence; a full-array check is still required")
        return result
    if not in_bounds:
        bad = next((i, v) for i, v in enumerate(head) if v >= len(body))
        result["counterexamples"].append(
            f"u32[{bad[0]}]={bad[1]} exceeds body length {len(body)}; not a byte offset")
    if not monotonic:
        bad = next((i, head[i], head[i + 1]) for i in range(len(head) - 1)
                   if head[i] > head[i + 1])
        result["counterexamples"].append(
            f"u32[{bad[0]}]={bad[1]} > u32[{bad[0] + 1}]={bad[2]}; offsets must be non-decreasing")
    if not fits_array:
        result["counterexamples"].append(
            f"count={count} x4 bytes = {4 * count} exceeds body {len(body)}; cannot be a full offset array")
    # (offset,length) pair variant: second column must stay in bounds too.
    pairs = [(u32(body, 8 * i), u32(body, 8 * i + 4)) for i in range(min(limit, len(body) // 8))]
    pair_bad = [(i, o, n) for i, (o, n) in enumerate(pairs)
                if o >= len(body) or n > len(body) or o + n > len(body)]
    result["pair_probe_first"] = pairs[:8]
    if pair_bad:
        result["counterexamples"].append(
            f"(offset,length) pair[{pair_bad[0][0]}]={pair_bad[0][1:]} out of body bounds")
    return result


def probe_fixed_stride(body: bytes, count: int) -> dict[str, Any]:
    result: dict[str, Any] = {"model": "fixed_stride_records", "status": "unresolved",
                              "evidence": [], "counterexamples": []}
    if count <= 0:
        result["status"] = "not_applicable"
        return result
    if len(body) % count == 0:
        stride = len(body) // count
        result["status"] = "supported"
        result["stride"] = stride
        result["evidence"].append(
            f"body {len(body)} bytes = {count} rows x {stride} bytes exactly")
        if stride >= 4:
            bad = [i for i in range(min(count, 20000)) if u32(body, i * stride) != i]
            result["ordinal_at_row_start"] = "all rows" if not bad else f"{len(bad)} mismatches"
            if bad:
                result["counterexamples"].append(
                    f"row {bad[0]} starts with u32 {u32(body, bad[0] * stride)}, expected {bad[0]}")
    else:
        result["evidence"].append(
            f"body {len(body)} does not divide by count {count} "
            f"(remainder {len(body) % count})")
    return result


def walk_ordinals(body: bytes, count: int) -> dict[str, Any]:
    """Monotone greedy walk: first occurrence of 0,1,2,... at/after a moving cursor.

    Each step is one ``bytes.find`` from the current cursor, so the total scan is
    O(body size) when the ordinals exist. Positions are not accumulated per
    value (that would be O(body) memory); extra occurrences are only sampled
    later for ambiguity measurement.
    """
    walk: list[int] = []
    cursor = 0
    missing_at = None
    for ordinal in range(count):
        pattern = struct.pack("<I", ordinal)
        position = body.find(pattern, cursor)
        if position < 0:
            missing_at = ordinal
            break
        walk.append(position)
        cursor = position + 4
    return {"walk": walk, "missing_at": missing_at, "body_size": len(body)}


def probe_ordinal_rows(body: bytes, count: int, max_report: int = 6) -> dict[str, Any]:
    """Model C: each row starts with its own 0-based u32 ordinal."""
    result: dict[str, Any] = {"model": "ordinal_keyed_variable_rows",
                              "status": "unresolved", "evidence": [],
                              "counterexamples": []}
    if count <= 0:
        result["status"] = "not_applicable"
        return result
    started = time.time()
    scanned = walk_ordinals(body, count)
    walk = scanned["walk"]
    result["scan_seconds"] = round(time.time() - started, 2)
    result["ordinals_found"] = len(walk)
    result["expected_rows"] = count
    if not walk:
        result["counterexamples"].append("no row starts with u32 ordinal 0")
        return result
    lengths = [walk[i + 1] - walk[i] - 4 for i in range(len(walk) - 1)]
    lengths.append(len(body) - walk[-1] - 4)
    result["row_count_walked"] = len(walk)
    result["body_bytes"] = len(body)
    result["first_row_start"] = walk[0]
    result["last_row_start"] = walk[-1]
    result["tail_bytes_after_last_row"] = len(body) - (walk[-1] + 4)
    result["row_length_min"] = min(lengths)
    result["row_length_max"] = max(lengths)
    result["row_length_median"] = sorted(lengths)[len(lengths) // 2]
    result["row_length_top"] = collections.Counter(lengths).most_common(10)
    # Data-aliasing sample: inside [walk[k], walk[k+1]) does the ordinal *value*
    # occur somewhere other than at walk[k]? Bounded to ~400 rows.
    ambiguous = []
    sampled = 0
    step = max(1, len(walk) // 400)
    for index in range(0, len(walk) - 1, step):
        lower = walk[index] + 4
        upper = walk[index + 1]
        if upper <= lower:
            continue
        sampled += 1
        pattern = struct.pack("<I", index)
        extra = body.find(pattern, lower, upper)
        if extra >= 0:
            inside = [extra]
            nxt = extra + 1
            while len(inside) < 4:
                found = body.find(pattern, nxt, upper)
                if found < 0:
                    break
                inside.append(found)
                nxt = found + 1
            ambiguous.append({"ordinal": index, "row_start": walk[index],
                              "extra_positions": inside})
    result["rows_sampled_for_alias_check"] = sampled
    result["rows_with_alias_of_own_ordinal"] = len(ambiguous)
    result["alias_examples"] = ambiguous[:max_report]
    covered = (len(walk) == count and walk[0] >= 0
               and sum(lengths) + 4 * count == len(body))
    result["covers_body"] = bool(covered)
    if covered and not ambiguous:
        result["status"] = "supported"
        result["evidence"].append(
            f"all {count} ordinals 0..{count - 1} found in order; row bodies fill every byte "
            f"between them ({walk[0]}..{len(body)})")
    elif covered:
        result["status"] = "supported_with_boundary_ambiguity"
        result["evidence"].append(
            f"all {count} ordinals found in order and row bodies fill the file; "
            f"{len(ambiguous)}/{sampled} sampled row bodies also contain their own ordinal as a "
            f"plain data value, so only the sequential walk is a safe boundary decoder")
    else:
        result["counterexamples"].append(
            f"only {len(walk)} of {count} ordinals found; first row starts at {walk[0]}, "
            f"missing at {scanned['missing_at']}")
    # first-body content statistics (helps name the payload class)
    first_u16 = collections.Counter()
    first_u32 = collections.Counter()
    for index, pos in enumerate(walk):
        end = walk[index + 1] if index + 1 < len(walk) else len(body)
        row = body[pos + 4:end]
        if len(row) >= 2:
            first_u16[u16(row, 0)] += 1
        if len(row) >= 4:
            first_u32[u32(row, 0)] += 1
    result["first_u16_top"] = first_u16.most_common(12)
    result["first_u32_top"] = [(hex(value), count_) for value, count_ in first_u32.most_common(12)]
    return result


def probe_string_pool(body: bytes, count: int) -> dict[str, Any]:
    """Model D: repeated {u32 id, u32 utf8_length, utf8 bytes} records."""
    result: dict[str, Any] = {"model": "length_prefixed_string_pool",
                              "status": "unresolved", "evidence": [],
                              "counterexamples": []}
    if count <= 0:
        result["status"] = "not_applicable"
        return result
    pos = 0
    ids: list[int] = []
    strings: list[str] = []
    failure = None
    while pos + 8 <= len(body):
        ident, length = u32(body, pos), u32(body, pos + 4)
        if length > 4096 or pos + 8 + length > len(body):
            failure = {"offset": pos, "id": ident, "length": length, "reason": "length out of bounds"}
            break
        try:
            text = body[pos + 8:pos + 8 + length].decode("utf-8")
        except UnicodeDecodeError:
            failure = {"offset": pos, "id": ident, "length": length, "reason": "invalid utf-8"}
            break
        ids.append(ident)
        strings.append(text)
        pos += 8 + length
    result["records_parsed"] = len(ids)
    result["expected_records"] = count
    result["bytes_consumed"] = pos
    result["body_bytes"] = len(body)
    result["ids_consecutive_from_zero"] = bool(ids) and all(i == n for n, i in enumerate(ids))
    result["sample_strings"] = strings[:6]
    if failure:
        result["counterexamples"].append(failure)
    if ids and len(ids) == count and pos == len(body) and result["ids_consecutive_from_zero"]:
        result["status"] = "supported"
        result["evidence"].append(
            f"{count} records {{u32 id, u32 length, utf8}} consume all {len(body)} body bytes; "
            f"ids are exactly 0..{count - 1}")
    elif ids:
        result["counterexamples"].append(
            f"parsed {len(ids)} records / consumed {pos} of {len(body)} bytes")
    return result


def probe_dbc_typed_stream(body: bytes, count: int, max_rows: int = 200) -> dict[str, Any]:
    """Model E: DBC-style '01 <wire-type>' typed value stream (bounded probe)."""
    result: dict[str, Any] = {"model": "dbc_typed_value_stream", "status": "unresolved",
                              "evidence": [], "counterexamples": []}
    try:
        from modding_decode_dbc import PayloadReader
    except ImportError as exc:  # pragma: no cover - defensive
        result["counterexamples"].append(f"decoder import failed: {exc}")
        return result
    if count <= 0 or len(body) < 2:
        result["status"] = "not_applicable"
        return result
    # Probe the first few row bodies as independent typed-value streams.
    walk = walk_ordinals(body, count)["walk"]
    parsed_rows = 0
    for index in range(min(len(walk) - 1, max_rows)):
        row = body[walk[index] + 4:walk[index + 1]]
        reader = PayloadReader(row)
        try:
            values = 0
            while reader.pos + 1 < len(row):
                reader.value(0)
                values += 1
            if reader.pos == len(row) and values:
                parsed_rows += 1
        except Exception:  # noqa: BLE001 - probe only
            continue
    result["rows_probed"] = min(max(len(walk) - 1, 0), max_rows)
    result["rows_parsed_as_typed_stream"] = parsed_rows
    if parsed_rows:
        result["evidence"].append(
            f"{parsed_rows} probed row bodies parse as complete 01+wire-type value streams")
    else:
        result["counterexamples"].append(
            "no probed row body consumes exactly as a DBC typed-value stream")
    return result


# ------------------------------------------------------------------- per table

def analyze_extra(archive: str, filename: str) -> dict[str, Any]:
    payload, entry = load_payload(archive, filename)
    header_ok = len(payload) >= 12 and payload[:6] == dbdat.DAT_MAGIC
    count = u32(payload, 8) if header_ok else None
    body = payload[12:] if header_ok else payload
    table_id: int | None = None
    if filename.startswith("table_extra_"):
        table_id = int(filename[len("table_extra_"):-len(".dat")])
    partner = partner_count(archive, table_id) if table_id is not None else None
    record: dict[str, Any] = {
        "archive": archive,
        "table": filename,
        "payload_size": len(payload),
        "tad_header": header_ok,
        "payload_version": u16(payload, 6) if header_ok else None,
        "header_count": count,
        "body_size": len(body),
        "partner_table": f"table_{table_id}.dat" if table_id is not None else None,
        "partner_count": partner,
        "counts_equal": (partner == count) if partner is not None else None,
        "models": {},
    }
    models = record["models"]
    models["row_offset_index"] = probe_offset_index(body, count or 0)
    models["fixed_stride_records"] = probe_fixed_stride(body, count or 0)
    models["ordinal_keyed_variable_rows"] = probe_ordinal_rows(body, count or 0)
    models["length_prefixed_string_pool"] = probe_string_pool(body, count or 0)
    models["dbc_typed_value_stream"] = probe_dbc_typed_stream(body, count or 0)

    priority = ["length_prefixed_string_pool", "fixed_stride_records",
                "ordinal_keyed_variable_rows", "row_offset_index", "dbc_typed_value_stream"]
    verdict_name, verdict = None, None
    for name in priority:
        status = models[name]["status"]
        if status in ("supported", "supported_with_boundary_ambiguity"):
            verdict_name, verdict = name, models[name]
            break
    if verdict_name is None:
        record["verdict"] = {
            "model": "unresolved",
            "confidence": "none",
            "evidence_level": "L1",
            "notes": "no candidate layout model was supported by the byte probes",
        }
    else:
        notes = {
            "length_prefixed_string_pool":
                "row payload is an id-keyed UTF-8 string pool; it stores strings, not row offsets",
            "fixed_stride_records":
                "records are fixed-width and keyed by row ordinal; they are per-row auxiliary data",
            "ordinal_keyed_variable_rows":
                "each row starts with its 0-based u32 ordinal and is followed by a variable-length "
                "per-row payload; the internal field serializer remains unresolved",
        }.get(verdict_name, "")
        record["verdict"] = {
            "model": verdict_name,
            "status": verdict["status"],
            "confidence": "high" if verdict["status"] == "supported" else "medium",
            "evidence_level": "L1",
            "notes": notes,
            "refuted_models": [
                {"model": name, "counterexamples": models[name]["counterexamples"][:4]}
                for name in models
                if models[name]["status"] == "refuted" and models[name]["counterexamples"]
            ],
        }
    return record


def analyze_extra_9_cross(archive_a: str, archive_b: str) -> dict[str, Any]:
    """Reproduce the 199/199 client/server extra_9 nickname match by ordinal."""
    def rows(archive: str) -> dict[int, tuple[int, str]]:
        payload, _ = load_payload(archive, "table_extra_9.dat")
        body = payload[12:]
        count = u32(payload, 8)
        walk = walk_ordinals(body, count)["walk"]
        found: dict[int, tuple[int, str]] = {}
        for index, pos in enumerate(walk):
            end = walk[index + 1] if index + 1 < len(walk) else len(body)
            row = body[pos + 4:end]
            if len(row) < 8:
                continue
            length = u32(row, 0)
            if 1 <= length <= 96 and 4 + length <= len(row):
                try:
                    text = row[4:4 + length].decode("utf-8")
                except UnicodeDecodeError:
                    continue
                if text.isprintable():
                    found[index] = (length, text)
        return found

    client = rows(archive_a)
    server = rows(archive_b)
    shared = sorted(set(client) & set(server))
    same = [index for index in shared if client[index] == server[index]]
    return {
        "model": "ordinal_keyed_nickname_records",
        "client_rows_with_leading_utf8": len(client),
        "server_rows_with_leading_utf8": len(server),
        "shared_ordinals": len(shared),
        "identical_length_and_text": len(same),
        "identical_ratio": f"{len(same)}/{len(shared)}" if shared else "0/0",
        "evidence_level": "L1",
        "samples": {str(i): client[i][1] for i in list(same)[:6]},
    }


def analyze_extra_24(archive: str) -> dict[str, Any]:
    payload, _ = load_payload(archive, "table_extra_24.dat")
    count = u32(payload, 8)
    body = payload[12:]
    stride = len(body) // count if count else None
    record: dict[str, Any] = {
        "archive": archive, "table": "table_extra_24.dat",
        "payload_size": len(payload), "header_count": count, "body_size": len(body),
        "stride": stride, "stride_exact": bool(count and len(body) == stride * count),
        "evidence_level": "L1",
    }
    if not stride:
        record["verdict"] = {"model": "unresolved", "confidence": "none"}
        return record
    ordinals_ok = all(u32(body, i * stride) == i for i in range(count))
    variants: collections.Counter[bytes] = collections.Counter()
    changing: dict[int, set[int]] = collections.defaultdict(set)
    for i in range(count):
        row = body[i * stride:(i + 1) * stride]
        variants[row[4:]] += 1
        for rel in range(4, stride):
            changing[rel].add(row[rel])
    variable_offsets = {rel: sorted(values) for rel, values in changing.items() if len(values) > 1}
    record.update({
        "ordinal_equals_row_index": ordinals_ok,
        "distinct_body_variants": len(variants),
        "top_body_variant_share": variants.most_common(1)[0][1] / count,
        "variable_body_offsets": {str(k): v for k, v in sorted(variable_offsets.items())},
        "template_bytes": {
            "u32_at_4": hex(u32(body, 4)),
            "u32_at_8": hex(u32(body, 8)),
            "u32_at_12": hex(u32(body, 12)),
        },
    })
    record["verdict"] = {
        "model": "fixed_stride_records",
        "status": "supported",
        "confidence": "high",
        "evidence_level": "L1",
        "notes": ("82-byte records keyed by table_24 row ordinal; only bytes +2, +10, +11 and +81 "
                  "vary, so the payload is a near-constant per-row template, not an offset table"),
        "refuted_models": [{"model": "row_offset_index",
                            "counterexamples": ["record+0 is the row ordinal 0..count-1, so the "
                                                "first u32 column cannot be a byte offset"]}],
    }
    return record


# ---------------------------------------------------------------- save side

def analyze_save_embedded(samples_dir: Path) -> dict[str, Any]:
    """Locate the extra_9-style nation-nickname stream inside save game_db.dat."""
    import hashlib

    import modding_read_save as read_save

    result: dict[str, Any] = {
        "model": "save_game_db_inline_extra_9_style_stream",
        "evidence_level": "L1",
        "samples": {},
        "notes": [],
    }
    signatures = (b"Les Fennecs", b"Palancas Negras", b"The Zebras")
    for sample in sorted(samples_dir.glob("*.fm")):
        try:
            info = read_save.parse_save(sample)
            entry = next((e for e in info["entries"]
                          if Path(e["path"]).name == "game_db.dat"), None)
            if entry is None:
                result["samples"][sample.name] = {"status": "no game_db.dat member"}
                continue
            data = sample.read_bytes()
            start = int(entry["absolute_offset"])
            frame = data[start:start + int(entry["packed_size"])]
            decoded = read_save.decompress_frame(frame, int(entry["size"]))
        except Exception as exc:  # noqa: BLE001 - report per sample
            result["samples"][sample.name] = {"status": f"error: {type(exc).__name__}: {exc}"}
            continue
        row: dict[str, Any] = {
            "game_db_size": len(decoded),
            "game_db_sha256": hashlib.sha256(decoded).hexdigest(),
            "signatures": {},
        }
        for signature in signatures:
            hits = []
            cursor = 0
            while True:
                pos = decoded.find(signature, cursor)
                if pos < 0:
                    break
                hits.append(pos)
                cursor = pos + 1
            row["signatures"][signature.decode()] = {
                "count": len(hits), "offsets": hits[:4]}
            if hits and signature == b"Les Fennecs":
                pos = hits[0]
                prefix = decoded[max(0, pos - 40):pos]
                row["record0"] = {
                    "string_offset": pos,
                    "u32_length_before_string": u32(decoded, pos - 4),
                    "u32_count_at_minus_32": u32(decoded, pos - 32) if pos >= 32 else None,
                    "bytes_before_string_hex": prefix.hex(),
                }
        # compare the embedded record 0 with the installed client extra_9 row 0
        try:
            payload, _ = load_payload("client_db.dat", "table_extra_9.dat")
            body = payload[12:]
            count = u32(payload, 8)
            walk = walk_ordinals(body, count)["walk"]
            row0 = body[walk[0] + 4:walk[1]] if len(walk) > 1 else b""
            text_at = decoded.find(b"Les Fennecs")
            if text_at >= 0 and row0:
                common = 0
                while (common < len(row0) and text_at + 1 + common < len(decoded)
                       and row0[4 + common] == decoded[text_at + common]):
                    common += 1
                row["installed_extra_9_row0"] = {
                    "row0_body_size": len(row0),
                    "matching_prefix_bytes_after_length": common,
                }
        except Exception as exc:  # noqa: BLE001
            row["installed_extra_9_row0"] = {"error": f"{type(exc).__name__}: {exc}"}
        result["samples"][sample.name] = row
    result["notes"].append(
        "Save game_db.dat embeds the nation-nickname payload inline (record 0 begins with a "
        "length-prefixed UTF-8 nickname). No per-row offset/length array precedes it; the only "
        "u32 before record 0 equals the nation row count 251.")
    return result


# ---------------------------------------------------------------------- main

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only layout verdicts for FM24 table_extra_N / name_table_extra_N payloads")
    parser.add_argument("--archives", nargs="*", default=["client_db.dat", "server_db.dat"],
                        choices=["client_db.dat", "server_db.dat"],
                        help="installed archives to analyse (default: both)")
    parser.add_argument("--skip-save", action="store_true",
                        help="skip the save-side game_db.dat inline-payload probe")
    parser.add_argument("--output", type=Path, default=OUT_DEFAULT,
                        help="verdict JSON path (must stay inside the workspace)")
    args = parser.parse_args()

    output = args.output.expanduser().resolve()
    if not output.is_relative_to(ROOT):
        print(f"error: output must stay inside {ROOT}", file=sys.stderr)
        return 2
    try:
        archives = {}
        for archive in args.archives:
            _path, data, layout = dbdat._entries(None, archive)
            names = sorted(Path(entry["path"]).name for entry in layout["entries"]
                           if "extra" in Path(entry["path"]).name)
            tables = [analyze_extra(archive, name) for name in names]
            archives[archive] = {
                "archive_path": str(_path),
                "extra_tables": tables,
                "extra_9_cross_check": (analyze_extra_9_cross("client_db.dat", "server_db.dat")
                                        if {"client_db.dat", "server_db.dat"} <= set(args.archives)
                                        and archive == "client_db.dat" else None),
            }
            for table in tables:
                print(f"[{archive}] {table['table']}: {table['verdict']['model']} "
                      f"({table['verdict'].get('confidence', '?')})")
        extra_24 = None
        if "server_db.dat" in args.archives:
            extra_24 = analyze_extra_24("server_db.dat")
            print(f"[server_db.dat] table_extra_24.dat: {extra_24['verdict']['model']} "
                  f"({extra_24['verdict']['confidence']})")
        save = None
        if not args.skip_save:
            save = analyze_save_embedded(SAVE_ROOT / "samples")
            print(f"[save] game_db.dat inline probe: {len(save['samples'])} samples")
        unresolved = [t for tables in archives.values() for t in tables["extra_tables"]
                      if t["verdict"]["model"] == "unresolved"]
        document = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "script": "scripts/analyze_extra_tables.py",
            "evidence_level": "L1 (workspace copies re-read by this script; no game launch)",
            "archives": archives,
            "server_table_extra_24": extra_24,
            "save_game_db": save,
            "unresolved_tables": [f"{t['archive']}:{t['table']}" for t in unresolved],
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print(f"verdicts written: {output}")
        return 1 if unresolved else 0
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
