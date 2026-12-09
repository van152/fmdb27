#!/usr/bin/env python3
"""FM27 unified pure-Python SDK / CLI.

All heavy submodules are imported lazily.  No process is launched, no external
game/editor directory is written; paths come exclusively from fm27_config.

CLI
    fm27_sdk.py --help
    fm27_sdk.py inventory
    fm27_sdk.py lookup <uid_or_name>
    fm27_sdk.py selftest

Exit codes: 0 ok / 1 verification failure / 2 fatal argument or IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sqlite3
import sys
import time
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

SUBMODULES = {
    "reader": "w2_01_fm27_reader",
    "special": "w1_02_special_members",
    "history": "w1_04_history_db",
    "warehouse": "w2_03_warehouse",
    "basic": "ext1_basic_people",
    "people": "ext1_people_pure_py",
    "roundtrip": "w2_02_roundtrip",
    "summary": "w3_03_summary_l3",
    "lang": "w1_05_lang_db",  # optional; w2_03 has its own reader
}

ARCHIVES = [
    "server_db.dat", "client_db.dat", "people_db.dat", "basic_people_db.dat",
    "lang_db.dat", "lang_db_general.dat", "pl_hist_id.dat", "non_pl_hist_id.dat",
    "pl_hist_dt.dat", "non_pl_hist_dt.dat", "summary.dat",
]


def mod(name: str):
    """Return a lazily imported submodule, or None when it is optional/missing."""
    try:
        return importlib.import_module(SUBMODULES[name])
    except (ImportError, OSError, SyntaxError):
        return None


def log(msg: str) -> None:
    print(f"[fm27-sdk] {msg}", flush=True)


# --------------------------------------------------------------------- inventory

_KNOWN_COUNTS = {
    ("server", 0): 3902, ("server", 2): 58475, ("server", 3): 100432,
    ("server", 5): 7, ("server", 6): 136, ("server", 8): 126,
    ("server", 9): 502, ("server", 10): 251, ("server", 19): 28,
    ("server", 21): 52406, ("server", 24): 100930, ("server", 25): 8084,
    ("server", 41): 173, ("server", 45): 99066, ("server", 47): 2532,
}


def inventory() -> dict:
    out: dict = {
        "sdk": "fm27_sdk", "version": 1,
        "config": {"db_dir": str(cfg.DB_DIR), "db_version": cfg.DB_VERSION,
                   "db_version_hex": hex(cfg.DB_VERSION)},
        "archives": {}, "modules": {}, "warehouse": {}, "history": {},
        "evidence": {"L4": 0},
    }
    for name in ARCHIVES:
        path = cfg.dat_path(name)
        out["archives"][name] = {
            "exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0,
            "sha256": None,
        }
    # full 13-archive inventory when present
    dats = sorted(cfg.DB_DIR.glob("*.dat"))
    out["archive_count"] = len(dats)
    out["archives_all"] = [p.name for p in dats]

    for key in SUBMODULES:
        m = mod(key)
        out["modules"][key] = {
            "available": m is not None,
            "path": str(Path(m.__file__).resolve()) if m else None,
        }

    reader = mod("reader")
    profiles = reader._profiles() if reader else {}
    out["numbered_tables"] = {
        "profiles": len(profiles), "closed_probes": {},
        "expected_rows": None,  # row counts are validated via closed_probes below
    }
    if reader and profiles:
        for key2, expected in _KNOWN_COUNTS.items():
            try:
                rows = list(reader.iter_rows(*key2, True))
                actual = len(rows)
                dom = [r["uid"] for r in rows]
                out["numbered_tables"]["closed_probes"][f"{key2[0]}/{key2[1]}"] = {
                    "rows": actual, "expected": expected,
                    "closed": actual == expected and len(set(dom)) == actual,
                }
            except Exception as exc:
                out["numbered_tables"]["closed_probes"][f"{key2[0]}/{key2[1]}"] = {
                    "status": "held", "reason": f"{type(exc).__name__}: {exc}"}

    basic = mod("basic")
    if basic:
        try:
            payload, meta = basic.decode_payload(cfg.dat_path("basic_people_db.dat"))
            count, reserved = basic.HEADER.unpack_from(payload, 0)
            out["basic_people"] = {"rows": count, "reserved": reserved,
                                   "payload_sha256": meta["payload_sha256"]}
        except Exception as exc:
            out["basic_people"] = {"status": "held", "reason": f"{type(exc).__name__}: {exc}"}

    special = mod("special")
    if special:
        pools = {}
        for i, label in enumerate(("first", "second", "common")):
            cache = cfg.SCRATCH_DIR / "w1_02_special" / "out" / \
                f"payload_server_name_table_extra_{i}.bin"
            pools[label] = {"rows": 0, "source": str(cache) if cache.is_file()
                            else "server FMF member"}
            if cache.is_file():
                data = cache.read_bytes()
                declared = int.from_bytes(data[8:12], "little")
                p, rows = 12, 0
                while p + 8 <= len(data):
                    length = int.from_bytes(data[p + 4:p + 8], "little")
                    p += 8 + length
                    rows += 1
                pools[label] = {"rows": rows, "declared": declared,
                                "closed": p == len(data) and rows == declared,
                                "sha256": hashlib.sha256(data).hexdigest()}
        out["name_pools"] = pools
        out["name_pools"]["total"] = sum(v.get("rows", 0) for k, v in pools.items()
                                         if k in ("first", "second", "common"))

    hist = mod("history")
    if hist:
        try:
            hs = hist.HistorySet("pl_hist")
            out["history"]["pl_hist"] = {
                "index_rows": len(hs.uid), "dt_rows": hs.nrows, "stride": hs.stride,
                "closed": len(hs.uid) == 646036 and hs.nrows == 5718899}
        except Exception as exc:
            out["history"]["pl_hist"] = {"status": "held",
                                         "reason": f"{type(exc).__name__}: {exc}"}
        try:
            hs = hist.HistorySet("non_pl_hist")
            out["history"]["non_pl_hist"] = {
                "index_rows": len(hs.uid), "id_pairs": len(hs.first),
                "dt_rows": hs.nrows, "stride": hs.stride,
                "null_ordinals": sum(v == 0xFFFFFFFF for v in hs.ordinal),
                "closed": len(hs.uid) == 746641 and hs.nrows == 3527045}
        except Exception as exc:
            out["history"]["non_pl_hist"] = {"status": "held",
                                             "reason": f"{type(exc).__name__}: {exc}"}

    # lang_db via the warehouse's verified reader (FM27 t3 = ...VBHS)
    wh = mod("warehouse")
    if wh:
        try:
            ar = wh.LangArchive(cfg.dat_path("lang_db.dat"))
            out["lang_db"] = {"members": len(ar.entries),
                              "closed": len(ar.entries) == 400}
            focus = {}
            for lid in (8, 1000002, 1000003):
                rows = 0
                for tid, layout in wh.LANG_LAYOUTS.items():
                    p = f"lang_db/{lid}_{tid}.dat"
                    if p in ar.entries:
                        rows += sum(1 for _ in wh.parse_lang_member(ar.payload(p), tid))
                    if tid == 3:
                        focus[lid] = {"table_type_3_keys": len(
                            {r[0] for r in wh.parse_lang_member(ar.payload(p), tid)})}
                focus[lid]["text_rows_all_tables"] = rows
            out["lang_db"]["focus"] = focus
        except Exception as exc:
            out["lang_db"] = {"status": "held", "reason": f"{type(exc).__name__}: {exc}"}

    if DB_PATH.is_file():
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            counts = wh.table_counts(conn) if wh else {
                r[0]: int(r[1]) for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'")}
            out["warehouse"] = {
                "path": str(DB_PATH), "bytes": DB_PATH.stat().st_size,
                "tables": len(counts), "rows": sum(counts.values()),
                "integrity_check": conn.execute("PRAGMA integrity_check").fetchone()[0],
                "key_counts": {k: counts.get(k, 0) for k in
                               ("wire_rows", "basic_people", "name_pools", "lang_zh_cn",
                                "pl_hist_summary", "non_pl_hist_summary")},
            }
        finally:
            conn.close()
    else:
        out["warehouse"] = {"status": "not built", "expected_path": str(DB_PATH)}
    return out


# --------------------------------------------------------------------- lookup

def _query_warehouse(term: str) -> dict:
    if not DB_PATH.is_file():
        return {"status": "warehouse not built", "path": str(DB_PATH)}
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        return _find(conn, term)
    finally:
        conn.close()


def _find(conn: sqlite3.Connection, term: str) -> dict:
    out: dict = {"term": term, "kind": "uid" if term.isdigit() else "name", "found": []}
    if term.isdigit():
        uid = int(term)
        anchors = conn.execute("SELECT uid, CA, PA, DOB_year FROM basic_people "
                               "WHERE uid=?", (uid,)).fetchone()
        if anchors:
            out["found"].append({"source": "basic_people", "data": dict(anchors)})
        for table in ("clubs", "teams", "comps", "cities", "stadiums", "nations"):
            row = conn.execute(f'SELECT * FROM "{table}" WHERE uid=? LIMIT 1',
                               (uid,)).fetchone()
            if row:
                out["found"].append({"source": table, "data": dict(row)})
        for table in ("summary_people", "pl_hist_summary", "non_pl_hist_summary"):
            rows = conn.execute(f'SELECT * FROM "{table}" WHERE uid=? LIMIT 3',
                                (uid,)).fetchall()
            for r in rows:
                out["found"].append({"source": table, "data": dict(r)})
        for table in ("lang_zh_cn", "lang_en", "lang_zh_tw"):
            rows = conn.execute(f'SELECT * FROM "{table}" WHERE row_key=? LIMIT 20',
                                (uid,)).fetchall()
            if rows:
                out["found"].append({"source": table, "rows": [dict(r) for r in rows]})
        rows = conn.execute("SELECT * FROM person_names WHERE qualifier_uid=? LIMIT 10",
                            (uid,)).fetchall()
        if rows:
            out["found"].append({"source": "person_names",
                                 "rows": [dict(r) for r in rows]})
    else:
        esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pat = f"%{esc}%"
        plans = [
            ("summary_people", "second_name", 5), ("summary_people", "inline_full_name", 5),
            ("name_pools", "text", 10), ("clubs", "col_27", 10), ("clubs", "col_64", 10),
            ("lang_zh_cn", "text", 10), ("lang_en", "text", 10),
            ("person_names", "s0", 10), ("person_names", "s2", 10),
        ]
        for table, col, limit in plans:
            try:
                rows = conn.execute(
                    f'SELECT * FROM "{table}" WHERE "{col}" LIKE ? ESCAPE \'\\\' '
                    f'LIMIT {limit}', (pat,)).fetchall()
            except sqlite3.Error:
                continue
            if rows:
                out["found"].append({"source": table, "column": col,
                                     "rows": [dict(r) for r in rows]})
    return out


def lookup(term: str) -> dict:
    if DB_PATH.is_file():
        return _query_warehouse(term)
    # fallback: direct verified decoders, only when the warehouse isn't built
    out: dict = {"term": term, "source": "decoders", "found": []}
    if term.isdigit():
        uid = int(term)
        basic = mod("basic")
        if basic:
            payload, meta = basic.decode_payload(cfg.dat_path("basic_people_db.dat"))
            count = basic.HEADER.unpack_from(payload, 0)[0]
            cursor = 5
            for i in range(count):
                width = basic.WIDTHS.get(payload[cursor + 1])
                rec, _ = basic.record_from_row(payload[cursor:cursor + width], i)
                if rec["uid"] == uid:
                    out["found"].append({"source": "basic_people", "data": rec})
                    break
                cursor += width
        hist = mod("history")
        if hist:
            for name in ("pl_hist", "non_pl_hist"):
                try:
                    hs = hist.HistorySet(name)
                    indices = [i for i, v in enumerate(hs.uid) if v == uid]
                    for i in indices[:3]:
                        out["found"].append({"source": name, "ordinal": int(hs.ordinal[i])})
                except Exception:
                    pass
    return out


# --------------------------------------------------------------------- selftest

def selftest() -> int:
    checks: list[tuple[str, bool, str]] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    required = ("reader", "special", "history", "warehouse", "basic",
                "roundtrip", "summary")
    for key in required:
        m = mod(key)
        ck(f"module:{key}", m is not None,
           "" if m else f"missing {SUBMODULES[key]}")
    ck("optional module:people", mod("people") is not None)
    ck("optional module:lang", mod("lang") is not None or mod("warehouse") is not None,
       "w1_05_lang_db optional; w2_03 supplies the lang reader")
    ck("db dir exists", cfg.DB_DIR.is_dir(), str(cfg.DB_DIR))
    ck("db version", cfg.DB_VERSION == 4000, hex(cfg.DB_VERSION))
    ck("dat archives 13", len(list(cfg.DB_DIR.glob("*.dat"))) == 13,
       str(len(list(cfg.DB_DIR.glob("*.dat")))))

    reader = mod("reader")
    if reader:
        profiles = reader._profiles()
        ck("79 numbered profiles", len(profiles) == 79, str(len(profiles)))
    basic = mod("basic")
    if basic:
        try:
            payload, meta = basic.decode_payload(cfg.dat_path("basic_people_db.dat"))
            ck("basic_people 701095", basic.HEADER.unpack_from(payload, 0)[0] == 701095)
        except Exception as exc:
            ck("basic_people decode", False, str(exc))
    special = mod("special")
    if special:
        total = 0
        for i in range(3):
            cache = cfg.SCRATCH_DIR / "w1_02_special" / "out" / \
                f"payload_server_name_table_extra_{i}.bin"
            if cache.is_file():
                data = cache.read_bytes()
                p, rows = 12, 0
                while p + 8 <= len(data):
                    length = int.from_bytes(data[p + 4:p + 8], "little")
                    p += 8 + length
                    rows += 1
                total += rows
        ck("name pools 1063170", total == 1063170, str(total))
    hist = mod("history")
    if hist:
        try:
            hs = hist.HistorySet("pl_hist")
            ck("pl_hist 646036/5718899",
               len(hs.uid) == 646036 and hs.nrows == 5718899,
               f"{len(hs.uid)}/{hs.nrows}")
        except Exception as exc:
            ck("pl_hist decode", False, str(exc))

    ck("warehouse db exists", DB_PATH.is_file(), str(DB_PATH))
    if DB_PATH.is_file():
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            ck("warehouse integrity", conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
            wh = mod("warehouse")
            counts = wh.table_counts(conn) if wh else {
                r[0]: int(conn.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            for name, expected in (("basic_people", 701095), ("wire_rows", 3301147),
                                   ("name_pools", 1063170), ("pl_hist_summary", 646036),
                                   ("non_pl_hist_summary", 739120)):
                ck(f"warehouse:{name}", counts.get(name) == expected,
                   f"{counts.get(name, 0):,} != {expected:,}")
            row = conn.execute("SELECT CA, PA, DOB_year FROM basic_people WHERE uid=28049320"
                               ).fetchone()
            ck("Kane anchor", row and row[0] == 188 and row[1] == 190 and row[2] == 1993,
               str(row))
        finally:
            conn.close()
    for path_obj in (REPORT_JSON, FK_JSON, OUT / "REPORT.md", OUT / "DONE.md"):
        ck(f"artifact:{path_obj.name}", path_obj.is_file(), str(path_obj))
    if REPORT_JSON.is_file():
        rep = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
        ck("report complete", rep.get("status") == "complete", str(rep.get("status")))
        ck("query benchmark", bool(rep.get("query_timings_ms")),
           str(len(rep.get("query_timings_ms", {}))))
    if FK_JSON.is_file():
        fk = json.loads(FK_JSON.read_text(encoding="utf-8"))
        ck("fk graph edges>=44", fk.get("w3_graph", {}).get("edges", 0) >= 44,
           str(fk.get("w3_graph", {}).get("edges")))

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}" + (f" <- {detail}" if not ok else ""))
    print(f"selftest: {len(checks) - len(failed)}/{len(checks)} pass")
    return 0 if not failed else 1


# --------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("inventory", help="report archives, decoders and warehouse status")
    p_lookup = sub.add_parser("lookup", help="lookup a numeric UID or text fragment")
    p_lookup.add_argument("term")
    sub.add_parser("selftest", help="validate SDK, decoders and warehouse")
    args = ap.parse_args(argv)
    try:
        t0 = time.perf_counter()
        if args.cmd == "inventory":
            result = inventory()
        elif args.cmd == "lookup":
            result = lookup(args.term)
        else:
            return selftest()
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    except (OSError, ValueError, sqlite3.Error, KeyError) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
