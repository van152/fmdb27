#!/usr/bin/env python3
"""b37: per-offset census of the opaque ``game_info.dat`` region (bytes 25..257).

Decompresses ``game_info.dat`` from every workspace save sample, aligns the four
copies byte by byte and classifies each offset (all-sample constant / version text /
sample specific / possible cross-member linkage). The point is to replace the phrase
"offset 25-257 still holds opaque data" with a per-offset table plus a falsifiable
fingerprint hypothesis list.

Read-only: samples are read from ``reports/save_decode/samples/``; the only write is
``reports/save_decode/game_info_census.json``.

Usage:
    python -I scripts/game_info_census.py
    python -I scripts/game_info_census.py --json reports/save_decode/game_info_census.json

Exit codes: 0 = completed, 1 = a sample lacked game_info.dat, 2 = usage / fatal error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "reports" / "save_decode" / "samples"
DEFAULT_JSON = ROOT / "reports" / "save_decode" / "game_info_census.json"
OPAQUE_WINDOW = (25, 258)

if str(ROOT / "tools" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools" / "python"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

import modding_read_save as save_reader  # read-only reuse


def printable_runs(data: bytes, minimum: int = 4) -> list[dict]:
    runs = []
    for match in re.finditer(rb"[\x20-\x7e]{%d,}" % minimum, data):
        runs.append({"offset": match.start(), "length": match.end() - match.start(),
                     "text": match.group().decode("latin1")})
    return runs


def classify(values: list[int]) -> str:
    if len(set(values)) == 1:
        return "constant"
    return "variant"


def analyse(samples: list[Path]) -> dict:
    copies: dict[str, bytes] = {}
    for sample in samples:
        info = save_reader.parse_save(sample)
        entry = next((e for e in info["entries"]
                      if Path(e["path"]).name == "game_info.dat"), None)
        if entry is None:
            raise ValueError(f"game_info.dat not found in {sample.name}")
        data = sample.read_bytes()
        frame = data[entry["absolute_offset"]:
                     entry["absolute_offset"] + int(entry["packed_size"])]
        copies[sample.stem] = save_reader.decompress_frame(frame, int(entry["size"]))

    names = list(copies)
    lengths = {name: len(copies[name]) for name in names}
    if len(set(lengths.values())) != 1:
        raise ValueError(f"game_info.dat lengths differ across samples: {lengths}")
    size = lengths[names[0]]

    per_offset = []
    for offset in range(size):
        values = [copies[name][offset] for name in names]
        per_offset.append({"offset": offset, "values": values,
                           "classification": classify(values)})

    runs = []
    for row in per_offset:
        if runs and runs[-1]["classification"] == row["classification"] \
                and runs[-1]["offset_end"] == row["offset"]:
            runs[-1]["offset_end"] = row["offset"] + 1
            runs[-1]["values_by_sample"].append(row["values"])
        else:
            runs.append({"offset_start": row["offset"], "offset_end": row["offset"] + 1,
                         "classification": row["classification"],
                         "values_by_sample": [row["values"]]})
    for run in runs:
        run["length"] = run["offset_end"] - run["offset_start"]
        if run["length"] > 24:
            run["values_by_sample"] = run["values_by_sample"][:6]
            run["values_truncated_after"] = 6

    window_start, window_end = OPAQUE_WINDOW
    window = [row for row in per_offset if window_start <= row["offset"] < window_end]
    window_runs = [run for run in runs
                   if run["offset_start"] < window_end and run["offset_end"] > window_start]
    window_variant_offsets = [row["offset"] for row in window
                             if row["classification"] == "variant"]

    # Cross-member linkage probes: does game_info repeat game_db facts?
    linkage = []
    for sample in samples:
        info = save_reader.parse_save(sample)
        db_entry = next((e for e in info["entries"]
                         if Path(e["path"]).name == "game_db.dat"), None)
        if db_entry is None:
            continue
        game = copies[sample.stem]
        raw = sample.read_bytes()
        db_frame = raw[db_entry["absolute_offset"]:
                       db_entry["absolute_offset"] + int(db_entry["packed_size"])]
        db_decoded = save_reader.decompress_frame(db_frame, int(db_entry["size"]))
        size_u32 = int(db_entry["size"]) & 0xFFFFFFFF
        probes = {
            "game_db_decompressed_size": int(db_entry["size"]),
            "game_db_decompressed_size_u64_present": (
                struct.pack("<Q", int(db_entry["size"])) in game),
            "game_db_decompressed_size_u32_present": (
                struct.pack("<I", size_u32) in game),
            "game_db_decompressed_size_u32_offsets": [
                offset for offset in range(size - 4)
                if struct.unpack_from("<I", game, offset)[0] == size_u32],
            "game_db_sha256_digest_in_game_info": (
                bytes.fromhex(hashlib.sha256(db_decoded).hexdigest()) in game),
            "game_db_first_16_bytes_in_game_info": db_decoded[:16] in game,
            "game_db_packed_size_present": (
                struct.pack("<Q", int(db_entry["packed_size"])) in game),
            "save_file_size_present": (
                struct.pack("<Q", len(raw)) in game or struct.pack("<I", len(raw)) in game),
            "sha256_digest_of_game_info_elsewhere": None,
        }
        linkage.append({"sample": sample.stem, **probes})

    return {
        "samples": names,
        "sample_sha256": {name: hashlib.sha256(copies[name]).hexdigest() for name in names},
        "size": size,
        "identical_across_all_samples": len({copies[n] for n in names}) == 1,
        "constant_offsets": sum(1 for row in per_offset if row["classification"] == "constant"),
        "variant_offsets": sum(1 for row in per_offset if row["classification"] == "variant"),
        "runs": runs,
        "opaque_window": {"start": window_start, "end": window_end,
                          "variant_offset_count": len(window_variant_offsets),
                          "variant_offsets": window_variant_offsets,
                          "runs": window_runs,
                          "per_offset": window},
        "printable_runs": printable_runs(copies[names[0]]),
        "linkage_probes": linkage,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="game_info.dat per-offset census")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON,
                        help="machine-readable output path")
    args = parser.parse_args()
    samples = sorted(SAMPLES.glob("*.fm"))
    if not samples:
        print(f"error: no save samples under {SAMPLES}", file=sys.stderr)
        return 2
    try:
        report = analyse(samples)
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    window = report["opaque_window"]
    print(f"samples: {len(report['samples'])}, game_info size {report['size']} bytes")
    print(f"identical across samples: {report['identical_across_all_samples']}")
    print(f"constant offsets {report['constant_offsets']} / "
          f"variant offsets {report['variant_offsets']}")
    print(f"opaque window {window['start']}..{window['end']}: "
          f"{window['variant_offset_count']} variant offsets "
          f"({', '.join(str(o) for o in window['variant_offsets'][:24])}"
          f"{'...' if len(window['variant_offsets']) > 24 else ''})")
    print(f"printable runs: {len(report['printable_runs'])}")
    for run in report["printable_runs"][:12]:
        print(f"   {run['offset']:>5} {run['length']:>4} {run['text'][:60]}")
    print("report:", args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
