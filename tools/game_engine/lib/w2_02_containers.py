"""W2-02 container toolkit: read/write the four FM27 `.dat` container families.

Pure stdlib + `zstandard`.  Never writes to the read-only game tree; callers only
ever hand these functions bytes and receive bytes back.

Container families covered
--------------------------
* FMF   (``server_db``, ``client_db``, ``lang_db``, ``lang_db_general``)
        12-byte ``tad.`` shell + FMF v8 header/TOC/directory tree + per-member
        Zstd frames.
* ZSTD  (``people_db``, ``basic_people_db``, ``pl_hist_index``,
        ``non_pl_hist_index``)
        12-byte ``tad.`` shell + a single Zstd frame.
* TADC  (``pl_hist_id``, ``pl_hist_dt``, ``non_pl_hist_id``, ``non_pl_hist_dt``)
        8-byte ``tadc`` shell + back-to-back Zstd frames + one trailing
        skippable seek-table frame (``0x184D2A5E`` / magic ``0x8F92EAB1``).
* SUMMARY (``summary.dat``)
        bespoke ``tad.`` shell carrying a record list delimited by
        ``FF FF FF FF 07``.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import zstandard

# ------------------------------------------------------------------ constants
DAT_MAGIC = b"\x03\x01tad."
TAD_SHELL = bytes.fromhex("03017461642ea00fa90e0900")        # 12 B
TADC_SHELL = {0x0001: bytes.fromhex("0301746164630100"),      # *_hist_id
              0x0003: bytes.fromhex("0301746164630300")}      # *_hist_dt
FMF_MAGIC = bytes.fromhex("0201666d662e080000")
ZSTD_MAGIC = bytes.fromhex("28b52ffd")
SKIP_MAGIC = 0x184D2A5E
SEEK_FOOTER_MAGIC = 0x8F92EAB1
SUMMARY_SEP = bytes.fromhex("ffffffff07")

# zstd frame shape of the shipped members: checksum present, no content-size.
ZSTD_LEVEL = 15


class ContainerError(ValueError):
    """Structural violation in a container (never swallowed)."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------ zstd helpers
def compress_frame(payload: bytes, level: int = ZSTD_LEVEL) -> bytes:
    """One Zstd frame: checksum on, no content-size field (streaming shape)."""
    cctx = zstandard.ZstdCompressor(level=level, write_checksum=True,
                                    write_content_size=False)
    return cctx.compress(payload)


def decompress_region(region: bytes) -> tuple[bytes, int]:
    """Inflate exactly one Zstd frame; return (data, bytes_consumed)."""
    dobj = zstandard.ZstdDecompressor().decompressobj()
    data = dobj.decompress(region)
    if not dobj.eof:
        raise ContainerError("truncated Zstd frame")
    consumed = len(region) - len(dobj.unused_data)
    if consumed <= 0:
        raise ContainerError("Zstd made no progress")
    return data, consumed


def iter_frames(payload: bytes) -> list[tuple[bytes, bytes]]:
    """Split a multi-frame Zstd stream into [(frame_bytes, frame_data), ...]."""
    out: list[tuple[bytes, bytes]] = []
    pos = 0
    while pos < len(payload):
        if payload[pos:pos + 4] != ZSTD_MAGIC:
            raise ContainerError(f"no Zstd magic at offset {pos}")
        data, consumed = decompress_region(payload[pos:])
        out.append((payload[pos:pos + consumed], data))
        pos += consumed
    return out


def zstd_frame_checksum(frame_data: bytes) -> int:
    """Low 32 bits of Zstd's XXH64 content checksum for `frame_data`."""
    wrapped = zstandard.ZstdCompressor(write_checksum=True).compress(frame_data)
    return int.from_bytes(wrapped[-4:], "little")


