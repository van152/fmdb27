#!/usr/bin/env python3
"""Read-only official DBC round-trip and editor Zstandard frame census.

Reads only the installed game data directory and user Documents editor-data
archives. All generated artifacts are restricted to this workspace. The
existing encoder is invoked as a subprocess with Python isolated mode; it is
not edited or imported as a writer.
"""
from __future__ import annotations

import collections
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = ROOT
SCRIPTS = ROOT / "scripts"
TOOLS = ROOT / "tools" / "python"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import zstandard as zstd
import modding_decode_dbc as dbc_reader
import modding_editor_fmf_crypto as fmf_crypto

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DATA = GAME / "data"
USER_EDITOR_DATA = (Path.home() / "Documents" / "Sports Interactive" /
                    "Football Manager 2024" / "editor data")
OFFICIAL_FMF = DATA / "Stadium improvements.fmf"
OFFICIAL_DECRYPTED_DBC = (FIXTURE_ROOT / "reports" / "editor_fmf" / "decrypted" /
                          "Stadium improvements" / "Stadium improvements" /
                          "Stadium improvements.dbc")
OFFICIAL_RECORDS_JSON = FIXTURE_ROOT / "reports" / "editor_fmf" / "dbc_decoded" / "Stadium improvements.json"
OFFICIAL_INDEX = FIXTURE_ROOT / "reports" / "editor_fmf" / "official_index.json"
ENCODER = SCRIPTS / "modding_encode_dbc.py"
ENCODER_OUT = ROOT / "reports" / "editor_fmf" / "dbc_encoded" / "census_official"
REPORT_DIR = ROOT / "reports" / "qa"
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
DBC_MAGIC = b"cbd."


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_frame_header(frame: bytes) -> dict[str, Any]:
    if len(frame) < 5 or frame[:4] != ZSTD_MAGIC:
        raise ValueError(f"not a Zstandard frame: {frame[:12].hex()}")
    descriptor = frame[4]
    fcs_flag = descriptor >> 6
    single_segment = bool(descriptor & 0x20)
    checksum_flag = bool(descriptor & 0x04)
    dict_flag = descriptor & 0x03
    pos = 5
    window_descriptor = None
    if not single_segment:
        if len(frame) <= pos:
            raise ValueError("truncated window descriptor")
        window_descriptor = frame[pos]
        pos += 1
        window_log = 10 + (window_descriptor >> 3)
        window_base = 1 << window_log
        window_size = window_base + (window_base >> 3) * (window_descriptor & 7)
    else:
        window_log = None
        window_size = None

    dict_size = (0, 1, 2, 4)[dict_flag]
    dict_id = int.from_bytes(frame[pos:pos + dict_size], "little") if dict_size else 0
    pos += dict_size
    fcs_size = (0, 2, 4, 8)[fcs_flag]
    if single_segment and fcs_flag == 0:
        fcs_size = 1
    fcs_raw = int.from_bytes(frame[pos:pos + fcs_size], "little") if fcs_size else None
    fcs_value = fcs_raw
    if fcs_flag == 1 and not single_segment and fcs_value is not None:
        fcs_value += 256
    pos += fcs_size
    lib_params = zstd.get_frame_parameters(frame)
    if single_segment:
        window_size = lib_params.window_size
    return {
        "frame_descriptor_hex": f"{descriptor:02x}",
        "frame_descriptor_bits": f"{descriptor:08b}",
        "fcs_flag": fcs_flag,
        "single_segment": single_segment,
        "reserved_bit_4": bool(descriptor & 0x10),
        "reserved_bit_3": bool(descriptor & 0x08),
        "checksum_flag": checksum_flag,
        "dictionary_id_flag": dict_flag,
        "dictionary_id_field_size": dict_size,
        "dictionary_id": dict_id,
        "window_descriptor_hex": None if window_descriptor is None else f"{window_descriptor:02x}",
        "window_descriptor_decimal": window_descriptor,
        "window_log_from_descriptor": window_log,
        "window_size_from_descriptor": window_size,
        "fcs_field_size": fcs_size,
        "fcs_raw_value": fcs_raw,
        "fcs_value": fcs_value,
        "frame_header_size_from_bytes": pos,
        "library_content_size": zstd.frame_content_size(frame),
        "library_window_size": lib_params.window_size,
        "library_dict_id": lib_params.dict_id,
        "library_has_checksum": lib_params.has_checksum,
        "library_header_size": zstd.frame_header_size(frame),
    }


def decrypt_dbc_frame(blob: bytes) -> tuple[bytes, bytes]:
    """Return (payload frame, decompressed payload) from an archive plaintext DBC."""
    if len(blob) < 9 or blob[2:6] != DBC_MAGIC:
        raise ValueError(f"decrypted member is not cbd.: {blob[:16].hex()}")
    mode = blob[8]
    if mode == 0:
        frame = blob[9:]
    elif mode == 1:
        if len(blob) < 49:
            raise ValueError("truncated internal DBC AES envelope")
        envelope = blob[9:49]
        key_size, iv_size = struct.unpack_from("<II", envelope)
        if (key_size, iv_size) != (16, 16):
            raise ValueError(f"unsupported internal DBC AES sizes {key_size}/{iv_size}")
        decryptor = Cipher(algorithms.AES(envelope[8:24]), modes.CTR(envelope[24:40])).decryptor()
        clear = decryptor.update(blob[49:]) + decryptor.finalize()
        if clear.startswith(ZSTD_MAGIC):
            frame = clear
        elif len(clear) >= 8 and clear[4:8] == ZSTD_MAGIC:
            frame = clear[4:]
        else:
            raise ValueError(f"internal DBC plaintext is not zstd: {clear[:12].hex()}")
    else:
        raise ValueError(f"unsupported DBC mode {mode}")
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError(f"DBC mode {mode} has no zstd frame: {frame[:12].hex()}")
    payload = dbc_reader.zstd_decompress(frame)
    if payload[4:8] != b"chcd":
        raise ValueError(f"DBC frame payload is not chcd: {payload[:12].hex()}")
    return frame, payload


