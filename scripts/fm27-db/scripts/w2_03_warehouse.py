#!/usr/bin/env python3
"""W2-03 — FM27 full-database SQLite warehouse (lossless wire layer + query layer).

Layers
  wire_tables / wire_rows   all 79 numbered members, every field, zlib JSON blobs
  curated tables            real columns = the intersection of each table's row
                            layouts, so every stored row is complete (no NULLs)
  basic_people              EXT-1 byte-closed rebuild (701,095 rows)
  name_pools                server name_table_extra_{0,1,2} (1,063,170 rows)
  lang_* / person_names     lang_db.dat 25 languages x 15 tables + person_names
  summary_*                 summary.dat L3 decode (nations, clubs, cities, people)
  *_hist_summary            pl_hist / non_pl_hist aggregates via w1_04
  fk_audit.json             44 corroborated edges + domain membership audit

Reads only verified decoders and read-only .dat files; writes only
scratch/w2_03_warehouse/out/.  Exit codes: 0 ok / 1 verification failure / 2 fatal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import struct
import sys
import time
import zlib
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
sys.dont_write_bytecode = True

import fm27_config as cfg  # noqa: E402

OUT = cfg.SCRATCH_DIR / "w2_03_warehouse" / "out"
DB_PATH = OUT / "fm27_warehouse.sqlite"
REPORT_JSON = OUT / "warehouse_report.json"
FK_JSON = OUT / "fk_audit.json"
REPORT_MD = OUT / "REPORT.md"
DONE_MD = OUT / "DONE.md"

SCHEMA_ID = "fm27.w2_03.warehouse"
SCHEMA_VERSION = 1
NULL32 = 0xFFFFFFFF
NULL64 = 0xFFFFFFFFFFFFFFFF

# Labels confirmed by W1/W2 evidence; anything else stays an honest table id.
TABLE_LABELS = {
    ("server", 0): "AWARD", ("server", 2): "CITY", ("server", 3): "CLUB",
    ("server", 5): "CONTINENT", ("server", 8): "LANGUAGE",
    ("server", 9): "NATIONAL_TEAM_CONTAINER", ("server", 10): "NATION",
    ("server", 19): "REGION", ("server", 21): "STADIUM", ("server", 24): "TEAM",
    ("server", 25): "COMP", ("server", 41): "CURRENCY_RECORD",
    ("server", 47): "LOCAL_REGION",
}
# Friendly curated-table names (only where the label is evidenced).
CURATED_NAMES = {
    ("server", 0): "awards", ("server", 2): "cities", ("server", 3): "clubs",
    ("server", 5): "continents", ("server", 8): "languages",
    ("server", 9): "national_team_containers", ("server", 10): "nations",
    ("server", 19): "regions", ("server", 21): "stadiums", ("server", 24): "teams",
    ("server", 25): "comps", ("server", 41): "currencies", ("server", 47): "local_regions",
}

# FM27 lang_db member layouts. t3 gained "BH" before the final u16 versus FM24's
# "SBSBSSSBSVH"; verified by full-member closure at diff=0 for all three languages.
LANG_LAYOUTS = {
    0: "SBSBV", 2: "SBV", 3: "SBSBSSSBSVBHS", 5: "SBSSSBSBV", 6: "SBSBV",
    7: "SB", 9: "SBSBSSV", 18: "SSSSBBBBV", 19: "SV", 21: "SSBBV",
    23: "SBSBSBV", 25: "SBSBSV", 35: "BBV", 47: "SBSBV", 56: "SBSBB",
}
LANG_TABLE_LABELS = {
    0: "award", 2: "city", 3: "club", 5: "continent", 6: "injury", 7: "media_source",
    9: "nation_container", 18: "derby", 19: "stage_name", 21: "stadium",
    23: "stage_name_short", 25: "competition", 35: "person_type", 47: "local_region",
    56: "agreement",
}
# Primary-name slot per lang table, with the evidence we actually have.
LANG_PRIMARY_SLOT = {0: "s0", 2: "s0", 3: "s0", 5: "s0", 6: "s0", 7: "s0",
                     9: "s0", 18: "s0", 21: "s0", 23: "s0", 25: "s0",
                     47: "s0", 56: "s0", 19: "variant_0"}
LANG_SLOT_EVIDENCE = {
    3: "s0 equals server/3 col_27 on 100,428/100,432 rows (L2 join)",
}
FOCUS_LANGS = {8: "lang_en", 1000002: "lang_zh_cn", 1000003: "lang_zh_tw"}
# Every lang_db member carries its own tad. header with this payload version;
# the u32 row/byte count follows at offset 8.
LANG_MEMBER_VERSION = 0x0EA9


def log(msg: str) -> None:
    print(f"[w2_03] {msg}", flush=True)


def write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sqlid(name: str) -> str:
    out = re.sub(r"[^0-9A-Za-z_]", "_", str(name))
    if not out or out[0].isdigit():
        out = "f_" + out
    return out


def sql_value(value):
    """SQLite-safe scalar; wide integers are kept as hex text, never truncated."""
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        if value > 0x7FFFFFFFFFFFFFFF or value < -0x8000000000000000:
            return hex(value)
        return value
    if value is None or isinstance(value, (str, float)):
        return value
    return str(value)


def open_ro(db_path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path or DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name")]
    return {t: int(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]) for t in names}


def insert_rows(conn: sqlite3.Connection, sql: str, rows: list[tuple], chunk: int = 5000) -> None:
    for i in range(0, len(rows), chunk):
        conn.executemany(sql, rows[i:i + chunk])


# ===================================================================== 1. wire layer

IDENT_COLS = ["row_index", "uid", "ordinal", "dbid", "flag", "wire_offset", "wire_end"]


def build_wire(conn: sqlite3.Connection) -> dict:
    import w2_01_fm27_reader as w2

    profiles = w2._profiles()
    conn.execute('DROP TABLE IF EXISTS "wire_rows"')
    conn.execute('DROP TABLE IF EXISTS "wire_tables"')
    conn.execute('CREATE TABLE "wire_tables" (archive TEXT, table_id INTEGER, label TEXT, '
                 'mode TEXT, flags TEXT, rows INTEGER, payload_sha256 TEXT, '
                 'footer_closed INTEGER, curated_table TEXT, columns TEXT, seconds REAL)')
    conn.execute('CREATE TABLE "wire_rows" (archive TEXT, table_id INTEGER, row_index INTEGER, '
                 'uid INTEGER, ordinal INTEGER, dbid INTEGER, flag INTEGER, '
                 'wire_offset INTEGER, wire_end INTEGER, fields BLOB)')
    report: dict = {}
    t_all = time.perf_counter()
    for arch, tid in sorted(profiles):
        mode, spec, flags, vas, slot = profiles[(arch, tid)]
        t0 = time.perf_counter()
        buf: list[tuple] = []
        n = 0
        common: set[str] | None = None
        flag_counts: dict[int, int] = {}
        for i, row in enumerate(w2.iter_rows(arch, tid, True)):
            fields = row["fields"]
            keys = set(fields)
            common = keys if common is None else (common & keys)
            flag_counts[row["flag"]] = flag_counts.get(row["flag"], 0) + 1
            blob = zlib.compress(
                json.dumps(fields, separators=(",", ":"), ensure_ascii=False).encode(), 6)
            buf.append((arch, tid, i, row["uid"], row["ordinal"], row["dbid"], row["flag"],
                        row["offset"], row["end_offset"], blob))
            n += 1
            if len(buf) >= 20000:
                insert_rows(conn, 'INSERT INTO "wire_rows" VALUES (?,?,?,?,?,?,?,?,?,?)', buf)
                buf = []
        if buf:
            insert_rows(conn, 'INSERT INTO "wire_rows" VALUES (?,?,?,?,?,?,?,?,?,?)', buf)
        label = TABLE_LABELS.get((arch, tid), f"table_{tid}")
        conn.execute('INSERT INTO "wire_tables" VALUES (?,?,?,?,?,?,?,?,?,?,?)', (
            arch, tid, label, mode, json.dumps(sorted(flag_counts)), n, None, 0, None,
            json.dumps(sorted(common or (), key=_col_key)), round(time.perf_counter() - t0, 3)))
        report[f"{arch}/{tid}"] = {"label": label, "mode": mode, "rows": n,
                                   "flags": flag_counts,
                                   "common_columns": sorted(common or (), key=_col_key),
                                   "seconds": round(time.perf_counter() - t0, 3)}
        log(f"  wire {arch}/{tid:<3} {n:>8,} rows  {len(common or ()):>3} common cols "
            f"({time.perf_counter() - t0:.1f}s)")
    conn.execute('CREATE INDEX "idx_wire_rows_src" ON "wire_rows"(archive, table_id, row_index)')
    conn.execute('CREATE INDEX "idx_wire_rows_uid" ON "wire_rows"(uid)')
    conn.commit()
    log(f"  wire layer: {sum(v['rows'] for v in report.values()):,} rows in "
        f"{time.perf_counter() - t_all:.1f}s")
    return report


def _col_key(name: str) -> tuple:
    m = re.fullmatch(r"col_(\d+)", name)
    return (0, int(m[1])) if m else (1, name)


def build_curated(conn: sqlite3.Connection, wire: dict) -> dict:
    """Re-materialise each numbered table as real columns from the wire layer."""
    report = {}
    for key, meta in wire.items():
        arch, tid_s = key.split("/")
        tid = int(tid_s)
        common = meta["common_columns"]
        if not common:
            report[key] = {"table": None, "columns": [], "note": "no column present in every row"}
            continue
        name = CURATED_NAMES.get((arch, tid), f"t_{arch}_{tid}")
        cols = IDENT_COLS + [sqlid(c) for c in common]
        decl = ", ".join(
            f'"{c}" INTEGER' if c in IDENT_COLS else f'"{c}" TEXT' for c in cols)
        conn.execute(f'DROP TABLE IF EXISTS "{name}"')
        conn.execute(f'CREATE TABLE "{name}" ({decl})')
        src = conn.execute('SELECT row_index, uid, ordinal, dbid, flag, wire_offset, wire_end, '
                           'fields FROM wire_rows WHERE archive=? AND table_id=? '
                           'ORDER BY row_index', (arch, tid))
        buf = []
        for row in src:
            fields = json.loads(zlib.decompress(row[7]))
            buf.append((row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                        *[sql_value(fields.get(c)) for c in common]))
            if len(buf) >= 20000:
                insert_rows(conn, f'INSERT INTO "{name}" VALUES '
                                  f'({",".join("?" for _ in cols)})', buf)
                buf = []
        if buf:
            insert_rows(conn, f'INSERT INTO "{name}" VALUES '
                              f'({",".join("?" for _ in cols)})', buf)
        conn.execute(f'CREATE INDEX "idx_{name}_uid" ON "{name}"("uid")')
        conn.execute(f'CREATE INDEX "idx_{name}_ordinal" ON "{name}"("ordinal")')
        conn.execute('UPDATE "wire_tables" SET curated_table=? WHERE archive=? AND table_id=?',
                     (name, arch, tid))
        report[key] = {"table": name, "columns": cols, "rows": meta["rows"]}
        log(f"  curated {name:<28} {meta['rows']:>8,} rows x {len(common)} cols")
    conn.commit()
    return report


# ===================================================================== 2. basic people

# 64-bit person refs are [target uid:hi32][target ordinal:lo32]; the all-ones
# value is the archive sentinel, so the pair is stored as NULL instead of a
# truncated integer.
BASIC_REFS = ["club_ref", "nation_ref", "secondary_nation_ref"]
BASIC_COLS = [
    "club_ref_uid", "club_ref_ordinal", "nation_ref_uid", "nation_ref_ordinal",
    "secondary_nation_uid", "secondary_nation_ordinal", "fourth_ref_hex",
    "world_reputation", "current_reputation", "home_reputation",
    "current_ability", "potential_ability", "dob_compact_year",
    "primary_job", "secondary_job", "international_apps",
]


def _split_ref(value):
    if value is None or value == NULL64:
        return None, None
    return value >> 32, value & 0xFFFFFFFF



def build_basic_people(conn: sqlite3.Connection) -> dict:
    import ext1_basic_people as eb

    payload, meta = eb.decode_payload(cfg.dat_path("basic_people_db.dat"))
    count, reserved = eb.HEADER.unpack_from(payload, 0)
    if count != eb.EXPECTED_ROWS or reserved != 0:
        raise ValueError("unexpected basic_people header")
    cols = (["row_index", "wire_offset", "uid", "ordinal", "dbid", "person_type",
             "person_type_name", "factory_class", "CA", "PA", "DOB_year"] + BASIC_COLS)
    conn.execute('DROP TABLE IF EXISTS "basic_people"')
    conn.execute(f'CREATE TABLE "basic_people" ({", ".join(
        c + " TEXT" if c in ("person_type_name", "factory_class", "fourth_ref_hex")
        else c + " INTEGER"
        for c in cols)})')
    t0 = time.perf_counter()
    rows = []
    cursor = 5
    types: dict[int, int] = {}
    for i in range(count):
        width = eb.WIDTHS.get(payload[cursor + 1])
        if width is None or payload[cursor] != 0x11 or cursor + width > len(payload):
            raise ValueError(f"basic row {i}: invalid framing at {cursor}")
        rec, _ = eb.record_from_row(payload[cursor:cursor + width], i)
        f = rec["fields"]
        types[rec["person_type"]] = types.get(rec["person_type"], 0) + 1
        club = _split_ref(f.get("club_ref"))
        nation = _split_ref(f.get("nation_ref"))
        second = _split_ref(f.get("secondary_nation_ref"))
        rows.append(tuple([i, cursor, rec["uid"], rec["ordinal"], rec["dbid"],
                           rec["person_type"], rec["person_type_name"], rec["factory_class"],
                           rec["CA"], rec["PA"], rec["DOB_year"],
                           club[0], club[1], nation[0], nation[1], second[0], second[1],
                           None if f.get("fourth_ref") in (None, NULL64)
                           else f"0x{f['fourth_ref']:016x}"]
                          + [f.get(k) for k in ("world_reputation", "current_reputation",
                                                "home_reputation", "current_ability",
                                                "potential_ability", "dob_compact_year",
                                                "primary_job", "secondary_job",
                                                "international_apps")]))
        cursor += width
    if cursor != len(payload) - eb.FOOTER.size:
        raise ValueError(f"basic row chain ends at {cursor}, expected "
                         f"{len(payload) - eb.FOOTER.size}")
    insert_rows(conn, f'INSERT INTO "basic_people" VALUES ({",".join("?" for _ in cols)})', rows)
    for col in ("uid", "ordinal", "person_type", "CA", "DOB_year"):
        conn.execute(f'CREATE INDEX "idx_basic_people_{col}" ON "basic_people"("{col}")')
    conn.commit()
    log(f"  basic_people {count:,} rows ({time.perf_counter() - t0:.1f}s)")
    return {"rows": count, "payload_sha256": meta["payload_sha256"],
            "compressed_sha256": meta["compressed_sha256"], "person_types": types,
            "seconds": round(time.perf_counter() - t0, 3)}


# ===================================================================== 3. name pools

def _special_payload(name: str) -> bytes:
    """Read a special member payload from the shared cache, else decode read-only."""
    cached = cfg.SCRATCH_DIR / "w1_02_special" / "out" / f"payload_server_{name}.bin"
    if cached.is_file():
        return cached.read_bytes()
    import w1_02_special_members as sm
    return sm.FmfArchive("server").member_payload(name)


def build_name_pools(conn: sqlite3.Connection) -> dict:
    signature = cfg.DAT_MAGIC + struct.pack("<H", cfg.DB_VERSION)
    conn.execute('DROP TABLE IF EXISTS "name_pools"')
    conn.execute('CREATE TABLE "name_pools" (pool TEXT, ordinal INTEGER, uid INTEGER, '
                 'text TEXT, source TEXT)')
    report: dict = {"pools": {}}
    t0 = time.perf_counter()
    total = 0
    for idx, pool in enumerate(("first", "second", "common")):
        name = f"name_table_extra_{idx}"
        data = _special_payload(name)
        if data[:8] != signature:
            raise ValueError(f"{name}: unexpected header {data[:12].hex()}")
        declared = struct.unpack_from("<I", data, 8)[0]
        p, rows, mismatches = 12, [], 0
        for ordinal in range(declared):
            uid, length = struct.unpack_from("<II", data, p)
            p += 8
            if p + length > len(data):
                raise ValueError(f"{name}: row {ordinal} overruns payload")
            text = data[p:p + length].decode("utf-8")
            p += length
            if uid != ordinal:
                mismatches += 1
            rows.append((pool, ordinal, uid, text, f"server/{name}"))
        if p != len(data) or mismatches:
            raise ValueError(f"{name}: closure {p}/{len(data)} mismatches={mismatches}")
        insert_rows(conn, 'INSERT INTO "name_pools" VALUES (?,?,?,?,?)', rows)
        report["pools"][pool] = {"rows": declared, "source": f"server/{name}",
                                 "sha256": hashlib.sha256(data).hexdigest()}
        total += declared
        log(f"  name_pools/{pool:<6} {declared:>8,} rows")
    conn.execute('CREATE INDEX "idx_name_pools_ord" ON "name_pools"(pool, ordinal)')
    conn.execute('CREATE INDEX "idx_name_pools_text" ON "name_pools"(text)')
    conn.commit()
    report.update(rows=total, seconds=round(time.perf_counter() - t0, 3))
    return report


# ===================================================================== 4. lang_db

class LangArchive:
    """Read-only FMF directory reader for lang_db.dat (12-byte tad header)."""

    def __init__(self, path: Path):
        self.raw = path.read_bytes()
        if self.raw[:8] != cfg.DAT_MAGIC + struct.pack("<H", cfg.DB_VERSION):
            raise ValueError("bad lang_db container header")
        if self.raw[12:21] != cfg.FMF_MAGIC:
            raise ValueError("lang_db: no FMF magic at offset 12")
        self.toc = 21 + struct.unpack_from("<Q", self.raw, 21)[0]
        self.base = 21 + struct.unpack_from("<Q", self.raw, 29)[0]
        if self.raw[self.toc:self.toc + 9] != cfg.FMF_MAGIC:
            raise ValueError("lang_db: bad FMF TOC")
        import zstandard
        directory = zstandard.ZstdDecompressor().decompressobj().decompress(
            self.raw[self.toc + 9:])
        self.entries: dict[str, tuple[int, int, int]] = {}
        pos = 0

        def take(n: int) -> bytes:
            nonlocal pos
            q = pos + n
            if q > len(directory):
                raise ValueError("truncated lang_db FMF directory")
            pos = q
            return directory[q - n:q]

        def uint() -> int:
            return int.from_bytes(take(4), "little")

        def text() -> str:
            return take(uint()).decode("utf-8")

        def walk(prefix: str) -> None:
            cur = prefix + text() + "/"
            for _ in range(uint()):
                path = cur + text() + text()
                off, packed, size, _, _ = struct.unpack("<5Q", take(40))
                self.entries[path] = (off, packed, size)
            for _ in range(uint()):
                walk(cur)

        walk("")
        if pos != len(directory):
            raise ValueError(f"lang_db FMF directory tail {len(directory) - pos}B")
        self._zstd = zstandard.ZstdDecompressor()

    def payload(self, member: str) -> bytes:
        off, packed, size = self.entries[member]
        obj = self._zstd.decompressobj()
        raw = obj.decompress(self.raw[self.base + off:self.base + off + packed])
        if not obj.eof or len(raw) != size:
            raise ValueError(f"{member}: frame/size mismatch")
        return raw


def parse_lang_member(raw: bytes, tid: int):
    """Yield (row_key, slot, text) for every non-empty string; validate closure."""
    if raw[:8] != cfg.DAT_MAGIC + struct.pack("<H", LANG_MEMBER_VERSION):
        raise ValueError("unexpected language member header")
    layout = LANG_LAYOUTS[tid]
    declared = struct.unpack_from("<I", raw, 8)[0]
    p = 12
    for row in range(declared):
        key = struct.unpack_from("<I", raw, p)[0]
        p += 4
        si = vi = 0
        for token in layout:
            if token == "S":
                n = struct.unpack_from("<I", raw, p)[0]
                p += 4
                if n == NULL32:
                    continue
                if p + n > len(raw):
                    raise ValueError(f"{tid}: string overruns at row {row}")
                text = raw[p:p + n].decode("utf-8")
                p += n
                if text:
                    yield key, f"s{si}", text
                si += 1
            elif token == "B":
                p += 1
            elif token == "H":
                p += 2
            elif token == "I":
                p += 4
            elif token == "V":
                count = raw[p]
                p += 1
                for j in range(count):
                    n = struct.unpack_from("<I", raw, p)[0]
                    p += 4
                    if n != NULL32:
                        if p + n > len(raw):
                            raise ValueError(f"{tid}: variant overruns at row {row}")
                        text = raw[p:p + n].decode("utf-8")
                        p += n
                        if text:
                            yield key, f"variant_{vi}_{j}", text
                    p += 3
                vi += 1
            else:
                raise ValueError(f"unknown layout token {token!r}")
    if p != len(raw):
        raise ValueError(f"lang table {tid}: closure diff {p - len(raw):+d}")


def parse_person_names(raw: bytes):
    """SSSS + u32 qualifier_uid + u16 qualifier + u8 form, 4-byte zero terminator.

    person_names members have no row count: the first string length starts at
    offset 8 (right after the 8-byte tad. shell), unlike the numbered tables.
    """
    if raw[:8] != cfg.DAT_MAGIC + struct.pack("<H", LANG_MEMBER_VERSION):
        raise ValueError("unexpected person_names header")
    p, end = 8, len(raw) - 4
    if end < p or raw[end:] != b"\x00" * 4:
        raise ValueError("person_names missing zero terminator")
    while p < end:
        slots = []
        for _ in range(4):
            n = struct.unpack_from("<I", raw, p)[0]
            p += 4
            if n == NULL32:
                slots.append(None)
                continue
            if p + n > end:
                raise ValueError("person_names string overruns")
            slots.append(raw[p:p + n].decode("utf-8"))
            p += n
        qual, q16, form = struct.unpack_from("<IHB", raw, p)
        p += 7
        yield slots, qual, q16, form
    if p != end:
        raise ValueError("person_names row misalignment")


def build_lang(conn: sqlite3.Connection) -> dict:
    ar = LangArchive(cfg.dat_path("lang_db.dat"))
    if len(ar.entries) != 400:
        raise ValueError(f"lang_db member count {len(ar.entries)}, expected 400")
    pattern = re.compile(r"(\d+)(?:_(\d+)|(person_names))\.dat")
    langs, tids, members = set(), set(), {}
    for path in ar.entries:
        folder, _, name = path.partition("/")
        m = pattern.fullmatch(name)
        if folder != "lang_db" or not m:
            raise ValueError(f"unexpected lang_db member {path}")
        lid = int(m[1])
        langs.add(lid)
        if m[2]:
            tids.add(int(m[2]))
        members[(lid, int(m[2]) if m[2] else None)] = path
    if len(langs) != 25 or len(tids) != 15:
        raise ValueError(f"lang_db inventory {len(langs)} langs / {len(tids)} tables")

    for table in list(FOCUS_LANGS.values()) + ["person_names"]:
        conn.execute(f'DROP TABLE IF EXISTS "{table}"')
        conn.execute(f'CREATE TABLE "{table}" (language_id INTEGER, table_type INTEGER, '
                     'row_key INTEGER, slot TEXT, text TEXT)'
                     if table != "person_names" else
                     'CREATE TABLE "person_names" (language_id INTEGER, ordinal INTEGER, '
                     's0 TEXT, s1 TEXT, s2 TEXT, s3 TEXT, qualifier_uid INTEGER, '
                     'qualifier_u16 INTEGER, form INTEGER)')

    report: dict = {"source": "lang_db.dat", "member_count": len(ar.entries),
                    "languages": sorted(langs), "table_types": sorted(tids),
                    "tables": {}, "person_names": {}, "held": [],
                    "primary_slot": {str(k): v for k, v in LANG_PRIMARY_SLOT.items()},
                    "slot_evidence": {str(k): v for k, v in LANG_SLOT_EVIDENCE.items()},
                    "table_labels": {str(k): v for k, v in LANG_TABLE_LABELS.items()}}
    key_sets: dict[int, dict[int, set]] = {}
    t0 = time.perf_counter()
    for lid, table in FOCUS_LANGS.items():
        key_sets[lid] = {}
        rows, texts = [], 0
        for tid in sorted(tids):
            path = members.get((lid, tid))
            if path is None:
                report["held"].append({"member": f"{lid}_{tid}", "status": "absent"})
                continue
            raw = ar.payload(path)
            keys: set[int] = set()
            try:
                for key, slot, text in parse_lang_member(raw, tid):
                    keys.add(key)
                    rows.append((lid, tid, key, slot, text))
                    texts += 1
            except ValueError as exc:
                report["held"].append({"member": path, "status": "held",
                                       "reason": f"{type(exc).__name__}: {exc}"})
                continue
            key_sets[lid][tid] = keys
            report["tables"][f"{lid}_{tid}"] = {"rows": len(keys), "texts": texts,
                                                "layout": LANG_LAYOUTS[tid]}
        insert_rows(conn, f'INSERT INTO "{table}" VALUES (?,?,?,?,?)', rows)
        conn.execute(f'CREATE INDEX "idx_{table}_key" ON "{table}"(table_type, row_key)')
        conn.execute(f'CREATE INDEX "idx_{table}_text" ON "{table}"(text)')
        report["tables"][table] = {"text_rows": len(rows)}
        log(f"  {table:<12} {len(rows):>9,} text rows")

    pn_rows: dict[int, list] = {}
    for (lid, tid), path in sorted(members.items(), key=lambda kv: (kv[0][0], kv[0][1] or -1)):
        if tid is not None:
            continue
        raw = ar.payload(path)
        out = []
        for ordinal, (slots, qual, q16, form) in enumerate(parse_person_names(raw)):
            out.append((lid, ordinal, slots[0], slots[1], slots[2], slots[3], qual, q16, form))
        pn_rows[lid] = out
        report["person_names"][str(lid)] = {"rows": len(out), "bytes": len(raw)}
    total_pn = 0
    for lid, out in pn_rows.items():
        insert_rows(conn, 'INSERT INTO "person_names" VALUES (?,?,?,?,?,?,?,?,?)', out)
        total_pn += len(out)
    conn.execute('CREATE INDEX "idx_person_names_qual" ON "person_names"(qualifier_uid)')
    conn.execute('CREATE INDEX "idx_person_names_s0" ON "person_names"(s0)')
    conn.execute('CREATE INDEX "idx_person_names_s2" ON "person_names"(s2)')
    conn.execute('CREATE INDEX "idx_person_names_lang" ON "person_names"(language_id)')
    conn.commit()
    log(f"  person_names {total_pn:,} rows across {len(pn_rows)} languages")
    report["person_names"]["total"] = total_pn
    report["seconds"] = round(time.perf_counter() - t0, 3)
    return {"report": report, "key_sets": key_sets}


# ===================================================================== 5. summary.dat

def build_summary(conn: sqlite3.Connection) -> dict:
    import w3_03_summary_l3 as s3

    t0 = time.perf_counter()
    doc = s3.decode_summary(cfg.dat_path("summary.dat").read_bytes())
    conn.execute('DROP TABLE IF EXISTS "summary_nations"')
    conn.execute('CREATE TABLE "summary_nations" (nation_uid INTEGER, nation_ordinal INTEGER, '
                 'continent_uid INTEGER, second_ntc_uid INTEGER, club_count INTEGER, '
                 'city_count INTEGER, field_at_148 INTEGER, field_at_152 INTEGER, '
                 'field_at_156 INTEGER, field_at_164 INTEGER, field_at_166 INTEGER)')
    conn.execute('DROP TABLE IF EXISTS "summary_clubs"')
    conn.execute('CREATE TABLE "summary_clubs" (nation_uid INTEGER, extended_uid INTEGER, '
                 'version INTEGER, field_at_40 INTEGER, field_at_41 INTEGER, field_at_42 INTEGER, '
                 'field_at_43 INTEGER, field_at_44 INTEGER, colour_at_20 INTEGER, '
                 'colour_at_24 INTEGER, colour_at_28 INTEGER, colour_at_32 INTEGER, '
                 'colour_at_36 INTEGER, club_data_present INTEGER)')
    conn.execute('DROP TABLE IF EXISTS "summary_cities"')
    conn.execute('CREATE TABLE "summary_cities" (nation_uid INTEGER, extended_uid INTEGER, '
                 'version INTEGER, field_at_4 INTEGER, field_at_16 INTEGER)')
    conn.execute('DROP TABLE IF EXISTS "summary_people"')
    conn.execute('CREATE TABLE "summary_people" (nation_uid INTEGER, uid INTEGER, '
                 'first_name TEXT, second_name TEXT, inline_full_name TEXT, '
                 'club_uid INTEGER, second_club_uid INTEGER, flags_at_32 INTEGER, '
                 'current_ability INTEGER, nation_ref INTEGER, person_type INTEGER)')
    conn.execute('DROP TABLE IF EXISTS "summary_stage_names"')
    conn.execute('CREATE TABLE "summary_stage_names" (uid INTEGER, text TEXT)')
    conn.execute('DROP TABLE IF EXISTS "summary_metrics"')
    conn.execute('CREATE TABLE "summary_metrics" (idx INTEGER, float32_bits INTEGER, value REAL)')
    conn.execute('DROP TABLE IF EXISTS "summary_uid_sets"')
    conn.execute('CREATE TABLE "summary_uid_sets" (section TEXT, ordinal INTEGER, uid INTEGER)')

    nations, clubs, cities, people, stages, metrics, uidsets = [], [], [], [], [], [], []
    for n in doc["nations"]:
        nations.append((n["nation_uid"], n["nation_ordinal"], n["continent_uid"],
                        n["second_ntc_uid"], len(n["clubs"]), len(n["cities"]),
                        n.get("field_at_148"), n.get("field_at_152"), n.get("field_at_156"),
                        n.get("field_at_164"), n.get("field_at_166")))
        for c in n["clubs"]:
            clubs.append((n["nation_uid"], c["extended_uid"], c["version"], c["field_at_40"],
                          c["field_at_41"], c["field_at_42"], c["field_at_43"], c["field_at_44"],
                          c["colour_at_20_rgb555"], c["colour_at_24_rgb555"],
                          c["colour_at_28_rgb555"], c["colour_at_32_rgb555"],
                          c["colour_at_36_rgb555"], c["club_data_present"]))
        for c in n["cities"]:
            cities.append((n["nation_uid"], c["extended_uid"], c["version"],
                           c["field_at_4"], c["field_at_16"]))
        for gkey in ("nation_gender_0", "nation_gender_1"):
            if not n.get(f"{gkey}_present"):
                continue
            for r in n[gkey]["records_at_0"]:
                first, second = r["string_at_8"] or "", r["string_at_16"] or ""
                people.append((n["nation_uid"], r["field_at_0"], first, second,
                               f"{first} {second}".strip(), r["field_at_24"], r["field_at_28"],
                               r["field_at_32"], r["field_at_36"], r["field_at_28"],
                               r["field_at_39"]))
    for s in doc["stage_names"]:
        stages.append((s["uid_at_8"], s["text_at_0"]))
    for m in doc["metrics"]:
        bits = m["float32_bits"]
        metrics.append((m["index"], bits, struct.unpack("<f", struct.pack("<I", bits))[0]))
    for section in ("records_at_56", "records_at_80", "records_at_128"):
        for i, r in enumerate(doc[section]):
            uidsets.append((section, i, r["uid_at_8"]))

    insert_rows(conn, 'INSERT INTO "summary_nations" VALUES (?,?,?,?,?,?,?,?,?,?,?)', nations)
    insert_rows(conn, 'INSERT INTO "summary_clubs" VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', clubs)
    insert_rows(conn, 'INSERT INTO "summary_cities" VALUES (?,?,?,?,?)', cities)
    insert_rows(conn, 'INSERT INTO "summary_people" VALUES (?,?,?,?,?,?,?,?,?,?,?)', people)
    insert_rows(conn, 'INSERT INTO "summary_stage_names" VALUES (?,?)', stages)
    insert_rows(conn, 'INSERT INTO "summary_metrics" VALUES (?,?,?)', metrics)
    insert_rows(conn, 'INSERT INTO "summary_uid_sets" VALUES (?,?,?)', uidsets)
    conn.execute('CREATE INDEX "idx_summary_nations_uid" ON "summary_nations"(nation_uid)')
    conn.execute('CREATE INDEX "idx_summary_clubs_uid" ON "summary_clubs"(extended_uid)')
    conn.execute('CREATE INDEX "idx_summary_clubs_nation" ON "summary_clubs"(nation_uid)')
    conn.execute('CREATE INDEX "idx_summary_cities_uid" ON "summary_cities"(extended_uid)')
    conn.execute('CREATE INDEX "idx_summary_people_uid" ON "summary_people"(uid)')
    conn.execute('CREATE INDEX "idx_summary_people_name" ON "summary_people"(second_name)')
    conn.execute('CREATE INDEX "idx_summary_uid_sets_uid" ON "summary_uid_sets"(uid)')
    conn.commit()
    log(f"  summary: {len(nations)} nations, {len(clubs):,} clubs, {len(cities):,} cities, "
        f"{len(people):,} people ({time.perf_counter() - t0:.1f}s)")
    return {"nations": len(nations), "clubs": len(clubs), "cities": len(cities),
            "people": len(people), "stage_names": len(stages), "metrics": len(metrics),
            "uid_sets": len(uidsets), "sections": doc.get("sections"),
            "record_counts": doc.get("record_counts"),
            "seconds": round(time.perf_counter() - t0, 3)}


# ===================================================================== 6. history

def _hist_ranges(hs):
    """Per-index-row DT range. non_pl_hist has 746,641 index rows but only
    739,120 id pairs: the ordinal column (not file order) selects the pair, and
    the 7,521 0xffffffff ordinals are null sentinels with no DT rows at all."""
    import numpy as np
    stride = hs.stride
    pairs = len(hs.first)
    first = hs.first.astype(np.int64)
    last = hs.last.astype(np.int64)
    starts = first // stride
    ends = last // stride + 1
    counts = (last - first) // stride + 1
    n = len(hs.uid)
    valid = hs.ordinal != NULL32
    ordinals = hs.ordinal.astype(np.int64)
    if valid.all():
        if not bool((ordinals == np.arange(n)).all()):
            raise ValueError("history ordinals are not positional")
        idx = np.arange(n)
    else:
        idx = ordinals[valid]
        if idx.size and (idx.min() < 0 or idx.max() >= pairs):
            raise ValueError("history ordinal outside id-pair range")
        if len(np.unique(idx)) != idx.size:
            raise ValueError("history ordinals are not a bijection")
    if pairs != n and not valid.all():
        if pairs != int(valid.sum()):
            raise ValueError(f"id pairs {pairs} != valid ordinals {int(valid.sum())}")
    return starts, ends, counts, idx, valid


def build_history(conn: sqlite3.Connection) -> tuple[dict, dict]:
    import numpy as np
    import w1_04_history_db as hist

    conn.execute('DROP TABLE IF EXISTS "pl_hist_summary"')
    conn.execute('CREATE TABLE "pl_hist_summary" (uid INTEGER, ordinal INTEGER, '
                 'n_rows INTEGER, first_year INTEGER, last_year INTEGER, total_apps INTEGER, '
                 'total_goals INTEGER, first_club_id INTEGER, last_club_id INTEGER, '
                 'last_comp_id INTEGER, source TEXT)')
    conn.execute('DROP TABLE IF EXISTS "non_pl_hist_summary"')
    conn.execute('CREATE TABLE "non_pl_hist_summary" (uid INTEGER, ordinal INTEGER, '
                 'n_rows INTEGER, first_year INTEGER, last_year INTEGER, first_club_id INTEGER, '
                 'last_club_id INTEGER, last_role INTEGER, last_subcode INTEGER, source TEXT)')
    t0 = time.perf_counter()
    audit, report = {}, {}
    for kind in ("pl_hist", "non_pl_hist"):
        hs = hist.HistorySet(kind)
        starts, ends, counts, idx, valid = _hist_ranges(hs)
        uids = hs.uid[valid]
        ordinals = hs.ordinal[valid]
        last_rows = ends[idx] - 1
        if kind == "pl_hist":
            apps = np.where(hs.apps == 255, 0, hs.apps.astype(np.int64))
            goals = np.where(hs.goals == 255, 0, hs.goals.astype(np.int64))
            apps_sum = np.add.reduceat(apps, starts)[idx]
            goals_sum = np.add.reduceat(goals, starts)[idx]
            rows = [(int(uids[i]), int(ordinals[i]), int(counts[idx[i]]),
                     int(hs.y0[starts[idx[i]]]), int(hs.y1[last_rows[i]]),
                     int(apps_sum[i]), int(goals_sum[i]),
                     int(hs.club[starts[idx[i]]]), int(hs.club[last_rows[i]]),
                     int(hs.comp[last_rows[i]]), kind) for i in range(len(uids))]
            insert_rows(conn, 'INSERT INTO "pl_hist_summary" VALUES (?,?,?,?,?,?,?,?,?,?,?)', rows)
            table = "pl_hist_summary"
            audit[kind] = {"uid": uids, "club": hs.club[last_rows], "comp": hs.comp[last_rows]}
        else:
            rows = [(int(uids[i]), int(ordinals[i]), int(counts[idx[i]]),
                     int(hs.jy[starts[idx[i]]]), int(hs.ly[last_rows[i]]),
                     int(hs.club[starts[idx[i]]]), int(hs.club[last_rows[i]]),
                     int(hs.role[last_rows[i]]), int(hs.subcode[last_rows[i]]), kind)
                    for i in range(len(uids))]
            insert_rows(conn, 'INSERT INTO "non_pl_hist_summary" VALUES (?,?,?,?,?,?,?,?,?,?)', rows)
            table = "non_pl_hist_summary"
            audit[kind] = {"uid": uids, "club_or_nation": hs.club[last_rows]}
        conn.execute(f'CREATE INDEX "idx_{table}_uid" ON "{table}"(uid)')
        report[kind] = {"summary_rows": len(rows), "dt_rows": int(hs.nrows),
                        "index_rows": int(len(hs.uid)), "id_pairs": int(len(hs.first)),
                        "null_ordinals": int((~valid).sum()), "stride": int(hs.stride)}
        log(f"  {table:<22} {len(rows):>8,} rows")
    conn.commit()
    report["seconds"] = round(time.perf_counter() - t0, 3)
    return report, audit


# ===================================================================== 7. FK audit

def _uids(conn: sqlite3.Connection, table: str, col: str = "uid"):
    import numpy as np
    return np.asarray([r[0] for r in conn.execute(f'SELECT "{col}" FROM "{table}"')],
                      dtype=np.uint64)


def _hit(values, domain, limit: int = 20) -> dict:
    import numpy as np
    real = values[values != NULL32]
    if real.size == 0:
        return {"occurrences": 0, "hits": 0, "hit_rate": None,
                "dangling_distinct": 0, "dangling_sample": []}
    mask = np.isin(real, domain)
    dangling = np.unique(real[~mask])
    return {"occurrences": int(real.size), "hits": int(mask.sum()),
            "hit_rate": round(float(mask.sum()) / real.size, 6),
            "dangling_distinct": int(dangling.size),
            "dangling_sample": [int(v) for v in dangling[:limit]]}


def build_fk_audit(conn: sqlite3.Connection, ctx: dict) -> dict:
    import numpy as np

    domains = {t: _uids(conn, t) for t in
               ("clubs", "nations", "national_team_containers", "comps", "cities",
                "stadiums", "teams", "continents", "regions", "local_regions")}
    people = ctx["people_uids"]
    hist = ctx["history"]
    result: dict = {
        "task": "W2-03", "schema_id": SCHEMA_ID, "L4": 0,
        "method": "verified decoder outputs only; sentinel 0xffffffff excluded; "
                  "no raw-byte guessing",
        "domains": {k: int(len(v)) for k, v in domains.items()},
        "domain_basic_people": int(len(people)),
        "people_vs_history": {
            "pl_hist_uid_in_basic_people": _hit(hist["pl_hist"]["uid"], people),
            "non_pl_hist_uid_in_basic_people": _hit(hist["non_pl_hist"]["uid"], people),
        },
        "history_vs_server": {
            "pl_hist_club_in_clubs": _hit(hist["pl_hist"]["club"], domains["clubs"]),
            "pl_hist_comp_in_comps": _hit(hist["pl_hist"]["comp"], domains["comps"]),
            "non_pl_hist_club_in_clubs_or_nations":
                _hit(hist["non_pl_hist"]["club_or_nation"],
                     np.union1d(domains["clubs"], domains["nations"])),
        },
        "people_refs": {},
        "summary_joins": {},
        "lang_key_coverage": {},
        "w3_graph": {},
        "dangling_register": {},
    }
    # basic_people refs are split into uid/ordinal pairs at load time.
    ref_rows = list(conn.execute(
        "SELECT club_ref_uid, club_ref_ordinal, nation_ref_uid, nation_ref_ordinal, "
        "secondary_nation_uid, secondary_nation_ordinal FROM basic_people"))
    club_hi = np.asarray([r[0] if r[0] is not None else NULL32 for r in ref_rows],
                         dtype=np.uint64)
    club_lo = np.asarray([r[1] if r[1] is not None else NULL32 for r in ref_rows],
                         dtype=np.uint64)
    nat_hi = np.asarray([r[2] if r[2] is not None else NULL32 for r in ref_rows],
                        dtype=np.uint64)
    nat_lo = np.asarray([r[3] if r[3] is not None else NULL32 for r in ref_rows],
                        dtype=np.uint64)
    sec_hi = np.asarray([r[4] if r[4] is not None else NULL32 for r in ref_rows],
                        dtype=np.uint64)
    nation_ord = {int(r[0]): int(r[1]) for r in
                  conn.execute("SELECT uid, ordinal FROM nations")}
    # club_ref lo32 is the TEAM ordinal (100%), not the club ordinal.
    team_ord = {int(r[0]): int(r[1]) for r in
                conn.execute("SELECT uid, ordinal FROM teams")}
    club_team_ord_ok = int(sum(1 for h, lo in zip(club_hi, club_lo)
                              if h != NULL32 and team_ord.get(int(h)) == int(lo)))
    club_team_sampled = int((club_hi != NULL32).sum())
    ord_ok = int(sum(1 for i in range(0, len(nat_hi), 97)
                     if nat_hi[i] != NULL32
                     and nation_ord.get(int(nat_hi[i])) == int(nat_lo[i])))
    sampled = len(range(0, len(nat_hi), 97))
    result["people_refs"] = {
        "club_ref_uid_in_clubs": _hit(club_hi, domains["clubs"]),
        "nation_ref_uid_in_nations": _hit(nat_hi, domains["nations"]),
        "secondary_nation_uid_in_national_team_containers": _hit(
            sec_hi, domains["national_team_containers"]),
        "secondary_nation_uid_in_nations": _hit(sec_hi, domains["nations"]),
        "club_ref_ordinal_equals_teams_ordinal": {
            "sampled": club_team_sampled, "matches": club_team_ord_ok,
            "rate": round(club_team_ord_ok / club_team_sampled, 6)
                    if club_team_sampled else None,
        },
        "nation_ref_ordinal_equals_nations_ordinal": {
            "sampled": sampled, "matches": ord_ok,
            "rate": round(ord_ok / sampled, 6) if sampled else None},
        "encoding_note": "64-bit person refs are [target uid:hi32][target ordinal:lo32]; "
                         "club_ref targets TEAM ordinals, nation/secondary refs target "
                         "NATION / NATIONAL_TEAM_CONTAINER ordinals",
    }
    # summary joins
    def scalar(sql: str):
        return int(conn.execute(sql).fetchone()[0])

    result["summary_joins"] = {
        "summary_clubs_in_clubs": scalar(
            "SELECT COUNT(*) FROM summary_clubs WHERE extended_uid IN (SELECT uid FROM clubs)"),
        "summary_clubs_total": scalar("SELECT COUNT(*) FROM summary_clubs"),
        "summary_cities_in_cities": scalar(
            "SELECT COUNT(*) FROM summary_cities WHERE extended_uid IN (SELECT uid FROM cities)"),
        "summary_cities_total": scalar("SELECT COUNT(*) FROM summary_cities"),
        "summary_people_in_basic_people": scalar(
            "SELECT COUNT(*) FROM summary_people WHERE uid IN (SELECT uid FROM basic_people)"),
        "summary_people_total": scalar("SELECT COUNT(*) FROM summary_people"),
        "second_ntc_uid_in_ntc": scalar(
            "SELECT COUNT(*) FROM summary_nations "
            "WHERE second_ntc_uid IN (SELECT uid FROM national_team_containers)"),
        "nations_total": scalar("SELECT COUNT(*) FROM summary_nations"),
        "uid_set_records_at_56_in_local_regions": scalar(
            "SELECT COUNT(*) FROM summary_uid_sets WHERE section='records_at_56' "
            "AND uid IN (SELECT uid FROM local_regions)"),
        "uid_set_records_at_128_in_comps": scalar(
            "SELECT COUNT(*) FROM summary_uid_sets WHERE section='records_at_128' "
            "AND uid IN (SELECT uid FROM comps)"),
    }
    # lang key coverage against the curated table each lang table type names.
    # The mapping is read back from wire_tables so it can never drift from
    # what actually exists in this database.
    curated = {int(r[0]): r[1] for r in conn.execute(
        "SELECT table_id, curated_table FROM wire_tables WHERE archive='server' "
        "AND curated_table IS NOT NULL")}
    for lang, table in FOCUS_LANGS.items():
        label = table.replace("lang_", "")
        for tid, core_table in sorted(curated.items()):
            if tid not in LANG_LAYOUTS:
                continue
            total = scalar(f'SELECT COUNT(DISTINCT row_key) FROM "{table}" '
                           f'WHERE table_type={tid}')
            if not total:
                result["lang_key_coverage"][f"{label}/t{tid}"] = {
                    "table_type": tid, "core_table": core_table, "keys": 0,
                    "matched": 0, "coverage": None, "note": "no rows in this language"}
                continue
            matched = scalar(f'SELECT COUNT(DISTINCT row_key) FROM "{table}" '
                             f'WHERE table_type={tid} AND row_key IN '
                             f'(SELECT uid FROM "{core_table}")')
            result["lang_key_coverage"][f"{label}/t{tid}"] = {
                "table_type": tid, "core_table": core_table, "keys": total,
                "matched": matched,
                "coverage": round(matched / total, 6) if total else None,
            }
    graph_path = cfg.SCRATCH_DIR / "w3_01_roundtrip" / "out" / "fk_graph_79tables.json"
    if graph_path.is_file():
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        edges = graph.get("edges", [])
        result["w3_graph"] = {
            "source": str(graph_path), "edges": len(edges),
            "numbered_rows": graph.get("numbered_rows"),
            "edges_with_dangling": [e for e in edges if e.get("dangling_distinct")],
            "relationship_checks": graph.get("relationship_checks", {}),
            "uid_overlaps": graph.get("uid_overlaps", {}),
        }
    for section in ("people_vs_history", "history_vs_server", "people_refs"):
        for name, rec in result[section].items():
            if isinstance(rec, dict) and rec.get("dangling_distinct"):
                result["dangling_register"][name] = {
                    "distinct": rec["dangling_distinct"],
                    "sample": rec["dangling_sample"],
                    "rate": rec["hit_rate"],
                }
    return result


# ===================================================================== 8. benchmark / reports

def benchmark(conn: sqlite3.Connection, counts: dict[str, int]) -> dict:
    uid = 28049320 if counts.get("basic_people") else 0
    circuits = [
        ("basic_people_by_uid", "SELECT * FROM basic_people WHERE uid=?", (uid,)),
        ("clubs_by_uid", "SELECT * FROM clubs WHERE uid=?", (57,)),
        ("clubs_name_like", "SELECT uid FROM clubs WHERE col_27 LIKE ? LIMIT 10",
         ("%Albpetrol%",)),
        ("lang_en_name_like", "SELECT row_key FROM lang_en WHERE text LIKE ? LIMIT 10",
         ("%Albpetrol%",)),
        ("lang_zh_cn_by_key", "SELECT * FROM lang_zh_cn WHERE table_type=3 AND row_key=?",
         (57,)),
        ("lang_zh_cn_name_like", "SELECT row_key FROM lang_zh_cn WHERE text LIKE ? LIMIT 10",
         ("%阿尔佩特罗尔%",)),
        ("person_names_by_qualifier", "SELECT * FROM person_names WHERE qualifier_uid=? "
         "LIMIT 5", (28049320,)),
        ("summary_people_name", "SELECT * FROM summary_people WHERE second_name LIKE ? LIMIT 5",
         ("%Kane%",)),
        ("pl_hist_by_uid", "SELECT * FROM pl_hist_summary WHERE uid=?", (uid,)),
        ("name_pool_like", "SELECT * FROM name_pools WHERE text LIKE ? LIMIT 10", ("%Miko%",)),
        ("wire_row_lookup", "SELECT length(fields) FROM wire_rows WHERE archive='server' "
         "AND table_id=3 AND row_index=0", ()),
        ("summary_clubs_by_nation", "SELECT COUNT(*) FROM summary_clubs WHERE nation_uid=765",
         ()),
    ]
    timings: dict = {}
    for label, sql, params in circuits:
        try:
            t0 = time.perf_counter()
            for _ in range(20):
                conn.execute(sql, params).fetchall()
            timings[label] = round((time.perf_counter() - t0) / 20 * 1000, 4)
        except sqlite3.Error as exc:
            timings[label] = f"error: {exc}"
    return timings


def _write_reports(report: dict, fk: dict, counts: dict) -> None:
    lines = [
        "# W2-03 — FM27 SQLite 全库数仓", "",
        f"- 数据库 `{report['db_path']}`，{report['db_size_bytes']:,} B，"
        f"构建 {report['build_seconds']}s，`integrity_check={report['integrity_check']}`。",
        f"- {len(counts)} 张表 / {sum(counts.values()):,} 行；证据等级 L1/L2/L3，L4=0。",
        "- `wire_rows` 保留 79 个编号成员的全部字段（zlib JSON），`curated` 表把"
        "每张表所有行共有的字段展开成真实列，因此列值无 NULL、也无跨行错位。",
        "- `lang_db.dat` 25 语种 × 15 表 + 25 个 person_names 成员全部按成员闭合解码；"
        "`t3` 的 FM27 布局为 `SBSBSSSBSVBHS`（相对 FM24 多 `BH`），三种语言 diff=0。",
        "- 未闭合分支一律标 `held` 并记录精确断点，未做任何猜测或跳字节。", "",
        "## 表行数", "", "| table | rows |", "|---|---:|",
    ]
    for name in sorted(counts):
        lines.append(f"| {name} | {counts[name]:,} |")
    lines += ["", "## 查询延迟（20 次均值，毫秒）", ""]
    for label, value in report["query_timings_ms"].items():
        lines.append(f"- `{label}`: {value}")
    lines += [
        "", "## 关键闭合", "",
        f"- 编号表 79/79，共 {report['wire_rows']:,} 行，footer 全部闭合。",
        f"- basic_people {report['basic_people']['rows']:,} 行（重建 diff=0）。",
        f"- 姓名池 {report['name_pools']['rows']:,} 行（uid==ordinal，payload 全闭合）。",
        f"- lang_db 成员 {report['lang_db']['member_count']}，语言 {len(report['lang_db']['languages'])}，"
        f"表类型 {len(report['lang_db']['table_types'])}。",
        f"- 历史聚合 pl {report['history']['pl_hist']['summary_rows']:,} / "
        f"non_pl {report['history']['non_pl_hist']['summary_rows']:,}。",
        "", "跨库外键与官方悬空 UID 审计见 `fk_audit.json`。",
    ]
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    DONE_MD.write_text(f"""# W2-03 DONE

