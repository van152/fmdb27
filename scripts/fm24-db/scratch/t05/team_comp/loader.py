"""Read-only loader for server_db/client_db members, t05c.

Wraps the upstream (read-only) modding_read_dbdat.py.  The upstream
_resolve_table() offset is NOT the zstd frame start, so we search the first
64 bytes after it for the frame magic 28 b5 2f fd and decompress from there.
"""
from __future__ import annotations

import hashlib
import importlib.util
import struct

DB = r"<steam-lib>/steamapps/common/Football Manager 2024\data\database\db\2430\2430_fm"
UPSTREAM = r"<work-root>/fm24/scripts/modding_read_dbdat.py"
MAGIC = bytes.fromhex("28b52ffd")


def _upstream():
    spec = importlib.util.spec_from_file_location("oldread", UPSTREAM)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_member(archive: str, tid: int, sha_expect: str | None = None) -> bytes:
    old = _upstream()
    path, data, layout = old._entries(DB, archive)
    entry = None
    for e in layout["entries"]:
        if old._table_id(e.get("path", "")) == tid and e["path"].endswith(f"table_{tid}.dat"):
            entry = e
            break
    if entry is None:
        raise SystemExit(f"table_{tid} not found in {archive}")
    base = layout["data_base"]
    start = base + entry["offset"]
    win = data[start:start + 64]
    idx = win.find(MAGIC)
    if idx < 0:
        raise SystemExit(f"no zstd magic within 64B of offset for {archive}:{entry['path']}")
    fstart = start + idx
    raw = old._stream_decompress(data[fstart:fstart + entry["packed_size"] - idx + 16],
                                 min(old.MAX_ENTRY_SIZE, entry["size"]))
    if len(raw) != entry["size"]:
        raise SystemExit(f"size mismatch {len(raw)} != {entry['size']}")
    sha = hashlib.sha256(raw).hexdigest()
    if sha_expect and sha != sha_expect:
        raise SystemExit(f"sha mismatch {sha} != {sha_expect}")
    return raw


def header(raw: bytes) -> dict:
    return {
        "magic": raw[:6].hex(),
        "tail": raw[6:8].hex(),
        "count": struct.unpack_from("<I", raw, 8)[0],
        "row_start": 14,
        "footer": raw[-8:].hex(),
    }