# ====================================================================
# FMF (server / client / lang)
# ====================================================================
class _DirReader:
    """FMF directory-tree reader (flat member list, absolute offsets)."""

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.members: list[dict] = []

    def _take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise ContainerError(f"truncated FMF directory at 0x{self.pos:x}")
        v = self.data[self.pos:self.pos + n]
        self.pos += n
        return v

    def u32(self) -> int:
        return struct.unpack("<I", self._take(4))[0]

    def string(self) -> str:
        n = self.u32()
        return self._take(n).decode("utf-8")

    def folder(self, parent: str = "", depth: int = 0) -> None:
        if depth > 32:
            raise ContainerError("FMF directory nesting exceeds 32")
        name = self.string()
        current = f"{parent}{name}/"
        for _ in range(self.u32()):
            fname, ext = self.string(), self.string()
            off, packed, size, t1, t2 = struct.unpack("<5Q", self._take(40))
            self.members.append({"path": current + fname + ext, "offset": off,
                                 "packed_size": packed, "size": size,
                                 "t1": t1, "t2": t2})
        for _ in range(self.u32()):
            self.folder(current, depth + 1)


def parse_directory_tree(data: bytes) -> tuple[dict, int]:
    """Parse the uncompressed FMF directory into a nested tree.

    node = {"name": str, "files": [file, ...], "subdirs": [node, ...]}
    file = {"name", "ext", "offset", "packed_size", "size", "t1", "t2"}
    """
    pos = 0

    def u32() -> int:
        nonlocal pos
        v = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        return v

    def string() -> str:
        nonlocal pos
        n = u32()
        v = data[pos:pos + n].decode("utf-8")
        pos += n
        return v

    def folder(parent: str, depth: int = 0) -> dict:
        nonlocal pos
        if depth > 32:
            raise ContainerError("FMF directory nesting exceeds 32")
        name = string()
        cur = f"{parent}{name}/"
        files = []
        for _ in range(u32()):
            fname, ext = string(), string()
            off, packed, size, t1, t2 = struct.unpack_from("<5Q", data, pos)
            pos += 40
            files.append({"name": fname, "ext": ext, "path": cur + fname + ext,
                          "offset": off, "packed_size": packed, "size": size,
                          "t1": t1, "t2": t2})
        subs = [folder(cur, depth + 1) for _ in range(u32())]
        return {"name": name, "files": files, "subdirs": subs}

    tree = folder("")
    return tree, pos


def serialize_directory_tree(node: dict) -> bytes:
    """Inverse of `parse_directory_tree`; the round trip is byte-exact."""
    out = bytearray()

    def emit_string(text: str) -> None:
        enc = text.encode("utf-8")
        out.extend(struct.pack("<I", len(enc)))
        out.extend(enc)

    def emit_folder(nd: dict) -> None:
        emit_string(nd["name"])
        out.extend(struct.pack("<I", len(nd["files"])))
        for f in nd["files"]:
            emit_string(f["name"])
            emit_string(f["ext"])
            out.extend(struct.pack("<5Q", f["offset"], f["packed_size"], f["size"],
                                   f["t1"], f["t2"]))
        out.extend(struct.pack("<I", len(nd["subdirs"])))
        for sub in nd["subdirs"]:
            emit_folder(sub)

    emit_folder(node)
    return bytes(out)


def flatten_files(node: dict):
    """Yield every file record of a directory tree in on-disk order."""
    for f in node["files"]:
        yield f
    for sub in node["subdirs"]:
        yield from flatten_files(sub)


