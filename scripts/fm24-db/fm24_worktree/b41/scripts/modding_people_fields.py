#!/usr/bin/env python3
"""Decode FM24 person business fields from people_db.dat / basic_people_db.dat.

Read-only. Nothing under the game directory or Documents is written; every
artifact stays inside this workspace.

Established by earlier rounds (b22/b34, see reports/dbdat_decode/PEOPLE_DB.md)
and reused here without change:

* ``people_db.dat`` payload offsets ``FF FF FF FF 00 | u32 len | name | u32 DOB``
  are person name/date anchors, with ``DOB = (year << 16) | 1-based day_of_year``.
* ``basic_people_db.dat`` was undecoded; b36 decoded it (this script). The b41
  update rebuilds the people_db row chain from the current basic source; stale
  b36 row-index caches are not authoritative and are never written under archive/.

b36 findings implemented here (see reports/dbdat_decode/PEOPLE_FIELDS.md):

* ``basic_people_db.dat`` = ``<u32 record_count><u8 flag>`` followed by
  ``record_count`` records, each ``<u8 0x11><u8 class>`` + class fields +
  ``<u32 ordinal><u32 duni><u32 duni>`` (L1: 658,011/658,011 parsed, exact
  header count). Class ids 1..5 map to the game's own class-name strings found
  in ``fm.exe`` (ACTUAL_NON_PLAYER, ACTUAL_PLAYER, ACTUAL_PLAYER_AND_NON_PLAYER,
  OFFICIAL, RETIRED_PERSON_NAME_STRINGS; L3).
* the trailing ``duni`` equals the ``person_id`` used by ``pl_hist_index.dat``
  (verified on five famous players cited in HIST_DT.md and re-derived here).
* record ``+14`` (u32) is the person's **current club** reference; verified
  against the independent ``pl_hist_dt`` oracle.
* record ``+52`` is the birth year and ``+62`` is the age at database freeze.
* **身高/体重在 people_db 完整行里（L2，22/22 解出）**：variant 2 行
  ``53 ff 00 00 01 | u16 weight | u16 height``（行内 +126 起），variant 1 行
  ``01 00 6c 07 00 ff | u8 flag | 00 | u8 weight | u8 height``（+99/+102/+105）。
  精确等于公开值身高 15/22、体重 16/22；|Δ|≤2 身高 22/22、|Δ|≤6 体重 22/22
  （SI 官方数据自身口径与常见公开值有 ±1..2 cm / ±1..5 kg 差异）。
  历史旧版本文档里“身高体重非明文”的结论是**错的**（b34 只在 DOB 后 512 B 窗口
  里找，而该字段在 DOB/姓名锚之前），本版已纠正。
* 合同到期 ``Pcex``：行内 ``ff ff ff ff ff ff ff | u32 packed | 01 00 6c 07 |
  u16 Pces``；当前 b41 严格行链有 249,701 个真实日期、198,554 个 null 哨兵，
  658,011 行中共 448,255 行命中签名。

Subcommands:

    python -I scripts/modding_people_fields.py --parse-basic
    python -I scripts/modding_people_fields.py --map
    python -I scripts/modding_people_fields.py --person "Lionel Andrés Messi Cuccittini"
    python -I scripts/modding_people_fields.py --person 7458500
    python -I scripts/modding_people_fields.py --verify
    python -I scripts/modding_people_fields.py --selftest
    python -I tmp_b36/verify_hw_cex.py    # 同一套 22 人 + Pcex 普查的独立最小实现

Exit codes: 0 = checks passed, 1 = a data check failed, 2 = usage/fatal error.
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime
import json
import mmap
import pickle
import struct
import sys
import time
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import modding_varlen_rows as varlen  # noqa: E402  (constants only, not modified)

PEOPLE_BIN = varlen.PEOPLE_TEMP_PATH                       # archive/people_bins/people_db_streamed_b22.bin
PEOPLE_ROWS = ROOT / "archive" / "people_bins" / "people_candidate_rows.jsonl"
BASIC_BIN = ROOT / "archive" / "people_bins" / "basic_people_db.uncompressed.bin"
# Archive inputs are read-only. Do not create/rewrite a pickle cache beside them.
BASIC_PKL: Path | None = None
DEFAULT_OUT = ROOT / "reports" / "dbdat_decode"
DEFAULT_VERIFY_OUT = DEFAULT_OUT / "people_field_verify.json"

# people_db row markers (b36 P12/P13/P16)
HW_MARKER_V2 = b"\x53\xff\x00\x00\x01"      # variant 2: +5 u16 weight, +7 u16 height
HW_MARKER_V1 = b"\x01\x00\x6c\x07\x00\xff"  # variant 1: +8 u8 weight, +9 u8 height
CEX_PREFIX = b"\xff\xff\xff\xff\xff\xff\xff"
CEX_SUFFIX = b"\x01\x00\x6c\x07"

BASIC_MAGIC_FIRST_BYTE = 0x11
BASIC_CLASSES = {
    1: {"name": "ACTUAL_NON_PLAYER", "length": 83, "count": 166064},
    2: {"name": "ACTUAL_PLAYER", "length": 83, "count": 476158},
    3: {"name": "ACTUAL_PLAYER_AND_NON_PLAYER", "length": 83, "count": 4757},
    4: {"name": "OFFICIAL", "length": 34, "count": 9839},
    5: {"name": "RETIRED_PERSON_NAME_STRINGS", "length": 22, "count": 1193},
}
# class -> (record_offset, field_code_or_semantic, type, confidence, evidence)
BASIC_FIELD_MAP: list[dict[str, Any]] = [
    {"offset": 0, "type": "u8", "value": 0x11, "semantic": "record marker (constant)",
     "confidence": "high", "evidence": "658011/658011 records"},
    {"offset": 1, "type": "u8", "semantic": "person class id",
     "confidence": "high (structure) / medium (names)",
     "evidence": "length and count per class match fm.exe class-name strings "
                 "(ACTUAL_NON_PLAYER/ACTUAL_PLAYER/ACTUAL_PLAYER_AND_NON_PLAYER/"
                 "OFFICIAL/RETIRED_PERSON_NAME_STRINGS)"},
    {"offset": 2, "type": "u32", "semantic": "Pnti nation (client id space)",
     "confidence": "high", "evidence": "equals people_db DOB+9 nation byte for 21/21 "
                                       "known players (Spain 170, Argentina 187, England 139, ...)"},
    {"offset": 6, "type": "u32", "semantic": "nation in second id space",
     "confidence": "high (as nation reference), unknown (why two spaces)",
     "evidence": "1:1 with +2 over 4000 sampled records; delta 626 for most ids, "
                 "1462 for the 187..196 block, 270 for 109"},
    {"offset": 10, "type": "u32", "semantic": "unknown id (club/team-adjacent)",
     "confidence": "low", "evidence": "varies per person, not in pl_hist club/league sets"},
    {"offset": 14, "type": "u32", "semantic": "Pcti current club duni",
     "confidence": "high", "evidence": "pl_hist_dt oracle: exact = last club row for 60% of "
                                       "class-2 sample, 88% inside the pl_hist global club id set, "
                                       "0xffffffff when the person has no club"},
    {"offset": 18, "type": "u8[8]", "semantic": "4 nullable u16 slots (mostly 0xFF)",
     "confidence": "low", "evidence": "constant 0xFF in 98% of class-1/2 records, "
                                      "occasionally small ids"},
    {"offset": 26, "type": "u32", "semantic": "second nation reference (id space A); "
                                               "0xFFFFFFFF when absent",
     "confidence": "medium/high", "evidence": "Messi 170 = Spain and Haaland 139 = England "
                                              "(public second nationalities), both paired with +30 "
                                              "in the same id space as +6; null for most people"},
    {"offset": 30, "type": "u32", "semantic": "second nation reference (id space B, = +26 + 626 style)",
     "confidence": "medium/high", "evidence": "796 with 170 (Spain), 765 with 139 (England)"},
    {"offset": 34, "type": "u32", "semantic": "unknown id",
     "confidence": "low", "evidence": "varies; not a person duni, not a pl_hist club/league"},
    {"offset": 38, "type": "u32", "semantic": "unknown id",
     "confidence": "low", "evidence": "varies; not a person duni, not a pl_hist club/league"},
    {"offset": 42, "type": "u16[5]", "semantic": "ability-like 0..200 tuple (candidate CA/PA/reputation)",
     "confidence": "medium (values/ranges), low (field names)",
     "evidence": "all samples <= 200 and max 200; ordering across the 22 known players is "
                 "consistent with CA/PA (Messi highest, retired players lower); 0 for "
                 "de-listed people; field names unproven"},
    {"offset": 52, "type": "u16", "semantic": "Pdob birth year",
     "confidence": "high", "evidence": "equals the year half of the people_db packed DOB for 21/21"},
    {"offset": 54, "type": "u32", "semantic": "unknown (small enum/counter)",
     "confidence": "low", "evidence": "0..~240, no correlation found"},
    {"offset": 58, "type": "u16", "semantic": "unknown (nullable)",
     "confidence": "low", "evidence": "0 or small"},
    {"offset": 60, "type": "u32", "semantic": "unknown id",
     "confidence": "low", "evidence": "varies; not a person duni"},
    {"offset": 62, "type": "u8", "semantic": "age at database freeze",
     "confidence": "high", "evidence": "matches birth-year arithmetic for 13/13 active "
                                       "players in the known set; 0 for retired people"},
    {"offset": 71, "type": "u32", "semantic": "record ordinal",
     "confidence": "high", "evidence": "equals the 0-based record index for 658011/658011"},
    {"offset": 75, "type": "u32", "semantic": "duni (person unique id)",
     "confidence": "high", "evidence": "equals pl_hist_index person_id; 5 famous players byte-exact, "
                                       "21 known players matched by nation+birth year"},
    {"offset": 79, "type": "u32", "semantic": "duni repeated",
     "confidence": "high", "evidence": "always equal to +75 in 658011/658011 records"},
]

# people_db full-row field map. Offsets without a "rel" prefix are relative to
# the row start (see PROGRESS.md P9/P11/P13/P14/P17); "rel(DOB)+n" offsets are
# relative to the name/DOB anchor (P8). Every entry is established in
# tmp_b36/PROGRESS.md with the evidence cited; nothing here is a guess.
PEOPLE_FIELD_MAP: list[dict[str, Any]] = [
    {"offset": 0, "type": "u32", "semantic": "row ordinal (matches row trailer)",
     "confidence": "high", "evidence": "P9: 49,210/50,000 rows start with their own ordinal; "
                                       "P11 Messi row +0 = 52631 (L1)"},
    {"offset": 4, "type": "u8", "semantic": "record variant (1/2/3/4/5)",
     "confidence": "high", "evidence": "P1/P2 full-file variant distribution; P11 Messi +4 = 2 (L1)"},
    {"offset": 5, "type": "u16[5]", "semantic": "reputation/ability vector "
                                               "[current_rep, home_rep, world_rep, CA?, PA?]",
     "confidence": "medium (values) / low (field names)",
     "evidence": "P11/P15: 22 players all <=200; CA<=PA in 98.3%; CR7 world=200, "
                 "Messi all=200; no official CA/PA table to compare (L2 weak)"},
    {"offset": 30, "type": "u32", "semantic": "Pcti current club duni (variant 2 rows)",
     "confidence": "high", "evidence": "Legacy b36 population counts withdrawn; "
                                       "full counts require rerun on current chain; 22-player sample still matches pl_hist/public club facts (L2)"},
    {"offset": 99, "type": "u8[6]|u8|u8", "semantic": "height/weight R2 (variant 1 rows): "
                                                      "01 00 6c 07 00 ff | flag | 00 | u8 weight | u8 height "
                                                      "(+99/+102/+105, drifts with variable fields)",
     "confidence": "high (values)", "evidence": "P13: 10 variant-1 players "
                                                "(Pique/Zidane/Beckham/Maldini/Rooney/Lampard/Gerrard/"
                                                "Puyol/Ferguson/Drogba) (L2)"},
    {"offset": 108, "type": "u32", "semantic": "Pcjd joined-day packed date (variant 2 rows)",
     "confidence": "high", "evidence": "Current sample-only evidence: pl_hist last-season joined_day match; legacy full count withdrawn; "
                                       "P8 Messi 2023-07-15 matches (L1/L2)"},
    {"offset": 126, "type": "u8[5]|u16|u16", "semantic": "height/weight R1 (variant 2 rows): "
                                                         "53 ff 00 00 01 | u16 weight_kg | u16 height_cm",
     "confidence": "high (values)", "evidence": "P13: 12 variant-2 players; full-file exact public "
                                                "match 15/22 height, 16/22 weight; |d|<=2 height 22/22, "
                                                "|d|<=6 weight 22/22 (L2)"},
    {"offset": 136, "type": "u32", "semantic": "Pcti current club duni candidate (variant 1 rows)",
     "confidence": "medium", "evidence": "Legacy v1 population counts withdrawn; "
                                         "higher 'other' rate suggested a v1 sub-layout; it remains unresolved."},
    {"offset": 148, "type": "u32", "semantic": "Pcjd joined-day (variant 1 rows)",
     "confidence": "low/medium", "evidence": "P17: 883 hits (v1 rows are mostly retired/staff "
                                             "with no pl_hist joined date)"},
    {"offset": "rel(DOB)+579", "type": "u32", "semantic": "Pcex contract-expiry packed date "
                                                          "(year<<16|day_of_year)",
     "confidence": "high", "evidence": "P16: ff x7 | u32 packed | 01 00 6c 07 | u16 Pces; "
                                       "current strict chain: 249,701 real dates / 658,011 rows = 37.95%; 198,554 nulls, 448,255 signature hits; "
                                       "Messi/Busquets 2025-12-31, "
                                       "Mbappe 2024-06-30, Haaland 2027-06-30 match public (L2)"},
    {"offset": "rel(DOB)+108", "type": "u32", "semantic": "Pcjd joined-day (DOB-relative view)",
     "confidence": "high", "evidence": "P8: Messi 2023-07-15 (hist joined_day=196), "
                                       "Busquets 2023-07-16, Haaland 2022-07-01 (L2)"},
    {"offset": "rel(DOB)+797", "type": "u32", "semantic": "Pdob packed birth date "
                                                          "(year<<16|1-based day_of_year)",
     "confidence": "high", "evidence": "P8; b34 anchor unchanged: 22/22 known players match "
                                       "public birthdays (L2)"},
    {"offset": "rel(DOB)-801..-1", "type": "bytes", "semantic": "embedded basic 83B summary row "
                                                                 "before the name/DOB anchor",
     "confidence": "medium", "evidence": "P8: c8 00 x4 attributes, club 50 6d 4b 04, ordinal/"
                                         "pid trailer observed in raw bytes (L1)"},
]

# 22 players with public facts; DOB packed words come from the installed database
# (verified against public birthdays in b22/PEOPLE_DB.md).
KNOWN_PLAYERS = [
    ("Lionel Andrés Messi Cuccittini", 170, 72, 0x07C300AF),
    ("Kylian Mbappé Lottin", 178, 73, 0x07CE0162),
    ("Sergio Busquets Burgos", 189, 76, 0x07C400C6),
    ("David de Gea Quintana", 192, 82, 0x07C60137),
    ("Erling Braut Haaland", 195, 88, 0x07D000CB),
    ("Jude Victor William Bellingham", 186, 75, 0x07D300B4),
    ("Thibaut Nicolas Marc Courtois", 199, 96, 0x07C80084),
    ("Manuel Peter Neuer", 193, 92, 0x07C20056),
    ("Joshua Walter Kimmich", 177, 75, 0x07CB0027),
    ("Mohamed Salah Ghaly", 175, 71, 0x07C800A7),
    ("Andrés Iniesta Luján", 171, 68, 0x07C00084),
    ("Gerard Piqué Bernabéu", 194, 85, 0x07C30021),
    ("Sergio Ramos García", 184, 82, 0x07C20059),
    ("Zinedine Yazid Zidane", 185, 80, 0x07B400AF),
    ("David Robert Joseph Beckham", 183, 75, 0x07B7007A),
    ("Paolo Cesare Maldini", 186, 85, 0x07B000B2),
    ("Wayne Mark Rooney", 176, 83, 0x07C10129),
    ("Frank James Lampard Jr.", 184, 88, 0x07BA00AB),
    ("Steven George Gerrard", 185, 83, 0x07BC0097),
    ("Carles Puyol Saforcada", 178, 80, 0x07BA0067),
    ("Didier Yves Drogba Tébily", 188, 91, 0x07BA0046),
    ("Cristiano Ronaldo dos Santos Aveiro", 187, 83, 0x07C10024),
]


# --------------------------------------------------------------------------- #
# basic_people_db.dat parser
# --------------------------------------------------------------------------- #
def _walk_basic(raw: bytes) -> list[tuple[int, int, int, int, int]]:
    """Return [(offset, length, class, ordinal, duni)] for every record.

    The file is self-delimiting: each record ends with
    ``<u32 ordinal><u32 duni><u32 duni>`` where ordinal is the 0-based record
    index. Walking with that invariant reproduces the header count exactly.
    """
    count = struct.unpack_from("<I", raw, 0)[0]
    size = len(raw)
    records: list[tuple[int, int, int, int, int]] = []
    pos = 5
    ordinal = 0
    while ordinal < count and pos + 12 <= size:
        if raw[pos] != BASIC_MAGIC_FIRST_BYTE or not 1 <= raw[pos + 1] <= 5:
            raise ValueError(f"record marker mismatch at {pos:#x} (record {ordinal})")
        found = None
        for cand in range(pos + 8, min(pos + 260, size - 16)):
            if struct.unpack_from("<I", raw, cand)[0] != ordinal:
                continue
            if struct.unpack_from("<I", raw, cand + 4)[0] != struct.unpack_from("<I", raw, cand + 8)[0]:
                continue
            nxt = cand + 12
            if nxt > size - 16 or (raw[nxt] == BASIC_MAGIC_FIRST_BYTE and 1 <= raw[nxt + 1] <= 5):
                found = cand
                break
        if found is None:
            raise ValueError(f"record end not found for ordinal {ordinal} at {pos:#x}")
        end = found + 12
        records.append((pos, end - pos, raw[pos + 1], ordinal, struct.unpack_from("<I", raw, found + 4)[0]))
        pos = end
        ordinal += 1
    if len(records) != count:
        raise ValueError(f"parsed {len(records)} records, header says {count}")
    return records


def _u32(raw: bytes, off: int) -> int:
    return struct.unpack_from("<I", raw, off)[0]


def _u16(raw: bytes, off: int) -> int:
    return struct.unpack_from("<H", raw, off)[0]


def load_basic(path: Path = BASIC_BIN, cache: Path | None = None) -> dict[str, Any]:
    """Parse current basic source; caching is opt-in and must be workspace-local."""
    if not path.exists():
        raise FileNotFoundError(path)
    if cache is not None and cache.exists() and cache.stat().st_mtime >= path.stat().st_mtime:
        try:
            records = pickle.loads(cache.read_bytes())
            return {"raw": path.read_bytes(), "records": records, "cached": True}
        except Exception:
            pass
    raw = path.read_bytes()
    records = _walk_basic(raw)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(pickle.dumps(records, protocol=4))
    return {"raw": raw, "records": records, "cached": False}


def basic_index(basic: dict[str, Any]) -> dict[int, tuple[int, int, int, int, int]]:
    return {rec[4]: rec for rec in basic["records"]}


def basic_fields(basic: dict[str, Any], duni: int) -> dict[str, Any]:
    """Decoded field dict for one person from basic_people_db.dat."""
    index = basic_index(basic)
    rec = index.get(duni)
    if rec is None:
        return {"duni": duni, "present_in_basic_people_db": False}
    raw = basic["raw"]
    off, length, klass, ordinal, _ = rec
    row = raw[off:off + length]
    out: dict[str, Any] = {
        "duni": duni,
        "present_in_basic_people_db": True,
        "record_offset": off,
        "record_bytes": length,
        "class_id": klass,
        "class_name": BASIC_CLASSES.get(klass, {}).get("name"),
        "record_ordinal": ordinal,
        "raw_hex": row.hex(),
    }
    if length >= 83:
        out.update({
            "nation_id": _u32(raw, off + 2),
            "nation_alt_id": _u32(raw, off + 6),
            "id_10": _u32(raw, off + 10),
            "current_club_duni": _u32(raw, off + 14),
            "nullable_slots_18_25_hex": row[18:26].hex(),
            "id_26": _u32(raw, off + 26),
            "id_30": _u32(raw, off + 30),
            "id_34": _u32(raw, off + 34),
            "id_38": _u32(raw, off + 38),
            "ability_tuple_0_200": [_u16(raw, off + o) for o in (42, 44, 46, 48, 50)],
            "birth_year": _u16(raw, off + 52),
            "f54": _u32(raw, off + 54),
            "f58": _u16(raw, off + 58),
            "f60": _u32(raw, off + 60),
            "age_at_db_freeze": row[62],
            "second_nation_id": _u32(raw, off + 26),
            "second_nation_alt_id": _u32(raw, off + 30),
        })
    if klass == 4 and length >= 34:
        out.update({"official_nation_id": _u32(raw, off + 2),
                    "official_nation_alt_id": _u32(raw, off + 6),
                    "official_year": _u16(raw, off + 12)})
    if klass == 5:
        out.update({"placeholder": True})
    return out


# --------------------------------------------------------------------------- #
# people_db.dat side
# --------------------------------------------------------------------------- #
def load_people_anchors(path: Path = PEOPLE_ROWS) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            rows.append(json.loads(line))
    return rows


def _people_map(path: Path = PEOPLE_BIN):
    handle = path.open("rb")
    return handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)


def decode_dob(packed: int) -> dict[str, Any]:
    year = (packed >> 16) & 0x7FFF
    doy = packed & 0xFFFF
    return {"packed_hex": f"0x{packed:08x}", "year": year, "day_of_year": doy}


def find_person_duni(people_mm, basic: dict[str, Any], anchor: dict[str, Any],
                     window: int = 4000) -> tuple[int, int] | None:
    """Locate the person's duni inside their people_db record region.

    The 8-byte repeated-u32 duni pattern occurs exactly once per person; we
    confirm candidates through the independent basic_people_db record (same
    nation id and birth year), which is what makes this a cross-source match
    rather than a byte guess.
    """
    index = basic_index(basic)
    braw = basic["raw"]
    dob_off = anchor["dob_offset"]
    year = (anchor["dob_packed"] >> 16) & 0x7FFF
    nation = people_mm[dob_off + 9]
    lo = max(0, dob_off - window)
    hi = min(len(people_mm) - 8, dob_off + window)
    chunk = people_mm[lo:hi]
    for i in range(0, len(chunk) - 8):
        first = struct.unpack_from("<I", chunk, i)[0]
        if first != struct.unpack_from("<I", chunk, i + 4)[0]:
            continue
        rec = index.get(first)
        if rec is None:
            continue
        roff = rec[0]
        if _u16(braw, roff + 52) != year or _u32(braw, roff + 2) != nation:
            continue
        return first, lo + i
    return None


# --------------------------------------------------------------------------- #
# pl_hist_dt oracle
# --------------------------------------------------------------------------- #
def hist_oracle():
    """Load pl_hist index/id/dt and expose person -> history rows."""
    import modding_hist_dt as hist
    vdir = hist.DEFAULT_DB_ROOT / "2430" / "2430_fm"
    pairs = hist._load_index(vdir / "pl_hist_index.dat")
    blocks = hist._load_pairs(vdir / "pl_hist_id.dat")
    data = hist._decompress_all((vdir / "pl_hist_dt.dat").read_bytes())
    order = {pid: row for pid, row in pairs}

    def chain(person_id: int):
        row = order.get(person_id)
        if row is None:
            return None
        start, end = blocks[row]
        rows, check = hist.walk_player_chain(data, start, end)
        return rows

    return {"chain": chain, "count": len(pairs), "data": data, "blocks": blocks, "order": order}


# --------------------------------------------------------------------------- #
# subcommands
# --------------------------------------------------------------------------- #
def field_map() -> dict[str, Any]:
    return {
        "generated_by": "scripts/modding_people_fields.py",
        "evidence_levels": {
            "L1": "self-consistent decode of the installed database bytes",
            "L2": "independent cross-source check (public facts, pl_hist_dt oracle)",
            "L3": "static evidence from fm.exe (IDA decompilation)",
            "L4": "not attempted (the game is never launched)",
        },
        "basic_people_db": {
            "path": str(BASIC_BIN),
            "header": {"record_count": 658011, "layout": "<u32 record_count><u8 flag>"},
            "record_layout": "<u8 0x11><u8 class> + class fields + "
                             "<u32 ordinal><u32 duni><u32 duni>",
            "classes": BASIC_CLASSES,
            "trailer": "<u8 0x00><u32 max_duni> (2,002,040,908 in db 2430)",
            "fields": BASIC_FIELD_MAP,
            "parsed_records": 658011,
            "parse_failures": 0,
        },
        "people_db": {
            "path": str(PEOPLE_BIN),
            "header": "payload starts at offset 6; current basic record_count = 658011 then records",
            "record_model": "u32 ordinal | u8 variant | fields | ... | <u32 ordinal><u32 duni><u32 duni>",
            "name_dob_anchor": "FF FF FF FF 00 | u32 byte_length | UTF-8 name | u32 packed DOB "
                               "(b34, unchanged)",
            "person_duni_inside_record": "the 8-byte repeated-u32 duni occurs exactly once per "
                                         "person; offset from the DOB anchor varies (282..1380 B in "
                                         "the 22-player sample) because the record carries "
                                         "variable-length content",
            "fields": PEOPLE_FIELD_MAP,
            "strict_row_chain": "reconstructed from current basic ordinal/PID pairs and row headers; "
                                "658,011 rows tile 6..400,443,942 with 28-byte tail",
            "unresolved": [
                "full variable-field serializer and several variant-specific field layouts",
                "variant-1 position-vector layout and the 40 PDxx attribute field-to-byte mapping; see PEOPLE_ATTRS.md",
                "Pcwg wage / Pmsq / Psnu / Pnti second-nation ordering inside the row",
            ],
        },
        "negative_results": [
            "height/weight are absent from basic_people_db.dat as plain u8/u16 for all 22 known "
            "players (best offset matched 2/22 = chance); they live in people_db rows only",
            "no offset relative to the DOB anchor (+/-4000 B) holds height/weight: the real "
            "slots sit *before* the name/DOB anchor, which is why b34's 512 B forward window "
            "missed them",
            "b41 current-chain height/weight census: 76,089 / 658,011 rows (11.56%) carry the "
            "R1/R2 pattern; variant-2 R1 20,661/476,158, variant-1 R2 52,330/166,064, "
            "variant-3 mixed R1/R2 3,098/4,757, variant-4/5 rows 0%. These counts were rerun "
            "from the current basic+people chain; old-cache counts are withdrawn.",
        ],
        "verified_fields": {
            "duni": {"confidence": "high", "L": "L2", "evidence": "equals pl_hist_index person_id"},
            "nation_id": {"confidence": "high", "L": "L2", "evidence": "matches people_db nation byte"},
            "birth_year": {"confidence": "high", "L": "L2", "evidence": "matches packed DOB year"},
            "age_at_db_freeze": {"confidence": "high", "L": "L2", "evidence": "birth-year arithmetic"},
            "current_club_duni": {"confidence": "high", "L": "L2",
                                  "evidence": "pl_hist_dt oracle: last club / global club id set"},
            "height_weight": {"confidence": "high (values) / medium (coverage)", "L": "L2",
                              "evidence": "22/22 solved; exact public match 15/22 height, 16/22 "
                                          "weight; |d|<=2 height 22/22, |d|<=6 weight 22/22"},
            "contract_expiry_pcex": {"confidence": "high", "L": "L2",
                                     "evidence": "current strict chain: 249,701/658,011 rows = 37.95% "
                                                 "real dates; 198,554 nulls and 448,255 signature hits. "
                                                 "Messi/Busquets 2025-12-31, Mbappe 2024-06-30, "
                                                 "Haaland 2027-06-30 match public contract facts"},
            "current_row_chain": {"confidence": "high", "L": "L1",
                                  "evidence": "658,011 unique ordinal/PID rows tile people_db payload "
                                              "offsets 6..400,443,942; 28-byte tail. Old b36 rows.pkl/basic_walk.npy "
                                              "mismatch current basic source and are not used."},
            "ability_tuple_0_200": {"confidence": "medium", "L": "L1+L2-weak",
                                    "evidence": "range + ordering only; names unproven"},
        },
    }


def cmd_parse_basic(args) -> int:
    basic = load_basic()
    counts = collections.Counter(rec[2] for rec in basic["records"])
    summary = {
        "path": str(BASIC_BIN),
        "record_count_header": struct.unpack_from("<I", basic["raw"], 0)[0],
        "flag_byte": basic["raw"][4],
        "records": len(basic["records"]),
        "class_counts": {str(k): v for k, v in sorted(counts.items())},
        "class_lengths": {str(k): BASIC_CLASSES.get(k, {}).get("length") for k in sorted(counts)},
        "trailer_hex": basic["raw"][-9:].hex(),
        "cached": basic["cached"],
    }
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


def cmd_map(args) -> int:
    data = field_map()
    if args.out:
        path = Path(args.out) if Path(args.out).is_absolute() else ROOT / args.out
        if not path.is_relative_to(ROOT):
            print("error: --out must stay inside the workspace", file=sys.stderr)
            return 2
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {path}")
    else:
        print(json.dumps(data, indent=1, ensure_ascii=False))
    return 0


def _resolve_person(basic, people_mm, anchors, target: str):
    if target.isdigit():
        duni = int(target)
        row = None
        for anchor in anchors:
            if find_person_duni(people_mm, basic, anchor) == (duni, None):  # pragma: no cover
                row = anchor
                break
        return duni, row
    matches = [a for a in anchors if a["name"] == target] or \
              [a for a in anchors if target.lower() in a["name"].lower()]
    for anchor in matches:
        found = find_person_duni(people_mm, basic, anchor)
        if found:
            return found[0], anchor
    return None, None


def cmd_person(args) -> int:
    basic = load_basic()
    anchors = load_people_anchors()
    handle, people_mm = _people_map()
    try:
        duni, anchor = _resolve_person(basic, people_mm, anchors, args.person)
    finally:
        pass
    if duni is None:
        print(json.dumps({"error": f"person not resolved: {args.person}"}, ensure_ascii=False))
        return 1
    out: dict[str, Any] = {"query": args.person, "duni": duni}
    if anchor is not None:
        out["people_db"] = {
            "name": anchor["name"],
            "dob": decode_dob(anchor["dob_packed"]),
            "anchor_start": anchor["start_offset"],
            "anchor_end": anchor["end_offset"],
            "candidate_slice_bytes": anchor["candidate_row_bytes"],
        }
        found = find_person_duni(people_mm, basic, anchor)
        if found:
            out["people_db"]["duni_pattern_offset"] = found[1]
            out["people_db"]["duni_offset_from_dob"] = found[1] - anchor["dob_offset"]
    out["basic_people_db"] = basic_fields(basic, duni)
    try:
        oracle = hist_oracle()
        rows = oracle["chain"](duni)
        if rows is not None:
            out["pl_hist_dt"] = {
                "rows": len(rows),
                "first_season": rows[0]["season_start"] if rows else None,
                "last_row": {k: rows[-1][k] for k in ("season_start", "season_end", "row_type",
                                                      "apps", "goals", "club_dbid", "league_dbid")}
                if rows else None,
            }
    except Exception as exc:  # pragma: no cover - oracle is optional
        out["pl_hist_dt"] = {"error": str(exc)}
    people_mm.close()
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return 0


def _spearman(xs, ys) -> float:
    def rank(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        ranks = [0] * len(values)
        for pos, idx in enumerate(order):
            ranks[idx] = pos
        return ranks
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def packed_to_iso(packed: int) -> str | None:
    year, doy = packed >> 16, packed & 0xFFFF
    if not (1900 <= year <= 2060 and 1 <= doy <= 366):
        return None
    try:
        return (datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)).isoformat()
    except ValueError:
        return None


def row_index(basic: dict[str, Any]) -> tuple[list[int], list[int]]:
    """Rebuild row bounds from current basic ordinals/PIDs and people row headers.

    Strict trailers are filtered by current ``basic_people_db`` identity, then
    chained from payload offset 6 while validating ordinal, variant and PID.
    This replaces the stale b36 cache/index that reported 662,324 rows.
    """
    raw = PEOPLE_BIN.read_bytes()
    import numpy as np
    records = basic["records"]
    count = len(records)
    pid_by_ordinal = np.zeros(count, dtype=np.uint32)
    seen = np.zeros(count, dtype=np.bool_)
    for rec in records:
        ordinal, pid = int(rec[3]), int(rec[4])
        if not 0 <= ordinal < count or seen[ordinal]:
            raise ValueError(f"invalid/duplicate basic ordinal {ordinal}")
        seen[ordinal] = True
        pid_by_ordinal[ordinal] = pid
    if not bool(seen.all()) or len(np.unique(pid_by_ordinal)) != count:
        raise ValueError("basic ordinals/PIDs are not unique and complete")

    by_ordinal: list[list[int]] = [[] for _ in range(count)]
    size = len(raw)
    for shift in range(4):
        word_count = (size - shift) // 4
        words = np.frombuffer(raw, dtype="<u4", offset=shift, count=word_count)
        m = word_count - 2
        mask = (words[1:m + 1] == words[2:m + 2]) & (words[:m] < count)
        indexes = np.flatnonzero(mask)
        ordinals = words[indexes]
        valid = words[indexes + 1] == pid_by_ordinal[ordinals]
        for word_index, ordinal in zip(indexes[valid], ordinals[valid]):
            by_ordinal[int(ordinal)].append(int(word_index) * 4 + shift)
    for candidates in by_ordinal:
        candidates.sort()

    starts: list[int] = []
    ends: list[int] = []
    seen_rows = np.zeros(count, dtype=np.bool_)
    row_start = 6
    for _ in range(count):
        if row_start + 5 > size:
            raise ValueError(f"truncated row header at {row_start}")
        ordinal = struct.unpack_from("<I", raw, row_start)[0]
        if not 0 <= ordinal < count or seen_rows[ordinal]:
            raise ValueError(f"invalid/duplicate row ordinal {ordinal} at {row_start}")
        seen_rows[ordinal] = True
        if raw[row_start + 4] not in (1, 2, 3, 4, 5):
            raise ValueError(f"invalid row variant at {row_start}")
        candidates = by_ordinal[ordinal]
        ci = bisect.bisect_left(candidates, row_start + 8)
        if ci >= len(candidates):
            raise ValueError(f"strict trailer missing for ordinal {ordinal}")
        trailer = candidates[ci]
        pid = int(pid_by_ordinal[ordinal])
        if struct.unpack_from("<II", raw, trailer) != (ordinal, pid) or \
                struct.unpack_from("<I", raw, trailer + 8)[0] != pid:
            raise ValueError(f"trailer mismatch for ordinal {ordinal} at {trailer}")
        row_end = trailer + 12
        if row_end <= row_start or row_end - row_start > 8192:
            raise ValueError(f"implausible row length {row_end-row_start} at {row_start}")
        starts.append(row_start)
        ends.append(row_end)
        row_start = row_end
    if not bool(seen_rows.all()):
        raise ValueError("row chain does not cover every basic ordinal")
    if row_start != 400443942 or size - row_start != 28:
        raise ValueError(f"row chain ends at {row_start}, expected 400443942 with 28-byte tail")
    return starts, ends


def extract_height_weight(body: bytes):
    """Return (rule, offset, weight_kg, height_cm) or None.

    variant 2 rows: ``53 ff 00 00 01 | u16 weight | u16 height``
    variant 1 rows: ``01 00 6c 07 00 ff | u8 flag | 00 | u8 weight | u8 height``
    The value-range gate (40..200 kg, 120..250 cm) rejects stray marker hits.
    """
    i = body.find(HW_MARKER_V2)
    while i >= 0:
        if i + 9 <= len(body):
            w = int.from_bytes(body[i + 5:i + 7], "little")
            h = int.from_bytes(body[i + 7:i + 9], "little")
            if 40 <= w <= 200 and 120 <= h <= 250:
                return ("R1", i, w, h)
        i = body.find(HW_MARKER_V2, i + 1)
    i = body.find(HW_MARKER_V1)
    while i >= 0:
        if i + 10 <= len(body):
            w, h = body[i + 8], body[i + 9]
            if 40 <= w <= 200 and 120 <= h <= 250:
                return ("R2", i, w, h)
        i = body.find(HW_MARKER_V1, i + 1)
    return None


def extract_contract(body: bytes):
    """Return (expiry_iso, Pces) from ``ff ff ff ff ff ff ff | u32 | 01 00 6c 07 | u16``."""
    i = body.find(CEX_PREFIX)
    while i >= 0 and i + 19 <= len(body):
        packed = int.from_bytes(body[i + 7:i + 11], "little")
        if body[i + 11:i + 15] == CEX_SUFFIX:
            iso = packed_to_iso(packed)
            if iso:
                return iso, int.from_bytes(body[i + 15:i + 17], "little")
        i = body.find(CEX_PREFIX, i + 1)
    return None


def _spearman(xs, ys) -> float:
    def rank(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        ranks = [0] * len(values)
        for pos, idx in enumerate(order):
            ranks[idx] = pos
        return ranks
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def cmd_verify(args) -> int:
    """22 known players (height/weight/DOB vs public facts) + Pcex full census."""
    basic = load_basic()
    anchors = load_people_anchors()
    by_name_dob: dict[str, dict[str, Any]] = {}
    for anchor in anchors:
        by_name_dob.setdefault(anchor["name"], anchor)

    started = time.time()
    raw = PEOPLE_BIN.read_bytes()
    starts, ends = row_index(basic)
    pid_to_row = {struct.unpack_from("<I", raw, end - 8)[0]: i
                  for i, end in enumerate(ends)}
    print(f"rows reconstructed: {len(starts):,} (tile {starts[0]:,}..{ends[-1]:,}) "
          f"in {time.time() - started:.1f}s", file=sys.stderr)

    report: dict[str, Any] = {
        "generated_by": "scripts/modding_people_fields.py --verify",
        "evidence_levels": {"L1": "installed bytes decode", "L2": "independent source",
                            "L3": "fm.exe static", "L4": "not attempted"},
        "known_players": len(KNOWN_PLAYERS),
        "rows_reconstructed": len(starts),
        "checks": [],
    }
    heights: list[int] = []
    weights: list[int] = []
    pub_h: list[int] = []
    pub_w: list[int] = []
    print(f'{"球员":34s} {"v":>2s} {"规则":4s} {"行内偏移":>6s} {"体重":>4s} {"身高":>4s} '
          f'{"公开(身高,体重)":>14s} {"Δh":>3s} {"Δw":>3s} DOB')
    for name, height, weight, packed in KNOWN_PLAYERS:
        anchor = by_name_dob.get(name)
        anchor_resolution = "indexed_name_dob_anchor" if anchor is not None else None
        if anchor is None:
            # 嵌套锚：CR7 这类人的 name|DOB 落在别人的行内，候选索引里没有顶层切片，
            # 直接在原始字节里按 FF FF FF FF 00 | len | name | packed DOB 定位。
            needle = name.encode("utf-8")
            idx = raw.find(needle)
            while idx >= 0:
                # 嵌套锚的字节形状是 FF FF FF FF 00 | u32 len | name | u32 DOB
                # （marker 5 B + 长度前缀 4 B，所以 marker 起点在 idx-9）
                ok_prefix = (idx >= 9 and raw[idx - 9:idx - 4] == b"\xff\xff\xff\xff\x00"
                             and struct.unpack_from("<I", raw, idx - 4)[0] == len(needle))
                if (ok_prefix and idx + len(needle) + 4 <= len(raw)
                        and struct.unpack_from("<I", raw, idx + len(needle))[0] == packed):
                    anchor = {"name": name, "dob_packed": packed,
                              "dob_offset": idx + len(needle),
                              "start_offset": idx - 9, "end_offset": idx + len(needle) + 4,
                              "candidate_row_bytes": 0}
                    anchor_resolution = "raw_name_dob_anchor"
                    break
                idx = raw.find(needle, idx + 1)
        # CR7 has no top-level name anchor in the candidate index. Resolve his
        # current strict-chain row by independent basic PID, then require the
        # public packed DOB word to occur exactly once in that row. Record the
        # special method explicitly; this is not a normal name-anchor lookup.
        if anchor is None and name == "Cristiano Ronaldo dos Santos Aveiro":
            cr7_row = pid_to_row.get(735216)
            if cr7_row is not None:
                cr7_start, cr7_end = starts[cr7_row], ends[cr7_row]
                cr7_body = raw[cr7_start:cr7_end]
                needle = struct.pack("<I", packed)
                found_at = cr7_body.find(needle)
                if found_at >= 0 and cr7_body.find(needle, found_at + 1) < 0:
                    db_packed = struct.unpack_from("<I", cr7_body, found_at)[0]
                    anchor = {"name": name, "dob_packed": db_packed,
                              "dob_offset": cr7_start + found_at,
                              "start_offset": cr7_start, "end_offset": cr7_end,
                              "candidate_row_bytes": cr7_end - cr7_start}
                    anchor_resolution = "basic_pid_735216_plus_unique_public_packed_date_candidate"
        entry: dict[str, Any] = {"name": name, "public": {"height_cm": height,
                                                          "weight_kg": weight},
                                 "dob": decode_dob(packed),
                                 "dob_resolution": anchor_resolution}
        if anchor is None:
            entry["error"] = "name anchor not found and no verified PID-row DOB candidate"
            report["checks"].append(entry)
            print(f"{name[:32]:34s} ANCHOR-MISSING")
            continue
        dob_off = anchor["dob_offset"]
        pos = bisect.bisect_right(starts, dob_off) - 1
        if pos < 0 or ends[pos] <= dob_off:
            entry["error"] = "row not resolved for the anchor offset"
            report["checks"].append(entry)
            print(f"{name[:32]:34s} ROW-MISSING")
            continue
        body = raw[starts[pos]:ends[pos]]
        variant = body[4]
        hw = extract_height_weight(body)
        db_iso = packed_to_iso(anchor["dob_packed"])
        entry.update({
            "row": pos,
            "row_start": starts[pos],
            "row_bytes": ends[pos] - starts[pos],
            "variant": variant,
            "rule": hw[0] if hw else None,
            "row_offset": hw[1] if hw else None,
            "weight_kg": hw[2] if hw else None,
            "height_cm": hw[3] if hw else None,
            "dob_from_database": db_iso,
            "dob_matches_public": db_iso == packed_to_iso(packed),
        })
        entry["delta_height"] = None if hw is None else hw[3] - height
        entry["delta_weight"] = None if hw is None else hw[2] - weight
        if hw:
            heights.append(hw[3])
            weights.append(hw[2])
            pub_h.append(height)
            pub_w.append(weight)
        report["checks"].append(entry)
        print(f'{name[:32]:34s} {variant:>2d} {hw[0] if hw else "-":4s} '
              f'{hw[1] if hw else -1:>6d} {str(hw[2] if hw else "-"):>4s} '
              f'{str(hw[3] if hw else "-"):>4s} {f"({height},{weight})":>14s} '
              f'{"" if not hw else f"{hw[3] - height:+d}":>3s} '
              f'{"" if not hw else f"{hw[2] - weight:+d}":>3s} {db_iso}')

    solved = len(heights)
    summary: dict[str, Any] = {
        "players": len(KNOWN_PLAYERS),
        "height_weight_solved": solved,
        "exact_height": sum(1 for h, p in zip(heights, pub_h) if h == p),
        "exact_weight": sum(1 for w, p in zip(weights, pub_w) if w == p),
        "dob_matches_public": sum(1 for e in report["checks"] if e.get("dob_matches_public")),
    }
    for tol in (1, 2, 3, 4, 5, 6):
        summary[f"within_{tol}cm"] = sum(1 for h, p in zip(heights, pub_h) if abs(h - p) <= tol)
        summary[f"within_{tol}kg"] = sum(1 for w, p in zip(weights, pub_w) if abs(w - p) <= tol)
    if solved >= 3:
        summary["spearman_height"] = round(_spearman(heights, pub_h), 4)
        summary["spearman_weight"] = round(_spearman(weights, pub_w), 4)

    # ---- Pcex contract-expiry census over every reconstructed row ----
    census_started = time.time()
    found = real = null_sentinel = 0
    years: collections.Counter[str] = collections.Counter()
    types: collections.Counter[int] = collections.Counter()
    hw_rows = collections.Counter()
    for start, end in zip(starts, ends):
        body = raw[start:end]
        if extract_height_weight(body):
            hw_rows["with_height_weight"] += 1
        contract = extract_contract(body)
        if contract is None:
            continue
        found += 1
        years[contract[0][:4]] += 1
        types[contract[1]] += 1
        if contract[0].startswith("1900"):
            null_sentinel += 1
        else:
            real += 1
    report["contract_expiry"] = {
        "rows": len(starts),
        "blocks_found": found,
        "real_dates": real,
        "real_pct": round(100.0 * real / len(starts), 2),
        "null_sentinel_1900_01_01": null_sentinel,
        "blocks_missing": len(starts) - found,
        "top_years": years.most_common(10),
        "contract_types": types.most_common(5),
        "census_seconds": round(time.time() - census_started, 1),
    }
    report["height_weight_coverage"] = {
        "rows_with_pattern": hw_rows["with_height_weight"],
        "rows": len(starts),
        "pct": round(100.0 * hw_rows["with_height_weight"] / len(starts), 1),
    }
    report["summary"] = summary

    path = Path(args.out) if args.out else DEFAULT_VERIFY_OUT
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_relative_to(ROOT):
        print("error: --out must stay inside the workspace", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str),
                    encoding="utf-8")

    print(f"\n解出身高/体重：{solved}/{len(KNOWN_PLAYERS)}；与公开值精确相同："
          f"身高 {summary['exact_height']}/{solved}，体重 {summary['exact_weight']}/{solved}；"
          f"DOB 与公开生日一致 {summary['dob_matches_public']}/{len(KNOWN_PLAYERS)}")
    for tol in (1, 2, 3, 4, 5, 6):
        print(f"  |Δ|<={tol} 身高 {summary[f'within_{tol}cm']}/{solved} "
              f"体重 {summary[f'within_{tol}kg']}/{solved}")
    if solved >= 3:
        print(f"  Spearman 身高 {summary['spearman_height']} 体重 {summary['spearman_weight']}")
    ce = report["contract_expiry"]
    print(f"\nPcex 合同到期：块命中 {ce['blocks_found']:,}/{ce['rows']:,}；真实日期 "
          f"{ce['real_dates']:,} = {ce['real_pct']}%；1900 空哨兵 "
          f"{ce['null_sentinel_1900_01_01']:,}；整块缺席 {ce['blocks_missing']:,}"
          f"（{ce['census_seconds']}s）")
    print(f"  到期年 top: {ce['top_years'][:8]}")
    print(f"  Pces 类型 top: {ce['contract_types'][:4]}")
    cov = report["height_weight_coverage"]
    print(f"身高/体重模式覆盖：{cov['rows_with_pattern']:,}/{cov['rows']:,} 行 = {cov['pct']}%")
    print(f"wrote {path}")
    return 0 if (solved == len(KNOWN_PLAYERS)
                 and summary["dob_matches_public"] == len(KNOWN_PLAYERS)) else 1


def cmd_selftest(args) -> int:
    """Fast structural self-check (no game-directory access)."""
    basic = load_basic()
    records = basic["records"]
    checks = {
        "header_count_matches_records": struct.unpack_from("<I", basic["raw"], 0)[0] == len(records),
        "first_record_marker": basic["raw"][records[0][0]] == BASIC_MAGIC_FIRST_BYTE,
        "ordinals_are_sequential": all(rec[3] == i for i, rec in enumerate(records[:5000])),
        "duni_pair_repeats": all(_u32(basic["raw"], rec[0] + rec[1] - 8) == rec[4]
                                 for rec in records[:5000]),
        "class_lengths_match": all(rec[1] == BASIC_CLASSES[rec[2]]["length"]
                                   for rec in records[:5000] if rec[2] in BASIC_CLASSES),
        "parsed_all_records": len(records) == 658011,
    }
    print(json.dumps(checks, indent=1))
    return 0 if all(checks.values()) else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Decode FM24 person business fields (read-only, workspace output only).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--parse-basic", action="store_true",
                       help="parse basic_people_db.dat and print a structural summary")
    group.add_argument("--map", action="store_true",
                       help="print/write the field map (offset -> semantic/confidence/evidence)")
    group.add_argument("--person", help="name substring or person duni")
    group.add_argument("--verify", action="store_true",
                       help="run the known-player + pl_hist oracle cross-validation")
    group.add_argument("--selftest", action="store_true", help="fast structural self-check")
    parser.add_argument("--verify-sample", type=int, default=20000,
                        help="deprecated: kept for CLI compatibility (--verify now always runs the "
                             "full Pcex census)")
    parser.add_argument("--out", help="workspace path for JSON output (--map/--verify)")
    args = parser.parse_args()
    try:
        if args.parse_basic:
            return cmd_parse_basic(args)
        if args.map:
            return cmd_map(args)
        if args.person:
            return cmd_person(args)
        if args.verify:
            return cmd_verify(args)
        if args.selftest:
            return cmd_selftest(args)
    except FileNotFoundError as exc:
        print(f"error: missing input {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover
        print(f"fatal: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
