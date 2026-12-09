from __future__ import annotations

import struct
from pathlib import PurePosixPath


class DirectoryReader:
    """Read the nested fmf directory payload used by FM save containers."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.entries = []

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise ValueError("truncated directory")
        value = self.data[self.pos:self.pos + n]
        self.pos += n
        return value

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def string(self) -> str:
        length = self.u32()
        if length > 4096:
            raise ValueError("invalid directory string length")
        return self.take(length).decode("utf-8")

    def directory(self, parent: PurePosixPath = PurePosixPath(), depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("excessive directory nesting")
        folder = parent / self.string()
        count = self.u32()
        if count > 100000:
            raise ValueError("excessive file count")
        for _ in range(count):
            name, ext = self.string(), self.string()
            offset, packed, size, time1, time2 = struct.unpack("<5Q", self.take(40))
            self.entries.append({
                "path": str(folder / (name + ext)),
                "folder": str(folder),
                "name": name,
                "extension": ext,
                "offset": offset,
                "packed_size": packed,
                "size": size,
                "time_fields": [time1, time2],
            })
        child_count = self.u32()
        if child_count > 100000:
            raise ValueError("excessive folder count")
        for _ in range(child_count):
            self.directory(folder, depth + 1)