class FmfArchive:
    """Read + rebuild one FMF `*_db.dat` archive."""

    def __init__(self, raw: bytes, name: str = "fmf"):
        self.name = name
        self.raw = raw
        if raw[:12] != TAD_SHELL:
            raise ContainerError(f"{name}: bad 12-byte tad. shell")
        if raw[12:21] != FMF_MAGIC:
            raise ContainerError(f"{name}: no FMF signature at offset 12")
        self.toc = 21 + struct.unpack_from("<Q", raw, 21)[0]
        self.base = 21 + struct.unpack_from("<Q", raw, 29)[0]
        if not (38 <= self.base <= self.toc < len(raw)):
            raise ContainerError(f"{name}: FMF offsets outside file")
        if raw[self.toc:self.toc + 9] != FMF_MAGIC:
            raise ContainerError(f"{name}: missing secondary FMF header")
        self.header_extra = raw[37:self.base]
        dir_raw = zstandard.ZstdDecompressor().decompressobj().decompress(raw[self.toc + 9:])
        self.dir_raw = dir_raw
        self.tree, consumed = parse_directory_tree(dir_raw)
        if consumed != len(dir_raw):
            raise ContainerError(f"{name}: {len(dir_raw) - consumed} unparsed directory bytes")
        self.members = list(flatten_files(self.tree))

    # -- member access ---------------------------------------------------
    def member_frame(self, member: dict) -> bytes:
        start = self.base + member["offset"]
        return self.raw[start:start + member["packed_size"]]

    def member_payload(self, member: dict) -> bytes:
        frames = iter_frames(self.member_frame(member))
        hits = [d for _fb, d in frames if len(d) == member["size"]]
        if len(hits) != 1:
            raise ContainerError(f"{self.name}:{member['path']}: "
                                 f"{len(hits)} size-matched frames")
        return hits[0]

    # -- rebuild ---------------------------------------------------------
    def build(self, replacements: dict[str, bytes] | None = None,
              copy_original_frames: bool = True,
              preserve_directory_frame: bool = True) -> tuple[bytes, dict]:
        """Re-emit the archive.

        `replacements` maps member path -> new *decompressed payload* bytes;
        those members get a freshly compressed frame, every other member keeps
        its on-disk frame byte-for-byte (`copy_original_frames`) so the rebuilt
        file is byte-identical to the original when nothing is replaced.

        `preserve_directory_frame` keeps the original compressed TOC frame
        whenever the re-serialized directory blob is byte-identical to the
        original (which it always is unless member sizes changed).
        """
        replacements = replacements or {}
        stats = {"recompressed": [], "copied": 0, "frames": []}
        body = bytearray()
        running = 0
        new_meta: dict[str, dict] = {}
        for m in self.members:
            if m["path"] in replacements:
                payload = replacements[m["path"]]
                frame = compress_frame(payload)
                packed, size = len(frame), len(payload)
                stats["recompressed"].append(m["path"])
            elif copy_original_frames:
                frame = self.member_frame(m)
                packed, size = m["packed_size"], m["size"]
                stats["copied"] += 1
            else:
                payload = self.member_payload(m)
                frame = compress_frame(payload)
                packed, size = len(frame), len(payload)
                stats["recompressed"].append(m["path"])
            if frame[:4] != ZSTD_MAGIC:
                raise ContainerError(f"{m['path']}: rebuilt frame lost Zstd magic")
            body.extend(frame)
            new_meta[m["path"]] = {"offset": running, "packed_size": packed,
                                   "size": size}
            stats["frames"].append({"path": m["path"], "offset": running,
                                    "packed_size": packed, "size": size})
            running += packed

        # Re-serialise a *copy* of the directory tree so the live `self.tree`
        # (whose offsets address the original file) is never mutated.
        import copy as _copy
        new_tree = _copy.deepcopy(self.tree)
        for f in flatten_files(new_tree):
            info = new_meta[f["path"]]
            f["offset"], f["packed_size"], f["size"] = (info["offset"],
                                                        info["packed_size"],
                                                        info["size"])
        dir_blob = serialize_directory_tree(new_tree)
        dir_frame = compress_frame(dir_blob)
        original_dir_frame = self.raw[self.toc + 9:]
        # With no replacements the re-serialized directory is byte-identical to
        # the original, so we keep the on-disk TOC frame and the whole rebuilt
        # file is byte-identical to the original (stage 1).  With replacements
        # the offsets/sizes legitimately change, so we ship the freshly
        # compressed directory and recompute the header's data-rel field so the
        # mutated member sizes are reflected (stage 2).
        directory_frame_preserved = (not replacements and preserve_directory_frame
                                     and dir_blob == self.dir_raw)
        if directory_frame_preserved:
            dir_frame = original_dir_frame
        # FMF header fields are *relative to offset 21* (just past the primary
        # FMF magic): [21:29] = data_rel, [29:37] = base_rel(=17).  The member
        # data region runs from the 38-byte header to the secondary FMF magic,
        # so data_rel == running + base_rel (the original file confirms:
        # 68763535 == 68763518 + 17) and the TOC only moves by the member-data
        # delta.  base_rel itself is copied verbatim.
        new_data_rel = running + (self.base - 21)
        out = bytearray()
        out.extend(self.raw[:12])                       # tad. shell
        out.extend(FMF_MAGIC)
        out.extend(struct.pack("<Q", new_data_rel))     # [21:29] data_rel
        out.extend(struct.pack("<Q", self.base - 21))   # [29:37] base_rel (verbatim)
        out.extend(self.header_extra)
        if len(out) != self.base:
            raise ContainerError(f"{self.name}: rebuilt header {len(out)} != base {self.base}")
        out.extend(body)
        out.extend(FMF_MAGIC)
        out.extend(dir_frame)
        if len(out) != self.base + running + 9 + len(dir_frame):
            raise ContainerError(f"{self.name}: rebuilt size {len(out)} != "
                                 f"{self.base + running + 9 + len(dir_frame)}")
        stats.update(total_packed=running, dir_raw_bytes=len(dir_blob),
                     dir_packed_bytes=len(dir_frame),
                     directory_frame_preserved=directory_frame_preserved,
                     directory_frame_identical=dir_frame == original_dir_frame,
                     directory_blob_identical=dir_blob == self.dir_raw,
                     file_identical_to_original=(not replacements
                                                 and dir_frame == original_dir_frame))
        return bytes(out), stats


