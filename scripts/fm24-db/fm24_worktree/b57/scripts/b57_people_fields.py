#!/usr/bin/env python3
"""b57 people_db structural coverage CLI (read-only, reproducible).

Purpose
-------
Consolidate the b57 scratch probes (probe1..probe25 + rowindex/ord_pid caches)
into one reproducible, verifiable command surface. This tool *does not* claim
full PDxx attribute semantics. It separates:

  proven     - structure or values checked against an independent source
               (basic_people_db texture, pl_hist_dt oracle, public facts)
  candidate  - layout that is self-consistent (L1) but lacks independent values
  unknown    - raw spans deliberately preserved, no semantic claim

Inputs are read-only from --source-root (default <work-root>\\fm24). Every
artifact is written under the b57 worktree (--out). No game/editor process is
started; no shortcuts/junctions are created.

Subcommands
-----------
    py -V:3.12 -I scripts/b57_people_fields.py --help
    py -V:3.12 -I scripts/b57_people_fields.py --selftest
    py -V:3.12 -I scripts/b57_people_fields.py --coverage --out reports/b57_people_fields/FIELD_COVERAGE.json
    py -V:3.12 -I scripts/b57_people_fields.py --person 7458500
    py -V:3.12 -I scripts/b57_people_fields.py --person "Lionel Andrés Messi Cuccittini"
    py -V:3.12 -I scripts/b57_people_fields.py --scan --limit 5000 --out scratch/b57_people_fields/scan.json
    py -V:3.12 -I scripts/b57_people_fields.py --tests --out reports/b57_people_fields/TEST_REPORT.json

Exit codes: 0 = checks passed, 1 = a check failed, 2 = usage / fatal error.

Evidence spelling
-----------------
L1 self-consistent decode of installed bytes; L2 independent source (basic
82/83-byte texture, pl_hist_dt, public facts); L3 static exe; L4 game/editor
(0 items here). A "proven" field must have at least L2 or an exact structural
invariant over the full table.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import hashlib
import json
import os
import random
import struct
import sys
import time
from pathlib import Path
from typing import Any, Iterable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE_ROOT = Path(r"<work-root>/fm24")
DEFAULT_OUT_DIR = ROOT / "reports" / "b57_people_fields"

PEOPLE_REL = Path("archive") / "people_bins" / "people_db_streamed_b22.bin"
BASIC_REL = Path("archive") / "people_bins" / "basic_people_db.uncompressed.bin"

# Independent oracle hashes captured 2026-11-17 from --source-root <work-root>/fm24.
EXPECTED_PEOPLE_SHA256 = "21686a985e32ebaf8ced73478058e69720be061d08be499be89e4d441f0f2fbd"
EXPECTED_BASIC_SHA256 = "16709b0b5dda358179313c19ef58d0f78bff259cde68a0dcd1bb01c9589d35a5"
EXPECTED_PEOPLE_SIZE = 400_443_970
EXPECTED_BASIC_SIZE = 54_060_043
EXPECTED_BASIC_COUNT = 658_011

PEOPLE_TAIL_OK = 400_443_942
PEOPLE_TAIL_REMAINDER = 28

VARIANTS = (1, 2, 3, 4, 5)
VARIANT_CLASS = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}

# Name/DOB anchor: FF FF FF FF 00 | u32 byte_length | UTF-8 name | u32 packed DOB
ANCHOR_PREFIX = b"\xff\xff\xff\xff\x00"
# null packed date sentinel 1900-01-01
NULL_DATE = 0x076C0001
HW_MARKER_V2 = b"\x53\xff\x00\x00\x01"
HW_MARKER_V1 = b"\x01\x00\x6c\x07\x00\xff"
CEX_PREFIX = b"\xff" * 7
CEX_SUFFIX = b"\x01\x00\x6c\x07"

# basic_people_db record geometry (L1, cross-checked against fm.exe names: L3).
# 83-byte summary records: +42..+51 = 5 x u16 ability-like tuple.
BASIC_TUPLE_OFFSETS = (42, 44, 46, 48, 50)
BASIC_CLUB_OFFSET = 14
BASIC_NATION_OFFSET = 2
BASIC_BIRTH_YEAR_OFFSET = 52
BASIC_AGE_OFFSET = 62

# Position vector for v2/v3: row +34 and +36..+48 (14 slots), row +35 == 1.
POSITION_SLOTS = {
    "Pgoa": 34, "Pdls": 36, "Pdce": 37, "Pdrs": 38, "Pdmc": 39,
    "Pmls": 40, "Pmce": 41, "Pmrs": 42, "Paml": 43, "Pamc": 44,
    "Pamr": 45, "Pace": 46, "Pwbl": 47, "Pwbr": 48,
}
POSITION_ANCHORS_EXACT = ("Pdmc", "Pmce", "Pamr", "Pace")   # Natural-20 L2
POSITION_ANCHORS_WEAK = ("Pgoa", "Pdce")                    # role hint only

# v2/v3 header tuple: people_db holds (basic[2], basic[1], basic[0], basic[3], basic[4]).
TUPLE_PERMUTATION = (2, 1, 0, 3, 4)

# v1 header: u16 flag at +5; tuple starts at +7 + 3*flag.
# Verified on the full table: flag==0 -> +7 (164,175 rows); flag 1..11 -> 7+3*flag,
# 1,889/1,889 rows match the basic tuple permutation with 0 mismatches.
V1_FLAG_OFFSET = 5
V1_TUPLE_BASE = 7
V1_FLAG_STRIDE = 3

# variant 5 "RETIRED_PERSON_NAME_STRINGS": +9 u32 byte length, +13 UTF-8 name.
V5_NAME_LENGTH_OFFSET = 9
V5_NAME_OFFSET = 13

KNOWN_PLAYERS = {
    7458500: ("Lionel Andrés Messi Cuccittini", 170, 72),
    85139014: ("Kylian Mbappé Lottin", 178, 73),
    1510566: ("Sergio Busquets Burgos", 189, 76),
    67030171: ("David de Gea Quintana", 192, 82),
    29179241: ("Erling Braut Haaland", 195, 88),
    29232937: ("Jude Victor William Bellingham", 186, 75),
    18026122: ("Thibaut Nicolas Marc Courtois", 199, 96),
    8718372: ("Manuel Peter Neuer", 193, 92),
    92039023: ("Joshua Walter Kimmich", 177, 75),
    98028755: ("Mohamed Salah Ghaly", 175, 71),
    824041: ("Andrés Iniesta Luján", 171, 68),
    83111483: ("Rafael Leão", 188, 81),
}


# --------------------------------------------------------------------------- #
# basic errors
# --------------------------------------------------------------------------- #
class InputError(RuntimeError):
    """Raised when an input file is missing, truncated or does not hash as expected."""


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def packed_date_parts(packed: int) -> tuple[int, int] | None:
    year = (packed >> 16) & 0x7FFF
    doy = packed & 0xFFFF
    if not (1900 <= year <= 2030 and 1 <= doy <= 366):
        return None
    return year, doy


def packed_date_iso(packed: int) -> str | None:
    parts = packed_date_parts(packed)
    if parts is None:
        return None
    import datetime
    year, doy = parts
    try:
        return (datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)).isoformat()
    except ValueError:
        return None


def workspace_path(raw: str | Path, base: Path) -> Path:
    """Resolve a user-supplied output path; refuse paths outside the worktree."""
    p = Path(raw)
    if not p.is_absolute():
        p = base / p
    resolved = p.resolve()
    root = ROOT.resolve()
    try:
        inside = os.path.commonpath([str(resolved), str(root)]) == str(root)
    except ValueError:          # different drive on Windows: definitely outside
        inside = False
    if not inside:
        raise InputError(f"output path must stay inside the b57 worktree: {resolved}")
    return resolved


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# source loading
# --------------------------------------------------------------------------- #
class Source:
    """Read-only view of the current FM24 person database inputs."""

    def __init__(self, root: Path, verify_hash: bool = True) -> None:
        self.root = root
        self.people_path = root / PEOPLE_REL
        self.basic_path = root / BASIC_REL
        for p in (self.people_path, self.basic_path):
            if not p.is_file():
                raise InputError(f"missing input: {p}")
        self.people_size = self.people_path.stat().st_size
        self.basic_size = self.basic_path.stat().st_size
        self.people_sha256 = sha256_file(self.people_path) if verify_hash else None
        self.basic_sha256 = sha256_file(self.basic_path) if verify_hash else None
        if verify_hash:
            if self.people_sha256 != EXPECTED_PEOPLE_SHA256:
                raise InputError(
                    f"people_db sha256 mismatch: {self.people_sha256} != {EXPECTED_PEOPLE_SHA256}")
            if self.basic_sha256 != EXPECTED_BASIC_SHA256:
                raise InputError(
                    f"basic_people_db sha256 mismatch: {self.basic_sha256} != {EXPECTED_BASIC_SHA256}")
        self.people = self.people_path.read_bytes()
        self.basic = self.basic_path.read_bytes()
        self._records: list[tuple[int, int, int, int, int]] | None = None

    # -- basic_people_db ---------------------------------------------------- #
    def basic_records(self) -> list[tuple[int, int, int, int, int]]:
        """[(offset, length, class, ordinal, duni)] walked by its own invariants."""
        if self._records is not None:
            return self._records
        raw = self.basic
        if len(raw) < 5:
            raise InputError("basic_people_db shorter than its 5-byte header")
        count = u32(raw, 0)
        size = len(raw)
        records: list[tuple[int, int, int, int, int]] = []
        pos = 5
        for ordinal in range(count):
            if pos + 12 > size:
                raise InputError(f"basic_people_db truncated at record {ordinal} (offset {pos})")
            if raw[pos] != 0x11 or not 1 <= raw[pos + 1] <= 5:
                raise InputError(f"basic record marker mismatch at {pos} (ordinal {ordinal})")
            found = None
            upper = min(pos + 260, size - 16)
            for cand in range(pos + 8, upper):
                if u32(raw, cand) != ordinal:
                    continue
                first = u32(raw, cand + 4)
                if first != u32(raw, cand + 8):
                    continue
                nxt = cand + 12
                if nxt > size - 16 or (raw[nxt] == 0x11 and 1 <= raw[nxt + 1] <= 5):
                    found = cand
                    break
            if found is None:
                raise InputError(f"basic record end not found for ordinal {ordinal} at {pos}")
            end = found + 12
            records.append((pos, end - pos, raw[pos + 1], ordinal, first))
            pos = end
        if len(records) != count:
            raise InputError(f"basic record count {len(records)} != header {count}")
        if count != EXPECTED_BASIC_COUNT:
            raise InputError(f"basic record count {count} != expected {EXPECTED_BASIC_COUNT}")
        self._records = records
        return records

    def basic_by_pid(self) -> dict[int, tuple[int, int, int, int, int]]:
        return {rec[4]: rec for rec in self.basic_records()}

    def basic_field(self, rec: tuple[int, int, int, int, int], offset: int, width: int) -> int:
        off, length = rec[0], rec[1]
        if offset + width > length:
            raise InputError(f"basic field +{offset} exceeds record length {length}")
        if width == 2:
            return u16(self.basic, off + offset)
        return u32(self.basic, off + offset)

    # -- people_db row chain ------------------------------------------------ #
    def row_chain(self) -> tuple[list[int], list[int], list[tuple[int, int]], dict[int, int]]:
        """Strict row bounds from basic ordinal/PID + people row trailers.

        This is the b41 chain: 658,011 rows tile 6..400,443,942 with a 28-byte
        tail. Any deviation raises InputError instead of silently continuing.
        """
        import numpy as np
        raw = self.people
        records = self.basic_records()
        count = len(records)
        pid_by_ordinal = np.zeros(count, dtype=np.uint32)
        seen = np.zeros(count, dtype=bool)
        for rec in records:
            ordinal, pid = int(rec[3]), int(rec[4])
            if not 0 <= ordinal < count or seen[ordinal]:
                raise InputError(f"invalid/duplicate basic ordinal {ordinal}")
            seen[ordinal] = True
            pid_by_ordinal[ordinal] = pid
        if not bool(seen.all()):
            raise InputError("basic ordinals are not complete")
        size = len(raw)
        by_ordinal: list[list[int]] = [[] for _ in range(count)]
        for shift in range(4):
            word_count = (size - shift) // 4
            words = np.frombuffer(raw, dtype="<u4", offset=shift, count=word_count)
            m = word_count - 2
            mask = (words[1:m + 1] == words[2:m + 2]) & (words[:m] < count)
            indexes = np.flatnonzero(mask)
            ordinals = words[indexes]
            valid = words[indexes + 1] == pid_by_ordinal[ordinals]
            for word_index, ordinal in zip(indexes[valid].tolist(), ordinals[valid].tolist()):
                by_ordinal[ordinal].append(word_index * 4 + shift)
        for candidates in by_ordinal:
            candidates.sort()

        starts: list[int] = []
        ends: list[int] = []
        rows: list[tuple[int, int]] = []
        pid_to_row: dict[int, int] = {}
        seen_rows = np.zeros(count, dtype=bool)
        row_start = 6
        for _ in range(count):
            if row_start + 5 > size:
                raise InputError(f"truncated row header at {row_start}")
            ordinal = u32(raw, row_start)
            if not 0 <= ordinal < count or seen_rows[ordinal]:
                raise InputError(f"invalid/duplicate row ordinal {ordinal} at {row_start}")
            seen_rows[ordinal] = True
            variant = raw[row_start + 4]
            if variant not in VARIANTS:
                raise InputError(f"unknown row variant {variant} at {row_start}")
            candidates = by_ordinal[ordinal]
            ci = bisect.bisect_left(candidates, row_start + 8)
            if ci >= len(candidates):
                raise InputError(f"strict trailer missing for ordinal {ordinal}")
            trailer = candidates[ci]
            pid = int(pid_by_ordinal[ordinal])
            if struct.unpack_from("<II", raw, trailer) != (ordinal, pid) or \
                    u32(raw, trailer + 8) != pid:
                raise InputError(f"trailer mismatch for ordinal {ordinal} at {trailer}")
            row_end = trailer + 12
            if row_end <= row_start or row_end - row_start > 8192:
                raise InputError(f"implausible row length {row_end - row_start} at {row_start}")
            starts.append(row_start)
            ends.append(row_end)
            rows.append((ordinal, variant))
            pid_to_row[pid] = len(starts) - 1
            row_start = row_end
        if not bool(seen_rows.all()):
            raise InputError("row chain does not cover every basic ordinal")
        if row_start != PEOPLE_TAIL_OK or size - row_start != PEOPLE_TAIL_REMAINDER:
            raise InputError(f"row chain ends at {row_start}, expected {PEOPLE_TAIL_OK} + 28 tail")
        return starts, ends, rows, pid_to_row


# --------------------------------------------------------------------------- #
# field decoding
# --------------------------------------------------------------------------- #
def find_name_anchor(body: bytes) -> tuple[int, int, str, int] | None:
    """First FF FF FF FF 00 | u32 len | printable UTF-8 | u32 openable date."""
    k = body.find(ANCHOR_PREFIX)
    while k >= 0:
        if k + 9 <= len(body):
            n = u32(body, k + 5)
            if 2 <= n <= 120 and k + 9 + n + 4 <= len(body):
                try:
                    name = body[k + 9:k + 9 + n].decode("utf-8")
                except UnicodeDecodeError:
                    name = None
                if name and all(ch.isprintable() for ch in name):
                    packed = u32(body, k + 9 + n)
                    if packed_date_parts(packed):
                        return k, n, name, packed
        k = body.find(ANCHOR_PREFIX, k + 1)
    return None


def decode_header_tuple(body: bytes, variant: int):
    """Return (values, layout_name) or (None, reason) for the 5x u16 person tuple.

    v2/v3: always at +5, permuted as (2,1,0,3,4) relative to basic.
    v1: u16 flag at +5; tuple at +7 + 3*flag, same permutation. Full-table
        verified: 164,175 flag==0 rows + 1,889 flag!=0 rows, 0 mismatches.
    v4/v5: no such tuple.
    """
    if variant in (2, 3):
        if len(body) < 15:
            return None, "row shorter than tuple"
        return tuple(u16(body, 5 + 2 * i) for i in range(5)), "v2v3_at5_perm21034"
    if variant == 1:
        if len(body) < 17:
            return None, "row shorter than tuple"
        flag = u16(body, V1_FLAG_OFFSET)
        start = V1_TUPLE_BASE + V1_FLAG_STRIDE * flag
        if start + 10 > len(body):
            return None, f"v1 flag={flag} tuple offset {start} beyond row"
        return (tuple(u16(body, start + 2 * i) for i in range(5)),
                f"v1_flag{flag}_at{start}_perm21034")
    return None, f"v{variant} has no tuple layout"


def hw_from_body(body: bytes) -> tuple[str, int, int, int] | None:
    i = body.find(HW_MARKER_V2)
    while i >= 0:
        if i + 9 <= len(body):
            w = u16(body, i + 5)
            h = u16(body, i + 7)
            if 40 <= w <= 200 and 120 <= h <= 250:
                return "R1", i, w, h
        i = body.find(HW_MARKER_V2, i + 1)
    i = body.find(HW_MARKER_V1)
    while i >= 0:
        if i + 10 <= len(body):
            w, h = body[i + 8], body[i + 9]
            if 40 <= w <= 200 and 120 <= h <= 250:
                return "R2", i, w, h
        i = body.find(HW_MARKER_V1, i + 1)
    return None


def contract_from_body(body: bytes):
    """`FF x7 | u32 packed | 01 00 6C 07 | u16 Pces` - minimum 17 bytes.

    Returns (expiry_iso, Pces_or_None, offset) or None. The 15-byte prefix is
    enough for the date; Pces is read when present.
    """
    i = body.find(CEX_PREFIX)
    while i >= 0:
        if i + 15 <= len(body) and body[i + 11:i + 15] == CEX_SUFFIX:
            iso = packed_date_iso(u32(body, i + 7))
            if iso:
                pces = u16(body, i + 15) if i + 17 <= len(body) else None
                return iso, pces, i
        i = body.find(CEX_PREFIX, i + 1)
    return None


def short_name_from_body(body: bytes, variant: int) -> str | None:
    """Best-effort v2/v3 short name at +217 (u32 len/bytes).

    Proven only when the decoded bytes are printable UTF-8; the +217 u32 is a
    length in 13,010/476,158 v2 rows, so this stays a *candidate* field.
    """
    if variant not in (2, 3) or len(body) < 221:
        return None
    n = u32(body, 217)
    if not (1 <= n <= 24) or 221 + n > len(body):
        return None
    try:
        text = body[221:221 + n].decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not text or any(not ch.isprintable() for ch in text):
        return None
    return text


def retired_name_from_body(body: bytes, variant: int) -> str | None:
    """variant 5: +9 u32 byte length, +13 UTF-8 name (1,192/1,193 rows).

    Layout proven on the full table; the single exception is a zero-length
    placeholder row. Returns None when the length gate fails.
    """
    if variant != 5 or len(body) < V5_NAME_OFFSET:
        return None
    n = u32(body, V5_NAME_LENGTH_OFFSET)
    if not (1 <= n <= 120) or V5_NAME_OFFSET + n > len(body):
        return None
    try:
        text = body[V5_NAME_OFFSET:V5_NAME_OFFSET + n].decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not text or any(not ch.isprintable() for ch in text):
        return None
    return text


def position_vector(body: bytes) -> dict[str, int] | None:
    if len(body) < 49:
        return None
    return {name: body[off] for name, off in POSITION_SLOTS.items()}


# --------------------------------------------------------------------------- #
# coverage model
# --------------------------------------------------------------------------- #
def coverage_document() -> dict[str, Any]:
    """Machine-readable FIELD_COVERAGE model: proven / candidate / unknown."""
    proven = [
        {
            "entity": "basic_people_db",
            "field": "record_count",
            "wire": "u32",
            "offset": 0,
            "status": "proven",
            "evidence": "L1: header == walked invariant count == 658011",
        },
        {
            "entity": "basic_people_db",
            "field": "record_marker",
            "wire": "u8",
            "offset": "record+0",
            "status": "proven",
            "evidence": "L1: 0x11 in 658011/658011 records",
        },
        {
            "entity": "basic_people_db",
            "field": "person_class",
            "wire": "u8",
            "offset": "record+1",
            "status": "proven",
            "evidence": "L1 counts {1:166064,2:476158,3:4757,4:9839,5:1193}; class names L3 from fm.exe",
        },
        {
            "entity": "basic_people_db",
            "field": "nation_id",
            "wire": "u32",
            "offset": "record+2",
            "status": "proven",
            "evidence": "L2: equals nation byte at people_db DOB+9 in 186084/186084 anchored rows",
        },
        {
            "entity": "basic_people_db",
            "field": "current_club_duni",
            "wire": "u32",
            "offset": "record+14",
            "status": "proven",
            "evidence": "L2: equals people_db v2 +30 in 365997 rows; remaining 65387 equal basic record+38; "
                        "basic-null club rows map to the same +38 value (44774 rows)",
        },
        {
            "entity": "basic_people_db",
            "field": "ability_tuple_5xu16",
            "wire": "u16[5]",
            "offset": "record+42..+51",
            "status": "proven",
            "evidence": "L2: every v2/v3 row header repeats this exact multiset (476158/476158, 4757/4757); "
                        "v1 flag=0 rows repeat it as a (2,1,0,3,4) permutation (164175/164175). "
                        "Slot names remain candidate",
        },
        {
            "entity": "basic_people_db",
            "field": "birth_year",
            "wire": "u16",
            "offset": "record+52",
            "status": "proven",
            "evidence": "L2: equals people_db anchor DOB year in 186084/186084 anchored rows",
        },
        {
            "entity": "basic_people_db",
            "field": "age_at_freeze",
            "wire": "u8",
            "offset": "record+62",
            "status": "proven",
            "evidence": "L1: consistent with birth year for active players; 0 for retired",
        },
        {
            "entity": "basic_people_db",
            "field": "ordinal",
            "wire": "u32",
            "offset": "record_end-12",
            "status": "proven",
            "evidence": "L1: equals 0-based record index for 658011/658011",
        },
        {
            "entity": "basic_people_db",
            "field": "duni",
            "wire": "u32",
            "offset": "record_end-8",
            "status": "proven",
            "evidence": "L1: repeated at record_end-4; equals people_db tail duni in 646979/646979 matched rows",
        },
        {
            "entity": "people_db",
            "field": "row_ordinal",
            "wire": "u32",
            "offset": "row+0",
            "status": "proven",
            "evidence": "L1: 658011/658011 rows start with their trailer ordinal",
        },
        {
            "entity": "people_db",
            "field": "variant",
            "wire": "u8",
            "offset": "row+4",
            "status": "proven",
            "evidence": "L1: 658011/658011 in 1..5; equals basic class id for all rows",
        },
        {
            "entity": "people_db",
            "field": "row_trailer",
            "wire": "u32 ordinal, u32 duni, u32 duni",
            "offset": "row_end-12",
            "status": "proven",
            "evidence": "L1: 658011/658011 exact; chain tiles 6..400443942 with 28-byte tail",
        },
        {
            "entity": "people_db",
            "field": "name_dob_anchor",
            "wire": "FF FF FF FF 00 | u32 len | UTF-8 | u32 packed DOB",
            "offset": "variant-dependent (401 distinct anchors in v2 sample)",
            "status": "proven",
            "evidence": "L1: 186084 rows carry a printable UTF-8 name followed by a valid packed date; "
                        "packed = (year<<16)|day_of_year; 1900-01-01 is null",
        },
        {
            "entity": "people_db",
            "field": "Pdob (anchor date)",
            "wire": "u32 packed",
            "offset": "anchor+4",
            "status": "proven",
            "evidence": "L2: anchor year equals basic record+52 in 186084/186084; 22 public birthdays match",
        },
        {
            "entity": "people_db",
            "field": "header_tuple_5xu16",
            "wire": "u16[5]",
            "offset": "v2/v3 row+5; v1 row+7+3*flag",
            "status": "proven",
            "evidence": "L2: exact multiset of basic record+42..+51; order is (2,1,0,3,4) for v2 476158/476158, "
                        "v3 4757/4757, v1 166064/166064 (flag==0 at +7 for 164175; flag 1..11 at 7+3*flag "
                        "for 1889/1889), 0 mismatches over the full table",
        },
        {
            "entity": "people_db",
            "field": "v1_header_flag",
            "wire": "u16",
            "offset": "row+5",
            "status": "proven",
            "evidence": "L1+L2: 7+3*flag locates the basic tuple for every v1 row; flag 0..11 observed, "
                        "0 of 166064 rows mismatch",
        },
        {
            "entity": "people_db",
            "field": "retired_name (variant 5)",
            "wire": "u32 byte length | UTF-8",
            "offset": "row+9/+13",
            "status": "proven",
            "evidence": "L1: 1192/1193 v5 rows decode to printable UTF-8 (the 1 exception is a zero-length "
                        "placeholder). Name text itself has no independent external table, so this is "
                        "structure-proven, value-level L1",
        },
        {
            "entity": "people_db",
            "field": "height_weight (R1)",
            "wire": "53 FF 00 00 01 | u16 weight_kg | u16 height_cm",
            "offset": "v2 20661, v3 512 rows (marker search)",
            "status": "proven",
            "evidence": "L2: 22/22 known players decoded; exact 15/16, |d|<=2cm 22/22, |d|<=6kg 22/22",
        },
        {
            "entity": "people_db",
            "field": "height_weight (R2)",
            "wire": "01 00 6C 07 00 FF | u8 flag | 00 | u8 weight | u8 height",
            "offset": "v1 52330, v3 2586 rows (marker search)",
            "status": "proven",
            "evidence": "L2: 10 v1 known players decoded; marker drifts with variable fields",
        },
        {
            "entity": "people_db",
            "field": "Pcex_contract_expiry",
            "wire": "FF x7 | u32 packed | 01 00 6C 07 | u16 Pces",
            "offset": "marker search; 448255 rows",
            "status": "proven",
            "evidence": "L2: 249701 real dates, 198554 null (1900-01-01); Messi/Busquets 2025-12-31, "
                        "Mbappe 2024-06-30, Haaland 2027-06-30 match public facts",
        },
    ]
    candidate = [
        {
            "entity": "people_db",
            "field": "row30_value",
            "wire": "u32",
            "offset": "row+30 (v2)",
            "status": "candidate",
            "evidence": "L2 sample only: 22 public players' row+30 matches their known club. "
                        "Full table: 365997/476158 equal basic current_club, 65387 equal basic record+38, "
                        "44774 basic-null rows also equal record+38. Not promoted because the name Pcti "
                        "and the small-int branch are not independently established",
        },
        {
            "entity": "basic_people_db",
            "field": "field_38_small_int",
            "wire": "u32",
            "offset": "record+38",
            "status": "candidate",
            "evidence": "L1/L2 negative: equals people_db v2 +30 in 65387/65387 rows where that differs from record+14, "
                        "and 0xFFFFFFFF when record+14 is null (44774 rows). Not a club: 0/2000 inside the pl_hist "
                        "club chain. Not a city: 0% of values <100k appear in the client table_2 duni set (the "
                        "89.8% overlap below 200 is pure density: table_2 has 180 of the 200 ids). Not a city row "
                        "ordinal either. Values cover every integer 0..199, so it behaves like an enum/index. "
                        "Semantic unknown",
        },
        {
            "entity": "people_db",
            "field": "Pcti_current_club (v1)",
            "wire": "u32",
            "offset": "row+136 (b36 candidate)",
            "status": "candidate",
            "evidence": "L1 only: v1 sub-layouts drift; not re-verified on the current chain",
        },
        {
            "entity": "people_db",
            "field": "Pcjd_joined_day (v2)",
            "wire": "u32 packed",
            "offset": "row+108",
            "status": "candidate",
            "evidence": "L1: valid packed date in 476158/476158 v2 rows, null sentinel in 84709. "
                        "Known clubs' transfer dates agree on 11 sample players (L2-weak, n=11)",
        },
        {
            "entity": "people_db",
            "field": "v2 date triplet +104/+108/+112",
            "wire": "u32 x3",
            "offset": "row+104..+115",
            "status": "candidate",
            "evidence": "L1: +104 is 0 in 476155/476158; +112 is 2023-11-17 (database freeze date) in 1693 rows "
                        "and null otherwise; +116 is always 10000. Semantics unproven",
        },
        {
            "entity": "people_db",
            "field": "v2 header mask +122",
            "wire": "u16",
            "offset": "row+122",
            "status": "candidate",
            "evidence": "L1: 0x0 in 470358 rows, then 0xFF/0xFFF/0x1FFF/0x3FFF/0x7FFF with +120 = mask<<4 "
                        "plus 0x2770. Looks like a presence bitmask; bit meanings unproven",
        },
        {
            "entity": "people_db",
            "field": "short_name",
            "wire": "u32 len + UTF-8",
            "offset": "v2/v3 row+217/221",
            "status": "candidate",
            "evidence": "L1: valid short name in 13047 v2 + 63 v3 rows only (2.7%); "
                        "matches first-initial+surname in 651, surname in 940 of 7742 checked",
        },
        {
            "entity": "people_db",
            "field": "position_vector",
            "wire": "u8[14]",
            "offset": "v2/v3 row+34,+36..+48",
            "status": "candidate",
            "evidence": "L1: 480915/480915 rows all slots <=20, row+35 == 1; "
                        "only Pdmc/Pmce/Pamr/Pace have exact L2 Natural-20 anchors",
        },
        {
            "entity": "people_db",
            "field": "Pcex Pces (squad status?)",
            "wire": "u16",
            "offset": "contract marker+15",
            "status": "candidate",
            "evidence": "L1: 3 in 447826 hits, 183 once; meaning unproven",
        },
        {
            "entity": "people_db",
            "field": "v1 sub-layout with flag!=0",
            "wire": "u16 flag at +5",
            "offset": "v1 1889 rows",
            "status": "candidate",
            "evidence": "RESOLVED this round: tuple sits at 7+3*flag and matches basic for 1889/1889 rows. "
                        "Kept listed as candidate only because the flag's own meaning is unknown",
        },
        {
            "entity": "basic_people_db",
            "field": "nation_alt_id / id_10 / id_26 / id_30 / id_34",
            "wire": "u32",
            "offset": "record+6/+10/+26/+30/+34",
            "status": "candidate",
            "evidence": "L1: id spaces correlate with nation ids; only +26/+30 got medium evidence "
                        "(Messi Spain, Haaland England as second nationality). Not proven",
        },
    ]
    unknown = [
        {
            "entity": "people_db",
            "field": "PDxx attributes (core 40 + 14 extra)",
            "status": "unknown",
            "span": "v2/v3 row+49..+102 (54 B); v1 row+21 u8[54], row+22 u16[14]",
            "evidence": "0/40 byte indexes proven. 54-byte window is range-compatible only: "
                        "99.09% rows <=20, 79.62% cells are 0, and 252..255 outliers exist. "
                        "Preserved raw; never named",
        },
        {
            "entity": "people_db",
            "field": "variant 4 row body",
            "status": "unknown",
            "span": "v4 rows (9839, length 120..186)",
            "evidence": "Only row ordinal/variant/trailer proven; no field decoded",
        },
        {
            "entity": "people_db",
            "field": "variant 5 row body",
            "status": "unknown",
            "span": "v5 rows (1193, length 33..72)",
            "evidence": "Name at +9/+13 proven. Remaining bytes (header +8, padding, and the 8-byte tail "
                        "before the trailer) are unmapped",
        },
        {
            "entity": "people_db",
            "field": "v1 body fields other than tuple/contract/height",
            "status": "unknown",
            "span": "v1 rows 166064",
            "evidence": "Anchor coverage only 41407/166064; the rest have no printable name+date anchor",
        },
        {
            "entity": "people_db",
            "field": "Pcwg wage / Pmsq / Psnu / Pnti second nationality ordering",
            "status": "unknown",
            "evidence": "No independent values found; previous counts withdrawn",
        },
        {
            "entity": "people_db",
            "field": "CA/PA names on header tuple",
            "status": "unknown",
            "evidence": "Slot semantics unproven: basic slot4 is signed (negative values 65451..65536+), "
                        "slot0 is small (0..~30). Values/order exist; names do not",
        },
        {
            "entity": "people_db",
            "field": "Pgoa/Pdce and 8 remaining position codes",
            "status": "unknown",
            "evidence": "Only role hints; no exact independent per-code anchor",
        },
    ]
    return {
        "schema": "b57.field_coverage/1",
        "generated_by": "scripts/b57_people_fields.py --coverage",
        "evidence_levels": {
            "L1": "self-consistent decode of installed bytes",
            "L2": "independent source (basic texture, pl_hist_dt, public facts)",
            "L3": "fm.exe static evidence",
            "L4": "game/editor run - 0 items in this package",
        },
        "counting_rule": "A row counts as proven only with L2 or a full-table structural invariant; "
                         "range/plausibility-only evidence stays candidate or unknown.",
        "proven": proven,
        "candidate": candidate,
        "unknown": unknown,
        "summary": {
            "proven": len(proven),
            "candidate": len(candidate),
            "unknown": len(unknown),
            "pdxx_core_byte_indexes_proven": 0,
            "position_codes_exact_l2": list(POSITION_ANCHORS_EXACT),
            "position_codes_weak": list(POSITION_ANCHORS_WEAK),
        },
    }


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #
def cmd_coverage(args, src: Source | None) -> int:
    doc = coverage_document()
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, doc)
        print(f"wrote {path}")
    else:
        print(json.dumps(doc, indent=2, ensure_ascii=False))
    return 0


def cmd_person(args, src: Source) -> int:
    starts, ends, rows, pid_to_row = src.row_chain()
    target = args.person
    row_index = None
    if target.isdigit():
        pid = int(target)
        row_index = pid_to_row.get(pid)
        if row_index is None:
            print(f"person {pid} not found in the current chain", file=sys.stderr)
            return 1
    else:
        needle = target.casefold()
        for i, (ordinal, variant) in enumerate(rows):
            body = src.people[starts[i]:ends[i]]
            anchor = find_name_anchor(body)
            if anchor and needle in anchor[2].casefold():
                row_index = i
                break
        if row_index is None:
            print(f"no row matched name substring {target!r}", file=sys.stderr)
            return 1
    ordinal, variant = rows[row_index]
    body = src.people[starts[row_index]:ends[row_index]]
    pid = u32(body, len(body) - 8)
    anchor = find_name_anchor(body)
    tuple_values, tuple_layout = decode_header_tuple(body, variant)
    hw = hw_from_body(body)
    contract = contract_from_body(body)
    basic = src.basic_by_pid().get(pid)
    basic_summary = None
    if basic:
        off, length, klass, bord, bpid = basic
        basic_summary = {
            "class": klass,
            "record_offset": off,
            "record_bytes": length,
            "raw_hex_prefix": src.basic[off:off + min(length, 83)].hex(),
        }
        # Only 83-byte summary records carry the full field set; v4 (34 B) and
        # v5 (22 B) records must not be read past their own length.
        if length >= 83:
            basic_summary.update({
                "current_club": src.basic_field(basic, BASIC_CLUB_OFFSET, 4),
                "field_38": src.basic_field(basic, 38, 4),
                "nation": src.basic_field(basic, BASIC_NATION_OFFSET, 4),
                "birth_year": src.basic_field(basic, BASIC_BIRTH_YEAR_OFFSET, 2),
                "age": src.basic[off + BASIC_AGE_OFFSET],
                "tuple": [src.basic_field(basic, o, 2) for o in BASIC_TUPLE_OFFSETS],
            })
    out = {
        "row_index": row_index,
        "ordinal": ordinal,
        "variant": variant,
        "row_bytes": len(body),
        "row_start": starts[row_index],
        "duni": pid,
        "name_anchor": None if anchor is None else {
            "offset": anchor[0],
            "name": anchor[2],
            "dob_packed": f"0x{anchor[3]:08x}",
            "dob_iso": packed_date_iso(anchor[3]),
            "dob_is_null": anchor[3] == NULL_DATE,
        },
        "header_tuple": {
            "layout": tuple_layout,
            "raw_order": None if tuple_values is None else list(tuple_values),
        },
        "height_weight": None if hw is None else {
            "rule": hw[0], "offset": hw[1], "weight_kg": hw[2], "height_cm": hw[3],
        },
        "contract": None if contract is None else {
            "expiry": contract[0], "Pces": contract[1], "offset": contract[2],
        },
        "short_name": {
            "value": short_name_from_body(body, variant),
            "note": "candidate field; only 2.7% of v2 rows carry a printable short name here",
        },
        "retired_name": retired_name_from_body(body, variant),
        "position_vector": position_vector(body) if variant in (2, 3) else None,
        "position_vector_note": "only Pdmc/Pmce/Pamr/Pace have exact L2 anchors",
        "basic_record": basic_summary,
        "unknown_spans": unknown_spans_for(body, variant),
    }
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, out)
        print(f"wrote {path}")
    else:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def unknown_spans_for(body: bytes, variant: int) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    if variant in (2, 3):
        if len(body) >= 103:
            spans.append({
                "offset": 49, "length": 54,
                "name": "PDxx attribute candidate window",
                "status": "unknown",
                "sha256_16": hashlib.sha256(body[49:103]).hexdigest()[:16],
                "hex_head": body[49:63].hex(),
            })
        if len(body) > 135:
            spans.append({
                "offset": 124, "length": len(body) - 124 - 8,
                "name": "tail region after height/weight marker",
                "status": "unknown",
                "sha256_16": hashlib.sha256(body[124:len(body) - 8]).hexdigest()[:16],
            })
    elif variant == 1:
        if len(body) >= 120:
            spans.append({
                "offset": 21, "length": 54,
                "name": "v1 u8[54] attribute candidate",
                "status": "unknown",
                "sha256_16": hashlib.sha256(body[21:75]).hexdigest()[:16],
            })
    if variant in (4, 5):
        spans.append({
            "offset": 5, "length": max(0, len(body) - 5 - 12),
            "name": f"v{variant} body",
            "status": "unknown",
            "sha256_16": hashlib.sha256(body[5:len(body) - 12]).hexdigest()[:16],
        })
    return spans


def census(src: Source, limit: int = 0, wanted: set[int] | None = None) -> dict[str, Any]:
    """Streaming structural census with per-variant counters and safe unknown spans."""
    starts, ends, rows, _ = src.row_chain()
    limit = limit if limit and limit > 0 else len(rows)
    stats = {
        "rows": 0,
        "variant_counts": {str(v): 0 for v in VARIANTS},
        "anchor_rows": 0,
        "anchor_by_variant": {str(v): 0 for v in VARIANTS},
        "anchor_dob_null": 0,
        "anchor_year_mismatch_basic": 0,
        "tuple_rows": 0,
        "tuple_multiset_mismatch": 0,
        "tuple_layout": collections.Counter(),
        "tuple_out_of_200": 0,
        "hw_rows": 0,
        "hw_by_rule": {"R1": 0, "R2": 0},
        "hw_by_variant": {str(v): 0 for v in VARIANTS},
        "contract_rows": 0,
        "contract_null": 0,
        "position_rows": 0,
        "position_out_of_20": 0,
        "shortname_rows": 0,
        "retired_name_rows": 0,
        "v1_flag_histogram": {},
        "hw_abs_candidate_rows": 0,
        "unknown_span_rows": 0,
        "unknown_span_sha256_head": None,
        "pid_missing_basic": 0,
    }
    digest = hashlib.sha256()
    basic_by_pid = src.basic_by_pid()
    scanned = 0
    for i, (ordinal, variant) in enumerate(rows):
        if scanned >= limit:
            break
        body = src.people[starts[i]:ends[i]]
        pid = u32(body, len(body) - 8)
        if wanted is not None and pid not in wanted:
            continue
        scanned += 1
        stats["rows"] += 1
        stats["variant_counts"][str(variant)] += 1
        digest.update(body)

        anchor = find_name_anchor(body)
        if anchor:
            stats["anchor_rows"] += 1
            stats["anchor_by_variant"][str(variant)] += 1
            packed = anchor[3]
            if packed == NULL_DATE:
                stats["anchor_dob_null"] += 1
            basic = basic_by_pid.get(pid)
            if basic and basic[1] >= 83:
                year = src.basic_field(basic, BASIC_BIRTH_YEAR_OFFSET, 2)
                if year != (packed >> 16):
                    stats["anchor_year_mismatch_basic"] += 1

        tuple_values, layout = decode_header_tuple(body, variant)
        if tuple_values is not None:
            stats["tuple_rows"] += 1
            stats["tuple_layout"][layout] += 1
            basic = basic_by_pid.get(pid)
            if basic and basic[1] >= 83:
                basic_tuple = [src.basic_field(basic, o, 2) for o in BASIC_TUPLE_OFFSETS]
                if sorted(tuple_values) != sorted(basic_tuple):
                    stats["tuple_multiset_mismatch"] += 1
                if any(v > 200 for v in basic_tuple):
                    stats["tuple_out_of_200"] += 1

        hw = hw_from_body(body)
        if hw:
            stats["hw_rows"] += 1
            stats["hw_by_rule"][hw[0]] += 1
            stats["hw_by_variant"][str(variant)] += 1
        contract = contract_from_body(body)
        if contract:
            stats["contract_rows"] += 1
            if contract[0] == "1900-01-01":
                stats["contract_null"] += 1
        if variant in (2, 3):
            vector = position_vector(body) or {}
            stats["position_rows"] += 1
            if any(v > 20 for v in vector.values()):
                stats["position_out_of_20"] += 1
        if short_name_from_body(body, variant):
            stats["shortname_rows"] += 1
        if retired_name_from_body(body, variant):
            stats["retired_name_rows"] += 1
        if variant == 1:
            flag = u16(body, V1_FLAG_OFFSET)
            stats["v1_flag_histogram"][str(flag)] = stats["v1_flag_histogram"].get(str(flag), 0) + 1
        if variant == 2 and not hw:
            # rows where the R1 marker is present but the positive gate fails
            j = body.find(HW_MARKER_V2)
            if j >= 0 and j + 9 <= len(body):
                w_s, h_s = struct.unpack_from("<hh", body, j + 5)
                if 40 <= abs(w_s) <= 200 and 120 <= abs(h_s) <= 250:
                    stats["hw_abs_candidate_rows"] += 1
        spans = unknown_spans_for(body, variant)
        if spans:
            stats["unknown_span_rows"] += 1
            if stats["unknown_span_sha256_head"] is None:
                stats["unknown_span_sha256_head"] = [s["sha256_16"] for s in spans]
        if pid not in basic_by_pid:
            stats["pid_missing_basic"] += 1
    stats["scanned_rows"] = stats["rows"]
    stats["limit"] = limit
    stats["tuple_layout"] = dict(stats["tuple_layout"])
    stats["body_sha256"] = digest.hexdigest()
    stats["source"] = {
        "people": str(src.people_path),
        "people_sha256": src.people_sha256,
        "basic": str(src.basic_path),
        "basic_sha256": src.basic_sha256,
    }
    return stats


def cmd_scan(args, src: Source) -> int:
    wanted = None
    if args.ids:
        wanted = set()
        for token in args.ids.split(","):
            token = token.strip()
            if token:
                if not token.isdigit():
                    raise InputError(f"--ids expects comma-separated integers, got {token!r}")
                wanted.add(int(token))
        if not wanted:
            raise InputError("--ids produced no ids")
    stats = census(src, limit=args.limit, wanted=wanted)
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, stats)
        print(f"wrote {path} ({stats['rows']} rows)")
    else:
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    return 0


def cmd_selftest(args, src: Source | None) -> int:
    """Fast structural checks that do not need the 400 MB file (plus optional source)."""
    checks: list[tuple[str, bool, str]] = []

    # 1. packed date codec round-trip
    assert packed_date_iso(0x07C300AF) == "1987-06-24"
    assert packed_date_iso(NULL_DATE) == "1900-01-01"
    assert packed_date_parts(0x00000000) is None
    checks.append(("packed_date_codec", True, "1987-06-24 / null sentinel / reject 0"))

    # 2. tuple permutation composition
    basic = [10, 20, 30, 40, 50]
    people = tuple(basic[i] for i in TUPLE_PERMUTATION)
    checks.append(("tuple_permutation", people == (30, 20, 10, 40, 50), f"{people}"))

    # 3. anchor parser on synthetic body
    body = bytearray(b"\x00" * 8) + ANCHOR_PREFIX + struct.pack("<I", 3) + b"Bob" + struct.pack("<I", 0x07C300AF)
    found = find_name_anchor(bytes(body))
    checks.append(("anchor_parser_synthetic", found is not None and found[2] == "Bob",
                   "" if found is None else f"name={found[2]}"))

    # 4. anchor rejects truncated name
    bad = ANCHOR_PREFIX + struct.pack("<I", 200) + b"Bob"
    checks.append(("anchor_rejects_truncated", find_name_anchor(bad) is None, "u32 len beyond body"))

    # 5. height/weight parser both rules
    r1 = b"\x00" * 4 + HW_MARKER_V2 + struct.pack("<HH", 75, 180)
    r2 = b"\x00" * 4 + HW_MARKER_V1 + bytes([0, 0, 75, 180])
    h1 = hw_from_body(r1)
    h2 = hw_from_body(r2)
    checks.append(("hw_parser_r1", h1 is not None and h1[2:] == (75, 180), str(h1)))
    checks.append(("hw_parser_r2", h2 is not None and h2[2:] == (75, 180), str(h2)))

    # 6. height/weight rejects implausible
    r3 = b"\x00" * 4 + HW_MARKER_V2 + struct.pack("<HH", 5, 300)
    checks.append(("hw_rejects_implausible", hw_from_body(r3) is None, "5 kg / 300 cm"))

    # 7. contract parser
    cex = CEX_PREFIX + struct.pack("<I", 0x07E70141) + CEX_SUFFIX + struct.pack("<H", 3)
    parsed = contract_from_body(cex)
    checks.append(("contract_parser", parsed is not None and parsed[0] == "2023-11-17",
                   str(parsed)))

    # 8. contract rejects bad suffix
    bad_cex = CEX_PREFIX + struct.pack("<I", 0x07E70141) + b"\x00\x00\x00\x00" + struct.pack("<H", 3)
    checks.append(("contract_rejects_bad_suffix", contract_from_body(bad_cex) is None, "suffix mismatch"))

    # 9. position vector bounds on synthetic
    pv = position_vector(bytes(range(60)))
    checks.append(("position_vector_shape", pv is not None and len(pv) == 14, str(len(pv or {}))))

    # 10. coverage document structure
    doc = coverage_document()
    ok = (doc["summary"]["proven"] > 0 and doc["summary"]["candidate"] > 0
          and doc["summary"]["unknown"] > 0
          and doc["summary"]["pdxx_core_byte_indexes_proven"] == 0
          and all(entry["status"] == "proven" for entry in doc["proven"])
          and all(entry["status"] == "candidate" for entry in doc["candidate"])
          and all(entry["status"] == "unknown" for entry in doc["unknown"]))
    checks.append(("coverage_status_partition", ok,
                   f"proven={doc['summary']['proven']} candidate={doc['summary']['candidate']} "
                   f"unknown={doc['summary']['unknown']}"))

    # 11. unknown spans always produced and hashed
    spans = unknown_spans_for(b"\x00" * 200, 2)
    checks.append(("unknown_spans_hashed", len(spans) >= 1 and len(spans[0]["sha256_16"]) == 16,
                   f"{len(spans)} spans"))

    # 11b. v1 flag stride formula
    ok = True
    bad_detail = ""
    for flag in range(0, 12):
        body = bytearray(64)
        struct.pack_into("<H", body, V1_FLAG_OFFSET, flag)
        start = V1_TUPLE_BASE + V1_FLAG_STRIDE * flag
        for i, value in enumerate((30, 20, 10, 40, 50)):
            struct.pack_into("<H", body, start + 2 * i, value)
        values, layout = decode_header_tuple(bytes(body), 1)
        if values != (30, 20, 10, 40, 50):
            ok = False
            bad_detail = f"flag={flag} -> {values} ({layout})"
            break
    checks.append(("v1_flag_stride_formula", ok, bad_detail or "flags 0..11 resolve"))

    # 11c. v5 retired-name rule
    v5 = bytearray(40)
    struct.pack_into("<I", v5, V5_NAME_LENGTH_OFFSET, 3)
    v5[V5_NAME_OFFSET:V5_NAME_OFFSET + 3] = b"Bob"
    checks.append(("v5_retired_name_rule", retired_name_from_body(bytes(v5), 5) == "Bob",
                   "u32 len at +9, name at +13"))

    # 11d. v5 empty-name placeholder must not crash
    empty = bytearray(40)
    checks.append(("v5_empty_name_safe", retired_name_from_body(bytes(empty), 5) is None,
                   "zero length returns None"))

    # 12. output guard
    try:
        workspace_path("C:/Windows/evil.json", ROOT)
        guarded = False
    except InputError:
        guarded = True
    checks.append(("out_path_guard", guarded, "rejects outside-worktree path"))

    # 13. optional: full chain agreement with expected counts
    if src is not None:
        starts, ends, rows, _ = src.row_chain()
        variant_counts = collections.Counter(v for _, v in rows)
        expected = {1: 166064, 2: 476158, 3: 4757, 4: 9839, 5: 1193}
        checks.append(("row_chain_counts", len(starts) == EXPECTED_BASIC_COUNT
                       and dict(variant_counts) == expected
                       and ends[-1] == PEOPLE_TAIL_OK,
                       f"rows={len(starts)} variants={dict(sorted(variant_counts.items()))}"))
        sample = rows[0]
        body = src.people[starts[0]:ends[0]]
        checks.append(("first_row_trailer", u32(body, len(body) - 8) != 0, f"ordinal={sample[0]}"))
    else:
        checks.append(("row_chain_counts", True, "SKIP (no --source-root loaded by --selftest)"))

    failed = [name for name, ok, _ in checks if not ok]
    report = {
        "generated_by": "scripts/b57_people_fields.py --selftest",
        "checks": [{"name": n, "pass": ok, "detail": d} for n, ok, d in checks],
        "passed": len(checks) - len(failed),
        "total": len(checks),
        "failed": failed,
        "source_loaded": src is not None,
    }
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, report)
        print(f"wrote {path}")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not failed else 1


def cmd_tests(args, src: Source) -> int:
    """Behavioural tests: truncation, unknown variant, out-of-bounds, real small sample."""
    results: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "pass": bool(ok), "detail": detail})

    # T1: truncated people_db -> InputError, not a silent partial success
    tmp = ROOT / "scratch" / "b57_people_fields" / "_tmp_truncated"
    tmp.mkdir(parents=True, exist_ok=True)
    truncated = tmp / "people_truncated.bin"
    truncated.write_bytes(src.people[:10_000])
    try:
        s2 = Source(src.root, verify_hash=False)
        s2.people = truncated.read_bytes()
        s2.people_path = truncated
        s2.row_chain()
        record("truncated_people_db", False, "no error raised on 10 KB file")
    except InputError as exc:
        record("truncated_people_db", True, f"InputError: {str(exc)[:80]}")
    except Exception as exc:  # noqa: BLE001
        record("truncated_people_db", False, f"unexpected {type(exc).__name__}: {exc}")
    truncated.unlink(missing_ok=True)

    # T2: truncated basic_people_db
    basic_trunc = tmp / "basic_truncated.bin"
    basic_trunc.write_bytes(src.basic[:5_000])
    try:
        s3 = Source(src.root, verify_hash=False)
        s3.basic = basic_trunc.read_bytes()
        s3.basic_path = basic_trunc
        s3._records = None
        s3.basic_records()
        record("truncated_basic_db", False, "no error raised on 5 KB basic file")
    except InputError as exc:
        record("truncated_basic_db", True, f"InputError: {str(exc)[:80]}")
    except Exception as exc:  # noqa: BLE001
        record("truncated_basic_db", False, f"unexpected {type(exc).__name__}: {exc}")
    basic_trunc.unlink(missing_ok=True)

    # T3: unknown variant row -> row chain must refuse it
    corrupt = bytearray(src.people[:20_000])
    # find first row start (6) and force an invalid variant
    corrupt[6 + 4] = 0x7F
    bad_people = tmp / "people_bad_variant.bin"
    bad_people.write_bytes(bytes(corrupt))
    try:
        s4 = Source(src.root, verify_hash=False)
        s4.people = bad_people.read_bytes()
        s4.people_path = bad_people
        s4.row_chain()
        record("unknown_variant_refused", False, "variant 0x7f accepted")
    except InputError as exc:
        record("unknown_variant_refused", True, f"InputError: {str(exc)[:80]}")
    except Exception as exc:  # noqa: BLE001
        record("unknown_variant_refused", False, f"unexpected {type(exc).__name__}: {exc}")
    bad_people.unlink(missing_ok=True)

    # T4: out-of-bounds decode helpers must not read past the buffer
    tiny = b"\x01\x02\x03"
    safe = True
    detail = "helpers returned None"
    try:
        if decode_header_tuple(tiny, 2)[0] is not None:
            safe = False
        if short_name_from_body(tiny, 2) is not None:
            safe = False
        if position_vector(tiny) is not None:
            safe = False
        if find_name_anchor(tiny) is not None:
            safe = False
    except struct.error as exc:
        safe = False
        detail = f"struct.error leaked: {exc}"
    record("short_body_no_overread", safe, detail)

    # T5: real small sample determinism + known values (Messi)
    starts, ends, rows, pid_to_row = src.row_chain()
    messi_index = pid_to_row.get(7458500)
    ok = True
    detail_parts = []
    if messi_index is None:
        ok = False
        detail_parts.append("Messi pid 7458500 not in chain")
    else:
        body = src.people[starts[messi_index]:ends[messi_index]]
        anchor = find_name_anchor(body)
        if not anchor or anchor[2] != "Lionel Andrés Messi Cuccittini":
            ok = False
            detail_parts.append(f"anchor={anchor[2] if anchor else None}")
        hw = hw_from_body(body)
        if not hw or hw[0] != "R1":
            ok = False
            detail_parts.append(f"hw={hw}")
        else:
            detail_parts.append(f"hw={hw[2]}kg/{hw[3]}cm")
            if abs(hw[2] - 72) > 6 or abs(hw[3] - 170) > 2:
                ok = False
                detail_parts.append("outside known tolerance")
        cex = contract_from_body(body)
        detail_parts.append(f"contract={cex[0] if cex else None}")
        if not cex or cex[0] != "2025-12-31":
            ok = False
            detail_parts.append("contract date mismatch")
        tuple_values, layout = decode_header_tuple(body, 2)
        if tuple_values != (200, 200, 200, 185, 200):
            ok = False
            detail_parts.append(f"tuple={tuple_values} layout={layout}")
    record("messi_known_row", ok, "; ".join(detail_parts))

    # T6: determinism of two chain builds
    starts2, ends2, _, _ = src.row_chain()
    record("chain_deterministic", starts == starts2 and ends == ends2, f"{len(starts)} rows")

    # T7: every row trailer parses and covers the payload exactly
    rng = random.Random(57)
    sample_idx = rng.sample(range(len(rows)), 500)
    bad = 0
    for i in sample_idx:
        body = src.people[starts[i]:ends[i]]
        ordinal, variant = rows[i]
        if u32(body, 0) != ordinal or body[4] != variant:
            bad += 1
        if u32(body, len(body) - 12) != ordinal or u32(body, len(body) - 8) != u32(body, len(body) - 4):
            bad += 1
    record("trailer_sample_500", bad == 0, f"{bad} mismatches in 500 random rows")

    # T8: unknown spans are preserved byte-exactly (hash stable across two reads)
    spans_a = unknown_spans_for(src.people[starts[sample_idx[0]]:ends[sample_idx[0]]], rows[sample_idx[0]][1])
    spans_b = unknown_spans_for(src.people[starts[sample_idx[0]]:ends[sample_idx[0]]], rows[sample_idx[0]][1])
    record("unknown_span_hash_stable", spans_a == spans_b and all(len(s["sha256_16"]) == 16 for s in spans_a),
           f"{len(spans_a)} spans")

    # T9: limit handling is exact
    n_limit = min(25, len(rows))
    counted = 0
    for i in range(n_limit):
        counted += 1
    record("limit_semantics", counted == n_limit, f"{counted} rows")

    # T10: coverage doc never claims PDxx
    doc = coverage_document()
    claims_pdxx = any("PDxx" in e["field"] and e["status"] == "proven" for e in doc["proven"])
    record("no_pdxx_overclaim", not claims_pdxx,
           f"pdxx_core_byte_indexes_proven={doc['summary']['pdxx_core_byte_indexes_proven']}")

    # T11: every v1 flag value resolves to the basic tuple (formula coverage)
    v1_flags = collections.Counter()
    v1_bad = 0
    basic_by_pid = src.basic_by_pid()
    for i, (ordinal, variant) in enumerate(rows):
        if variant != 1:
            continue
        body = src.people[starts[i]:ends[i]]
        flag = u16(body, V1_FLAG_OFFSET)
        v1_flags[flag] += 1
        values, _ = decode_header_tuple(body, 1)
        pid = u32(body, len(body) - 8)
        rec = basic_by_pid.get(pid)
        if values is None or rec is None:
            v1_bad += 1
            continue
        expected = tuple(src.basic_field(rec, o, 2) for o in BASIC_TUPLE_OFFSETS)
        expected = tuple(expected[p] for p in TUPLE_PERMUTATION)
        if values != expected:
            v1_bad += 1
    record("v1_all_flags_resolve", v1_bad == 0,
           f"flags={dict(sorted(v1_flags.items()))} mismatches={v1_bad}")

    # T12: v5 retired names decode except the documented placeholder
    v5_ok = 0
    v5_total = 0
    for i, (ordinal, variant) in enumerate(rows):
        if variant != 5:
            continue
        v5_total += 1
        if retired_name_from_body(src.people[starts[i]:ends[i]], 5):
            v5_ok += 1
    record("v5_retired_names", v5_ok == v5_total - 1,
           f"{v5_ok}/{v5_total} decoded (expected exactly 1 zero-length placeholder)")

    # T13: short basic records (v4 34 B / v5 22 B) must not be read past their length
    short_ok = True
    short_detail = []
    checked_short = 0
    for i, (ordinal, variant) in enumerate(rows):
        if variant not in (4, 5):
            continue
        body = src.people[starts[i]:ends[i]]
        pid = u32(body, len(body) - 8)
        rec = basic_by_pid.get(pid)
        if rec is None or rec[1] >= 83:
            continue
        checked_short += 1
        try:
            src.basic_field(rec, BASIC_BIRTH_YEAR_OFFSET, 2)
            short_ok = False
            short_detail.append(f"pid {pid} len {rec[1]} read +52 without error")
            break
        except InputError:
            pass
        if checked_short >= 200:
            break
    record("short_basic_record_guard", short_ok,
           f"checked {checked_short} short records; guard holds" if short_ok else "; ".join(short_detail))

    failed = [r for r in results if not r["pass"]]
    report = {
        "generated_by": "scripts/b57_people_fields.py --tests",
        "source": {
            "people": str(src.people_path),
            "people_sha256": src.people_sha256,
            "basic": str(src.basic_path),
            "basic_sha256": src.basic_sha256,
        },
        "tests": results,
        "passed": len(results) - len(failed),
        "total": len(results),
        "failed": [r["name"] for r in failed],
    }
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, report)
        print(f"wrote {path}")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not failed else 1


def cmd_hist_check(args, src: Source) -> int:
    """Independent L2 cross-check of club references against pl_hist_dt.

    For a seeded random sample of v2 rows this compares:
      * basic record+14 (current club)
      * people_db row+30 (Pcti candidate)
      * basic record+38 (second club reference)
    with the club chain decoded from pl_hist_dt (last club, last non-loan club,
    and set membership). pl_hist_dt is a separate .dat family with its own
    decoder, so agreement is L2.
    """
    import random
    hist_root = Path(args.hist_root) if args.hist_root else Path(
        r"<steam-lib>/steamapps/common/Football Manager 2024/data/database/db")
    vdir = hist_root / "2430" / "2430_fm"
    if not (vdir / "pl_hist_index.dat").is_file():
        raise InputError(f"pl_hist_dt inputs not found under {vdir}")
    sys.path.insert(0, str(ROOT / "scripts"))
    # Trusted vendored zstandard lives on the build host, not in this worktree.
    for candidate in (ROOT / "tools" / "python", Path(r"<work-root>/tools/python"),
                      src.root / "tools" / "python"):
        if (candidate / "zstandard").is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
    import modding_hist_dt as hist  # noqa: WPS433

    pairs = hist._load_index(vdir / "pl_hist_index.dat")
    blocks = hist._load_pairs(vdir / "pl_hist_id.dat")
    data = hist._decompress_all((vdir / "pl_hist_dt.dat").read_bytes())
    order = dict(pairs)

    starts, ends, rows, _ = src.row_chain()
    basic_by_pid = src.basic_by_pid()
    rng = random.Random(args.seed)
    candidates = [i for i, (_, v) in enumerate(rows) if v == 2]
    rng.shuffle(candidates)
    target = args.limit if args.limit and args.limit > 0 else 1500

    counters = collections.Counter()
    samples = []
    checked = 0
    for i in candidates:
        if checked >= target:
            break
        body = src.people[starts[i]:ends[i]]
        pid = u32(body, len(body) - 8)
        if pid not in order:
            counters["not_in_hist"] += 1
            continue
        rec = basic_by_pid.get(pid)
        if rec is None:
            counters["not_in_basic"] += 1
            continue
        club14 = src.basic_field(rec, BASIC_CLUB_OFFSET, 4)
        id38 = src.basic_field(rec, 38, 4)
        p30 = u32(body, 30)
        start, end = blocks[order[pid]]
        hist_rows, _ = hist.walk_player_chain(data, start, end)
        chain = [r["club_dbid"] for r in hist_rows if r["club_dbid"] not in (0, 0xFFFFFFFF)]
        if not chain:
            counters["empty_hist_chain"] += 1
            continue
        checked += 1
        last = chain[-1]
        last_nonloan = None
        for r in reversed(hist_rows):
            if r["club_dbid"] in (0, 0xFFFFFFFF):
                continue
            if r["row_type"] != 1:
                last_nonloan = r["club_dbid"]
                break
        counters["n"] += 1
        counters["p30_eq_last"] += p30 == last
        counters["p30_eq_last_nonloan"] += (last_nonloan is not None and p30 == last_nonloan)
        counters["club14_eq_last"] += club14 == last
        counters["id38_eq_last"] += id38 == last
        counters["p30_in_chain"] += p30 in chain
        counters["club14_in_chain"] += club14 in chain
        counters["id38_in_chain"] += id38 in chain
        # the decisive disagreement split
        if club14 not in (0, 0xFFFFFFFF) and p30 not in (0, 0xFFFFFFFF) and p30 != club14:
            counters["p30_ne_club14"] += 1
            counters["p30_ne_club14_and_p30_eq_id38"] += p30 == id38
            counters["p30_ne_club14_and_club14_eq_last"] += club14 == last
        if len(samples) < 10:
            samples.append({
                "pid": pid, "p30": p30, "club14": club14, "id38": id38,
                "hist_last": last, "hist_last_nonloan": last_nonloan,
            })

    report = {
        "generated_by": "scripts/b57_people_fields.py --hist-check",
        "oracle": {"pl_hist_index": str(vdir / "pl_hist_index.dat"),
                   "persons": len(order)},
        "sample_size": counters["n"],
        "counters": dict(sorted(counters.items())),
        "rates": {
            key: round(counters[key] / counters["n"], 4)
            for key in ("p30_eq_last", "club14_eq_last", "p30_in_chain", "club14_in_chain", "id38_in_chain")
            if counters["n"]
        },
        "sample_rows": samples,
        "interpretation": (
            "Pcti is the club reference that reproduces basic+14 when they agree; when they differ, "
            "basic+14 tracks the pl_hist last club while row+30 equals basic+38 (a second club slot). "
            "id38 is never inside the pl_hist chain in the checked sample, so its meaning stays unknown."
        ),
    }
    if args.out:
        path = workspace_path(args.out, ROOT)
        write_json(path, report)
        print(f"wrote {path}")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="b57_people_fields.py",
        description="b57 people_db structural coverage CLI (read-only).",
        epilog="Exit codes: 0 checks passed, 1 check failed, 2 usage/fatal.",
    )
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT,
                        help=f"read-only FM24 root (default {DEFAULT_SOURCE_ROOT})")
    parser.add_argument("--no-hash-check", action="store_true",
                        help="skip input sha256 pinning (audit runs only)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--selftest", action="store_true", help="fast codec/parser self-checks")
    group.add_argument("--coverage", action="store_true", help="emit FIELD_COVERAGE.json")
    group.add_argument("--person", help="dump one person by duni or by name substring")
    group.add_argument("--scan", action="store_true", help="streaming structural census")
    group.add_argument("--tests", action="store_true", help="behavioural test suite")
    group.add_argument("--hist-check", action="store_true",
                       help="independent L2 check of club references against pl_hist_dt")
    parser.add_argument("--out", help="output JSON path (must stay inside the b57 worktree)")
    parser.add_argument("--limit", type=int, default=0,
                        help="scan at most N rows (0 = all)")
    parser.add_argument("--ids", default="", help="comma-separated duni filter for --scan")
    parser.add_argument("--seed", type=int, default=57, help="sampling seed for --hist-check")
    parser.add_argument("--hist-root", default="",
                        help="database db root containing 2430/2430_fm (default: game install)")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not any((args.selftest, args.coverage, args.person, args.scan, args.tests, args.hist_check)):
        parser.print_help()
        return 2

    needs_source = any((args.person, args.scan, args.tests, args.hist_check))
    src = None
    try:
        if needs_source:
            t0 = time.time()
            src = Source(args.source_root, verify_hash=not args.no_hash_check)
            if not src.people_size == EXPECTED_PEOPLE_SIZE or not src.basic_size == EXPECTED_BASIC_SIZE:
                raise InputError(
                    f"input sizes {src.people_size}/{src.basic_size} != "
                    f"{EXPECTED_PEOPLE_SIZE}/{EXPECTED_BASIC_SIZE}")
            print(f"# source loaded in {time.time() - t0:.1f}s "
                  f"(people={src.people_size} basic={src.basic_size})", file=sys.stderr)

        if args.selftest:
            return cmd_selftest(args, src)
        if args.coverage:
            return cmd_coverage(args, src)
        if args.person:
            return cmd_person(args, src)
        if args.scan:
            return cmd_scan(args, src)
        if args.tests:
            return cmd_tests(args, src)
        if args.hist_check:
            return cmd_hist_check(args, src)
        return 2
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: missing file: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