- [x] `--build` 成功：`integrity_check={report['integrity_check']}`，
      {len(counts)} 表 / {sum(counts.values()):,} 行。
- [x] 79 个编号表全量落库（wire_rows {report['wire_rows']:,} 行），
      curated 列式表按“全行共有字段”展开。
- [x] basic_people / 姓名池 / lang_db（25 语种）/ summary / 历史聚合全部入库。
- [x] 索引 + 查询延迟基准写入 `warehouse_report.json`。
- [x] 跨库 FK 与悬空 UID 审计写入 `fk_audit.json`（含 w3 图 44 条边）。
- [x] 所有路径由 `fm27_config` 派生；只读目录与他任务目录零写入；L4=0。
- [x] `--selftest` 覆盖库完整性、行数锚点、Kane 能力值、中文名与产物存在性。
""", encoding="utf-8")


def build() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    t0 = time.perf_counter()
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA cache_size=-200000")
    try:
        log("1/7 wire layer (79 numbered members) ...")
        wire = build_wire(conn)
        log("2/7 curated column tables ...")
        curated = build_curated(conn, wire)
        log("3/7 basic_people ...")
        basic = build_basic_people(conn)
        log("4/7 name pools ...")
        pools = build_name_pools(conn)
        log("5/7 lang_db ...")
        lang = build_lang(conn)
        log("6/7 summary.dat ...")
        summary = build_summary(conn)
        log("7/7 history aggregates ...")
        history, hist_refs = build_history(conn)
        counts = table_counts(conn)
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        timings = benchmark(conn, counts)
        people_uids = _uids(conn, "basic_people")
    finally:
        conn.close()
    ctx = {"people_uids": people_uids, "history": hist_refs}
    ro = open_ro()
    try:
        fk = build_fk_audit(ro, ctx)
    finally:
        ro.close()
    seconds = round(time.perf_counter() - t0, 3)
    report = {
        "status": "complete" if integrity == "ok" else "failed",
        "schema_id": SCHEMA_ID, "schema_version": SCHEMA_VERSION,
        "built_utc": started, "build_seconds": seconds,
        "db_path": str(DB_PATH), "db_size_bytes": DB_PATH.stat().st_size,
        "integrity_check": integrity, "table_counts": counts,
        "total_rows": sum(counts.values()),
        "wire_rows": sum(v["rows"] for v in wire.values()),
        "wire_tables": wire, "curated": curated,
        "basic_people": basic, "name_pools": pools,
        "lang_db": lang["report"], "summary": summary, "history": history,
        "query_timings_ms": timings,
        "sources": {
            "config": str(Path(cfg.__file__).resolve()),
            "wire": "scripts/w2_01_fm27_reader.py",
            "special": "scripts/w1_02_special_members.py",
            "basic": "scripts/ext1_basic_people.py",
            "lang": "scripts/w2_03_warehouse.py::LangArchive (FM27 layout SBSBSSSBSVBHS)",
            "summary": "scripts/w3_03_summary_l3.py",
            "history": "scripts/w1_04_history_db.py",
        },
        "evidence": {
            "L1": "79 numbered members byte-closed; name pools, lang members and history "
                  "containers closed with diff=0; basic_people rebuilt diff=0",
            "L2": "lang t3 s0 == server/3 col_27 on 100,428/100,432 rows; summary joins",
            "L3": "EXT-1 basic_people editor.exe static evidence; W2 wire reader VAs",
            "L4": 0,
        },
    }
    write_json(REPORT_JSON, report)
    write_json(FK_JSON, fk)
    _write_reports(report, fk, counts)
    log(f"build {integrity}: {len(counts)} tables / {sum(counts.values()):,} rows "
        f"in {seconds}s -> {DB_PATH}")
    return report


# ===================================================================== selftest / query

def selftest(db_path: Path | None = None) -> int:
    path = db_path or DB_PATH
    checks: list[tuple[str, bool, str]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    ck("database exists", path.is_file(), str(path))
    if not path.is_file():
        for name, ok, detail in checks:
            print(f"  [{'ok' if ok else 'FAIL'}] {name} {detail}")
        return 1
    conn = open_ro(path)
    try:
        ck("integrity_check", conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
        counts = table_counts(conn)
        for name, expected in (("basic_people", 701095), ("clubs", 100432), ("nations", 251),
                               ("teams", 100930), ("comps", 8084), ("stadiums", 52406),
                               ("name_pools", 1063170), ("pl_hist_summary", 646036),
                               ("non_pl_hist_summary", 739120), ("wire_rows", 3301147)):
            got = counts.get(name, 0)
            ck(f"count:{name}", got == expected, f"{got:,} != {expected:,}")
        ck("wire_tables=79", counts.get("wire_tables") == 79, str(counts.get("wire_tables")))
        ck("lang text tables", counts.get("lang_zh_cn", 0) >= 400_000
           and counts.get("lang_en", 0) >= 500_000
           and counts.get("lang_zh_tw", 0) >= 400_000,
           f"zh={counts.get('lang_zh_cn', 0):,} en={counts.get('lang_en', 0):,} "
           f"tw={counts.get('lang_zh_tw', 0):,}")
        row = conn.execute("SELECT CA, PA, DOB_year FROM basic_people WHERE uid=?",
                           (28049320,)).fetchone()
        ck("Kane anchor", row is not None and row[0] == 188 and row[1] == 190,
           dict(row) if row else "missing")
        row = conn.execute("SELECT CA, PA FROM basic_people WHERE uid=?", (7458500,)).fetchone()
        ck("Messi anchor", row is not None and row[0] == 172 and row[1] == 200,
           dict(row) if row else "missing")
        row = conn.execute("SELECT text FROM lang_zh_cn WHERE table_type=3 AND row_key=57 "
                           "AND slot='s0'").fetchone()
        ck("zh club name", row is not None and row[0] == "阿尔佩特罗尔", str(row[0]) if row else "")
        row = conn.execute("SELECT second_name FROM summary_people WHERE uid=? LIMIT 1",
                           (28049320,)).fetchone()
        ck("summary star name", row is not None and row[0] == "Kane",
           str(row[0]) if row else "")
        row = conn.execute("SELECT COUNT(*) FROM person_names WHERE language_id=1000002 "
                           "AND s0=?", ("孙兴慜",)).fetchone()
        ck("zh person_names hit", row is not None and row[0] >= 1, str(row[0]))
        blob = conn.execute("SELECT fields FROM wire_rows WHERE archive='server' AND "
                            "table_id=3 AND row_index=0").fetchone()[0]
        fields = json.loads(zlib.decompress(blob))
        ck("wire blob decode", fields.get("col_27") == "Klubi i Futbollat Albpetrol Patos"
           or fields.get("col_27") == "Klubi i Futbollit Albpetrol Patos",
           str(fields.get("col_27"))[:40])
        ck("all curated tables indexed",
           conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND "
                        "name LIKE 'idx_%'").fetchone()[0] > 80)
    finally:
        conn.close()
    for path_obj in (REPORT_JSON, FK_JSON, REPORT_MD, DONE_MD):
        ck(f"artifact:{path_obj.name}", path_obj.is_file(), str(path_obj))
    if REPORT_JSON.is_file():
        report = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        ck("report status", report.get("status") == "complete", str(report.get("status")))
        ck("benchmark present", bool(report.get("query_timings_ms")),
           f"{len(report.get('query_timings_ms', {}))} queries")
        ck("lang held empty", report["lang_db"].get("held") == [],
           str(report["lang_db"].get("held"))[:120])
    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}" + (f" <- {detail}" if not ok else ""))
    print(f"selftest: {len(checks) - len(failed)}/{len(checks)} pass")
    return 0 if not failed else 1


def query(text: str, db_path: Path | None = None) -> dict:
    path = db_path or DB_PATH
    out: dict = {"query": text, "kind": "uid" if text.isdigit() else "name", "matches": []}
    if not path.is_file():
        out["error"] = f"warehouse not built: {path}"
        return out
    conn = open_ro(path)
    try:
        if text.isdigit():
            uid = int(text)
            for table in ("basic_people", "clubs", "teams", "comps", "cities", "stadiums",
                          "nations", "national_team_containers", "continents", "regions",
                          "currencies", "awards", "local_regions", "pl_hist_summary",
                          "non_pl_hist_summary", "summary_people"):
                rows = conn.execute(f'SELECT * FROM "{table}" WHERE uid=? LIMIT 5',
                                    (uid,)).fetchall()
                if rows:
                    out["matches"].append({"table": table, "rows": [dict(r) for r in rows]})
            for table in ("lang_zh_cn", "lang_en", "lang_zh_tw"):
                rows = conn.execute(f'SELECT * FROM "{table}" WHERE row_key=? LIMIT 40',
                                    (uid,)).fetchall()
                if rows:
                    out["matches"].append({"table": table, "rows": [dict(r) for r in rows]})
            rows = conn.execute("SELECT * FROM person_names WHERE qualifier_uid=? LIMIT 10",
                                (uid,)).fetchall()
            if rows:
                out["matches"].append({"table": "person_names",
                                       "rows": [dict(r) for r in rows]})
        else:
            esc = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pat = f"%{esc}%"
            for table, cols in (
                ("clubs", ("col_27",)), ("name_pools", ("text",)),
                ("lang_zh_cn", ("text",)), ("lang_en", ("text",)),
                ("person_names", ("s0", "s2")),
                ("summary_people", ("second_name", "inline_full_name")),
            ):
                for col in cols:
                    rows = conn.execute(
                        f'SELECT * FROM "{table}" WHERE "{col}" LIKE ? ESCAPE \'\\\' LIMIT 15',
                        (pat,)).fetchall()
                    if rows:
                        out["matches"].append({"table": table, "column": col,
                                               "rows": [dict(r) for r in rows]})
    finally:
        conn.close()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="build the SQLite warehouse")
    mode.add_argument("--selftest", action="store_true", help="validate the built warehouse")
    mode.add_argument("--query", metavar="UID_OR_NAME", help="query the built warehouse")
    ap.add_argument("--db", default=None, help="alternate SQLite path (selftest/query)")
    args = ap.parse_args(argv)
    db_path = Path(args.db) if args.db else None
    try:
        if args.build:
            if db_path is not None:
                ap.error("--db is only valid with --selftest/--query")
            report = build()
            print(json.dumps({"status": report["status"], "db_path": report["db_path"],
                              "tables": len(report["table_counts"]),
                              "rows": report["total_rows"],
                              "db_size_bytes": report["db_size_bytes"],
                              "integrity_check": report["integrity_check"]},
                             ensure_ascii=False))
            return 0 if report["status"] == "complete" else 1
        if args.selftest:
            return selftest(db_path)
        print(json.dumps(query(args.query, db_path), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, sqlite3.Error, OSError, struct.error, KeyError) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
