"""Read-only path constants for <fm27game>."""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GAME_DIR = Path(r"<steam-lib>/steamapps/common/Football Manager 27")
SCRATCH_DIR = REPO_ROOT / "tracks"
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
