#!/usr/bin/env python3
"""Unified, read-only FM27 v27.0.1 research SDK for Wave 8/9 artifacts.

SQLite archives are always opened in SQLite read-only mode. The only file-writing
features are explicit O9 commands whose output paths are supplied by the caller.
CA/PA model values and match-engine transforms retain their source evidence caveats.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent

def _find_root() -> Path:
    for candidate in (HERE, *HERE.parents):
        if (candidate / "AGENTS.md").is_file() and (candidate / "fm27game_import").is_dir():
            return candidate
    raise RuntimeError("Cannot locate fm27-db root (expected AGENTS.md and fm27game_import)")

ROOT = _find_root()
ARTIFACTS = {
    "warehouse": ROOT / "scratch/w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite",
    "plugin": ROOT / "scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite",
    "rtti": ROOT / "scratch/w9_marathon/m5_full_rtti_vtable_atlas/out/v2701_rtti_vtables.sqlite",
    "editor": ROOT / "scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite",
    "ca_results": ROOT / "scratch/w9_marathon/m1_ca_rca_exact_solver/out/results.json",
    "ca_engine": ROOT / "scratch/w9_marathon/m1_ca_rca_exact_solver/out/fm27_rca_engine.py",
    "match_engine": ROOT / "scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py",
    "o9": ROOT / "scratch/w8_deep_overnight/o9_gameassembly_modding_sdk/out/o9_modding.py",
}

POSITION_FIELDS = ("GK", "SW", "DL", "DC", "DR", "DM", "ML", "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR")
ATTRIBUTE_FIELDS = ("PDcr", "PDdr", "PDfn", "PDhd", "PDls", "PDmr", "PDmv", "PDps", "PDpn", "PDtk", "PDvs", "PDhn", "PDae", "PDca", "PDcm", "PDkc", "PDth", "PDan", "PDdc", "PDoo", "PDpt", "PDrf", "PDft", "PDtc", "PDlf", "PDri", "PDfl", "PDcs", "PDtm", "PDwr", "PDlt", "PDec", "PDro", "PDtp", "PDac", "PDfk", "PDst", "PDsm", "PDpc", "PDjm", "PDld", "PDdt", "PDbl", "PDbr", "PDcy", "PDag", "PDal", "PDim", "PDij", "PDvt", "PDnf", "PDde", "PDcp", "PDcc")


def _readonly_db(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError(f"Required SQLite artifact is missing: {path}")
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def _like(value: str) -> str:
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _load_module(name: str, path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"Required source artifact is missing: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FM27MasterSDK:
    """Convenience API over the preserved O1/O4/M1/M3/M5/M8/O9 outputs."""

    def __init__(self, paths: dict[str, Path] | None = None):
        self.paths = dict(ARTIFACTS)
        if paths:
            self.paths.update({k: Path(v) for k, v in paths.items()})

    def search_players(self, name: str | None = None, uid: int | None = None,
                       position: str | None = None, min_attributes: dict[str, int] | None = None,
                       limit: int = 25) -> list[dict[str, Any]]:
        """Search O1's full player view. Attribute/position thresholds are 0..20."""
        if not 1 <= limit <= 500:
            raise ValueError("limit must be 1..500")
        if position is not None and position not in POSITION_FIELDS:
            raise ValueError(f"position must be one of {POSITION_FIELDS}")
        attrs = min_attributes or {}
        unknown = set(attrs) - set(ATTRIBUTE_FIELDS)
        if unknown:
            raise ValueError(f"unknown attribute(s): {sorted(unknown)}")
        for key, value in attrs.items():
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 20:
                raise ValueError(f"{key} threshold must be an integer in [0,20]")
        clauses, params = [], []
        if uid is not None:
            clauses.append("uid=?"); params.append(int(uid))
        if name:
            clauses.append("(full_name LIKE ? ESCAPE '\\' COLLATE NOCASE OR name_zh_cn LIKE ? ESCAPE '\\' OR name_zh_tw LIKE ? ESCAPE '\\')")
            pat = _like(name); params.extend((pat, pat, pat))
        if position:
            clauses.append(f'"{position}" > 0')
        for attr, threshold in attrs.items():
            clauses.append(f'"{attr}" >= ?'); params.append(threshold)
        sql = "SELECT * FROM v_players_full" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY CA DESC, full_name COLLATE NOCASE LIMIT ?"
        params.append(limit)
        with _readonly_db(self.paths["warehouse"]) as con:
            return [dict(row) for row in con.execute(sql, params)]

    def estimate_player(self, uid: int, target: str = "CA") -> dict[str, Any]:
        """Return official stored CA/PA plus the M1 regression proxy; never call proxy official."""
        with _readonly_db(self.paths["warehouse"]) as con:
            row = con.execute("SELECT * FROM player_attributes WHERE uid=?", (int(uid),)).fetchone()
        if row is None:
            raise KeyError(f"player uid not found in player_attributes: {uid}")
        engine = _load_module("fm27_m1_proxy", self.paths["ca_engine"])
        attrs = {k: row[k] for k in ATTRIBUTE_FIELDS}
        positions = {k: row[k] for k in POSITION_FIELDS}
        estimates = engine.estimate_player(attrs, positions, target=target)
        estimates.update({"uid": int(uid), "full_name": row["full_name"], "database_CA": None, "database_PA": None})
        with _readonly_db(self.paths["warehouse"]) as con:
            basic = con.execute("SELECT CA,PA FROM basic_people WHERE uid=?", (int(uid),)).fetchone()
        if basic:
            estimates["database_CA"], estimates["database_PA"] = basic["CA"], basic["PA"]
        estimates["model_status"] = "empirical M1 proxy; not verified game CA/RCA formula"
        return estimates

    def _match_data(self):
        engine = _load_module("fm27_m3_match", self.paths["match_engine"])
        return engine, engine.load()

    def match_summary(self) -> dict[str, Any]:
        engine, data = self._match_data()
        return engine.summary(data)

    def predict_xg(self, shot_type: str, features: dict[str, float], version: str = "latest") -> dict[str, Any]:
        engine, data = self._match_data()
        return engine.predict_xg(data, shot_type, features, version)

    def rating_delta(self, set_index: int, events: dict[str, float], multiplier: str | None = None,
                     direction: str = "positive") -> dict[str, Any]:
        engine, data = self._match_data()
        return engine.rating_delta(data, set_index, events, multiplier, direction)

    def momentum_increment(self, event: str, zone: str, third: str) -> dict[str, Any]:
        engine, data = self._match_data()
        return engine.momentum_increment(data, event, zone, third)

    def plugin_search(self, term: str, limit: int = 50) -> dict[str, Any]:
        """Substring search O4's candidate strings and RTTI name candidates (RVA values)."""
        if not term or not 1 <= limit <= 500:
            raise ValueError("term is required and limit must be 1..500")
        pat = _like(term)
        with _readonly_db(self.paths["plugin"]) as con:
            strings = [dict(r) for r in con.execute("SELECT rva,text,subsystems FROM strings WHERE text LIKE ? ESCAPE '\\' COLLATE NOCASE ORDER BY rva LIMIT ?", (pat, limit))]
            rtti = [dict(r) for r in con.execute("SELECT rva,text FROM rtti_names WHERE text LIKE ? ESCAPE '\\' COLLATE NOCASE ORDER BY rva LIMIT ?", (pat, limit))]
            return {"strings": strings, "rtti_candidates": rtti, "warning": "Static scan candidates, not proof of runtime semantics or complete RTTI/vftable recovery."}

    def rtti_search(self, class_name: str, limit: int = 20, include_slots: bool = True) -> list[dict[str, Any]]:
        return self._type_search("rtti", class_name, limit, include_slots)

    def editor_search(self, class_name: str, limit: int = 20, include_slots: bool = True) -> list[dict[str, Any]]:
        return self._type_search("editor", class_name, limit, include_slots)

    def _type_search(self, artifact: str, query: str, limit: int, include_slots: bool) -> list[dict[str, Any]]:
        if not query or not 1 <= limit <= 200:
            raise ValueError("class_name is required and limit must be 1..200")
        with _readonly_db(self.paths[artifact]) as con:
            rows = con.execute("SELECT type_descriptor_rva,name FROM types WHERE name LIKE ? ESCAPE '\\' COLLATE NOCASE ORDER BY name LIMIT ?", (_like(query), limit)).fetchall()
            results = []
            for row in rows:
                td = row["type_descriptor_rva"]
                item: dict[str, Any] = {"type_descriptor_rva": hex(td), "name": row["name"]}
                item["vftables"] = [dict(v) | {"vftable_rva": hex(v["vftable_rva"])} for v in con.execute("SELECT vftable_rva,col_rva,object_offset,slot_count,all_slots_exception_valid FROM vftables WHERE type_descriptor_rva=? ORDER BY vftable_rva", (td,))]
                item["inheritance"] = []
                for loc in con.execute("SELECT col_rva,chd_rva,object_offset,cd_offset FROM locators WHERE type_descriptor_rva=? ORDER BY col_rva", (td,)):
                    bases = [dict(b) for b in con.execute("SELECT ordinal,type_name,type_descriptor_rva,contained_bases,mdisp,pdisp,vdisp,attributes FROM bases WHERE col_rva=? ORDER BY ordinal", (loc["col_rva"],))]
                    item["inheritance"].append({"col_rva": hex(loc["col_rva"]), "chd_rva": hex(loc["chd_rva"]), "object_offset": loc["object_offset"], "bases": bases})
                if include_slots:
                    slots = []
                    for vt in item["vftables"]:
                        raw_vt = int(vt["vftable_rva"], 16)
                        entries = [dict(s) | {"function_rva": hex(s["function_rva"])} for s in con.execute("SELECT slot,function_rva,exception_directory_hit FROM virtual_slots WHERE vftable_rva=? ORDER BY slot LIMIT 300", (raw_vt,))]
                        slots.append({"vftable_rva": vt["vftable_rva"], "slots": entries})
                    item["slots"] = slots
                results.append(item)
        return results

    def o9_command(self, args: list[str]) -> dict[str, Any]:
        """Run explicit O9 operation. Commands may write only their caller-supplied output."""
        script = self.paths["o9"]
        if not script.is_file():
            raise FileNotFoundError(script)
        cmd = [sys.executable, str(script), *args]
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=False)
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr, "command": cmd,
                "write_policy": "O9 output is written only to explicitly supplied output path; inputs are read-only."}

    def selftest(self) -> dict[str, Any]:
        required = ("warehouse", "plugin", "rtti", "editor", "ca_results", "ca_engine", "match_engine", "o9")
        missing = [f"{name}: {self.paths[name]}" for name in required if not self.paths[name].is_file()]
        counts: dict[str, Any] = {}
        if not missing:
            for key, tables in (("warehouse", ("player_attributes", "basic_people", "v_players_full")),
                                ("plugin", ("functions", "refs", "calls", "strings")),
                                ("rtti", ("types", "vftables", "virtual_slots")),
                                ("editor", ("types", "vftables", "virtual_slots"))):
                with _readonly_db(self.paths[key]) as con:
                    counts[key] = {table: con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}
        return {"ok": not missing, "missing": missing, "table_counts": counts,
                "read_only": True, "caveat": "M1 remains regression proxy; M3 scaling/logistic processing is partly experimental."}


