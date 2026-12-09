#!/usr/bin/env python3
"""b37: layout-model verdicts for every ``table_extra_N.dat`` in the installed DBs.

The b17 residue ("does table_extra_N record row offsets/lengths?") is settled here per
table with explicit model tests, counterexamples and an evidence label:

* ``row_offset_table``  - body is an array of monotonic u32/u64 row offsets
* ``row_length_table``  - body is an array of row lengths that sums to the body size
* ``ordinal_keyed_rows``- fixed stride where each record starts with its 0-based ordinal
* ``index_string_rows`` - variable rows starting with (u32 ordinal, u32 length, UTF-8)
* ``opaque``            - no model passes; counterexamples recorded

Evidence labels follow README: L1 = sample bytes / own decoder (no independent
reference), L2 = independent reference (the installed DB is the game's own data but is
read with our decoder, so it stays L1 unless cross-checked against another source).

Reads the installed archives read-only; writes only
``reports/dbdat_decode/extra_tables_verdict.json``.

Usage:
    python -I scripts/extra_tables_verdict.py            # installed client/server DBs
    python -I scripts/extra_tables_verdict.py --db-dir <dir>

Exit codes: 0 = completed, 1 = a table had no verdict, 2 = usage / fatal error.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GAME_DB = Path(
    "<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm")
OUT_JSON = ROOT / "reports" / "dbdat_decode" / "extra_tables_verdict.json"

if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

import modding_read_dbdat as dbdat  # read-only reuse

HEADER_PREFIX = 12  # 'tad.' + u16 version + u32 count


def u32(data: bytes, pos: int) -> int:
    return struct.unpack_from("<I", data, pos)[0]


def u16(data: bytes, pos: int) -> int:
    return struct.unpack_from("<H", data, pos)[0]


def u64(data: bytes, pos: int) -> int:
    return struct.unpack_from("<Q", data, pos)[0]


def header_count(raw: bytes) -> int | None:
    return u32(raw, 8) if len(raw) >= 12 else None


def test_row_offset_table(body: bytes, count: int, width: int,
                          header: int) -> dict:
    """Monotonic offset array keyed by row ordinal; first value should be 0 or header."""
    need = count * width
    result = {"width": width, "fits": False, "monotonic": None, "first_values": []}
    if count <= 0 or need > len(body):
        result["counterexample"] = (f"{count} x {width} = {need} bytes needed, "
                                    f"body has {len(body)}")
        return result
    values = [int.from_bytes(body[i * width:(i + 1) * width], "little")
              for i in range(min(count, 8))]
    result["first_values"] = values
    monotonic = all(values[i] < values[i + 1] for i in range(len(values) - 1))
    result["monotonic"] = monotonic
    result["fits"] = True
    if not monotonic:
        result["counterexample"] = (f"first offsets not increasing: "
                                    f"{[hex(v) for v in values[:4]]}")
    return result


def test_row_length_table(body: bytes, count: int, width: int) -> dict:
    if count <= 0 or count * width > len(body):
        return {"fits": False, "counterexample": f"{count} x {width} exceeds body {len(body)}"}
    values = [int.from_bytes(body[i * width:(i + 1) * width], "little")
              for i in range(count)]
    total = sum(values)
    inside = all(0 < v <= len(body) for v in values)
    return {"width": width, "fits": True, "sum": total, "body_size": len(body),
            "all_lengths_plausible": inside,
            "sum_matches_body": total == len(body),
            "counterexample": None if inside and total == len(body) else
            (f"length sum {total} != body {len(body)} "
             f"(first values {values[:6]})")}


def test_ordinal_fixed_stride(body: bytes, count: int, stride: int,
                              start: int) -> dict:
    records = body[start:]
    if count <= 0 or count * stride != len(records):
        return {"stride": stride, "start": start,
                "counterexample": f"{count} x {stride} != {len(records)} body bytes"}
    bad = None
    for index in range(count):
        serial = u32(records, index * stride)
        if serial != index:
            bad = (index, serial)
            break
    if bad:
        return {"stride": stride, "start": start, "ordinals_0_to_count_minus_1": False,
                "counterexample": f"record {bad[0]} stores serial {bad[1]}"}
    variable = []
    for rel in range(4, stride):
        values = {records[i * stride + rel] for i in range(count)}
        if len(values) > 1:
            variable.append({"record_offset": rel, "distinct": len(values),
                             "values": sorted(values)[:32]})
    return {"stride": stride, "start": start, "ordinals_0_to_count_minus_1": True,
            "variable_byte_offsets_after_ordinal": variable,
            "counterexample": None}


def test_ordinal_sequence_scan(extra: bytes, count: int, start: int = HEADER_PREFIX) -> dict:
    """Greedy scan for an increasing run of row ordinals 0,1,2,... inside the body.

    Rows may be variable-length (or contain binary payloads), so a stride model cannot
    see them. This test answers a narrower question: does the payload contain a run of
    positions p_k with u32(p_k) == k for k = 0..count-1, i.e. is each row tagged with
    its 0-based row ordinal?
    """
    expected = 0
    positions: list[int] = []
    for pos in range(start, len(extra) - 4):
        if u32(extra, pos) == expected:
            positions.append(pos)
            expected += 1
            if expected >= count:
                break
    gaps = [positions[i + 1] - positions[i] for i in range(len(positions) - 1)]
    return {
        "rows_with_ordinal_prefix": len(positions),
        "row_count": count,
        "all_rows_tagged": len(positions) == count,
        "first_positions": positions[:8],
        "row_gaps_first": gaps[:8],
        "variable_row_lengths": len(set(gaps)) > 1 if gaps else None,
        "counterexample": None if len(positions) == count else
        (f"ordinal run stops at row {len(positions)} (positions found: {len(positions)} of "
         f"{count}); the tagged rows are not a complete 0-based run"),
    }


def test_periodic_u32_runs(extra: bytes, minimum: int = 8, top: int = 6) -> dict:
    """Find long runs of identical consecutive u32 values (template/padding signatures).

    A row layout that repeats a 4-byte default pattern shows up here even when the row
    boundaries themselves cannot be recovered.
    """
    try:
        import numpy as np
    except ImportError:
        return {"error": "numpy unavailable"}
    best: list[dict] = []
    for phase in range(4):
        length = (len(extra) - phase) // 4
        if length < minimum:
            continue
        words = np.frombuffer(extra[phase : phase + length * 4], dtype="<u4")
        change = np.nonzero(np.diff(words) != 0)[0]
        starts = np.concatenate(([0], change + 1))
        ends = np.concatenate((change + 1, [len(words)]))
        for begin, finish in zip(starts, ends):
            run = int(finish - begin)
            if run >= minimum:
                best.append({"byte_offset": int(begin) * 4 + phase,
                             "value_hex": int(words[begin]).to_bytes(4, "little").hex(),
                             "repeats": run})
    best.sort(key=lambda item: -item["repeats"])
    return {"min_repeats": minimum, "longest_runs": best[:top], "any_run": bool(best)}


def test_row_offset_at_candidate_offsets(extra: bytes, count: int,
                                         candidates: range) -> dict:
    """Search for a monotonic u32 offset array beginning at other header offsets.

    The direct b17 question is "is there a row offset/length table?". Checking only
    offset 12 is not enough: a table preceded by its own header would start later.
    """
    body_end = len(extra)
    passing = []
    for start in candidates:
        if count <= 0 or start + 4 * count > body_end:
            continue
        values = [u32(extra, start + 4 * i) for i in range(min(count, 8))]
        if all(values[i] < values[i + 1] for i in range(len(values) - 1)) \
                and values[0] <= start and values[-1] < body_end:
            passing.append({"start": start, "first_values": values})
    return {"candidates_tested": [candidates.start, candidates.stop, candidates.step],
            "passing_offsets": passing,
            "counterexample": None if passing else
            ("no candidate header offset yields a monotonic u32 offset array: for every "
             "tested offset the first 8 u32 values are not increasing or leave the body")}


def test_ordinal_slot_stride(extra: bytes, count: int, start: int = HEADER_PREFIX,
                             min_stride: int = 8, max_stride: int = 1024,
                             sample: int = 1000) -> dict:
    """Look for fixed-size slots whose first u32 is the 0-based row ordinal.

    This catches tables whose records are padded (so the ordinal/detail part is not
    contiguous) and needs only ``sample`` rows per stride to reject a stride.
    """
    if count <= 1:
        return {"best_strides": [], "note": "count too small"}
    probe_rows = min(count, sample)
    scored = []
    for stride in range(min_stride, max_stride + 1):
        hits = 0
        for row in range(probe_rows):
            pos = start + row * stride
            if pos + 4 > len(extra):
                break
            if u32(extra, pos) == row:
                hits += 1
        if hits == probe_rows:
            full_ok = all(start + row * stride + 4 <= len(extra)
                          and u32(extra, start + row * stride) == row for row in range(count))
            scored.append({"stride": stride, "probe_rows": probe_rows,
                           "ordinal_matches_all_rows": full_ok,
                           "bytes_covered": start + count * stride})
    scored.sort(key=lambda item: item["stride"])
    return {"best_strides": scored[:8],
            "slots_cover_file": any(item["bytes_covered"] == len(extra) for item in scored),
            "counterexample": None if scored else
            (f"no stride in {min_stride}..{max_stride} has u32(slot) == row ordinal for "
             f"the first {probe_rows} rows")}


def test_index_string_rows(body: bytes, count: int, start: int = HEADER_PREFIX) -> dict:
    """Rows of (u32 ordinal, u32 byte length, UTF-8 text) with ordinal == row index."""
    pos = start
    rows = []
    failed_at = None
    while pos + 8 <= len(body) and len(rows) < count:
        ordinal = u32(body, pos)
        length = u32(body, pos + 4)
        if ordinal != len(rows) or not (0 < length <= 4096) or pos + 8 + length > len(body):
            failed_at = {"row": len(rows), "offset": pos, "ordinal": ordinal, "length": length}
            break
        try:
            text = body[pos + 8:pos + 8 + length].decode("utf-8")
        except UnicodeDecodeError:
            failed_at = {"row": len(rows), "offset": pos, "length": length,
                         "reason": "text not UTF-8"}
            break
        if not text.isprintable():
            failed_at = {"row": len(rows), "offset": pos, "length": length,
                         "reason": "text not printable"}
            break
        rows.append({"row": len(rows), "stored_ordinal": ordinal, "length": length,
                     "text": text[:60], "text_offset": pos + 8})
        pos += 8 + length
    return {"rows_decoded": len(rows), "bytes_consumed": pos - start,
            "consistent_ordinal_and_length_prefix": failed_at is None and len(rows) == count,
            "first_failure": failed_at, "samples": rows[:6],
            "tail_bytes_after_rows": len(body) - (start + (pos - start))}


def verdict_for(extra: bytes, main: bytes | None) -> dict:
    count = header_count(extra)
    main_count = header_count(main) if main else None
    body = extra[HEADER_PREFIX:]
    report: dict = {
        "extra_size": len(extra),
        "header_count": count,
        "main_table_count": main_count,
        "count_matches_main_table": count is not None and count == main_count,
        "body_bytes_after_12": len(body),
        "fixed_stride_if_body_starts_at_12": (
            (len(body) // count, len(body) % count == 0) if count else None),
        "first_64_bytes_hex": extra[:64].hex(),
        "models": {},
    }
    models = report["models"]
    if count:
        models["row_offset_u32"] = test_row_offset_table(body, count, 4, HEADER_PREFIX)
        models["row_offset_u64"] = test_row_offset_table(body, count, 8, HEADER_PREFIX)
        models["row_length_u32"] = test_row_length_table(body, count, 4)
        models["row_length_u16"] = test_row_length_table(body, count, 2)
        stride, exact = report["fixed_stride_if_body_starts_at_12"] or (None, False)
        if exact and stride and stride <= 512:
            # `body` already excludes the 12-byte TAD header, so the first record is at 0.
            models["ordinal_fixed_stride"] = test_ordinal_fixed_stride(body, count, stride, 0)
        models["index_string_rows"] = test_index_string_rows(extra, count)
        models["row_offset_at_candidate_offsets"] = test_row_offset_at_candidate_offsets(
            extra, count, range(12, 65, 2))
        models["ordinal_slot_stride"] = test_ordinal_slot_stride(extra, count)
        models["ordinal_sequence_scan"] = test_ordinal_sequence_scan(extra, count)
        models["periodic_u32_runs"] = test_periodic_u32_runs(extra)

    offset_model = any(models.get(key, {}).get("monotonic") and models[key].get("fits")
                       for key in ("row_offset_u32", "row_offset_u64"))
    length_model = any(models.get(key, {}).get("sum_matches_body")
                       and models[key].get("all_lengths_plausible")
                       for key in ("row_length_u32", "row_length_u16"))
    ordinal_model = models.get("ordinal_fixed_stride", {}).get("ordinals_0_to_count_minus_1")
    string_model = models.get("index_string_rows", {}).get("consistent_ordinal_and_length_prefix")
    slot_strides = models.get("ordinal_slot_stride", {}).get("best_strides", [])
    scan = models.get("ordinal_sequence_scan", {})
    gaps = scan.get("row_gaps_first") or []
    scan_reliable = bool(scan.get("all_rows_tagged")) and bool(gaps) and min(gaps) >= 16
    if offset_model:
        model = "row_offset_table"
    elif length_model:
        model = "row_length_table"
    elif ordinal_model:
        model = "ordinal_keyed_fixed_stride_rows"
    elif string_model:
        model = "indexed_string_rows"
    elif slot_strides:
        model = "ordinal_keyed_slot_stride_rows"
    elif scan.get("rows_with_ordinal_prefix", 0) > 0:
        model = "ordinal_tagged_variable_rows"
        report["row_boundaries_recovered"] = False
        report["ordinal_scan_is_heuristic"] = True
        report["ordinal_scan_min_gap"] = min(gaps) if gaps else None
        if not scan_reliable:
            report["ordinal_scan_counterexample"] = (
                "greedy ordinal positions are not usable row starts: the closest two "
                f"positions are {min(gaps) if gaps else 'n/a'} bytes apart, which is too "
                "short for a record, so the scan latched onto a stray u32 holding the "
                "expected value inside the previous row")
    else:
        model = "opaque"
    report["model"] = model
    report["model_evidence"] = {
        "row_offset_table": ("falsified: no monotonic u32/u64 offset array of `count` entries "
                             "fits the body" if not offset_model else "supported"),
        "row_length_table": ("falsified: no u16/u32 length array sums to the body size"
                             if not length_model else "supported"),
        "ordinal_keyed_rows": ("falsified" if not ordinal_model else "supported"),
        "index_string_rows": ("falsified" if not string_model else "supported"),
        "row_offset_table_at_any_probed_offset": (
            "falsified: no monotonic offset array at header offsets 12..64"
            if not models.get("row_offset_at_candidate_offsets", {}).get("passing_offsets")
            else "supported"),
        "ordinal_slot_stride": ("supported" if slot_strides else "falsified"),
        "ordinal_sequence_scan": ("supported (heuristic: a complete 0..count-1 increasing "
                                  "u32 run exists, but individual positions can be off by a "
                                  "stray match)" if scan.get("all_rows_tagged") else
                                  "partial/falsified: see counterexample"),
        "periodic_u32_runs": ("%d run(s) of >= %d identical consecutive u32 values" % (
            len(models.get("periodic_u32_runs", {}).get("longest_runs", [])),
            models.get("periodic_u32_runs", {}).get("min_repeats", 0))
            if models.get("periodic_u32_runs", {}).get("any_run") else "none found"),
        "evidence_level": "L1 (installed archive bytes read with the workspace decoder)",
    }
    return report


def analyse_archive(db_path: Path, archive: str, extended: bool) -> dict:
    entries = dbdat.list_tables(db_path, archive)
    by_name = {PurePosixPath(e["path"]).name: e for e in entries}
    data, layout = dbdat._read_archive(db_path / archive)
    out: dict = {"archive": archive, "entries": len(entries), "extras": {}}
    for name in sorted(by_name):
        if not name.startswith("table_extra_"):
            continue
        table_id = int(name[len("table_extra_"):-len(".dat")])
        extra = dbdat._decompress_entry(data, layout["data_base"], by_name[name])
        main_name = f"table_{table_id}.dat"
        main = (dbdat._decompress_entry(data, layout["data_base"], by_name[main_name])
                if main_name in by_name else None)
        report = verdict_for(extra, main)
        report["extra_entry"] = name
        report["main_entry_present"] = main_name in by_name
        # ordinals at 12 bytes per record for the extra_3 family: report a partial check
        if report["model"] == "opaque":
            report["opaque_probe"] = {
                "u32_at_12": u32(extra, 12),
                "u32_at_16": u32(extra, 16),
                "u32_at_20": u32(extra, 20),
                "u16_at_8": u16(extra, 8),
                "note": ("counterexamples retained above; no per-row boundary model passed, "
                         "so no field offsets are claimed for this table"),
            }
        out["extras"][name] = report
        print(f"  {archive} {name}: model={report['model']} count={report['header_count']} "
              f"size={report['extra_size']}")
    return out


def analyse_save_game_db(path: Path, byte_strides: list[int], min_run: int = 64) -> dict:
    """Does a save-side game_db.dat carry any table_extra_N-style ordinal-keyed run?

    ``game_db.dat`` has no member-name/table directory (no nested ``fmf.`` magic, no
    ``table_*`` name strings, a single ``tad.`` magic), so extra tables cannot be
    enumerated by name. This scan looks for the structural signatures instead: runs
    where the record field at a fixed in-row position equals an increasing ordinal.
    """
    import re
    if not path.is_file():
        return {"path": str(path), "error": "file not found"}
    data = path.read_bytes()
    report: dict = {
        "path": str(path), "size": len(data),
        "header_32_hex": data[:32].hex(),
        "magic": data[:6].decode("latin1"),
        "nested_fmf_magic_count": len(re.findall(re.escape(bytes.fromhex("0201666d662e080000")),
                                                 data)),
        "tad_magic_count": len(re.findall(re.escape(b"\x03\x01tad."), data)),
        "table_name_string_hits": len(re.findall(re.escape(b"table_"), data)),
        "member_name_string_hits": len(re.findall(re.escape(b"game_db"), data)),
        "verdict": ("no name-keyed table directory: extra tables cannot be enumerated by "
                    "member name on the save side"),
        "ordinal_runs": {},
    }
    try:
        import numpy as np
    except ImportError:
        report["ordinal_runs"]["error"] = "numpy unavailable; run scan skipped"
        return report
    words = len(data) // 4
    # Four byte-phase uint32 views: view p holds the u32 at byte offset 4*i + p.
    views = []
    for phase in range(4):
        count = (len(data) - phase) // 4
        views.append(np.frombuffer(data[phase : phase + count * 4], dtype="<u4"))
    from math import gcd
    for byte_stride in byte_strides:
        # A byte-stride S run sits in one phase view with word stride S/gcd(S,4); odd byte
        # strides cycle through all four phase views, even ones through fewer, so every
        # phase view is scanned.
        stride = byte_stride // gcd(byte_stride, 4)
        best: list[dict] = []
        for phase, view in enumerate(views):
            total = len(view)
            for word_offset in range(stride):
                rows = (total - word_offset) // stride
                if rows < min_run:
                    continue
                idx = word_offset + np.arange(rows, dtype=np.int64) * stride
                values = view[idx].astype(np.int64)
                if rows < min_run + 1:
                    continue
                diffs = np.diff(values)
                change = np.nonzero(np.diff(diffs) != 0)[0]
                starts = np.concatenate(([0], change + 1))
                ends = np.concatenate((change + 1, [len(diffs)]))
                for begin, finish in zip(starts, ends):
                    step = int(diffs[begin])
                    elems = int(finish - begin) + 1   # elements in the arithmetic run
                    if elems < min_run or not 1 <= step <= 64:
                        continue
                    best.append({
                        "view_phase": phase, "word_offset": word_offset,
                        "word_stride": stride,
                        "run_start_byte": int(idx[begin]) * 4 + phase,
                        "run_elements": elems,
                        "value_step": step,
                        "rows_covered": elems * (4 // gcd(byte_stride, 4)),
                        "ordinal_at_run_start": int(values[begin]),
                    })
                if best and len(best) > 4000:
                    break
        best.sort(key=lambda item: (-item["run_elements"], item["run_start_byte"]))
        report["ordinal_runs"][f"byte_stride_{byte_stride}"] = {
            "word_stride_scanned": stride, "run_count": len(best), "runs": best[:5],
        }
        print(f"   byte stride {byte_stride}: {len(best)} runs >= {min_run} rows", flush=True)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="table_extra_N layout-model verdicts")
    parser.add_argument("--db-dir", type=Path, default=DEFAULT_GAME_DB,
                        help=f"installed database directory (default {DEFAULT_GAME_DB})")
    parser.add_argument("--extended", action="store_true",
                        help="accepted for compatibility; verdicts are always full")
    parser.add_argument("--out", type=Path, default=OUT_JSON)
    parser.add_argument("--save-game-db", type=Path, default=None,
                        help="optional decoded save-side game_db.dat for the structural scan")
    args = parser.parse_args()
    db_dir = args.db_dir
    if not (db_dir / "client_db.dat").is_file():
        print(f"error: client_db.dat not found under {db_dir}", file=sys.stderr)
        return 2
    try:
        report = {
            "source": str(db_dir),
            "evidence_level": "L1 (installed game archives, workspace decoder, read-only)",
            "model_tests": ["row_offset_table(u32/u64)", "row_length_table(u16/u32)",
                            "ordinal_keyed_fixed_stride_rows", "indexed_string_rows",
                            "opaque (fallback with counterexamples)"],
            "archives": {},
        }
        for archive in ("client_db.dat", "server_db.dat"):
            print(f"== {archive}")
            report["archives"][archive] = analyse_archive(db_dir, archive, args.extended)
        opaque = [(archive, name) for archive, data in report["archives"].items()
                  for name, extra in data["extras"].items() if extra["model"] == "opaque"]
        report["tables_without_model"] = [f"{a}:{n}" for a, n in opaque]
        if args.save_game_db:
            print(f"== save-side scan {args.save_game_db}")
            report["save_side"] = analyse_save_game_db(args.save_game_db,
                                                       [38, 82, 127, 181, 250])
            print(json.dumps({k: v for k, v in report["save_side"].items()
                              if k != "ordinal_runs"}, ensure_ascii=False, indent=2))
            print("ordinal runs:", json.dumps(report["save_side"]["ordinal_runs"],
                                              ensure_ascii=False))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        print("verdict JSON:", args.out)
        print("tables without a model:", report["tables_without_model"] or "none")
        return 1 if opaque else 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
