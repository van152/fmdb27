#!/usr/bin/env python3
"""Read FM24 FMF archives whose TOC layout differs from the .dat variant.

The bare FMF files under data/game/ carry a u32 directory-frame length between
the secondary FMF header and the zstd directory frame; the .dat-wrapped
archives used by t112 do not. This probe locates the directory frame by
scanning for the zstd magic instead of assuming a fixed prefix, then walks the
members and extracts UTF-8 string runs.

Read-only. Evidence level: L3 (shipped game resource text, verbatim).
Outputs: scratch/task_ticket_probe/fmf_ticket_strings.json
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import fm24_config as cfg  # noqa: E402

cfg.ensure_vendor()
import zstandard as zstd  # noqa: E402
from t112_fm24_reader import _DirectoryReader  # noqa: E402

OUT = ROOT / "scratch" / "task_ticket_probe"
OUT.mkdir(parents=True, exist_ok=True)

FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
STR_RUN = re.compile(rb"[\x20-\x7e]{4,}")

KEYWORDS = {
    "ticket": re.compile(r"ticket", re.I),
    "attendance": re.compile(r"attendance|turnout|crowd|fan", re.I),
    "gate": re.compile(r"gate receipt|gate money|matchday|gate income", re.I),
    "price": re.compile(r"price|pricing|charge", re.I),
}
STRONG = re.compile(
    r"ticket price|ticketprices|ticket_prices|set ticket|price of ticket|"
    r"gate receipt|average attendance|match attendance|expected attendance|"
    r"season ticket|price limit|willingness to pay|price sensitivity|"
    r"attractiveness of|reputation.*attendance|attendance.*reputation|"
    r"ticket sales|turnout|gate income",
    re.I)


def classify(text: str) -> list[str]:
    return [name for name, rx in KEYWORDS.items() if rx.search(text)]


def read_layout(data: bytes) -> dict:
    """Locate the TOC and the member data base without assuming the .dat shape."""
    start = 8 if data[:8] == bytes.fromhex("03017461642e") and data[8:17] == FMF_MAGIC else 0
    if data[start:start + 9] != FMF_MAGIC:
        raise ValueError("no embedded FMF signature")
    toc = start + 9 + struct.unpack_from("<Q", data, start + 9)[0]
    base = start + 9 + struct.unpack_from("<Q", data, start + 17)[0]
    if data[toc:toc + 9] != FMF_MAGIC:
        raise ValueError("missing secondary FMF header")
    # The directory frame may be preceded by a u32 length; find the zstd magic
    # in the small window right after the secondary header.
    window = data[toc + 9:toc + 9 + 64]
    z = window.find(ZSTD_MAGIC)
    if z < 0:
        raise ValueError("no zstd directory frame after secondary header")
    d = zstd.ZstdDecompressor()
    obj = d.decompressobj()
    dir_bytes = obj.decompress(data[toc + 9 + z:])
    if not obj.eof:
        raise ValueError("FMF directory frame not closed")
    reader = _DirectoryReader(dir_bytes)
    reader.directory()
    if reader.pos != len(dir_bytes):
        raise ValueError(f"unparsed FMF directory bytes: {len(dir_bytes) - reader.pos}")
    return dict(data_base=base, toc_offset=toc, entries=reader.entries)


def scan(path: Path) -> tuple[list[dict], list[dict]]:
    data = path.read_bytes()
    layout = read_layout(data)
    dec = zstd.ZstdDecompressor()
    hits: list[dict] = []
    members: list[dict] = []
    for e in layout["entries"]:
        off = layout["data_base"] + e["offset"]
        # Member regions may carry a small header before the first zstd frame.
        z = data[off:off + 32].find(ZSTD_MAGIC)
        if z < 0:
            continue
        frame = dec.decompressobj()
        try:
            raw = frame.decompress(data[off + z:off + e["packed_size"]])
        except zstd.ZstdError:
            continue
        member_hits = 0
        for m in STR_RUN.finditer(raw):
            try:
                text = m.group().decode("utf-8")
            except UnicodeDecodeError:
                continue
            if not STRONG.search(text):
                continue
            member_hits += 1
            hits.append(dict(archive=str(path), member=e["path"],
                             member_size=e["size"], offset_in_member=m.start(),
                             text=text, families=classify(text)))
        if member_hits:
            members.append(dict(member=e["path"], size=e["size"], hits=member_hits))
    return hits, members


def main() -> int:
    game_dir = cfg.GAME_DIR / "data"
    targets = [p for p in [
        game_dir / "game" / n for n in
        ("hints.fmf", "panels.fmf", "classes.fmf", "properties.fmf",
         "templates.fmf", "menus.fmf", "configs.fmf", "actions.fmf",
         "settings.fmf", "tutorial.fmf", "ads.fmf")
    ] if p.exists()]
    targets += [p for p in [
        game_dir / "comp editor.fmf", game_dir / "resource archiver.fmf",
        game_dir / "fmgameextras.fmf"] if p.exists()]

    all_hits: list[dict] = []
    all_members: list[dict] = []
    errors: list[dict] = []
    for p in targets:
        try:
            h, m = scan(p)
        except Exception as exc:
            errors.append(dict(archive=str(p), error=f"{type(exc).__name__}: {exc}"))
            print(f"{p.name}: ERROR {type(exc).__name__}: {exc}")
            continue
        all_hits.extend(h)
        for mm in m:
            all_members.append(dict(archive=str(p), **mm))
        print(f"{p.name}: {len(h)} hits in {len(m)} members")

    result = dict(
        evidence_level="L3",
        source="FM24 shipped FMF game resources (read-only, never executed)",
        archives_scanned=[str(p) for p in targets],
        totals=dict(hits=len(all_hits), members_with_hits=len(all_members),
                    errors=len(errors)),
        errors=errors, members=all_members, hits=all_hits)
    (OUT / "fmf_ticket_strings.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"TOTAL hits={len(all_hits)} members_with_hits={len(all_members)} errors={len(errors)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
