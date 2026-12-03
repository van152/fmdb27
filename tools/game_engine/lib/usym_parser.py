#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unity IL2CPP ``il2cpp.usym`` (magic ``sym-``, version 2) pure-Python parser.

Binary layout (verified byte-for-byte against the FM27 file, and cross-checked
against Unity's DebugSymbolReader.cpp description):

    Header (24 bytes, little endian)
        u32 magic        = 0x2D6D7973  ("sym-")
        u32 version      = 2
        u32 record_count
        u32 id_offset        -> string table byte offset (assembly debug id)
        u32 os_offset        -> string table byte offset (e.g. "Windows")
        u32 arch_offset      -> string table byte offset (e.g. "x64")

    record_count x SourceRecord (24 bytes, packed little endian)
        u64 address          RVA relative to the image base
        u32 method_index     index into global-metadata.dat method table
        u32 file_offset      byte offset into the string table (source file)
        u32 line             source line number
        u32 parent_index     parent record index for inlined frames, 0xFFFFFFFF = none

    string table (NUL-terminated strings, starts at 24 + 24 * record_count)
        Offsets in the header/records are byte offsets into this region.

The ``method_index`` field was cross-validated against global-metadata.dat v39:
record 0 (addr 0x1E29) has method_index 143619, whose metadata name is
``<ApplyAlternateStyle>b__0`` and whose source file is
``AlternateStyleContainerComponent.cs:52`` -- a consistent triple.

Records are stored in ``array`` objects (~90 MB for 3.6 M records) rather than
Python dicts; per-record dicts are materialised on demand.  No game executable
is launched; all reads are offline and read-only.
"""

from __future__ import annotations

import hashlib
import struct
from array import array
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

MAGIC = 0x2D6D7973  # "sym-" little endian
VERSION = 2
HEADER_SIZE = 24
RECORD_SIZE = 24
NO_INDEX = 0xFFFFFFFF
_RECORD = struct.Struct("<QIIII")
_HEADER = struct.Struct("<6I")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class USymParser:
    """Static reader for a ``sym-`` v2 Unity symbol file."""

    def __init__(self, path: Path | str, method_names: Optional[Sequence[str]] = None):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        (
            self.magic,
            self.version,
            self.record_count,
            self.id_offset,
            self.os_offset,
            self.arch_offset,
        ) = _HEADER.unpack_from(self.data, 0)
        if self.magic != MAGIC:
            raise ValueError(f"bad USYM magic: {self.magic:#010x}")
        if self.version != VERSION:
            raise ValueError(f"unexpected USYM version: {self.version}")
        self.strings_offset = HEADER_SIZE + self.record_count * RECORD_SIZE
        if self.strings_offset > len(self.data):
            raise ValueError("USYM record area exceeds file size")
        self.strings = self.data[self.strings_offset:]
        self._string_cache: Dict[int, str] = {}
        self.method_names: Optional[Sequence[str]] = None

        self.addresses = array("Q")
        self.method_indices = array("I")
        self.file_offsets = array("I")
        self.lines = array("I")
        self.parents = array("I")
        record_area = memoryview(self.data)[HEADER_SIZE : self.strings_offset]
        for addr, mi, fi, line, parent in _RECORD.iter_unpack(record_area):
            self.addresses.append(addr)
            self.method_indices.append(mi)
            self.file_offsets.append(fi)
            self.lines.append(line)
            self.parents.append(parent)
        if len(self.addresses) != self.record_count:
            raise ValueError("record count mismatch")

        if method_names is not None:
            self.attach_method_names(method_names)

    # ------------------------------------------------------------------ header
    def header(self) -> Dict[str, object]:
        return {
            "file": str(self.path),
            "size": len(self.data),
            "sha256": sha256(self.path),
            "magic": self.data[:4].decode("ascii"),
            "magic_value": f"0x{self.magic:08X}",
            "version": self.version,
            "record_count": self.record_count,
            "header_size": HEADER_SIZE,
            "record_size": RECORD_SIZE,
            "strings_offset": self.strings_offset,
            "strings_size": len(self.strings),
            "id": self.string(self.id_offset),
            "os": self.string(self.os_offset),
            "arch": self.string(self.arch_offset),
        }

    # ----------------------------------------------------------------- strings
    def string(self, offset: int) -> str:
        """Resolve a NUL-terminated string by byte offset into the string table."""
        if offset is None or offset < 0 or offset >= len(self.strings):
            return ""
        if offset in self._string_cache:
            return self._string_cache[offset]
        end = self.strings.find(b"\x00", offset)
        if end < 0:
            end = len(self.strings)
        value = self.strings[offset:end].decode("utf-8", "replace")
        self._string_cache[offset] = value
        return value

    def all_strings(self) -> List[Tuple[int, str]]:
        """Enumerate every NUL-terminated string with its table offset."""
        out: List[Tuple[int, str]] = []
        i = 0
        while i < len(self.strings):
            end = self.strings.find(b"\x00", i)
            if end < 0:
                end = len(self.strings)
            if end > i:
                out.append((i, self.strings[i:end].decode("utf-8", "replace")))
            i = end + 1
        return out

    # ----------------------------------------------------------------- records
    def attach_method_names(self, method_names: Sequence[str]) -> None:
        """Inject global-metadata.dat method names so records resolve symbols."""
        self.method_names = method_names

    def record(self, index: int) -> Dict[str, object]:
        """Materialise one record as a dictionary with resolved symbol/file."""
        mi_raw = self.method_indices[index]
        fi_raw = self.file_offsets[index]
        line_raw = self.lines[index]
        parent_raw = self.parents[index]
        mi = mi_raw if mi_raw != NO_INDEX else -1
        return {
            "index": index,
            "address": self.addresses[index],
            "method_index": mi,
            "symbol": (
                self.method_names[mi]
                if self.method_names is not None and 0 <= mi < len(self.method_names)
                else ""
            ),
            "file_offset": fi_raw if fi_raw != NO_INDEX else -1,
            "source_file": self.string(fi_raw) if fi_raw != NO_INDEX else "",
            "line": line_raw if line_raw != NO_INDEX else -1,
            "parent": parent_raw if parent_raw != NO_INDEX else -1,
        }

    def lookup(self, address: int) -> Optional[Dict[str, object]]:
        """Return the record whose address is <= *address* (binary search)."""
        if not self.addresses or address < self.addresses[0]:
            return None
        idx = bisect_left(self.addresses, address)
        if idx < len(self.addresses) and self.addresses[idx] == address:
            return self.record(idx)
        return self.record(idx - 1)

    def source_files(self) -> Counter:
        """Counter of distinct source-file paths (records with a valid file)."""
        counter: Counter = Counter()
        cache: Dict[int, str] = {}
        for fi in self.file_offsets:
            if fi == NO_INDEX:
                continue
            if fi not in cache:
                cache[fi] = self.string(fi)
            counter[cache[fi]] += 1
        return counter

    def source_tree(self, limit: int = 400) -> List[Dict[str, object]]:
        """Group source files by directory, with record counts and address ranges."""
        dirs: Dict[str, Dict[str, object]] = defaultdict(
            lambda: {"files": set(), "records": 0, "min_addr": None, "max_addr": None}
        )
        cache: Dict[int, str] = {}
        for i, fi in enumerate(self.file_offsets):
            if fi == NO_INDEX:
                continue
            if fi not in cache:
                cache[fi] = self.string(fi)
            path = cache[fi]
            if not path:
                continue
            norm = path.replace("\\", "/")
            key = norm.rsplit("/", 1)[0] if "/" in norm else norm
            entry = dirs[key]
            entry["files"].add(path)
            entry["records"] += 1
            addr = self.addresses[i]
            if entry["min_addr"] is None or addr < entry["min_addr"]:
                entry["min_addr"] = addr
            if entry["max_addr"] is None or addr > entry["max_addr"]:
                entry["max_addr"] = addr
        ordered = sorted(dirs.items(), key=lambda kv: -int(kv[1]["records"]))
        return [
            {
                "directory": k,
                "files": len(v["files"]),
                "records": v["records"],
                "min_address": v["min_addr"],
                "max_address": v["max_addr"],
            }
            for k, v in ordered[:limit]
        ]

    def method_index_distribution(self) -> Dict[str, object]:
        recs = len(self.addresses)
        mapped = sum(1 for mi in self.method_indices if mi != NO_INDEX)
        inlined = sum(1 for p in self.parents if p != NO_INDEX)
        with_line = sum(1 for ln in self.lines if ln != NO_INDEX)
        return {
            "records": recs,
            "mapped_to_method": mapped,
            "unmapped": recs - mapped,
            "inlined_with_parent": inlined,
            "with_source_line": with_line,
            "distinct_method_indices": len(set(self.method_indices)),
            "distinct_source_files": len({fi for fi in self.file_offsets if fi != NO_INDEX}),
            "min_address": self.addresses[0] if recs else None,
            "max_address": self.addresses[-1] if recs else None,
            "addresses_monotonic": all(
                self.addresses[i] <= self.addresses[i + 1] for i in range(recs - 1)
            ),
        }

    def namespace_stats(
        self,
        method_to_namespace: Dict[int, str],
        prefixes: Iterable[str] = ("FM.", "SI.", "SportsInteractive."),
    ) -> Dict[str, object]:
        """Aggregate records by the namespace owning their method index."""
        prefixes = tuple(prefixes)
        counts: Counter = Counter()
        ranges: Dict[str, List[int]] = defaultdict(lambda: [None, None])
        files: Dict[str, set] = defaultdict(set)
        methods: Dict[str, set] = defaultdict(set)
        cache: Dict[int, str] = {}
        for i, mi_raw in enumerate(self.method_indices):
            mi = mi_raw if mi_raw != NO_INDEX else -1
            raw_ns = method_to_namespace.get(mi)
            ns = raw_ns if raw_ns is not None else "<unmapped>"
            if ns != "<unmapped>" and not ns.startswith(prefixes):
                ns = "<other>"
            counts[ns] += 1
            methods[ns].add(mi)
            rng = ranges[ns]
            addr = self.addresses[i]
            if rng[0] is None or addr < rng[0]:
                rng[0] = addr
            if rng[1] is None or addr > rng[1]:
                rng[1] = addr
            fi = self.file_offsets[i]
            if fi != NO_INDEX:
                if fi not in cache:
                    cache[fi] = self.string(fi)
                if cache[fi]:
                    files[ns].add(cache[fi])
        entries = []
        for ns, count in counts.most_common():
            entries.append(
                {
                    "namespace": ns,
                    "records": count,
                    "distinct_methods": len(methods.get(ns, ())),
                    "source_files": len(files.get(ns, ())),
                    "min_address": ranges[ns][0],
                    "max_address": ranges[ns][1],
                }
            )
        return {"prefixes": list(prefixes), "namespaces": entries}