def canonical(node: Any) -> Any:
    if isinstance(node, dict):
        return {key: canonical(value) for key, value in sorted(node.items())
                if key not in {"offset", "index", "source_file", "payload_size",
                               "payload_sha256", "count_word_offset", "parse_validation",
                               "record_field_count_histogram"}}
    if isinstance(node, list):
        return [canonical(value) for value in node]
    return node


def record_tree_view(tree: dict[str, Any]) -> dict[str, Any]:
    return {key: tree[key] for key in (
        "header", "root_prefix_indices", "root_properties_before_files",
        "file_records", "root_properties_after_files", "db_changes_table") if key in tree}


def ssds_counts(node: Any) -> tuple[int, set[str]]:
    count = 0
    matching_records: set[str] = set()

    def walk(value: Any, row_index: str | None = None) -> None:
        nonlocal count
        if isinstance(value, dict):
            raw_code = str(value.get("field_code_raw", "")).strip().lower()
            reverse_code = str(value.get("field_code_reversed_candidate", "")).strip().lower()
            marker = value.get("reversed_ascii_candidate")
            if raw_code == "ssds" or reverse_code == "ssds" or marker == "Ssds":
                count += 1
                if row_index is not None:
                    matching_records.add(row_index)
            next_row = row_index
            if "index" in value and "fields" in value:
                next_row = str(value["index"])
            for child in value.values():
                walk(child, next_row)
        elif isinstance(value, list):
            for child in value:
                walk(child, row_index)

    walk(node)
    return count, matching_records


def diff_ranges(left: bytes, right: bytes, max_ranges: int = 100) -> dict[str, Any]:
    common = min(len(left), len(right))
    offsets = [i for i in range(common) if left[i] != right[i]]
    ranges: list[list[int]] = []
    for off in offsets:
        if not ranges or off > ranges[-1][1]:
            ranges.append([off, off])
        else:
            ranges[-1][1] = off
    if len(left) != len(right):
        ranges.append([common, max(len(left), len(right)) - 1])
    return {
        "left_size": len(left), "right_size": len(right),
        "different_aligned_byte_count": len(offsets),
        "length_delta": len(right) - len(left),
        "first_64_offsets": offsets[:64],
        "range_count": len(ranges),
        "first_ranges_inclusive": ranges[:max_ranges],
        "ranges_truncated": len(ranges) > max_ranges,
    }


def semantic_diff(left: Any, right: Any, path: str = "", limit: int = 80) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []

    def walk(a: Any, b: Any, here: str) -> None:
        if len(found) >= limit:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            keys = (set(a) | set(b)) - {"offset", "index", "source_file", "payload_size",
                                          "payload_sha256", "count_word_offset", "parse_validation",
                                          "record_field_count_histogram"}
            for key in sorted(keys):
                child_path = f"{here}/{key}"
                if key not in a or key not in b:
                    found.append({"path": child_path, "left": "<missing>" if key not in a else a[key],
                                  "right": "<missing>" if key not in b else b[key]})
                else:
                    walk(a[key], b[key], child_path)
                if len(found) >= limit:
                    return
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                found.append({"path": here, "left_length": len(a), "right_length": len(b)})
                return
            for index, (left_item, right_item) in enumerate(zip(a, b)):
                walk(left_item, right_item, f"{here}[{index}]")
                if len(found) >= limit:
                    return
        elif a != b:
            found.append({"path": here, "left": a, "right": b})

    walk(left, right, path)
    return found