# ====================================================================
# ZSTD (people / basic_people / *_hist_index)
# ====================================================================
def zstd_decode(raw: bytes, name: str = "zstd") -> tuple[bytes, bytes]:
    """Split a 12-byte tad. shell + single Zstd frame into (shell, payload)."""
    if raw[:12] != TAD_SHELL:
        raise ContainerError(f"{name}: bad tad. shell {raw[:12].hex()}")
    if raw[12:16] != ZSTD_MAGIC:
        raise ContainerError(f"{name}: no Zstd frame at offset 12")
    dobj = zstandard.ZstdDecompressor().decompressobj()
    payload = dobj.decompress(raw[12:])
    if not dobj.eof or dobj.unused_data:
        raise ContainerError(f"{name}: Zstd stream not exactly one closed frame")
    return raw[:12], payload


def zstd_encode(shell: bytes, payload: bytes) -> bytes:
    """Rebuild a 12-byte tad. shell + single Zstd frame archive."""
    if len(shell) != 12:
        raise ContainerError("zstd shell must be 12 bytes")
    return shell + compress_frame(payload)


# ====================================================================
# TADC seekable (pl_hist_* / non_pl_hist_*)
# ====================================================================
def tadc_split(raw: bytes, name: str = "tadc") -> tuple[bytes, bytes]:
    """Split an 8-byte tadc shell from its seekable Zstd payload."""
    if raw[:6] != b"\x03\x01tadc":
        raise ContainerError(f"{name}: bad tadc prefix")
    shell = raw[:8]
    if shell not in set(TADC_SHELL.values()):
        raise ContainerError(f"{name}: unknown tadc tag {shell.hex()}")
    return shell, raw[8:]


