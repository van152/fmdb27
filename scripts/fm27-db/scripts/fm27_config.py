#!/usr/bin/env python3
"""Central path and dependency configuration for fm27-db scripts.

All new code must import this module instead of hardcoding D:\\ / Z:\\ paths.
Every default can be overridden with an environment variable.

Environment variables:
    FM27_ROOT           repository root (default: parent of scripts/)
    FM27_GAME_DIR       FM27 game installation directory (READ-ONLY)
    FM27_EDITOR_DIR     FM27 Pre-Game Editor directory (READ-ONLY)
    FM27_DB_DIR         directory holding the 13 raw FM27 .dat files (READ-ONLY)
    FM27_MAIN_DIR       prior FM27 schema/IDA repo <work-root>\\fm27\\fm27main (READ-ONLY)
    FM27_GAME_MAIN_DIR  prior FM27 game_plugin repo <work-root>\\fm27\\fm27game_main (READ-ONLY)
    FM24_DB_DIR         FM24 reference repo <fm24-db> (READ-ONLY)
    FM27_TOOLS_DIR      shared tools dir <work-root>\\tools
    FM27_IDA_LIB_DIR    IDA Professional 9.4 idalib python directory
    FM27_PYTHON         Python launcher (default: py -V:3.12)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("FM27_ROOT", Path(__file__).resolve().parent.parent)).resolve()
SCRIPTS_DIR = ROOT / "scripts"
REPORTS_DIR = ROOT / "reports"
DOCS_DIR = ROOT / "docs"
PROMPTS_DIR = ROOT / "prompts"
SCRATCH_DIR = ROOT / "scratch"

GAME_DIR = Path(os.environ.get("FM27_GAME_DIR", r"<game-root>/Football Manager 27 v27.0.1"))
EDITOR_DIR = Path(os.environ.get("FM27_EDITOR_DIR", r"<game-root>/FootballManager27Pre-GameEditor_0.9.58.0"))
DB_DIR = Path(os.environ.get("FM27_DB_DIR", GAME_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm"))

EDITOR_EXE = EDITOR_DIR / "editor.exe"
EDITOR_FORMAT_FMF = EDITOR_DIR / "data" / "format.fmf"
EDITOR_FMF = EDITOR_DIR / "shared" / "data" / "editor.fmf"
GAME_PLUGIN_DLL = GAME_DIR / "fm_Data" / "Plugins" / "x86_64" / "game_plugin.dll"

FM27_MAIN_DIR = Path(os.environ.get("FM27_MAIN_DIR", r"<work-root>/fm27/fm27main"))
FM27_GAME_MAIN_DIR = Path(os.environ.get("FM27_GAME_MAIN_DIR", r"<work-root>/fm27/fm27game_main"))
FM24_DB_DIR = Path(os.environ.get("FM24_DB_DIR", r"<fm24-db>"))
TOOLS_DIR = Path(os.environ.get("FM27_TOOLS_DIR", r"<work-root>/tools"))

# Read-only source IDA database from fm27main (ALWAYS copy into scratch/<task>/ before opening!)
SRC_EDITOR_I64 = FM27_MAIN_DIR / "ida" / "fm27_editor.i64"
FM27_SCHEMA_INDEX = FM27_MAIN_DIR / "reports" / "fm27_schema_index.json"
FM27_VS_FM24_FIELDS = FM27_MAIN_DIR / "data" / "fm27_vs_fm24_fields.json"
FM27_ENUM_DIFF = FM27_MAIN_DIR / "data" / "fm27_enum_diff.json"
FM24_MASTER_L3 = FM24_DB_DIR / "scratch" / "t121" / "out" / "master_79of79_l3.json"
FM24_WIRE_TRACES = FM24_DB_DIR / "scratch" / "t121" / "out" / "wire_traces_79of79.json"

IDA_LIB_DIR = Path(os.environ.get("FM27_IDA_LIB_DIR", r"<ida-root> Professional 9.4\idalib\python"))
VENDOR_PYTHON_DIR = FM27_MAIN_DIR / "tools" / "python"

# All 13 FM27 .dat archives
THIRTEEN_DAT = [
    "server_db.dat",
    "client_db.dat",
    "people_db.dat",
    "basic_people_db.dat",
    "lang_db.dat",
    "lang_db_general.dat",
    "summary.dat",
    "pl_hist_dt.dat",
    "pl_hist_id.dat",
    "pl_hist_index.dat",
    "non_pl_hist_dt.dat",
    "non_pl_hist_id.dat",
    "non_pl_hist_index.dat",
]

DB_VERSION = 0x0FA0  # 4000
DAT_MAGIC = b"\x03\x01tad."
TADC_MAGIC = b"\x03\x01tadc"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")

_PYTHON = os.environ.get("FM27_PYTHON", "py -V:3.12").split()


def python_cmd(*args: str) -> list[str]:
    return [*_PYTHON, "-B", *args]


def ensure_vendor() -> None:
    for p in (VENDOR_PYTHON_DIR, TOOLS_DIR / "python"):
        s = str(p)
        if p.is_dir() and s not in sys.path:
            sys.path.insert(0, s)


def dat_path(name: str) -> Path:
    return DB_DIR / name


if __name__ == "__main__":
    for k in ("ROOT", "DB_DIR", "EDITOR_EXE", "SRC_EDITOR_I64", "FM27_SCHEMA_INDEX", "FM24_DB_DIR"):
        v = globals()[k]
        print(f"{k}={v}  exists={v.exists()}")