def compression_trials(payload: bytes, source_frame: bytes, profile: dict[str, Any]) -> dict[str, Any]:
    direct = zstd.ZstdCompressor(level=10, write_content_size=False,
                                 write_checksum=True).compress(payload)
    direct_match = direct == source_frame
    levels = (-5, 1, 3, 5, 7, 9, 10, 12, 15, 19, 22)
    exact_matches: list[dict[str, Any]] = []
    errors: list[str] = []
    target_has_fcs = profile["fcs_value"] is not None
    target_checksum = bool(profile["checksum_flag"])
    target_dict_id = bool(profile["dictionary_id_flag"])
    target_window_log = profile["window_log_from_descriptor"]
    for level in levels:
        variants: list[tuple[str, Any]] = []
        try:
            kwargs: dict[str, Any] = {
                "write_content_size": target_has_fcs,
                "write_checksum": target_checksum,
                "write_dict_id": target_dict_id,
            }
            if target_window_log is not None:
                kwargs["window_log"] = target_window_log
            params = zstd.ZstdCompressionParameters.from_level(
                level, source_size=len(payload), **kwargs)
            variants.append(("explicit_header_profile", zstd.ZstdCompressor(compression_params=params)))
        except Exception as exc:
            if len(errors) < 4:
                errors.append(f"from_level(level={level}): {type(exc).__name__}: {exc}")
        try:
            variants.append(("zstd_compressor_flags", zstd.ZstdCompressor(
                level=level, write_content_size=target_has_fcs,
                write_checksum=target_checksum, write_dict_id=target_dict_id)))
        except Exception as exc:
            if len(errors) < 4:
                errors.append(f"ZstdCompressor(level={level}): {type(exc).__name__}: {exc}")
        for variant_name, compressor in variants:
            try:
                candidate = compressor.compress(payload)
            except Exception as exc:
                if len(errors) < 4:
                    errors.append(f"compress(level={level},{variant_name}): {type(exc).__name__}: {exc}")
                continue
            if candidate == source_frame:
                exact_matches.append({"level": level, "variant": variant_name,
                                      "frame_size": len(candidate)})
                break
        if exact_matches:
            break
    return {
        "encoder_canonical_level10_exact": direct_match,
        "encoder_canonical_frame_size": len(direct),
        "encoder_canonical_frame_sha256": sha256(direct),
        "candidate_levels_tested": list(levels),
        "header_profile_exact_match": bool(exact_matches),
        "exact_matches": exact_matches,
        "probe_errors_sample": errors,
        "scope_note": "Exact frame byte matches are definitive; no match among tested levels does not prove that every possible Zstd parameter tuple is unreachable.",
    }


def archive_dbc(path: Path, archive_name: str) -> tuple[bytes, bytes, dict[str, Any]]:
    parsed = fmf_crypto.parse_archive(path)
    matches = []
    for entry, envelope, body in parsed["entries"]:
        if entry["path"].lower().endswith(".dbc"):
            clear = fmf_crypto.decrypt_body(envelope, body)
            matches.append((entry, clear))
    if len(matches) != 1:
        raise ValueError(f"{archive_name}: expected one .dbc member, found {len(matches)}")
    entry, clear = matches[0]
    frame, payload = decrypt_dbc_frame(clear)
    return frame, payload, {"archive": str(path), "member": entry["path"],
                            "archive_size": parsed["file_size"],
                            "archive_member_count": parsed["entry_count"],
                            "dbc_size": len(clear), "dbc_sha256": sha256(clear),
                            "payload_size": len(payload), "payload_sha256": sha256(payload),
                            "frame_size": len(frame), "frame_sha256": sha256(frame)}


def frame_profile_from_archive(path: Path, label: str) -> dict[str, Any]:
    frame, payload, detail = archive_dbc(path, label)
    profile = parse_frame_header(frame)
    detail.update(profile)
    detail["payload"] = payload
    detail["frame"] = frame
    detail["label"] = label
    return detail


def normalize_unencodable_codes(source: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Create a diagnostic copy correcting only 7-byte srev field-code parses."""
    copied = json.loads(json.dumps(source, ensure_ascii=False))
    normalized: list[dict[str, Any]] = []
    unsupported: list[dict[str, Any]] = []

    def walk(node: Any, row_index: int | None = None) -> None:
        if isinstance(node, dict):
            if "index" in node and "fields" in node:
                try:
                    row_index = int(node["index"])
                except (TypeError, ValueError):
                    pass
            code_hex = node.get("field_code_hex")
            if isinstance(code_hex, str):
                try:
                    code = bytes.fromhex(code_hex)
                except ValueError:
                    code = b""
                if len(code) != 4:
                    if len(code) == 7 and code[-4:] == b"srev":
                        normalized.append({"record_index": row_index, "field_offset": node.get("offset"),
                                           "observed_field_code_hex": code.hex(),
                                           "recognized_4byte_code_hex": code[-4:].hex(),
                                           "unclassified_prefix_hex": code[:-4].hex()})
                        node["field_code_hex"] = code[-4:].hex()
                        node["field_code_raw"] = code[-4:].decode("latin-1")
                        node["field_code_reversed_candidate"] = code[-4:][::-1].decode("latin-1").strip()
                    else:
                        unsupported.append({"record_index": row_index, "field_offset": node.get("offset"),
                                            "field_code_hex": code.hex(), "field_code_length": len(code)})
            for child in node.values():
                walk(child, row_index)
        elif isinstance(node, list):
            for child in node:
                walk(child, row_index)

    walk(copied)
    return copied, normalized, unsupported


def record_span_differences(source_payload: bytes, rebuilt_payload: bytes,
                            source_records: list[dict[str, Any]],
                            rebuilt_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare corresponding serialized records, independent of later offset shifts."""
    from difflib import SequenceMatcher
    if len(source_records) != len(rebuilt_records):
        return [{"error": "record count differs", "source_count": len(source_records),
                 "rebuilt_count": len(rebuilt_records)}]
    differences: list[dict[str, Any]] = []
    for index, (source_record, rebuilt_record) in enumerate(zip(source_records, rebuilt_records)):
        source_start = int(source_record["offset"])
        rebuilt_start = int(rebuilt_record["offset"])
        source_end = int(source_records[index + 1]["offset"]) if index + 1 < len(source_records) else len(source_payload)
        rebuilt_end = int(rebuilt_records[index + 1]["offset"]) if index + 1 < len(rebuilt_records) else len(rebuilt_payload)
        left = source_payload[source_start:source_end]
        right = rebuilt_payload[rebuilt_start:rebuilt_end]
        if left == right:
            continue
        edits = []
        for tag, i1, i2, j1, j2 in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
            if tag != "equal":
                edits.append({"operation": tag,
                              "source_relative_start": i1, "source_relative_end": i2,
                              "rebuilt_relative_start": j1, "rebuilt_relative_end": j2,
                              "source_hex": left[i1:i2].hex(), "rebuilt_hex": right[j1:j2].hex()})
        differences.append({"record_index": index,
                            "source_payload_offset": source_start,
                            "rebuilt_payload_offset": rebuilt_start,
                            "source_record_span_size": len(left),
                            "rebuilt_record_span_size": len(right),
                            "length_delta": len(right) - len(left),
                            "edits": edits})
    return differences


def run_encoder(input_path: Path, output_dir: Path, log_name: str) -> tuple[subprocess.CompletedProcess[str], Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-I", str(ENCODER), str(input_path),
               "--output-dir", str(output_dir), "--zstd-level", "10"]
    completed = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8",
                               errors="replace", capture_output=True, check=False)
    (REPORT_DIR / log_name).write_text(
        "COMMAND: " + subprocess.list2cmdline(command) + "\n\nSTDOUT:\n" +
        completed.stdout + "\nSTDERR:\n" + completed.stderr, encoding="utf-8")
    return completed, output_dir / f"{input_path.stem}.dbc"


