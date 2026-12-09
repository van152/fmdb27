#!/usr/bin/env python3
"""Rename the archive member inside an afe-v8 .fmf without changing any content.

w4_04's to-fmf copies a template archive whose member name is the template's
stem.  FM27 matches the .dbc member name to the patch name, so a GNCL patch
must carry a GNCL member.  This script patches the 9-byte-magic-delimited TOC:
decompress -> replace the name bytes -> recompress -> rebuild offsets.

Usage: rename_fmf_member.py IN.fmf OUT.fmf OLD_NAME NEW_NAME
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import w4_01_fmf_codec as w  # noqa: E402


def main() -> None:
    src, dst, old, new = sys.argv[1:5]
    raw = Path(src).read_bytes()
    old_b, new_b = old.encode('utf-8'), new.encode('utf-8')

    # Locate the TOC via the 9-byte magic trailer before the directory tree.
    # Layout: [8-byte prefix][MAGIC][u64 toc_end][u64 body_base][body]...[MAGIC][toc_frame]
    magic = w.MAGIC
    assert raw[0:8] == b'\x02\x01afe.\x08\x00', 'unexpected outer header'
    pos = raw.rfind(magic)
    assert pos > 0, 'inner magic not found'
    toc_pos = pos
    toc, base = (9 + x for x in struct.unpack_from('<QQ', raw, 9))
    assert toc == toc_pos, f'toc mismatch: computed {toc}, found {toc_pos}'

    frame = raw[toc + len(magic):]
    tree, kind = w.inflate(frame)
    assert tree.count(old_b) >= 1, f'member name {old!r} not found in TOC'
    new_tree = tree.replace(old_b, new_b)

    new_frame = w.compress(new_tree, kind)
    # The body and its base offset are unchanged; only the TOC frame length
    # changes, so the first u64 (end-of-body = new toc position) must be updated.
    # raw[:9] = 8-byte outer header + first byte of the u64 pair.
    new_toc = base + (toc - base)  # body extent is unchanged
    header = raw[:9] + struct.pack('<Q', new_toc - 9)
    new_raw = header + raw[17:toc] + magic + new_frame
    Path(dst).write_bytes(new_raw)
    print(f'wrote {dst}: {len(raw)} -> {len(new_raw)} bytes, name {old!r} -> {new!r}')


if __name__ == '__main__':
    main()
