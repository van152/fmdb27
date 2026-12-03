"""BYOG path constants for the offline game-engine research tools.

Set FM27_GAME_DIR to your own legally obtained installation before running a
game-dependent command.  Without it, paths resolve to the current directory and
commands that need real files fail with a clear FileNotFoundError; --help and
synthetic selftests stay offline.
"""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GAME_DIR = Path(os.environ.get("FM27_GAME_DIR", ".")).expanduser().resolve()
SCRATCH_DIR = REPO_ROOT / "tracks"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
