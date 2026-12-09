"""Extract only .xml (and .txt/.cfg) members from the editor's remaining
resource roots (sitoolkit, shared, fmgameextras, simatchshared) using the
existing read-only FMF reader primitives.

Members are extracted to resources_modding/<stem>_xml/<in-pack path>.
"""
import struct
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
from modding_read_fmf import DirectoryReader, MAGIC, read_blocks  # noqa: E402

TARGETS = [
    GAME / "data" / "sitoolkit.fmf",
    GAME / "data" / "shared.fmf",
    GAME / "data" / "fmgameextras.fmf",
    GAME / "data" / "simatchshared.fmf",
]
TEXT_EXTS = {".xml", ".txt", ".cfg"}

def extract_text_members(path):
    length = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(26)
        if header[:9] != MAGIC:
            raise ValueError(f"unsupported FMF variant: {path.name}")
        toc, base = [9 + n for n in struct.unpack_from("<2Q", header, 9)]
        f.seek(toc)
        if f.read(9) != MAGIC:
            raise ValueError("missing secondary directory header")
        directory = read_blocks(f, toc + 9, length - toc - 9)
        reader = DirectoryReader(directory)
        reader.directory()
        if reader.pos != len(directory):
            raise ValueError("unparsed directory bytes")
        out_dir = ROOT / "resources_modding" / f"{path.stem}_xml"
        count = 0
        total = 0
        skipped = 0
        for entry in reader.entries:
            suffix = PurePosixPath(entry["path"]).suffix.lower()
            if suffix not in TEXT_EXTS:
                continue
            if base + entry["offset"] + entry["packed_size"] > toc:
                skipped += 1
                continue
            try:
                raw = read_blocks(f, base + entry["offset"], entry["packed_size"], entry["size"])
            except ValueError:
                skipped += 1
                continue
            if len(raw) > 4 * 1024 * 1024:
                continue
            destination = (out_dir / entry["path"]).resolve()
            allowed = out_dir.resolve()
            if not destination.is_relative_to(allowed):
                raise ValueError("unsafe archive path")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            count += 1
            total += len(raw)
    if skipped:
        print(f"  [warn] {path.name}: skipped {skipped} unreadable text members")
    return count, total

def main():
    for target in TARGETS:
        count, total = extract_text_members(target)
        print(f"[extract] {target.name}: {count} text members, {total:,} bytes -> {target.stem}_xml/")

if __name__ == "__main__":
    main()