def decode_seekable(payload: bytes) -> dict:
    """Inflate a seekable Zstd stream and verify it against its seek table."""
    data = bytearray()
    frames: list[bytes] = []
    frame_data: list[bytes] = []
    frame_info: list[dict] = []
    skips: list[dict] = []
    pos, n = 0, len(payload)
    while pos < n:
        magic = struct.unpack_from("<I", payload, pos)[0]
        if (magic & 0xFFFFFFF0) == (SKIP_MAGIC & 0xFFFFFFF0):
            size = struct.unpack_from("<I", payload, pos + 4)[0]
            body = payload[pos + 8:pos + 8 + size]
            if pos + 8 + size != n:
                raise ContainerError("skippable frame is not trailing")
            skips.append({"offset": pos, "magic": f"0x{magic:08x}", "size": size})
            pos += 8 + size
            break
        fdata, consumed = decompress_region(payload[pos:])
        frames.append(payload[pos:pos + consumed])
        frame_data.append(fdata)
        frame_info.append({"offset": pos, "compressed_size": consumed,
                           "decompressed_size": len(fdata)})
        data.extend(fdata)
        pos += consumed
    if len(skips) != 1:
        raise ContainerError(f"expected 1 trailing skippable frame, got {len(skips)}")
    body = payload[skips[0]["offset"] + 8:]
    if body[-4:] != struct.pack("<I", SEEK_FOOTER_MAGIC):
        raise ContainerError("bad seek-table footer magic")
    footer_off = len(body) - 9
    frame_count = struct.unpack_from("<I", body, footer_off)[0]
    table_off = footer_off - frame_count * 12
    if table_off < 0 or frame_count != len(frames):
        raise ContainerError(f"seek table entries {frame_count} != data frames {len(frames)}")
    checksum_ok = 0
    for i in range(frame_count):
        csize = struct.unpack_from("<I", body, table_off + i * 12)[0]
        dsize = struct.unpack_from("<H", body, table_off + i * 12 + 4)[0]
        if csize != frame_info[i]["compressed_size"]:
            raise ContainerError(f"frame {i}: compressed size mismatch")
        if dsize != frame_info[i]["decompressed_size"]:
            raise ContainerError(f"frame {i}: decompressed size mismatch")
        stored = int.from_bytes(body[table_off + i * 12 + 8:table_off + i * 12 + 12], "little")
        if stored == zstd_frame_checksum(frame_data[i]):
            checksum_ok += 1
    info = {"data_frames": frame_count, "skippable_frames": 1,
            "skippable_magic": skips[0]["magic"],
            "seek_table_entries": frame_count,
            "checksum_matches": checksum_ok,
            "frame0_decompressed": frame_info[0]["decompressed_size"] if frame_info else 0}
    return {"data": bytes(data), "frames": frames, "info": info}


def encode_seekable(frames: list[bytes], chunk_decomp: list[bytes] | None = None) -> bytes:
    """Rebuild a seekable Zstd payload from preserved (or fresh) frames.

    `frames` are the compressed frame bytes; `chunk_decomp[i]` is the
    decompressed content of frame i (needed to recompute the seek-table
    checksums).  When omitted, each frame is inflated to recover its content.
    """
    if chunk_decomp is None:
        chunk_decomp = [zstandard.ZstdDecompressor().decompress(f) for f in frames]
    if len(chunk_decomp) != len(frames):
        raise ContainerError("frame/content count mismatch")
    body = bytearray()
    for frame, content in zip(frames, chunk_decomp):
        checksum = zstd_frame_checksum(content)
        body.extend(struct.pack("<I", len(frame)))
        body.extend(struct.pack("<H", len(content)))
        body.extend(b"\x00\x00")
        body.extend(struct.pack("<I", checksum))
    body.extend(struct.pack("<II", len(frames), 0x80000000))
    body.extend(struct.pack("<I", SEEK_FOOTER_MAGIC))
    return b"".join(frames) + struct.pack("<II", SKIP_MAGIC, len(body)) + bytes(body)


