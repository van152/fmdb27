"""Read-only FM24 resource-FMF reader for this installation's Zstd variant.

Not a reader for editor-data/tactic/save files sharing the .fmf extension.
All offsets, packed sizes, decoded lengths, directory end and extraction paths
are checked. No archive writer or game-directory mutations are provided.
"""
import argparse
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
sys.path.insert(0, str(ROOT / "tools/python"))
sys.stdout.reconfigure(encoding="utf-8")
import zstandard as zstd

MAGIC = bytes.fromhex("0201666d662e080000")

class DirectoryReader:
    def __init__(self, data):
        self.data, self.pos, self.entries = data, 0, []

    def take(self, n):
        if n < 0 or self.pos + n > len(self.data):
            raise ValueError("truncated directory")
        value = self.data[self.pos:self.pos+n]
        self.pos += n
        return value

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def string(self):
        length = self.u32()
        if length > 4096:
            raise ValueError("invalid directory string length")
        return self.take(length).decode("utf-8")

    def directory(self, parent=PurePosixPath(), depth=0):
        if depth > 40:
            raise ValueError("excessive directory nesting")
        folder = parent / self.string()
        count = self.u32()
        if count > 100000:
            raise ValueError("excessive file count")
        for _ in range(count):
            name, ext = self.string(), self.string()
            offset, packed, size, time1, time2 = struct.unpack("<5Q", self.take(40))
            self.entries.append({"path": str(folder / (name + ext)),
                                 "folder": str(folder), "name": name, "extension": ext,
                                 "offset": offset, "packed_size": packed, "size": size,
                                 "time_fields": [time1, time2]})
        count = self.u32()
        if count > 100000:
            raise ValueError("excessive folder count")
        for _ in range(count):
            self.directory(folder, depth+1)

def read_blocks(handle, start, packed, expected_size=None):
    handle.seek(start)
    end, parts = start + packed, []
    total = 0
    while handle.tell() < end:
        if end - handle.tell() < 4:
            raise ValueError("truncated block length")
        n = struct.unpack("<I", handle.read(4))[0]
        if n > end - handle.tell():
            raise ValueError("compressed block exceeds entry")
        data = handle.read(n)
        size = zstd.frame_content_size(data)
        if size > 64 * 1024 * 1024:
            raise ValueError("unsupported/oversized decoded block")
        raw = zstd.ZstdDecompressor().decompress(data)
        if len(raw) != size:
            raise ValueError("decoded block size mismatch")
        parts.append(raw)
        total += len(raw)
        if total > 256 * 1024 * 1024:
            raise ValueError("entry exceeds research size limit")
    result = b"".join(parts)
    if expected_size is not None and len(result) != expected_size:
        raise ValueError("decoded entry size mismatch")
    return result

def inspect(path, extract=False):
    length = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(26)
        if header[:9] != MAGIC:
            raise ValueError("unsupported FMF signature/compression variant")
        toc, base = [9 + n for n in struct.unpack_from("<2Q", header, 9)]
        if not (26 <= base <= toc < length):
            raise ValueError("header offsets outside file")
        f.seek(toc)
        if f.read(9) != MAGIC:
            raise ValueError("missing secondary directory header")
        directory = read_blocks(f, toc+9, length-toc-9)
        reader = DirectoryReader(directory)
        reader.directory()
        if reader.pos != len(directory):
            raise ValueError(f"unparsed directory bytes: {len(directory)-reader.pos}")
        for entry in reader.entries:
            if base + entry["offset"] + entry["packed_size"] > toc:
                raise ValueError("entry exceeds data region")
            if extract:
                raw = read_blocks(f, base+entry["offset"], entry["packed_size"], entry["size"])
                destination = (ROOT / "resources_modding" / path.stem / entry["path"]).resolve()
                allowed = (ROOT / "resources_modding").resolve()
                if not destination.is_relative_to(allowed):
                    raise ValueError("unsafe archive path")
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(raw)
                entry["output"] = str(destination.relative_to(ROOT))
                entry["sha256"] = hashlib.sha256(raw).hexdigest()
    return {"archive": str(path.relative_to(GAME)), "file_size": length,
            "data_base": base, "toc_offset": toc, "directory_size": len(directory),
            "entry_count": len(reader.entries), "extracted": extract,
            "extensions": dict(collections.Counter(PurePosixPath(e["path"]).suffix for e in reader.entries)),
            "entries": reader.entries}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-small", action="store_true", help="extract archives <= 8 MiB into workspace only")
    args = parser.parse_args()
    results = []
    for path in sorted((GAME / "data").rglob("*.fmf")):
        try:
            result = inspect(path, args.extract_small and path.stat().st_size <= 8*1024*1024)
            print(json.dumps({k: v for k, v in result.items() if k != "entries"}, ensure_ascii=False))
        except Exception as exc:
            result = {"archive": str(path.relative_to(GAME)), "error": str(exc)}
            print(json.dumps(result))
        results.append(result)
    (ROOT / "reports/modding_resource_index.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
