#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
W5-33 reconnaissance scanner for FM27 (game_plugin.dll) and FM24 (fm.exe).
Locates serialization block-headers, compression markers (fmf/tad/zstd/zlib),
version constants and entity 4CC tags via static byte scanning (L3 static).
Outputs a compact JSON manifest to the track root.
"""
import json, os, re, struct, sys
from collections import defaultdict
import os

BIN_FM27 = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"
BIN_FM24 = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "fm24" + "/" + "fm.exe"
OUT = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5" + "/" + "w5_33_fm27_fm24_editor_data_fmf_and_save_compression_schema" + "/" + "recon_manifest.json"

CHUNK = 1 << 22  # 4 MiB read chunks
OVERLAP = 64     # overlap so patterns crossing chunk boundary are caught

# Magics of interest (byte patterns -> label)
MAGICS = {
    b"fmf": "MAGIC_FMF",
    b"FMF": "MAGIC_FMF_UP",
    b"tad": "MAGIC_TAD",
    b"TAD": "MAGIC_TAD_UP",
    b"\x28\xb5\x2f\xfd": "MAGIC_ZSTD_FRAME",  # zstd frame magic little-endian
    b"\x78\x9c": "MAGIC_ZLIB_DEFAULT",
    b"\x78\x01": "MAGIC_ZLIB_FAST",
    b"\x78\xda": "MAGIC_ZLIB_BEST",
    b"\x04\x22\x4d\x18": "MAGIC_LZ4_FRAME",   # LZ4 frame magic LE
    b"\x2a\x2a\x2a\x2a": "MAGIC_FOUR_STAR",
    b"PK\x03\x04": "MAGIC_ZIP_LOCAL",
}

# Entity 4CC / tag strings to hunt (ASCII). Case-insensitive search.
TAGS = [
    "ACTUAL_PLAYER", "ACTUALPLAYER", "PLAYER",
    "CLUB", "COMPETITION", "CONTRACT", "TACTIC",
    "FMF", "DBC", "SAVE", "SAVEGAME", "SAVE_GAME",
    "EDITOR", "EDITOR_DATA", "ARCHIVE", "RESOURCE",
    "SERIAL", "SERIALIZATION", "VERSION", "HEADER",
    "BLOCK", "CHUNK", "COMPRESS", "COMPRESSION",
]

def read_all(path):
    size = os.path.getsize(path)
    return size

def scan_file(path, label):
    size = os.path.getsize(path)
    results = defaultdict(list)
    tag_re = {t: re.compile(re.escape(t.encode("ascii")), re.IGNORECASE) for t in TAGS}
    with open(path, "rb") as f:
        prev = b""
        off = 0
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            data = prev + chunk
            base = off - len(prev)
            # magic scans (case-sensitive exact bytes)
            for pat, lbl in MAGICS.items():
                for m in re.finditer(re.escape(pat), data):
                    results[lbl].append(base + m.start())
            # tag scans (case-insensitive ascii)
            for t, rx in tag_re.items():
                for m in rx.finditer(data):
                    results["TAG:" + t].append(base + m.start())
            prev = data[-OVERLAP:]
            off += len(chunk)
    return size, results

def ctx(path, off, radius=32):
    with open(path, "rb") as f:
        f.seek(max(0, off - radius))
        raw = f.read(2 * radius + 1)
    # position of target within raw
    target_pos = off - max(0, off - radius)
    head = raw[:target_pos]
    tail = raw[target_pos + 1:]
    def esc(b):
        return "".join(chr(c) if 32 <= c < 127 else "." for c in b)
    return esc(head), esc(tail)

def u32le_at(path, off):
    with open(path, "rb") as f:
        f.seek(off)
        b = f.read(4)
    if len(b) < 4:
        return None
    return struct.unpack("<I", b)[0]

def main():
    manifest = {"fm27": {}, "fm24": {}}
    for label, path in (("fm27", BIN_FM27), ("fm24", BIN_FM24)):
        size, results = scan_file(path, label)
        entry = {"size": size, "magics": {}, "tags": {}}
        # summarize magics (top hits with context)
        for lbl, hits in results.items():
            if lbl.startswith("MAGIC_"):
                entry["magics"][lbl] = {
                    "count": len(hits),
                    "first10": hits[:10],
                    "contexts": [ctx(path, h) for h in hits[:6]],
                }
        for lbl, hits in results.items():
            if lbl.startswith("TAG:"):
                if hits:  # only keep tags actually found
                    entry["tags"][lbl] = {
                        "count": len(hits),
                        "first10": hits[:10],
                        "contexts": [ctx(path, h) for h in hits[:6]],
                    }
        manifest[label] = entry

    # Also probe u32le version-like constants right after fmf/tad magic hits
    for label, path in (("fm27", BIN_FM27), ("fm24", BIN_FM24)):
        entry = manifest[label]
        probes = {}
        for mlbl in ("MAGIC_FMF", "MAGIC_TAD"):
            hits = entry["magics"].get(mlbl, {}).get("first10", [])
            vals = []
            for h in hits[:5]:
                v_after = u32le_at(path, h + 3)
                v_at = u32le_at(path, h)
                vals.append({"at": h, "u32_at": v_at, "u32_after_3": v_after})
            probes[mlbl] = vals
        entry["version_probes"] = probes

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(json.dumps({"out": OUT, "sizes": {k: v["size"] for k, v in manifest.items()}}, indent=1))

if __name__ == "__main__":
    main()
