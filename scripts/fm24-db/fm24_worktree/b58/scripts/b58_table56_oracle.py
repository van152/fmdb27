#!/usr/bin/env python3
"""b58: table_56 agreement anchor audit (read-only).

Purpose
-------
Cross-check three independent official artifacts for FM24 DB table 56:

  1. the official Editor export XML from b56
     (Agreement "European Union", Unique ID 1, Short Name EU -> B56EU),
  2. the shipped client_db/server_db ``table_56.dat`` payload bytes,
  3. the shipped language layer ``lang_db``/``lang_update_db`` table 56 rows
     (names and short names per language).

Scope and honesty rules
-----------------------
* L2 = independent official artifact compared value-by-value. This tool
  establishes: table 56 is the agreement table, the row identity u64 at
  row+4 equals the Editor ``db_unique_id`` (4294967297 for row 1), and the
  localized Name/Short Name strings live in the *language layer*, keyed by
  that identity. It does NOT establish any DAT byte offset holding AGsn text,
  because AGsn is a client/language field stored outside the 13-byte row.
* ``row+0`` (u32 ordinal), ``row+4`` identity layout halves, and ``row+12``
  (constant 0 byte) remain structurally described, not semantically proven.
* All input is opened read-only. Output JSON is restricted to this worktree.

Exit codes: 0 all checks passed, 1 at least one check failed, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for candidate in (SCRIPTS, Path(r"<work-root>/tools/python")):
    if candidate.is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import modding_read_dbdat as dbdat  # noqa: E402

DEFAULT_SOURCE_ROOT = Path(
    r"<steam-lib>/steamapps/common/Football Manager 2024"
)
DEFAULT_ORACLE_XML = Path(
    r"<work-root>/fm24_worktree/b56/scratch/b56_cua/b56-oracle-eu-shortname-1407.xml"
)
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "master.json"
OUT_DIR = ROOT / "reports" / "b58_database_fields"
DAT_MAGIC = b"\x03\x01tad."
TABLE_ID = 56
STRIDE = 13
ROW_HEADER = 14
ROW_FOOTER = 8
ORACLE_PROPERTY = 1095201646          # big-endian 4cc "AGsn"
ORACLE_DB_UNIQUE_ID = 4294967297      # 0x0000000100000001
ORACLE_OLD_VALUE = "EU"
ORACLE_NEW_VALUE = "B56EU"


# --------------------------------------------------------------------------
# archive access
# --------------------------------------------------------------------------
def resolve_db_dirs(source_root: Path) -> tuple[Path, Path]:
    """Return (client_dir 2430_fm, base_lang_dir 2400_fm) from a flexible root."""
    root = source_root.resolve()
    candidates = [
        root / "data" / "database" / "db",
        root,
    ]
    for db in candidates:
        cur = db / "2430" / "2430_fm"
        base = db / "2400" / "2400_fm"
        if cur.is_dir() and base.is_dir():
            return cur, base
    if root.name == "2430_fm" and root.is_dir():
        base = root.parents[1] / "2400" / "2400_fm"
        if base.is_dir():
            return root, base
    raise FileNotFoundError(
        f"cannot locate 2430_fm and 2400_fm below source root {source_root}"
    )


def read_entry(archive_path: Path, entry_name: str) -> bytes:
    data, layout = dbdat._read_archive(archive_path)
    entry = next(
        (e for e in layout["entries"] if e["path"].endswith("/" + entry_name)),
        None,
    )
    if entry is None:
        raise KeyError(f"{entry_name} absent from {archive_path.name}")
    return dbdat._decompress_entry(data, layout["data_base"], entry)


def read_table(archive_path: Path, table_id: int) -> tuple[bytes, dict[str, Any]]:
    data, layout = dbdat._read_archive(archive_path)
    entry = next(
        (e for e in layout["entries"]
         if e["path"].endswith(f"/table_{table_id}.dat")),
        None,
    )
    if entry is None:
        raise KeyError(f"table_{table_id}.dat absent from {archive_path.name}")
    raw = dbdat._decompress_entry(data, layout["data_base"], entry)
    meta = {
        "archive": archive_path.name,
        "entry_path": entry["path"],
        "entry_offset": entry["offset"],
        "entry_packed_size": entry["packed_size"],
        "entry_decoded_size": entry["size"],
        "payload_sha256": hashlib.sha256(raw).hexdigest(),
    }
    return raw, meta


# --------------------------------------------------------------------------
# parsers
# --------------------------------------------------------------------------
def parse_table_header(raw: bytes) -> tuple[int, int]:
    if len(raw) < 12 or raw[:6] != DAT_MAGIC:
        raise ValueError("unexpected payload magic")
    version, count = struct.unpack_from("<HI", raw, 6)
    return version, count


def fixed_stride(raw: bytes, count: int) -> int | None:
    for stride in range(1, 2049):
        if ROW_HEADER + count * stride + ROW_FOOTER == len(raw):
            return stride
    return None


def parse_table56_rows(raw: bytes) -> dict[str, Any]:
    version, count = parse_table_header(raw)
    stride = fixed_stride(raw, count)
    rows: list[dict[str, Any]] = []
    if stride is None:
        return {"version": version, "count": count, "stride": None, "rows": rows}
    for i in range(count):
        start = ROW_HEADER + i * stride
        row = raw[start:start + stride]
        rdui = struct.unpack_from("<I", row, 0)[0]
        duni = struct.unpack_from("<Q", row, 4)[0]
        rows.append({
            "row_index": i,
            "offset": start,
            "raw_hex": row.hex(),
            "u32_at_0": rdui,
            "u64_at_4": duni,
            "identity_low_u32": struct.unpack_from("<I", row, 4)[0],
            "identity_high_u32": struct.unpack_from("<I", row, 8)[0],
            "u8_at_12": row[12],
            "doubled_identity": (duni >> 32) == (duni & 0xFFFFFFFF),
        })
    return {
        "version": version,
        "count": count,
        "stride": stride,
        "header_hex": raw[:ROW_HEADER].hex(),
        "footer_hex": raw[-ROW_FOOTER:].hex(),
        "rows": rows,
    }


def parse_lang_table56(raw: bytes) -> list[dict[str, Any]]:
    """Language table-56 row grammar, validated against all 22 official files:

        u32 dbid | str Name | u8 0xFF | str ShortName | u8 0xFF | u8 variants
        variant = str text | 3 flag bytes
    """
    version, count = parse_table_header(raw)
    pos = 12
    end = len(raw)
    rows = []

    def take_str(p: int) -> tuple[int, str | None]:
        if p + 4 > end:
            raise ValueError(f"truncated string length at {p}")
        n = struct.unpack_from("<I", raw, p)[0]
        if n == 0xFFFFFFFF:
            return p + 4, None
        if n > 4096 or p + 4 + n > end:
            raise ValueError(f"bad string length {n} at {p}")
        return p + 4 + n, raw[p + 4:p + 4 + n].decode("utf-8")

    for i in range(count):
        start = pos
        if pos + 4 > end:
            raise ValueError("truncated row identity")
        dbid = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        pos, name = take_str(pos)
        flag1 = raw[pos]
        pos += 1
        pos, short = take_str(pos)
        flag2 = raw[pos]
        pos += 1
        variants = raw[pos]
        pos += 1
        variant_list = []
        for _ in range(variants):
            pos, text = take_str(pos)
            if pos + 3 > end:
                raise ValueError("truncated variant flags")
            variant_list.append({"text": text, "flags": raw[pos:pos + 3].hex()})
            pos += 3
        rows.append({
            "row_index": i,
            "offset": start,
            "row_bytes": pos - start,
            "dbid": dbid,
            "name": name,
            "short_name": short,
            "flag1": flag1,
            "flag2": flag2,
            "variant_count": variants,
            "variants": variant_list,
        })
    if pos != end:
        raise ValueError(f"language payload not fully consumed: {pos} != {end}")
    return [{"payload_version": version, "count": count, "rows": rows}]


def parse_oracle_xml(path: Path) -> dict[str, Any]:
    tree = ET.parse(path)
    root = tree.getroot()
    change = root.find("./list[@id='db_changes']/record")
    if change is None:
        raise ValueError("oracle XML has no db_changes record")
    values: dict[str, Any] = {}
    for child in change:
        values[child.get("id")] = child.get("value")
    out = {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "database_table_type": int(values["database_table_type"]),
        "db_unique_id": int(values["db_unique_id"]),
        "property": int(values["property"]),
        "new_value": values.get("new_value"),
        "old_value": values.get("odvl"),
        "is_client_field": values.get("is_client_field"),
        "is_language_field": values.get("is_language_field"),
        "db_random_id": values.get("db_random_id"),
        "fourcc": int(values["property"]).to_bytes(4, "big").decode("ascii"),
    }
    return out


def schema_lookup(schema_path: Path, fourcc: str) -> dict[str, Any] | None:
    if not schema_path.is_file():
        return None
    data = json.loads(schema_path.read_text(encoding="utf-8"))
    entry = data.get("field_codes", {}).get(fourcc)
    if entry is None:
        return None
    return {
        "fourcc": fourcc,
        "name": entry.get("name"),
        "type": entry.get("type"),
        "locations": entry.get("locations", [])[:4],
        "is_client_field": "database/database/agreement.xml#agrm"
        in entry.get("locations", []),
    }


def language_label(file_id: int) -> str:
    """File ids 1..121 are ordinals; 1000000..1000004 map to 122..126."""
    try:
        from lang_update_layer import language_label as label  # noqa: WPS433
        return label(file_id)
    except Exception:  # pragma: no cover - fallback label only
        return f"lang#{file_id}"


def lang_file_ids(archive_path: Path) -> list[int]:
    """Language ids actually shipped in an archive (this install: 22 packs).

    Do not assume ordinals 1..126 exist: only installed language packs are
    present, e.g. 1..5, 9, 13, 14, 20, 23 are absent from this installation.
    """
    data, layout = dbdat._read_archive(archive_path)
    ids = set()
    for entry in layout["entries"]:
        name = entry["path"].rsplit("/", 1)[-1]
        if not name.endswith("_56.dat"):
            continue
        ids.add(int(name[:-7]))
    return sorted(ids)


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------
def audit(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    client_dir, base_dir = resolve_db_dirs(Path(args.source_root))
    checks: list[dict[str, Any]] = []

    def check(cid: str, ok: bool, detail: Any) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    client_raw, client_meta = read_table(client_dir / "client_db.dat", TABLE_ID)
    server_raw, server_meta = read_table(client_dir / "server_db.dat", TABLE_ID)
    client = parse_table56_rows(client_raw)
    server = parse_table56_rows(server_raw)

    check("client.row_boundary",
          client["stride"] == STRIDE
          and client["count"] * STRIDE + ROW_HEADER + ROW_FOOTER == len(client_raw),
          f"{ROW_HEADER} + {client['count']} * {client['stride']} + {ROW_FOOTER} = {len(client_raw)}")
    check("server.row_boundary", server["stride"] == STRIDE and server["count"] == client["count"],
          f"stride={server['stride']} count={server['count']} size={len(server_raw)}")
    check("client_server.identical_payload", client_raw == server_raw,
          {"client_sha256": client_meta["payload_sha256"],
           "server_sha256": server_meta["payload_sha256"]})

    ordinals_ok = all(r["u32_at_0"] == r["row_index"] for r in client["rows"])
    doubled_ok = all(r["doubled_identity"] for r in client["rows"])
    trailer_ok = all(r["u8_at_12"] == 0 for r in client["rows"])
    unique_identities = sorted({r["u64_at_4"] for r in client["rows"]})
    check("client.ordinal_equals_row_index", ordinals_ok,
          [r["u32_at_0"] for r in client["rows"]])
    check("client.identity_u64_halves_equal", doubled_ok,
          [hex(r["u64_at_4"]) for r in client["rows"]])
    check("client.identity_unique", len(unique_identities) == client["count"],
          [r["u64_at_4"] for r in client["rows"]])
    check("client.trailer_byte_zero", trailer_ok,
          sorted({r["u8_at_12"] for r in client["rows"]}))

    oracle = parse_oracle_xml(Path(args.oracle_xml)) if args.oracle_xml else None
    schema = schema_lookup(Path(args.schema), "AGsn")
    if oracle:
        check("oracle.table_is_56", oracle["database_table_type"] == TABLE_ID,
              oracle["database_table_type"])
        check("oracle.property_fourcc_AGsn", oracle["fourcc"] == "AGsn",
              {"property": oracle["property"], "fourcc": oracle["fourcc"]})
        row = next((r for r in client["rows"]
                    if r["u64_at_4"] == oracle["db_unique_id"]), None)
        check("oracle.db_unique_id_present_in_table56", row is not None,
              {"db_unique_id": oracle["db_unique_id"],
               "row_index": None if row is None else row["row_index"]})
        if schema:
            check("schema.AGsn_is_short_name",
                  schema["name"] == "Short Name"
                  and "agreement.xml" in " ".join(schema["locations"]),
                  schema)
        check("oracle.flags_client_language",
              oracle["is_client_field"] == "true"
              and oracle["is_language_field"] == "true",
              {"is_client_field": oracle["is_client_field"],
               "is_language_field": oracle["is_language_field"]})

    # ---- language layers -------------------------------------------------
    base_lang_path = base_dir / "lang_db.dat"
    update_lang_path = client_dir / "lang_update_db.dat"
    base_langs: dict[str, Any] = {}
    update_langs: dict[str, Any] = {}
    parse_errors: list[dict[str, Any]] = []
    base_ids = lang_file_ids(base_lang_path)
    update_ids = set(lang_file_ids(update_lang_path))
    scan_ids = [i for i in base_ids if not args.language or i in args.language]
    for lang_id in scan_ids:
        name = f"{lang_id}_56.dat"
        try:
            raw = read_entry(base_lang_path, name)
            parsed = parse_lang_table56(raw)
            base_langs[str(lang_id)] = {
                "label": language_label(lang_id),
                "count": parsed[0]["count"],
                "rows": parsed[0]["rows"],
                "payload_sha256": hashlib.sha256(raw).hexdigest(),
            }
        except (KeyError, ValueError, UnicodeDecodeError) as exc:
            parse_errors.append({"layer": "base", "language_id": lang_id, "error": str(exc)})
        if lang_id not in update_ids:
            continue
        try:
            raw = read_entry(update_lang_path, name)
            parsed = parse_lang_table56(raw)
            update_langs[str(lang_id)] = {
                "count": parsed[0]["count"],
                "rows": parsed[0]["rows"],
            }
        except (KeyError, ValueError, UnicodeDecodeError) as exc:
            parse_errors.append({"layer": "update", "language_id": lang_id, "error": str(exc)})

    base_counts = {v["count"] for v in base_langs.values()}
    check("lang.base_all_languages_parse",
          not parse_errors and len(base_langs) == len(scan_ids),
          {"shipped_language_files": len(base_ids),
           "scanned": len(scan_ids),
           "parsed_languages": len(base_langs),
           "update_layer_files": len(update_ids),
           "errors": parse_errors[:3]})
    if base_langs:
        check("lang.base_all_have_six_rows", base_counts == {client["count"]},
              sorted(base_counts))
        dbids_ok = all(
            [r["dbid"] for r in v["rows"]] == [r["u32_at_0"] + 1 for r in client["rows"]]
            for v in base_langs.values()
        )
        check("lang.base_row_keys_match_table_identity_low_u32", dbids_ok,
              [r["dbid"] for r in base_langs[sorted(base_langs)[0]]["rows"]])

    english = None
    for lang_id, payload in base_langs.items():
        if payload["label"] == "English":
            english = payload
            break
    if english and oracle:
        row = next((r for r in english["rows"]
                    if r["dbid"] == oracle["db_unique_id"] & 0xFFFFFFFF), None)
        check("lang.english_short_name_matches_oracle_old_value",
              row is not None and row["short_name"] == oracle["old_value"],
              {"dbid": None if row is None else row["dbid"],
               "short_name": None if row is None else row["short_name"]})
        check("lang.english_name_matches_oracle_object",
              row is not None and row["name"] == "European Union",
              None if row is None else row["name"])

    update_nonempty = {k: v for k, v in update_langs.items() if v["count"]}
    check("lang.update_layer_table56_empty", not update_nonempty,
          {k: v["count"] for k, v in update_nonempty.items()} or "all zero")

    # Oracle value must not exist anywhere in shipped table-56 payloads.
    needles = [ORACLE_NEW_VALUE.encode("utf-8"),
               ORACLE_NEW_VALUE.encode("utf-16-le")]
    found = [m["path"] for m in (client_meta, server_meta)
             if any(n in raw for n in needles for raw in (client_raw,))]
    if oracle:
        check("oracle.new_value_absent_from_shipped_table56",
              all(n not in raw for n in needles for raw in (client_raw, server_raw)),
              {"new_value": ORACLE_NEW_VALUE, "found_in": found})

    unknown_spans = [
        {"span": "row+0", "width": 4, "observed": "equals 0-based row index",
         "status": "structurally consistent; ordinal vs random id not proven"},
        {"span": "row+4..row+11", "width": 8,
         "observed": "u64 with equal high/low u32; equals Editor db_unique_id",
         "status": "L2 identity anchor; which half is the unique id is not proven"},
        {"span": "row+12", "width": 1, "observed": "constant 0x00 in all 6 rows",
         "status": "unknown flag/padding"},
        {"span": "language row flags", "width": 2,
         "observed": "0xFF,0xFF in all 132 base rows; variants count 0",
         "status": "unknown, likely null-string sentinels"},
    ]

    report = {
        "tool": "b58_table56_oracle.py",
        "generated_at": "2026-11-17",
        "scope": "table_56 agreement L2 anchor audit (read-only)",
        "source_root": str(Path(args.source_root)),
        "client_dir": str(client_dir),
        "base_lang_dir": str(base_dir),
        "oracle_xml": str(Path(args.oracle_xml)) if args.oracle_xml else None,
        "oracle": oracle,
        "schema_field": schema,
        "client_table": {**client_meta, **client},
        "server_table": {**server_meta, **server},
        "language_layer": {
            "base_layer": str(base_lang_path),
            "update_layer": str(update_lang_path),
            "base": base_langs,
            "update": update_langs,
            "parse_errors": parse_errors,
        },
        "unknown_spans": unknown_spans,
        "evidence": {
            "L2": [
                "Editor XML db_unique_id 4294967297 equals the u64 stored at "
                "client_db table_56 row0 +4",
                "Editor XML property 1095201646 decodes to 4cc AGsn -> "
                "agreement.xml Short Name (Editor schema)",
                "English language-layer row 1 name/short name are "
                "European Union / EU, matching the Editor object and odvl EU",
                "All shipped language files (22 packs in this installation) "
                "carry the same 6 agreement keys 1..6; the 2430 update layer "
                "is empty for table 56",
            ],
            "not_proven": [
                "no DAT byte offset stores AGsn text: it is a client/language "
                "field held in the language layer",
                "what row+0 and row+12 mean; no table-type enum was recovered "
                "from the executable in this package",
                "that every language pack installed elsewhere has the same 6 "
                "rows: only the 22 packs shipped with this install were read",
            ],
        },
        "checks": checks,
        "summary": {
            "checks_total": len(checks),
            "checks_failed": sum(1 for c in checks if not c["ok"]),
        },
    }
    return report, 0 if all(c["ok"] for c in checks) else 1


# --------------------------------------------------------------------------
# generic structural mode (no semantic claims)
# --------------------------------------------------------------------------
def structural(table_id: int, source_root: Path, limit: int) -> dict[str, Any]:
    client_dir, _ = resolve_db_dirs(source_root)
    raw, meta = read_table(client_dir / "client_db.dat", table_id)
    version, count = parse_table_header(raw)
    stride = fixed_stride(raw, count)
    rows = []
    if stride:
        for i in range(min(count, limit)):
            start = ROW_HEADER + i * stride
            rows.append({"row_index": i, "offset": start,
                         "raw_hex": raw[start:start + stride].hex()})
    return {
        "tool": "b58_table56_oracle.py",
        "mode": "structural",
        "table_id": table_id,
        "payload_version": version,
        "record_count": count,
        "payload_size": len(raw),
        "stride": stride,
        "rows_sample": rows,
        "semantics": "not audited in structural mode; no field names claimed",
        "meta": meta,
    }


# --------------------------------------------------------------------------
# selftest (synthetic data only, no game files)
# --------------------------------------------------------------------------
def synth_table(rows: list[tuple[int, int, int]]) -> bytes:
    # 13-byte row: u32 ordinal | u32 identity-low | u32 identity-high | u8
    body = b"".join(struct.pack("<IIIB", a, b, b, c) for a, b, c in rows)
    return DAT_MAGIC + struct.pack("<HI", 3569, len(rows)) + b"\x00\x00" + body + bytes(8)


def synth_lang(rows: list[tuple[int, str, str]]) -> bytes:
    out = bytearray(DAT_MAGIC + struct.pack("<HI", 3569, len(rows)))
    for dbid, name, short in rows:
        out += struct.pack("<I", dbid)
        nb = name.encode()
        out += struct.pack("<I", len(nb)) + nb + b"\xff"
        sb = short.encode()
        out += struct.pack("<I", len(sb)) + sb + b"\xff" + b"\x00"
    return bytes(out)


def selftest() -> int:
    failures: list[str] = []

    def expect(label: str, ok: bool) -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}")
        if not ok:
            failures.append(label)

    rows = [(0, 1, 0), (1, 2, 0), (2, 3, 0)]
    raw = synth_table(rows)
    parsed = parse_table56_rows(raw)
    expect("synth boundary", parsed["stride"] == 13 and parsed["count"] == 3)
    expect("synth identities", [r["u64_at_4"] for r in parsed["rows"]]
           == [4294967297, 8589934594, 12884901891])
    expect("synth ordinals", [r["u32_at_0"] for r in parsed["rows"]] == [0, 1, 2])
    expect("synth trailer", all(r["u8_at_12"] == 0 for r in parsed["rows"]))

    lang_raw = synth_lang([(1, "European Union", "EU"),
                           (2, "European Economic Area", "EEA")])
    lang = parse_lang_table56(lang_raw)[0]
    expect("lang count", lang["count"] == 2)
    expect("lang names", lang["rows"][0]["name"] == "European Union")
    expect("lang shorts", lang["rows"][1]["short_name"] == "EEA")
    expect("lang consumed exactly", lang["rows"][1]["offset"]
           + lang["rows"][1]["row_bytes"] == len(lang_raw))

    broken = bytearray(lang_raw)
    broken[8:12] = struct.pack("<I", 99)  # declares more rows than exist
    try:
        parse_lang_table56(bytes(broken))
    except ValueError:
        expect("lang rejects corrupted count", True)
    else:
        expect("lang rejects corrupted count", False)

    expect("real oracle property is AGsn",
           ORACLE_PROPERTY.to_bytes(4, "big") == b"AGsn")
    expect("real oracle unique id pattern",
           ORACLE_DB_UNIQUE_ID == (1 << 32) | 1)

    print(f"\nselftest: {len(failures)} failure(s)")
    return 0 if not failures else 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main() -> int:
    # Windows consoles default to a legacy code page; language names are UTF-8.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):  # pragma: no cover
        pass
    parser = argparse.ArgumentParser(
        description="Read-only audit of FM24 DB table 56 (agreement) against "
                    "the official Editor XML oracle and the language layer.",
    )
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT),
                        help="FM24 install root, its data/database/db folder, "
                             "or a 2430_fm directory")
    parser.add_argument("--table", type=int, default=TABLE_ID,
                        help="table id; 56 runs the agreement audit, other ids "
                             "run a structural-only scan")
    parser.add_argument("--oracle-xml", default=str(DEFAULT_ORACLE_XML),
                        help="official Editor db_changes XML to compare "
                             "(empty string disables)")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA),
                        help="reports/editor_schema/master.json for 4cc lookup")
    parser.add_argument("--language", type=int, action="append",
                        help="restrict language-layer scan to these ids "
                             "(repeatable); default scans all")
    parser.add_argument("--limit", type=int, default=6,
                        help="rows printed per table in structural mode")
    parser.add_argument("--out", default=None,
                        help="JSON output path inside this worktree")
    parser.add_argument("--selftest", action="store_true",
                        help="run synthetic parser tests only")
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    try:
        if args.table == TABLE_ID:
            report, rc = audit(args)
        else:
            report = structural(args.table, Path(args.source_root), max(args.limit, 1))
            rc = 0
    except (FileNotFoundError, KeyError, ValueError, OSError) as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = ROOT / out
        resolved = out.resolve()
        if not resolved.is_relative_to(ROOT.resolve()):
            print(f"FATAL: --out must stay inside {ROOT}", file=sys.stderr)
            return 2
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {resolved}")
    else:
        print(text)

    if args.table == TABLE_ID:
        for c in report["checks"]:
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}")
        print(f"checks: {report['summary']['checks_total']} total, "
              f"{report['summary']['checks_failed']} failed")
    return rc


if __name__ == "__main__":
    sys.exit(main())