def parse_seek_table_fast(payload: bytes) -> dict:
    """Map a seekable Zstd stream *without* inflating every frame.

    Walks the frames using the compressed/decompressed sizes recorded in the
    trailing seek table, so no re-compression is needed.  Returns the raw
    frame bytes, the trailing skippable frame and the stored checksums.
    """
    n = len(payload)
    if n < 17 or payload[-4:] != struct.pack("<I", SEEK_FOOTER_MAGIC):
        raise ContainerError("bad seek-table footer magic")
    frame_count = struct.unpack_from("<I", payload, n - 9)[0]
    body_len = frame_count * 12 + 9
    skip_pos = n - 8 - body_len
    if skip_pos < 0:
        raise ContainerError("bad seek-table frame count")
    skip_magic, skip_size = struct.unpack_from("<II", payload, skip_pos)
    if (skip_magic & 0xFFFFFFF0) != (SKIP_MAGIC & 0xFFFFFFF0) or skip_size != body_len:
        raise ContainerError(f"bad seek-table header at {skip_pos}")
    body = payload[skip_pos + 8:]
    footer_off = len(body) - 9
    table_off = footer_off - frame_count * 12
    if table_off < 0:
        raise ContainerError("bad seek-table frame count")
    entries = []
    for i in range(frame_count):
        csize = struct.unpack_from("<I", body, table_off + i * 12)[0]
        dsize = struct.unpack_from("<H", body, table_off + i * 12 + 4)[0]
        stored = int.from_bytes(body[table_off + i * 12 + 8:table_off + i * 12 + 12], "little")
        entries.append({"csize": csize, "dsize": dsize, "stored": stored})
    frames: list[bytes] = []
    pos = 0
    for e in entries:
        frames.append(payload[pos:pos + e["csize"]])
        if len(frames[-1]) != e["csize"] or frames[-1][:4] != ZSTD_MAGIC:
            raise ContainerError(f"frame at {pos} does not match seek table")
        pos += e["csize"]
    if pos != skip_pos:
        raise ContainerError("seek table sizes do not tile the data frames")
    return {"frames": frames, "entries": entries, "skip_pos": skip_pos,
            "body": body, "frame_count": frame_count}


def mutate_seekable_byte(payload: bytes, offset: int, new_value: int) -> dict:
    """Surgically flip one byte of a seekable Zstd payload.

    Only the *one* frame containing `offset` is inflated, patched and
    recompressed; every other frame is copied through byte-for-byte (its seek
    table entry, including the stored checksum, is reused verbatim).  The
    rebuilt stream therefore differs from the original in exactly one
    decompressed byte plus that single frame's compressed bytes and its seek
    table entry.
    """
    fast = parse_seek_table_fast(payload)
    frames, entries = list(fast["frames"]), list(fast["entries"])
    target = None
    covered = 0
    for i, e in enumerate(entries):
        if covered <= offset < covered + e["dsize"]:
            target = i
            break
        covered += e["dsize"]
    if target is None:
        raise ContainerError(f"offset {offset} outside seekable payload")
    content = bytearray(decompress_region(frames[target])[0])
    if len(content) != entries[target]["dsize"]:
        raise ContainerError("frame content size disagrees with seek table")
    rel = offset - covered
    content[rel] = new_value & 0xFF
    mutated_content = bytes(content)
    new_frame = compress_frame(mutated_content)
    # Rebuild: reuse every untouched frame and its stored seek entry verbatim.
    body = bytearray()
    for i, e in enumerate(entries):
        frame = new_frame if i == target else frames[i]
        csize = len(frame)
        dsize = e["dsize"]
        checksum = (zstd_frame_checksum(mutated_content) if i == target
                    else e["stored"])
        body.extend(struct.pack("<I", csize))
        body.extend(struct.pack("<H", dsize))
        body.extend(b"\x00\x00")
        body.extend(struct.pack("<I", checksum))
    body.extend(struct.pack("<II", len(frames), 0x80000000))
    body.extend(struct.pack("<I", SEEK_FOOTER_MAGIC))
    rebuilt = b"".join(frames[:target]) + new_frame + b"".join(frames[target + 1:])
    rebuilt += struct.pack("<II", SKIP_MAGIC, len(body)) + bytes(body)
    # Reconstruct the full decompressed content.  Frames other than the target
    # are byte-identical to the original, so inflate them once (cheap relative
    # to re-compression) and splice in the already-patched target content.
    dctx = zstandard.ZstdDecompressor()
    data = b"".join([mutated_content if i == target
                     else decompress_region(f)[0]
                     for i, f in enumerate(frames)])
    return {
        "payload": rebuilt,
        "frame_index": target,
        "frames_total": len(frames),
        "original_frame": frames[target],
        "mutated_frame": new_frame,
        "mutated_content": mutated_content,
        "data": data,
    }


