#!/usr/bin/env python3
"""BYOG paths and shared constants for the FM27 database tools.

Set the required variables in the environment or in a repository-root .env file:
FM27_GAME_DIR, FM27_EDITOR_DIR, FM27_DB_DIR, FM27_FM24_DB_DIR and
FM27_LEAGUE_DB_DIR.  FM27_WORK_DIR is optional and defaults to .work here.
Imports and --help do not require game files.  A required path raises a friendly
Bring Your Own Game error only when an operation actually tries to access it.
Game, editor and input database directories are read-only; runtime reports belong
under FM27_WORK_DIR or an explicitly selected output directory.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("FM27_ROOT", Path(__file__).resolve().parent.parent)).resolve()
SCRIPTS_DIR = ROOT / "scripts"
DOCS_DIR = ROOT / "docs"
WORK_DIR = Path(os.environ.get("FM27_WORK_DIR", ROOT / ".work")).expanduser().resolve()
SCRATCH_DIR = WORK_DIR
REPORTS_DIR = WORK_DIR / "reports"


def _load_dotenv() -> None:
    """Load simple KEY=VALUE lines without overriding the process environment."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


_load_dotenv()

BYOG_GUIDANCE = (
    "Bring Your Own Game (BYOG): set {names} in the environment or the "
    "repository-root .env file. Point them to your legally obtained game/editor "
    "and database directories. See .env.example. 请配置自有游戏与编辑器路径。"
)


class ConfigurationError(RuntimeError):
    """A required BYOG input has not been configured."""


class _RequiredPath:
    """Deferred path: safe to import, explicit when filesystem access is tried."""

    def __init__(self, variable: str, *, filename: str | None = None):
        self.variable = variable
        self.filename = filename

    def _fail(self) -> None:
        raise ConfigurationError(BYOG_GUIDANCE.format(names=self.variable))

    def __truediv__(self, child):
        return _RequiredPath(self.variable, filename=str(child) if self.filename is None
                             else f"{self.filename}/{child}")

    def __fspath__(self):
        self._fail()

    def __str__(self):
        return f"<{self.variable} not configured>"

    def __repr__(self):
        return str(self)

    @property
    def name(self):
        return Path(self.filename or ".").name

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        self._fail()


def _optional_path(variable: str, default: Path) -> Path:
    value = os.environ.get(variable)
    return Path(value).expanduser().resolve() if value else default


def _required_path(variable: str, *, filename: str | None = None) -> Path | _RequiredPath:
    value = os.environ.get(variable)
    return Path(value).expanduser().resolve() if value else _RequiredPath(variable, filename=filename)


GAME_DIR = _required_path("FM27_GAME_DIR")
EDITOR_DIR = _required_path("FM27_EDITOR_DIR")
DB_DIR = _required_path("FM27_DB_DIR")
FM24_DB_DIR = _required_path("FM27_FM24_DB_DIR")
FM27_LEAGUE_DB_DIR = _required_path("FM27_LEAGUE_DB_DIR")
EDITOR_EXE = EDITOR_DIR / "editor.exe"
EDITOR_FORMAT_FMF = EDITOR_DIR / "data" / "format.fmf"
EDITOR_FMF = EDITOR_DIR / "shared" / "data" / "editor.fmf"
GAME_PLUGIN_DLL = GAME_DIR / "fm_Data" / "Plugins" / "x86_64" / "game_plugin.dll"

# Optional external evidence locations.  No private installation paths are assumed.
_EXTERNAL = _optional_path("FM27_EXTERNAL_DIR", WORK_DIR / "external")
FM27_MAIN_DIR = _optional_path("FM27_MAIN_DIR", _EXTERNAL / "schema")
SRC_EDITOR_I64 = FM27_MAIN_DIR / "ida" / "fm27_editor.i64"
FM27_SCHEMA_INDEX = FM27_MAIN_DIR / "reports" / "fm27_schema_index.json"
FM27_VS_FM24_FIELDS = FM27_MAIN_DIR / "data" / "fm27_vs_fm24_fields.json"
FM27_ENUM_DIFF = FM27_MAIN_DIR / "data" / "fm27_enum_diff.json"
IDA_LIB_DIR = _optional_path("FM27_IDA_LIB_DIR", _EXTERNAL / "idalib" / "python")
VENDOR_PYTHON_DIR = FM27_MAIN_DIR / "tools" / "python"
TOOLS_DIR = _optional_path("FM27_TOOLS_DIR", _EXTERNAL / "tools")

THIRTEEN_DAT = [
    "server_db.dat", "client_db.dat", "people_db.dat", "basic_people_db.dat",
    "lang_db.dat", "lang_db_general.dat", "summary.dat", "pl_hist_dt.dat",
    "pl_hist_id.dat", "pl_hist_index.dat", "non_pl_hist_dt.dat",
    "non_pl_hist_id.dat", "non_pl_hist_index.dat",
]
DB_VERSION = 0x0FA0
DAT_MAGIC = b"\x03\x01tad."
TADC_MAGIC = b"\x03\x01tadc"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
_PYTHON = os.environ.get("FM27_PYTHON", sys.executable).split()


def python_cmd(*args: str) -> list[str]:
    return [*_PYTHON, "-B", *args]


def ensure_vendor() -> None:
    """Add explicitly configured optional tool directories to sys.path."""
    for path in (VENDOR_PYTHON_DIR, TOOLS_DIR / "python"):
        if path.is_dir() and str(path) not in sys.path:
            sys.path.insert(0, str(path))


def required_env(variable: str) -> str:
    """Read an optional operation-specific BYOG setting with a clear error."""
    value = os.environ.get(variable)
    if not value:
        raise ConfigurationError(
            f"Bring Your Own Game (BYOG): set {variable} to select your own "
            "sample input; no real database identifiers are bundled."
        )
    return value


def sample_uid(variable: str) -> int:
    return int(required_env(variable))


def dat_path(name: str) -> Path:
    return DB_DIR / name


if __name__ == "__main__":
    print(f"ROOT={ROOT}")
    print(f"WORK_DIR={WORK_DIR}")
    print("Required BYOG variables: FM27_GAME_DIR, FM27_EDITOR_DIR, FM27_DB_DIR, "
          "FM27_FM24_DB_DIR, FM27_LEAGUE_DB_DIR")
