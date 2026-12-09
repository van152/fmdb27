#!/usr/bin/env python3
"""Read-only integration regression for FM27 Wave 7/8/9 deliverables.

Runs SQLite integrity checks, selected CLI selftests, five O1/L3 player fixtures,
and static disassembly-atlas availability checks. Writes only verification_matrix.json
(or an explicit --output path); does not rebuild artifacts or touch game/editor inputs.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent

def find_root() -> Path:
    for p in (HERE, *HERE.parents):
        if (p / "AGENTS.md").is_file() and (p / "fm27game_import").is_dir():
            return p
    raise RuntimeError("Could not locate fm27-db project root")

ROOT = find_root()
OUT = HERE / "verification_matrix.json"
DBS = {
    "O1_player_warehouse": ROOT / "scratch/w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite",
    "O4_plugin_atlas": ROOT / "scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite",
    "M5_rtti_vftable_atlas": ROOT / "scratch/w9_marathon/m5_full_rtti_vtable_atlas/out/v2701_rtti_vtables.sqlite",
    "M8_editor_atlas": ROOT / "scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite",
}
FIXTURE_JSON = DBS["O1_player_warehouse"].parent / "player_attribute_validation.json"


def check(condition: bool, message: str, **details: Any) -> dict[str, Any]:
    return {"status": "PASS" if condition else "FAIL", "message": message, **details}


def open_ro(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError(path)
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def db_integrity() -> list[dict[str, Any]]:
    results = []
    for name, path in DBS.items():
        try:
            with open_ro(path) as con:
                val = con.execute("PRAGMA integrity_check").fetchone()[0]
                counts = {}
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                wanted = {
                    "O1_player_warehouse": ("basic_people", "player_attributes", "wire_tables"),
                    "O4_plugin_atlas": ("functions", "refs", "calls", "strings"),
                    "M5_rtti_vftable_atlas": ("types", "vftables", "virtual_slots"),
                    "M8_editor_atlas": ("functions", "instructions", "types", "vftables", "virtual_slots"),
                }[name]
                absent = [t for t in wanted if t not in tables]
                for table in wanted:
                    if table in tables:
                        counts[table] = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                min_counts = {
                    "O1_player_warehouse": {"basic_people": 701095, "player_attributes": 521500, "wire_tables": 79},
                    "O4_plugin_atlas": {"functions": 144550, "refs": 900000, "calls": 1000000, "strings": 5000000},
                    "M5_rtti_vftable_atlas": {"types": 6000, "vftables": 4138, "virtual_slots": 7000},
                    "M8_editor_atlas": {"functions": 69401, "instructions": 6800000, "types": 2603, "vftables": 2733, "virtual_slots": 5339},
                }[name]
                count_ok = all(counts.get(k, 0) >= v for k, v in min_counts.items())
                results.append(check(val == "ok" and not absent and count_ok,
                                     "SQLite PRAGMA integrity_check and key table cardinalities",
                                     artifact=name, path=str(path), integrity_check=val,
                                     table_counts=counts, absent_tables=absent,
                                     cardinality_thresholds=min_counts, size_bytes=path.stat().st_size))
        except Exception as e:
            results.append(check(False, "SQLite integrity check raised exception", artifact=name,
                                 path=str(path), error=f"{type(e).__name__}: {e}"))
    return results


def _command_result(label: str, cmd: list[str], note: str | None = None) -> dict[str, Any]:
    try:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=900)
        return check(proc.returncode == 0, "CLI selftest exit code", cli=label,
                     command=cmd, exit_code=proc.returncode,
                     stdout_tail=proc.stdout[-3000:], stderr_tail=proc.stderr[-2000:], note=note)
    except subprocess.TimeoutExpired as e:
        return check(False, "CLI selftest timed out", cli=label, command=cmd,
                     timeout_seconds=900, stdout_tail=str(e.stdout)[-1000:])
    except Exception as e:
        return check(False, "CLI selftest could not run", cli=label, command=cmd,
                     error=f"{type(e).__name__}: {e}")


def cli_selftests() -> list[dict[str, Any]]:
    py = sys.executable
    specs = [
        ("A4 unified SDK", [py, str(HERE / "fm27_master_sdk.py"), "selftest"], None),
        ("O1 warehouse", [py, str(ROOT / "scripts/o1_sqlite_warehouse.py"), "--selftest"],
         "Selftest refreshes player_attribute_validation.json; write is intercepted to preserve the O1 task output."),
        ("O4 plugin atlas", [py, str(ROOT / "scripts/o4_plugin_v2701_atlas.py"), "--selftest"], None),
        ("M1 CA/RCA proxy", [py, str(ROOT / "scratch/w9_marathon/m1_ca_rca_exact_solver/out/fm27_rca_engine.py"), "--selftest"], None),
        ("M3 match models", [py, str(ROOT / "scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py"), "--selftest"], None),
        ("M5 RTTI atlas", [py, str(ROOT / "scratch/w9_marathon/m5_full_rtti_vtable_atlas/out/query_rtti.py"), "--selftest"], None),
        ("M8 editor atlas", [py, str(ROOT / "scripts/query_editor.py"), "--selftest"], None),
        ("O9 modding/localization", [py, str(ROOT / "scratch/w8_deep_overnight/o9_gameassembly_modding_sdk/out/o9_modding.py"), "--selftest"], None),
    ]
    results = []
    for label, cmd, note in specs:
        if label == "O1 warehouse":
            # Run the real O1 entry point/selftest while suppressing its single documented
            # fixture-cache write. All DB opens and player checks remain the original CLI code.
            script = cmd[1]
            launcher = (
                "import pathlib,runpy,sys; "
                "target='player_attribute_validation.json'; original=pathlib.Path.write_text; "
                "pathlib.Path.write_text=lambda self,data,*a,**k: len(data) if self.name==target and 'w8_deep_overnight' in str(self) else original(self,data,*a,**k); "
                "sys.argv=[r'" + script.replace("'", "\\'") + r"','--selftest']; runpy.run_path(sys.argv[0],run_name='__main__')"
            )
            cmd = [py, "-c", launcher]
        results.append(_command_result(label, cmd, note))
    return results


def player_fixtures() -> list[dict[str, Any]]:
    names = ("Erling Haaland", "Kylian Mbappé", "Lamine Yamal", "Rodri", "Thibaut Courtois")
    attrs = ("PDcr", "PDdr", "PDfn", "PDhd", "PDls", "PDmr", "PDmv", "PDps", "PDpn", "PDtk", "PDvs", "PDhn", "PDae", "PDca", "PDcm", "PDkc", "PDth", "PDan", "PDdc", "PDoo", "PDpt", "PDrf", "PDft", "PDtc", "PDlf", "PDri", "PDfl", "PDcs", "PDtm", "PDwr", "PDlt", "PDec", "PDro", "PDtp", "PDac", "PDfk", "PDst", "PDsm", "PDpc", "PDjm", "PDld", "PDdt", "PDbl", "PDbr", "PDcy", "PDag", "PDal", "PDim", "PDij", "PDvt", "PDnf", "PDde", "PDcp", "PDcc")
    positions = ("GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR")
    try:
        cards = json.loads(FIXTURE_JSON.read_text(encoding="utf-8"))["fixtures"]
        results = []
        with open_ro(DBS["O1_player_warehouse"]) as con:
            for name in names:
                card = cards.get(name)
                if not card:
                    results.append(check(False, "L3 validation fixture exists", player=name)); continue
                row = con.execute("SELECT * FROM player_attributes WHERE uid=?", (int(card["uid"]),)).fetchone()
                basic = con.execute("SELECT CA,PA FROM basic_people WHERE uid=?", (int(card["uid"]),)).fetchone()
                if row is None:
                    results.append(check(False, "player uid exists in warehouse", player=name, uid=card["uid"])); continue
                stored = bytes([row[k] for k in positions + attrs])
                expected = bytes(card["positions"] + card["attributes"])
                fixture_bytes = bytes.fromhex(card["block_body_30_99_hex"])
                ok = (row["full_name"] == name and len(stored) == 69 and stored == expected == fixture_bytes
                      and card.get("all_69_bytes_equal_source") is True
                      and card.get("all_69_bytes_equal_L3_native") is True
                      and card.get("L3_native_block_offset") == 30 and card.get("ok") is True)
                checks = {"uid": int(card["uid"]), "ordinal": row["ordinal"], "name_matches": row["full_name"] == name,
                          "player_block_bytes": len(stored), "sqlite_equals_fixture": stored == expected,
                          "sqlite_equals_block_body_30_99": stored == fixture_bytes,
                          "source_and_L3_native_flags": [card.get("all_69_bytes_equal_source"), card.get("all_69_bytes_equal_L3_native")],
                          "L3_native_block_offset": card.get("L3_native_block_offset"),
                          "database_CA": basic["CA"] if basic else None, "database_PA": basic["PA"] if basic else None}
                if name == "Erling Haaland":
                    checks["selected_attribute_checks"] = {"finishing_19": row["PDfn"] == 19, "pace_19": row["PDpc"] == 19,
                                                            "strength_18": row["PDst"] == 18, "passing_13": row["PDps"] == 13}
                    ok = ok and all(checks["selected_attribute_checks"].values())
                if name == "Thibaut Courtois":
                    checks["goalkeeper_checks"] = {"GK_20": row["GK"] == 20, "handling_16": row["PDhn"] == 16, "reflexes_19": row["PDrf"] == 19}
                    ok = ok and all(checks["goalkeeper_checks"].values())
                results.append(check(ok, "SQLite row matches stored 69-byte L3 fixture", player=name, **checks))
        return results
    except Exception as e:
        return [check(False, "player fixture verification raised exception", error=f"{type(e).__name__}: {e}")]


def disassembly_indexes() -> list[dict[str, Any]]:
    results = []
    checks = {
        "O4 plugin function/ref/call index": ("O4_plugin_atlas", {"functions": 144550, "refs": 900000, "calls": 1000000}),
        "M5 RTTI/vftable index": ("M5_rtti_vftable_atlas", {"types": 6000, "vftables": 4138, "virtual_slots": 7000}),
        "M8 editor disassembly/vftable index": ("M8_editor_atlas", {"functions": 69401, "instructions": 6800000, "types": 2603, "vftables": 2733, "virtual_slots": 5339}),
    }
    tables_for = {"O4_plugin_atlas": ("functions", "refs", "calls"),
                  "M5_rtti_vftable_atlas": ("types", "vftables", "virtual_slots"),
                  "M8_editor_atlas": ("functions", "instructions", "types", "vftables", "virtual_slots")}
    for label, (key, minima) in checks.items():
        try:
            with open_ro(DBS[key]) as con:
                counts = {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables_for[key]}
                ok = all(counts[t] >= n for t, n in minima.items())
                results.append(check(ok, "Static disassembly/index tables available", index=label,
                                     database=str(DBS[key]), row_counts=counts, minimums=minima))
        except Exception as e:
            results.append(check(False, "Static disassembly index query failed", index=label,
                                 error=f"{type(e).__name__}: {e}"))
    return results


def run(output: Path) -> dict[str, Any]:
    sections = {
        "sqlite_integrity": db_integrity(),
        "cli_selftests": cli_selftests(),
        "star_player_fixtures": player_fixtures(),
        "disassembly_index_availability": disassembly_indexes(),
    }
    flat = [item for group in sections.values() for item in group]
    passed = sum(item["status"] == "PASS" for item in flat)
    failed = len(flat) - passed
    matrix = {
        "schema_version": "1.0",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "project_root": str(ROOT),
        "read_only_policy": "All SQLite opens use mode=ro and query_only; O1 selftest fixture-cache rewrite is intercepted; no build/repack operation is run.",
        "summary": {"checks": len(flat), "passed": passed, "failed": failed, "status": "PASS" if failed == 0 else "FAIL"},
        "sections": sections,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(matrix, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return matrix


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT, help="verification_matrix.json output path")
    parser.add_argument("--selftest", action="store_true", help="run complete regression suite (same as default)")
    args = parser.parse_args(argv)
    try:
        matrix = run(args.output)
        print(json.dumps({"status": matrix["summary"]["status"], "checks": matrix["summary"]["checks"],
                          "passed": matrix["summary"]["passed"], "failed": matrix["summary"]["failed"],
                          "output": str(args.output)}, ensure_ascii=False, indent=2))
        return 0 if matrix["summary"]["failed"] == 0 else 1
    except Exception as e:
        print(f"FATAL: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
