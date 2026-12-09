#!/usr/bin/env python3
"""Extract members from FM24 FMF archives to scratch files for text inspection.

Read-only on the game install; writes only under scratch/.
Usage:
  py -V:3.12 -B scratch/task_ticket_probe/fmf_extract.py --list "<archive glob>"
  py -V:3.12 -B scratch/task_ticket_probe/fmf_extract.py --extract "<archive glob>" --member "<path>" --out FILE
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import fm24_config as cfg  # noqa: E402

cfg.ensure_vendor()
import zstandard as zstd  # noqa: E402
from t112_fm24_reader import _DirectoryReader  # noqa: E402

FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")


def read_layout(data: bytes) -> dict:
    start = 8 if data[:8] == bytes.fromhex("03017461642e") and data[8:17] == FMF_MAGIC else 0
    if data[start:start + 9] != FMF_MAGIC:
        raise ValueError("no embedded FMF signature")
    toc = start + 9 + struct.unpack_from("<Q", data, start + 9)[0]
    base = start + 9 + struct.unpack_from("<Q", data, start + 17)[0]
    if data[toc:toc + 9] != FMF_MAGIC:
        raise ValueError("missing secondary FMF header")
    window = data[toc + 9:toc + 9 + 64]
    z = window.find(ZSTD_MAGIC)
    if z < 0:
        raise ValueError("no zstd directory frame")
    obj = zstd.ZstdDecompressor().decompressobj()
    dir_bytes = obj.decompress(data[toc + 9 + z:])
    if not obj.eof:
        raise ValueError("directory frame not closed")
    reader = _DirectoryReader(dir_bytes)
    reader.directory()
    return dict(data_base=base, toc_offset=toc, entries=reader.entries)


def member_bytes(data: bytes, layout: dict, entry: dict) -> bytes:
    """Decompress all zstd frames of a member.

    Verified layout on properties.fmf: the member region starts with a u32
    length prefix, then zstd frame(s); consecutive frames are separated by a
    short non-zstd gap, so the next frame is located by searching forward for
    the zstd magic.
    """
    off = layout["data_base"] + entry["offset"]
    end = off + entry["packed_size"]
    dec = zstd.ZstdDecompressor()
    chunks: list[bytes] = []
    pos = off
    while pos < end:
        z = data.find(ZSTD_MAGIC, pos, end)
        if z < 0:
            break
        frame = dec.decompressobj()
        chunk = frame.decompress(data[z:end])
        chunks.append(chunk)
        consumed = len(data[z:end]) - len(frame.unused_data)
        if consumed <= 0:
            break
        pos = z + consumed
    return b"".join(chunks)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", dest="list_glob")
    ap.add_argument("--extract", dest="extract_glob")
    ap.add_argument("--member")
    ap.add_argument("--out")
    args = ap.parse_args()

    if args.list_glob:
        base = cfg.GAME_DIR / "data"
        for p in sorted(base.glob(args.list_glob)):
            try:
                data = p.read_bytes()
                lay = read_layout(data)
            except Exception as exc:
                print(f"{p.name}: ERROR {exc}")
                continue
            print(f"=== {p.name} ({len(lay['entries'])} members) ===")
            for e in lay["entries"]:
                print(f"  {e['path']}  size={e['size']}")
        return 0

    if args.extract_glob:
        if not args.member or not args.out:
            print("--extract requires --member and --out", file=sys.stderr)
            return 2
        base = cfg.GAME_DIR / "data"
        for p in sorted(base.glob(args.extract_glob)):
            data = p.read_bytes()
            lay = read_layout(data)
            for e in lay["entries"]:
                if e["path"] == args.member:
                    raw = member_bytes(data, lay, e)
                    Path(args.out).write_bytes(raw)
                    print(f"wrote {args.out} ({len(raw)} bytes) from {p.name}:{args.member}")
                    return 0
        print(f"member not found: {args.member}", file=sys.stderr)
        return 1

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