def decode_seekable_fast(payload: bytes) -> dict:
    """Inflate + verify a seekable Zstd stream using its seek table.

    `decode_seekable` discovers frame boundaries by feeding the whole remaining
    tail to ``decompressobj`` per frame, which is pathological for the ~61k
    4 KiB frames of ``*_hist_dt.dat``.  Here the seek table supplies every
    frame's exact compressed/decompressed size up front, so each frame is
    sliced and inflated in isolation, and the stored XXH64 checksum is checked
    against the inflated content.
    """
    fast = parse_seek_table_fast(payload)
    frames, entries = fast["frames"], fast["entries"]
    data = bytearray()
    frame_data: list[bytes] = []
    checksum_ok = 0
    for frame, entry in zip(frames, entries):
        content = decompress_region(frame)[0]
        if len(content) != entry["dsize"]:
            raise ContainerError(f"frame content size {len(content)} != "
                                 f"seek table {entry['dsize']}")
        frame_data.append(content)
        data.extend(content)
        if entry["stored"] == zstd_frame_checksum(content):
            checksum_ok += 1
    info = {"data_frames": len(frames), "skippable_frames": 1,
            "skippable_magic": f"0x{SKIP_MAGIC:08x}",
            "seek_table_entries": len(entries),
            "checksum_matches": checksum_ok,
            "frame0_decompressed": entries[0]["dsize"] if entries else 0}
    return {"data": bytes(data), "frames": frames, "info": info,
            "frame_data": frame_data}


def build_seek_table(frames: list[bytes], chunk_decomp: list[bytes]) -> bytes:
    """Build only the trailing skippable seek-table frame."""
    body = bytearray()
    for frame, content in zip(frames, chunk_decomp):
        checksum = zstd_frame_checksum(content)
        body.extend(struct.pack("<I", len(frame)))
        body.extend(struct.pack("<H", len(content)))
        body.extend(b"\x00\x00")
        body.extend(struct.pack("<I", checksum))
    body.extend(struct.pack("<II", len(frames), 0x80000000))
    body.extend(struct.pack("<I", SEEK_FOOTER_MAGIC))
    return struct.pack("<II", SKIP_MAGIC, len(body)) + bytes(body)


def rebuild_chunked(content: bytes, chunk: int = 4096) -> tuple[bytes, list[bytes]]:
    """Deterministically re-chunk `content` into `chunk`-sized Zstd frames.

    Returns (seekable_payload, [decompressed chunk, ...]) with the seek table
    fully recomputed.
    """
    frames: list[bytes] = []
    chunks: list[bytes] = []
    for i in range(0, len(content), chunk):
        c = content[i:i + chunk]
        frames.append(compress_frame(c))
        chunks.append(c)
    return encode_seekable(frames, chunks), chunks


# ====================================================================
# SUMMARY (summary.dat)
# ====================================================================
def summary_split(raw: bytes) -> dict:
    """Split summary.dat into its header and its `FF FF FF FF 07` delimited
    record segments (the trailing segment carries the file footer).

    The summary shell reuses the `tad.` prefix but carries its own version
    (0x0003) and flags rather than the DB-version envelope, so only the 6-byte
    magic is enforced here.
    """
    if raw[:6] != DAT_MAGIC:
        raise ContainerError(f"summary: bad tad. magic {raw[:6].hex()}")
    positions: list[int] = []
    pos = 0
    while True:
        j = raw.find(SUMMARY_SEP, pos)
        if j < 0:
            break
        positions.append(j)
        pos = j + 1
    if not positions:
        raise ContainerError("summary: no record separator found")
    bounds = [positions[0]] + positions + [len(raw)]
    header = raw[:positions[0]]
    segments = [raw[bounds[k]:bounds[k + 1]] for k in range(1, len(bounds) - 1)]
    ids = []
    for seg in segments:
        if len(seg) < 9:
            raise ContainerError("summary: record segment shorter than 9 bytes")
        ids.append(struct.unpack_from("<I", seg, 5)[0])
    return {"header": header, "segments": segments, "ids": ids,
            "count": len(segments)}


def summary_join(parts: dict) -> bytes:
    """Re-emit summary.dat from its header and record segments."""
    return parts["header"] + b"".join(parts["segments"])
