#!/usr/bin/env python3
"""Member typed-header census for FM24 `.fm` saves (b37, read-only).

Every save member starts with a small typed header. From fm.exe static
evidence (sub_14196CF40 / sub_1418C67A0 / sub_1418C6990, see
reports/save_decode/IDA_LOAD_CHAIN.md 7.1) the on-disk order is:

    [u8 version][u8 flag][4CC tag][u16 subtype]  (optionally +1 byte if version <= 2)

and the 4CC tag is the *extension* of the directory entry packed big-endian
by sub_14196CF40 (<=4 chars, space padded). Because ".dat" packs to
0x2E646174, its little-endian bytes read back as "tad." -- which is why
earlier reports called it a magic, and why no "tad." literal exists in
fm.exe.

This script checks, for each member, that dword@+2 equals
pack4(directory extension) and reports the tag/subtype/flag census. It is
an independent L1 cross-check of the L3 decompiler reading. It never writes
outside the workspace and never modifies the source save.

Usage:
  python -I scripts/member_prefix_census.py
  python -I scripts/member_prefix_census.py --save "reports/save_decode/samples/1 1-大连人.fm"
  python -I scripts/member_prefix_census.py --all-samples --json reports/save_decode/member_prefix_census.json

Exit codes: 0 all members match, 1 mismatches found, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.dont_write_bytecode = True

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import modding_read_save as mrs  # noqa: E402  (read-only import; never modified)


def pack4(text: str) -> int:
    """Mirror sub_14196CF40: pack a short name into a big-endian 4CC.

    Branch layout is taken from the decompiled code, not guessed:
      len 1 -> (c0<<24) | 0x202020 ; len 2 -> (c0<<24)|(c1<<16)|0x2020
      len 3 -> (c0<<24)|(c1<<16)|(c2<<8)|0x20 ; len >= 4 -> first 4 bytes
    """
    raw = text.encode("utf-8")
    n = len(raw)
    if n == 1:
        return (raw[0] << 24) | 0x202020
    if n == 2:
        return (raw[0] << 24) | (raw[1] << 16) | 0x2020
    if n == 3:
        return (raw[0] << 24) | (raw[1] << 16) | (raw[2] << 8) | 0x20
    return int.from_bytes(raw[:4], "big")


def census_one(path: Path) -> dict[str, object]:
    info = mrs.parse_save(path)
    blob = path.read_bytes()
    base = info["data_base_absolute"]
    entries = info["entries"]

    ok = 0
    short = []
    mismatches = []
    tags: collections.Counter[str] = collections.Counter()
    versions: collections.Counter[int] = collections.Counter()
    flags: collections.Counter[int] = collections.Counter()
    ext_counts: collections.Counter[str] = collections.Counter()
    subtypes: dict[str, collections.Counter[int]] = collections.defaultdict(collections.Counter)

    for entry in entries:
        off = base + entry["offset"]
        frame = blob[off:off + entry["packed_size"]]
        decoded = mrs.decompress_frame(frame, entry["size"])
        ext = entry["extension"]
        ext_counts[ext] += 1
        if len(decoded) < 8:
            short.append({"path": entry["path"], "size": len(decoded)})
            continue
        version = decoded[0]
        flag = decoded[1]
        tag_raw = decoded[2:6]
        subtype = int.from_bytes(decoded[6:8], "little")
        expected = pack4(ext)
        got = int.from_bytes(tag_raw, "little")
        versions[version] += 1
        flags[flag] += 1
        tags[tag_raw.decode("latin-1")] += 1
        subtypes[ext][subtype] += 1
        if got == expected:
            ok += 1
        else:
            mismatches.append({
                "path": entry["path"], "extension": ext,
                "expected_dword": hex(expected), "observed_dword": hex(got),
                "observed_bytes": tag_raw.hex(" "),
            })

    return {
        "save": str(path),
        "members": len(entries),
        "tag_matches_extension_pack": ok,
        "mismatches": len(mismatches),
        "short_members": short,
        "mismatch_samples": mismatches[:20],
        "version_bytes": {str(k): v for k, v in sorted(versions.items())},
        "flag_bytes": {str(k): v for k, v in sorted(flags.items())},
        "tags": dict(tags.most_common()),
        "extensions": dict(ext_counts.most_common()),
        "subtypes_by_extension": {
            ext: {str(k): v for k, v in sorted(counter.items())}
            for ext, counter in sorted(subtypes.items())
        },
        "pack_note": "pack4('.dat')=0x2E646174; little-endian bytes = 74 61 64 2E = 'tad.'",
    }


def default_samples() -> list[Path]:
    return sorted((ROOT / "reports" / "save_decode" / "samples").glob("*.fm"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Census save-member typed headers and check tag == pack4(extension)")
    parser.add_argument("--save", type=Path, action="append", default=[],
                        help="save file to census (repeatable; default: all samples)")
    parser.add_argument("--all-samples", action="store_true",
                        help="explicitly use every reports/save_decode/samples/*.fm")
    parser.add_argument("--json", type=Path, default=None,
                        help="write machine-readable report here (workspace only)")
    args = parser.parse_args()

    targets = args.save or default_samples()
    if not targets:
        print("error: no save files found (pass --save)", file=sys.stderr)
        return 2
    for path in targets:
        if not path.exists():
            print(f"error: save not found: {path}", file=sys.stderr)
            return 2

    reports = []
    total_members = total_ok = total_bad = 0
    for path in targets:
        report = census_one(path)
        reports.append(report)
        total_members += report["members"]
        total_ok += report["tag_matches_extension_pack"]
        total_bad += report["mismatches"]
        print(f"{path.name}")
        print(f"  members                     : {report['members']}")
        print(f"  tag@+2 == pack4(extension)  : {report['tag_matches_extension_pack']}/{report['members']}")
        print(f"  extensions                  : {report['extensions']}")
        print(f"  version bytes               : {report['version_bytes']}")
        print(f"  flag bytes                  : {report['flag_bytes']}")
        print(f"  tags (as read)              : {report['tags']}")
        for ext, subs in report["subtypes_by_extension"].items():
            print(f"  subtypes {ext:<6}          : {subs}")
        for item in report["mismatch_samples"][:5]:
            print(f"  MISMATCH {item['path']}: expected {item['expected_dword']} "
                  f"got {item['observed_dword']} ({item['observed_bytes']})")

    print(f"\ntotal: {total_ok}/{total_members} members match, {total_bad} mismatches")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps({"saves": reports,
                        "totals": {"members": total_members,
                                   "matched": total_ok,
                                   "mismatches": total_bad}},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print(f"report: {args.json}")

    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