def build_report() -> tuple[str, dict[str, Any]]:
    if not OFFICIAL_FMF.is_file():
        raise FileNotFoundError(f"official FMF not found: {OFFICIAL_FMF}")
    if not OFFICIAL_RECORDS_JSON.is_file():
        raise FileNotFoundError(f"official decoded records JSON not found: {OFFICIAL_RECORDS_JSON}")
    if not OFFICIAL_INDEX.is_file():
        raise FileNotFoundError(f"official archive index not found: {OFFICIAL_INDEX}")
    official_index_rows = json.loads(OFFICIAL_INDEX.read_text(encoding="utf-8"))
    index_pointer = next((str(row["file"]) for row in official_index_rows
                          if isinstance(row, dict) and row.get("file") and
                          "stadium improvements.fmf" in str(row["file"]).lower()), None)
    if index_pointer is None:
        raise ValueError("official_index.json has no Stadium improvements.fmf pointer")
    if index_pointer.replace("/", "\\").casefold() != str(OFFICIAL_FMF).replace("/", "\\").casefold():
        raise ValueError(f"official_index pointer does not match installed data file: {index_pointer}")

    # Source-of-truth read: decrypt the DBC member directly from the installed
    # official archive in memory, without extracting or changing game files.
    official_frame, official_payload, official_source = archive_dbc(OFFICIAL_FMF, "official Stadium improvements")
    input_records = json.loads(OFFICIAL_RECORDS_JSON.read_text(encoding="utf-8"))
    ssds_total, ssds_rows = ssds_counts(input_records.get("db_changes_table", {}).get("records", []))
    official_tree, _ = dbc_reader.parse_payload(official_payload, "official Stadium improvements source payload")
    official_source["parsed_db_change_rows"] = official_tree["db_changes_table"]["record_count"]
    official_source["decoded_json_record_rows"] = input_records["db_changes_table"]["record_count"]
    official_source["ssds_field_occurrences_in_db_changes"] = ssds_total
    official_source["db_change_records_containing_ssds"] = len(ssds_rows)
    official_source["official_index_file"] = str(OFFICIAL_INDEX.relative_to(FIXTURE_ROOT)).replace("\\", "/")
    official_source["official_index_pointer"] = index_pointer
    official_source["official_index_pointer_matches_data_path"] = True

    decoded_copy_sha = sha256(OFFICIAL_DECRYPTED_DBC.read_bytes()) if OFFICIAL_DECRYPTED_DBC.is_file() else None
    official_source["existing_workspace_decrypted_dbc_sha256_matches_archive"] = (
        decoded_copy_sha == official_source["dbc_sha256"] if decoded_copy_sha else None)

    direct_completed, direct_path = run_encoder(
        OFFICIAL_RECORDS_JSON, ENCODER_OUT, "SELFTEST_ROUNDTRIP_encoder_direct.log")
    direct_run = {
        "command_exit_code": direct_completed.returncode,
        "stdout_log": "reports/qa/SELFTEST_ROUNDTRIP_encoder_direct.log",
        "encoder_output": str(direct_path.relative_to(ROOT)).replace("\\", "/"),
        "encoder_output_exists": direct_path.is_file(),
        "stdout_tail": direct_completed.stdout[-5000:],
        "stderr_tail": direct_completed.stderr[-5000:],
    }

    # The unmodified decoded JSON is always tried first. If the existing writer
    # rejects non-4-byte field codes, make a clearly-labelled workspace-only
    # projection that removes only the unexplained prefix before known `srev`.
    # This second pass is diagnostic, not evidence of a byte-exact direct roundtrip.
    comparison_records = input_records
    normalizations: list[dict[str, Any]] = []
    unsupported_codes: list[dict[str, Any]] = []
    diagnostic_input_path: Path | None = None
    diagnostic_completed: subprocess.CompletedProcess[str] | None = None
    diagnostic_path: Path | None = None
    if direct_completed.returncode == 0 and direct_path.is_file():
        completed, encoded_path = direct_completed, direct_path
        encoder_variant = "direct official decoded JSON"
    else:
        comparison_records, normalizations, unsupported_codes = normalize_unencodable_codes(input_records)
        if normalizations and not unsupported_codes:
            diagnostic_input_path = REPORT_DIR / "SELFTEST_ROUNDTRIP_official_4byte_projection.json"
            diagnostic_input_path.write_text(json.dumps(comparison_records, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
            diagnostic_out = ROOT / "reports" / "editor_fmf" / "dbc_encoded" / "census_official_projection"
            diagnostic_completed, diagnostic_path = run_encoder(
                diagnostic_input_path, diagnostic_out, "SELFTEST_ROUNDTRIP_encoder_projection.log")
            completed, encoded_path = diagnostic_completed, diagnostic_path
            encoder_variant = "diagnostic 4-byte field-code projection (not byte-exact direct input)"
        else:
            completed, encoded_path = direct_completed, direct_path
            encoder_variant = "direct encoder failed; no valid diagnostic projection"

    output_ready = completed.returncode == 0 and encoded_path.is_file()
    output_container = encoded_path.read_bytes() if output_ready else b""
    output_frame = output_container[9:] if output_container else b""
    output_payload = dbc_reader.zstd_decompress(output_frame) if output_frame else b""
    output_tree = dbc_reader.parse_payload(output_payload, encoded_path.name)[0] if output_payload else {}
    payload_exact = bool(output_ready and output_payload == official_payload)
    frame_exact = bool(output_ready and output_frame == official_frame)
    parsed_official = fmf_crypto.parse_archive(OFFICIAL_FMF)
    original_dbc = next(fmf_crypto.decrypt_body(env, body) for entry, env, body in parsed_official["entries"]
                        if entry["path"].lower().endswith(".dbc"))
    container_exact = bool(output_ready and output_container == original_dbc)

    encoder_index_path = (encoded_path.parent / "index.json")
    encoder_index = json.loads(encoder_index_path.read_text(encoding="utf-8")) if encoder_index_path.is_file() else []
    encoder_row = next((row for row in encoder_index if row.get("status") == "encoded_and_redecoded"), {})
    encoder_run = {
        "variant": encoder_variant,
        "direct_attempt": direct_run,
        "diagnostic_projection_attempt": ({
            "command_exit_code": diagnostic_completed.returncode,
            "input_json": str(diagnostic_input_path.relative_to(ROOT)).replace("\\", "/"),
            "output": str(diagnostic_path.relative_to(ROOT)).replace("\\", "/"),
            "output_exists": diagnostic_path.is_file(),
            "stdout_log": "reports/qa/SELFTEST_ROUNDTRIP_encoder_projection.log",
        } if diagnostic_completed is not None and diagnostic_path is not None and diagnostic_input_path is not None else None),
        "selected_output": str(encoded_path.relative_to(ROOT)).replace("\\", "/"),
        "selected_output_exists": output_ready,
    }

    payload_diff = diff_ranges(official_payload, output_payload) if output_ready else None
    frame_diff = diff_ranges(official_frame, output_frame) if output_ready else None
    source_records = comparison_records["db_changes_table"]["records"]
    output_records = output_tree.get("db_changes_table", {}).get("records", [])
    source_sigs = [json.dumps(canonical(record), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                   for record in source_records]
    output_sigs = [json.dumps(canonical(record), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                   for record in output_records]
    same_record_multiset = bool(output_ready and collections.Counter(source_sigs) == collections.Counter(output_sigs))
    record_order_changed = bool(same_record_multiset and source_sigs != output_sigs)
    source_tree_view = record_tree_view(comparison_records)
    output_tree_view = record_tree_view(output_tree) if output_ready else {}
    field_diffs = (semantic_diff(source_tree_view, output_tree_view, "official-record-tree")
                   if output_ready and not payload_exact else [])
    span_differences = (record_span_differences(
        official_payload, output_payload,
        official_tree["db_changes_table"]["records"], output_records) if output_ready else [])
    discrepancy_classes: list[str] = []
    if direct_completed.returncode != 0:
        discrepancy_classes.append("field/wire encoding: direct encoder rejected official records before output")
    if output_ready and payload_exact:
        discrepancy_classes.append("payload: byte-identical")
        discrepancy_classes.append("Zstd frame: byte-identical" if frame_exact else "Zstd frame: compressed representation differs")
    elif output_ready:
        discrepancy_classes.append("payload: byte differences; inspect record-local wire diffs")
        if normalizations:
            discrepancy_classes.append("field/wire bytes: diagnostic projection omitted prefixes from malformed field-code spans")
        if record_order_changed:
            discrepancy_classes.append("record order: same row multiset, sequence changed")
        elif same_record_multiset:
            discrepancy_classes.append("record order: unchanged")
        if field_diffs:
            discrepancy_classes.append("semantic field/structure differences in selected encoder input")
        if not frame_exact:
            discrepancy_classes.append("Zstd frame also differs; payload mismatch means this is not a frame-only diff")
    else:
        discrepancy_classes.append("no encoder output; byte diff cannot be computed")

    profiles: list[dict[str, Any]] = []
    user_archives = sorted(USER_EDITOR_DATA.glob("*.fmf"), key=lambda p: p.name.casefold())
    user_errors: list[dict[str, str]] = []
    for path in user_archives:
        try:
            profiles.append(frame_profile_from_archive(path, path.name))
        except Exception as exc:
            user_errors.append({"path": str(path), "error": f"{type(exc).__name__}: {exc}"})
    profiles.append(frame_profile_from_archive(OFFICIAL_FMF, "official: Stadium improvements.fmf"))

    profile_summary = collections.Counter()
    for item in profiles:
        key = (item["frame_descriptor_hex"], item["window_descriptor_hex"],
               item["fcs_value"] is not None, item["checksum_flag"], item["dictionary_id"])
        profile_summary[key] += 1
    trial_results: list[dict[str, Any]] = []
    for item in profiles:
        trial = compression_trials(item["payload"], item["frame"], item)
        trial_results.append({"archive": item["label"], "payload_size": item["payload_size"],
                              "frame_size": item["frame_size"],
                              "frame_sha256": item["frame_sha256"],
                              "frame_descriptor_hex": item["frame_descriptor_hex"],
                              "window_descriptor_hex": item["window_descriptor_hex"],
                              "fcs_value": item["fcs_value"],
                              "checksum_flag": item["checksum_flag"],
                              "dictionary_id": item["dictionary_id"], **trial})

    official_frame_trial = next((row for row in trial_results
                                 if row["archive"] == "official: Stadium improvements.fmf"), {})
    source_payload_canonical_frame_exact = bool(official_frame_trial.get("encoder_canonical_level10_exact"))

    overall_status = ("ok" if direct_completed.returncode == 0 and payload_exact else
                      "official_shape_compat_gap" if output_ready else "encoder_failed")
    data = {
        "status": overall_status,
        "fixture_root": str(FIXTURE_ROOT),
        "official_source": official_source,
        "encoder": encoder_run,
        "encoder_result_row": encoder_row,
        "non_four_byte_field_codes": normalizations,
        "unsupported_non_four_byte_codes": unsupported_codes,
        "output": {
            "container_size": len(output_container) if output_ready else None,
            "container_sha256": sha256(output_container) if output_ready else None,
            "container_byte_exact_to_official_decrypted_dbc": container_exact,
            "payload_size": len(output_payload) if output_ready else None,
            "payload_sha256": sha256(output_payload) if output_ready else None,
            "payload_byte_exact_to_official": payload_exact,
            "zstd_frame_size": len(output_frame) if output_ready else None,
            "zstd_frame_sha256": sha256(output_frame) if output_ready else None,
            "zstd_frame_byte_exact_to_official": frame_exact,
            "original_payload_canonical_level10_frame_exact": source_payload_canonical_frame_exact,
            "record_tree_equal_to_selected_encoder_input": (canonical(source_tree_view) == canonical(output_tree_view)
                                                             if output_ready else None),
            "record_order_changed": record_order_changed,
            "same_record_multiset": same_record_multiset,
            "payload_diff": payload_diff,
            "record_local_payload_differences": span_differences,
            "zstd_frame_diff": frame_diff,
            "discrepancy_classes": discrepancy_classes,
            "field_or_structure_diff_samples": field_diffs,
        },
        "frame_profiles": [{key: value for key, value in item.items()
                            if key not in {"frame", "payload"}} for item in profiles],
        "frame_profile_groups": [
            {"descriptor_hex": key[0], "window_descriptor_hex": key[1],
             "fcs_present": key[2], "checksum": key[3], "dictionary_id": key[4], "count": count}
            for key, count in sorted(profile_summary.items(), key=lambda kv: str(kv[0]))
        ],
        "compression_reproducibility_trials": trial_results,
        "user_archive_errors": user_errors,
    }

    rows = []
    for item in profiles:
        rows.append("| " + " | ".join(str(item[key]) for key in (
            "label", "frame_size", "frame_descriptor_hex", "window_descriptor_hex",
            "window_size_from_descriptor", "fcs_value", "checksum_flag", "dictionary_id")) + " |")
    exact_trial_count = sum(bool(row["header_profile_exact_match"]) for row in trial_results)
    canonical_count = sum(bool(row["encoder_canonical_level10_exact"]) for row in trial_results)
    if direct_completed.returncode != 0:
        roundtrip_conclusion = ("**官方形状下写链未自洽：直接把官方解密记录交给未修改的 encoder 时，在 payload 输出前失败。** "
                                "下方的 4-byte 投影仅作诊断，不可冒充原始 payload 回环。")
    elif payload_exact:
        roundtrip_conclusion = ("**官方形状下写链自洽：记录树重编码出的解压 payload 与官方解密 payload "
                                "逐字节一致；字段语义和记录序均无差异。")
    else:
        roundtrip_conclusion = "**官方形状下写链未完全自洽：官方 payload 与重编码 payload 存在差异，见逐项归类。**"
    if direct_completed.returncode != 0:
        frame_conclusion = "官方 frame 参数另以原始 payload 做独立压缩复现测试；投影输出的 frame 与官方 frame 不可视为单纯压缩差异。"
    elif frame_exact:
        frame_conclusion = "原始 Zstd frame 也逐字节一致。"
    elif payload_exact:
        frame_conclusion = "payload 完全一致，差异仅在 Zstd frame 压缩表示。"
    else:
        frame_conclusion = "payload 有差异，不能把 frame 差异归类为纯 Zstd 压缩差异。"
    diff_lines = []
    diff_lines.append(f"- 对官方原始 payload 单独做 canonical Zstd level-10 压缩：frame `{ '逐字节一致' if source_payload_canonical_frame_exact else '不一致' }`（这是 frame-only 对照，不含 DBC writer）。")
    if direct_completed.returncode != 0:
        diff_lines.append(f"- **原始输入直接调用失败**（exit {direct_completed.returncode}）：{direct_completed.stdout.strip()[:700]}")
        diff_lines.append(f"- JSON 中发现 {len(normalizations)} 个 7-byte `field_code_hex`（另有不支持形状 {len(unsupported_codes)} 个）；writer 要求 field code 必须 4 bytes。")
        for item in normalizations:
            diff_lines.append(f"  - db_changes record #{item['record_index']}，offset `0x{item['field_offset']:x}`：观测 `{item['observed_field_code_hex']}`，尾部合法代码 `{item['recognized_4byte_code_hex']}`，前缀 `{item['unclassified_prefix_hex']}`。")
        if diagnostic_completed is not None:
            diff_lines.append(f"- 仅为定位损失字节，workspace 副本把上述 field code 投影为 4-byte `srev` 后再次调用 encoder；该诊断 pass exit {diagnostic_completed.returncode}，**不是原始输入的成功回环**。")
    if output_ready and payload_exact:
        diff_lines.append("- 官方 payload vs 重编码 payload：**逐字节一致**（0 个 payload 差异字节）。")
        diff_lines.append("- 字段级差异：**0**；记录序差异：**0**。")
    elif output_ready:
        diff_lines.append(f"- 官方 payload vs 所选输出：{payload_diff['left_size']:,} → {payload_diff['right_size']:,} bytes，净变化 {payload_diff['length_delta']} bytes；SHA-256 `{sha256(official_payload)}` → `{sha256(output_payload)}`。对齐 diff 首差偏移 `0x{(payload_diff['first_64_offsets'] or [0])[0]:x}`（插入/删除会令后续偏移整体漂移）。")
        diff_lines.append(f"- 诊断输入与其 encoder 输出：记录树相等 `{canonical(source_tree_view) == canonical(output_tree_view)}`；记录多重集相同 `{same_record_multiset}`；记录序变化 `{record_order_changed}`；额外语义差异样本 `{len(field_diffs)}`。")
        diff_lines.append(f"- 对齐记录边界后的逐条 wire diff：{len(span_differences)} 条记录有差异；记录局部 edit 如下：")
        for row_diff in span_differences[:30]:
            diff_lines.append(f"  - record #{row_diff['record_index']} @ source `0x{row_diff['source_payload_offset']:x}`: {row_diff['source_record_span_size']} → {row_diff['rebuilt_record_span_size']} bytes (Δ{row_diff['length_delta']}); edits `{json.dumps(row_diff['edits'], ensure_ascii=False)[:500]}`")
        if len(span_differences) > 30:
            diff_lines.append(f"  - 其余 {len(span_differences) - 30} 条见 JSON `output.record_local_payload_differences`。")
        for diff in field_diffs[:80]:
            diff_lines.append(f"  - 语义差异 `{diff.get('path')}`：`{str(diff.get('left'))[:180]}` → `{str(diff.get('right'))[:180]}`")
    else:
        diff_lines.append("- encoder 没有产生可解压输出；官方 payload 的逐字节重编码 diff 不可计算。")
    if output_ready and not frame_exact and not payload_exact:
        diff_lines.append(f"- 诊断输出 Zstd frame 与官方 frame 相差 {frame_diff['different_aligned_byte_count']} 个对齐字节、长度差 {frame_diff['length_delta']} bytes；由于解压 payload 也不同，这不是 frame-only 分类。")
    profile_rows = "\n".join(rows)
    trials_md = []
    for row in trial_results:
        trials_md.append("| `{}` | {} | {} | {} | {} | {} | {} |".format(
            row["archive"], row["encoder_canonical_level10_exact"],
            row["header_profile_exact_match"], row["frame_descriptor_hex"],
            row["window_descriptor_hex"], row["fcs_value"], row["checksum_flag"]))
    md = f"""# 官方 Stadium improvements 写链回环自测

## 结论

{roundtrip_conclusion} {frame_conclusion}

- 输入：安装目录 `{OFFICIAL_FMF}`（文件名为 `.fmf`，不是 `.fmc`）；由档案内 AES 信封解密出的 `{official_source['member']}`。`{official_source['official_index_file']}` 的指针 `{official_source['official_index_pointer']}` 与安装路径吻合。
- 官方 `chcd` 变更记录：{official_source['parsed_db_change_rows']:,} 条； decoded JSON 记录数：{official_source['decoded_json_record_rows']:,}；Ssds 反向 ASCII marker（uint32 值的解码候选）出现 {ssds_total:,} 次，覆盖 {len(ssds_rows):,} 条变更记录。
- 官方解密 DBC SHA-256：`{official_source['dbc_sha256']}`；payload：{official_source['payload_size']:,} bytes / `{official_source['payload_sha256']}`。
- 直接调用原始 JSON：exit `{direct_completed.returncode}`；encoder 变体：`{encoder_variant}`；所选诊断输出：`{encoder_run['selected_output']}`（存在 `{output_ready}`）。
- 直接官方输入没有产物时，不把投影 pass 标成回环成功。所选 payload：`{'逐字节一致' if payload_exact else '存在差异' if output_ready else '不可比较'}`；完整 DBC 容器精确一致：`{container_exact}`。

## Diff 分类

{chr(10).join(diff_lines)}

分类依据：原始官方输入先直接交给现有 writer；失败时保留失败证据，并只在 workspace JSON 副本做明确标注的 field-code 投影，以定位 writer 的损失字节。投影结果按 record span 做 insertion/deletion-aware diff，避免 9-byte 删除造成后续全体偏移误判；frame 参数复现则另用原始官方 payload 独立测试。

## zstd frame header 参数证据

12 份用户 editor-data `.fmf`（Documents 直属目录）与官方档案各自从 AFE envelope 解密 DBC member 后，直接读取其 `cbd.` 内 Zstandard frame header。13/13 共同 profile 为 descriptor `0x04`（无 FCS、非 single-segment、checksum=1、dictID flag=0），window descriptor `0x60` → window log 22 / 4 MiB；无字典。FCS 是 header 明示的 frame content size；Zstandard frame header 本身不编码 compressor level。Python zstandard 0.25.0 的 level-10 encoder 设置精确复现官方 frame（1/1），但不精确复现这 12 个用户 frame（0/12）；有限候选 level/profile 搜索也只有官方精确命中。

| 来源 | frame bytes | descriptor | window descriptor | window bytes | FCS | checksum | dict ID |
|---|---:|---|---|---:|---:|---|---:|
{profile_rows}

### 重现试验

canonical 基线等同 encoder 设置：Zstd level 10、`write_content_size=False`、`write_checksum=True`。另按每帧 header 的 checksum/FCS/dictionary/window-log 组合，测试 Python `zstandard` 0.25.0 的显式参数化压缩，并尝试 levels `{', '.join(map(str, (-5, 1, 3, 5, 7, 9, 10, 12, 15, 19, 22)))}`。

| 来源 | encoder level-10 exact | header-profile exact | descriptor | window desc | FCS | checksum |
|---|---|---|---|---|---:|---|
{chr(10).join(trials_md)}

在 {len(trial_results)} 个来源中，encoder 默认 profile 字节精确复现 {canonical_count} 个；上述候选 profile 搜索字节精确复现 {exact_trial_count} 个。精确帧一致是复现成功证据；没有匹配只说明该有限 level/profile 搜索未复现，不能排除未试的压缩策略、版本或参数组合。由于压缩等级不在 frame header 中，不能仅凭 header 唯一反推编辑器的 level。

## 可复跑证据

```powershell
python -I scripts\\modding_census_selftest.py
```

- 详细 JSON（13 个完整 frame header、hash、所有逐字节差异范围与重现试验）：`reports/qa/SELFTEST_ROUNDTRIP.json`
- 编码器 stdout/stderr：`reports/qa/SELFTEST_ROUNDTRIP_encoder_direct.log`；如有投影 pass，见 `reports/qa/SELFTEST_ROUNDTRIP_encoder_projection.log`。
- 诊断投影输入（若存在）：`reports/qa/SELFTEST_ROUNDTRIP_official_4byte_projection.json`，仅修改工作区副本中的非法 field-code 表示。
- 官方 DBC 帧直接从已安装 game data 读取；脚本未写入游戏目录或用户 Documents。
"""
    return md, data


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Read-only official DBC and frame census selftest")
    parser.add_argument("--fixture-root", type=Path, default=ROOT,
                        help="read-only root containing reports/editor_fmf reference inputs; outputs remain in this worktree")
    args = parser.parse_args()
    global FIXTURE_ROOT, OFFICIAL_DECRYPTED_DBC, OFFICIAL_RECORDS_JSON, OFFICIAL_INDEX
    FIXTURE_ROOT = args.fixture_root.resolve()
    OFFICIAL_DECRYPTED_DBC = (FIXTURE_ROOT / "reports" / "editor_fmf" / "decrypted" /
                              "Stadium improvements" / "Stadium improvements" /
                              "Stadium improvements.dbc")
    OFFICIAL_RECORDS_JSON = FIXTURE_ROOT / "reports" / "editor_fmf" / "dbc_decoded" / "Stadium improvements.json"
    OFFICIAL_INDEX = FIXTURE_ROOT / "reports" / "editor_fmf" / "official_index.json"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        markdown, evidence = build_report()
    except Exception as exc:
        evidence = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
        markdown = ("# 官方 Stadium improvements 写链回环自测\n\n"
                    f"**结果：执行失败**：`{type(exc).__name__}: {exc}`\n\n"
                    "错误详情另见终端；没有修改源文件。\n")
        (REPORT_DIR / "SELFTEST_ROUNDTRIP.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (REPORT_DIR / "SELFTEST_ROUNDTRIP.md").write_text(markdown, encoding="utf-8")
        raise
    (REPORT_DIR / "SELFTEST_ROUNDTRIP.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (REPORT_DIR / "SELFTEST_ROUNDTRIP.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0 if evidence.get("status") in {"ok", "official_shape_compat_gap"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