def _print(obj: Any):
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("selftest", help="check artifact availability and core SQLite tables")
    q = sub.add_parser("players", help="search O1 player warehouse")
    q.add_argument("--name"); q.add_argument("--uid", type=int); q.add_argument("--pos", choices=POSITION_FIELDS)
    q.add_argument("--min-attr", action="append", default=[], metavar="CODE=0..20"); q.add_argument("--limit", type=int, default=25)
    q = sub.add_parser("estimate", help="M1 empirical CA/PA proxy for a warehouse player")
    q.add_argument("uid", type=int); q.add_argument("--target", choices=("CA", "PA"), default="CA")
    q = sub.add_parser("match-summary", help="summarize verified 198-JSB M3 model inventory")
    q = sub.add_parser("xg", help="evaluate archived xG coefficients; features are normalized inputs")
    q.add_argument("shot_type"); q.add_argument("--version", default="latest"); q.add_argument("--feature", action="append", default=[], metavar="NAME=VALUE")
    q = sub.add_parser("rating", help="evaluate M3 rating table arithmetic")
    q.add_argument("set_index", type=int); q.add_argument("--event", action="append", default=[], metavar="NAME=COUNT"); q.add_argument("--multiplier"); q.add_argument("--direction", choices=("positive", "negative"), default="positive")
    q = sub.add_parser("momentum", help="look up configured M3 momentum table increment")
    q.add_argument("event"); q.add_argument("zone"); q.add_argument("third")
    q = sub.add_parser("plugin", help="search O4 plugin static string/RTTI candidates")
    q.add_argument("term"); q.add_argument("--limit", type=int, default=50)
    for name in ("rtti", "editor"):
        q = sub.add_parser(name, help=f"search M5/M8 {name} atlas")
        q.add_argument("class_name"); q.add_argument("--limit", type=int, default=20); q.add_argument("--no-slots", action="store_true")
    q = sub.add_parser("o9", help="forward an explicit O9 command (localize/fmf-patch/skin-template/bundle-probe)")
    q.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args(argv); sdk = FM27MasterSDK()
    try:
        if a.command == "selftest": result = sdk.selftest()
        elif a.command == "players":
            thresholds = {}
            for v in a.min_attr:
                if "=" not in v: raise ValueError(f"--min-attr requires CODE=VALUE: {v}")
                k, val = v.split("=", 1); thresholds[k] = int(val)
            result = sdk.search_players(a.name, a.uid, a.pos, thresholds, a.limit)
        elif a.command == "estimate": result = sdk.estimate_player(a.uid, a.target)
        elif a.command == "match-summary": result = sdk.match_summary()
        elif a.command == "xg":
            features = {}
            for v in a.feature:
                if "=" not in v: raise ValueError(f"--feature requires NAME=VALUE: {v}")
                k, val = v.split("=", 1); features[k] = float(val)
            result = sdk.predict_xg(a.shot_type, features, a.version)
        elif a.command == "rating":
            events = {}
            for v in a.event:
                if "=" not in v: raise ValueError(f"--event requires NAME=COUNT: {v}")
                k, val = v.rsplit("=", 1); events[k] = float(val)
            result = sdk.rating_delta(a.set_index, events, a.multiplier, a.direction)
        elif a.command == "momentum": result = sdk.momentum_increment(a.event, a.zone, a.third)
        elif a.command == "plugin": result = sdk.plugin_search(a.term, a.limit)
        elif a.command in ("rtti", "editor"): result = getattr(sdk, a.command + "_search")(a.class_name, a.limit, not a.no_slots)
        elif a.command == "o9":
            forwarded = a.args[1:] if a.args[:1] == ["--"] else a.args
            result = sdk.o9_command(forwarded)
            _print(result); return int(result["returncode"])
        else: raise ValueError(a.command)
        _print(result)
        return 0 if (not isinstance(result, dict) or result.get("ok", True)) else 1
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
