"""Pure-Python UnityFS v8 and Unity SerializedFile (Unity 6.x/v22) helpers.

The module intentionally depends only on the Python standard library.  UnityFS
LZ4 blocks use the raw LZ4 block format (not an LZ4 frame).
"""
from __future__ import annotations

import hashlib
import lzma
import struct
from typing import Any, Iterable


class FormatError(ValueError):
    """Malformed or unsupported Unity binary structure."""


# Unity's stable common TypeTree strings. Offsets are byte offsets in the
# engine's shared string buffer, not indices into a Python array.
_COMMON_STRING_ITEMS = (
    (0, "AABB"), (5, "AnimationClip"), (19, "AnimationCurve"),
    (34, "AnimationState"), (49, "Array"), (55, "Base"),
    (60, "BitField"), (69, "bitset"), (76, "bool"), (81, "char"),
    (86, "ColorRGBA"), (96, "Component"), (106, "data"),
    (111, "deque"), (117, "double"), (124, "dynamic_array"),
    (138, "FastPropertyName"), (155, "first"), (161, "float"),
    (167, "Font"), (172, "GameObject"), (183, "Generic Mono"),
    (196, "GradientNEW"), (208, "GUID"), (213, "GUIStyle"),
    (222, "int"), (226, "list"), (231, "long long"), (241, "map"),
    (245, "Matrix4x4f"), (256, "MdFour"), (263, "MonoBehaviour"),
    (277, "MonoScript"), (288, "m_ByteSize"), (299, "m_Curve"),
    (307, "m_EditorClassIdentifier"), (331, "m_EditorHideFlags"),
    (349, "m_Enabled"), (359, "m_ExtensionPtr"), (374, "m_GameObject"),
    (387, "m_Index"), (395, "m_IsArray"), (405, "m_IsStatic"),
    (416, "m_MetaFlag"), (427, "m_Name"), (434, "m_ObjectHideFlags"),
    (452, "m_PrefabInternal"), (469, "m_PrefabParentObject"),
    (490, "m_Script"), (499, "m_StaticEditorFlags"), (519, "m_Type"),
    (526, "m_Version"), (536, "Object"), (543, "pair"),
    (548, "PPtr<Component>"), (564, "PPtr<GameObject>"),
    (581, "PPtr<Material>"), (596, "PPtr<MonoBehaviour>"),
    (616, "PPtr<MonoScript>"), (633, "PPtr<Object>"),
    (646, "PPtr<Prefab>"), (659, "PPtr<Sprite>"),
    (672, "PPtr<TextAsset>"), (688, "PPtr<Texture>"),
    (702, "PPtr<Texture2D>"), (718, "PPtr<Transform>"),
    (734, "Prefab"), (741, "Quaternionf"), (753, "Rectf"),
    (759, "RectInt"), (767, "RectOffset"), (778, "second"),
    (785, "set"), (789, "short"), (795, "size"), (800, "SInt16"),
    (807, "SInt32"), (814, "SInt64"), (821, "SInt8"),
    (827, "staticvector"), (840, "string"), (847, "TextAsset"),
    (857, "TextMesh"), (866, "Texture"), (874, "Texture2D"),
    (884, "Transform"), (894, "TypelessData"), (907, "UInt16"),
    (914, "UInt32"), (921, "UInt64"), (928, "UInt8"),
    (934, "unsigned int"), (947, "unsigned long long"),
    (966, "unsigned short"), (981, "vector"), (988, "Vector2f"),
    (997, "Vector3f"), (1006, "Vector4f"),
    (1015, "m_ScriptingClassIdentifier"), (1042, "Gradient"),
    (1051, "Type*"), (1057, "int2_storage"), (1070, "int3_storage"),
    (1083, "BoundsInt"), (1093, "m_CorrespondingSourceObject"),
    (1121, "m_PrefabInstance"), (1138, "m_PrefabAsset"),
    (1152, "FileSize"), (1161, "Hash128"),
    (1169, "RenderingLayerMask"), (1188, "fixed_array"),
    (1200, "EntityId"), (1209, "LoadableObjectId"),
    (1226, "LoadableSceneId"),
)
COMMON_STRINGS = dict(_COMMON_STRING_ITEMS)


def _need(data: bytes | bytearray | memoryview, pos: int, size: int, what: str) -> None:
    if pos < 0 or size < 0 or pos + size > len(data):
        raise FormatError(f"truncated {what} at 0x{pos:x} (need {size}, have {max(0, len(data)-pos)})")


def _u16(data: bytes, pos: int, endian: str = ">") -> int:
    _need(data, pos, 2, "u16")
    return struct.unpack_from(endian + "H", data, pos)[0]


def _u32(data: bytes, pos: int, endian: str = ">") -> int:
    _need(data, pos, 4, "u32")
    return struct.unpack_from(endian + "I", data, pos)[0]


def _u64(data: bytes, pos: int, endian: str = ">") -> int:
    _need(data, pos, 8, "u64")
    return struct.unpack_from(endian + "Q", data, pos)[0]


def _read_cstr(data: bytes, pos: int, limit: int | None = None) -> tuple[str, int]:
    stop = len(data) if limit is None else min(limit, len(data))
    end = data.find(b"\0", pos, stop)
    if end < 0:
        raise FormatError(f"unterminated C string at 0x{pos:x}")
    return data[pos:end].decode("utf-8", "replace"), end + 1


def align(value: int, boundary: int) -> int:
    return (value + boundary - 1) & ~(boundary - 1)


def lz4_decompress_block(src: bytes, expected_size: int | None = None) -> bytes:
    """Decode one raw LZ4 block, including overlapping match copies."""
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        literal_len = token >> 4
        if literal_len == 15:
            while True:
                if i >= n:
                    raise FormatError("LZ4 literal length is truncated")
                x = src[i]
                i += 1
                literal_len += x
                if x != 255:
                    break
        if i + literal_len > n:
            raise FormatError("LZ4 literals exceed compressed block")
        out.extend(src[i:i + literal_len])
        i += literal_len
        if i == n:
            break
        if i + 2 > n:
            raise FormatError("LZ4 match offset is truncated")
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0 or offset > len(out):
            raise FormatError(f"invalid LZ4 back-reference {offset} at 0x{i:x}")
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while True:
                if i >= n:
                    raise FormatError("LZ4 match length is truncated")
                x = src[i]
                i += 1
                match_len += x
                if x != 255:
                    break
        start = len(out) - offset
        for j in range(match_len):
            out.append(out[start + j])
        if expected_size is not None and len(out) > expected_size:
            raise FormatError("LZ4 output exceeds declared size")
    if expected_size is not None and len(out) != expected_size:
        raise FormatError(f"LZ4 output size {len(out)} != expected {expected_size}")
    return bytes(out)


def _write_lz4_len(out: bytearray, n: int) -> None:
    while n >= 255:
        out.append(255)
        n -= 255
    out.append(n)


def lz4_compress_block(src: bytes) -> bytes:
    """Greedy raw-block LZ4 encoder; emits valid LZ4 (not an LZ4 frame)."""
    n = len(src)
    if n == 0:
        return b"\x00"
    out = bytearray()
    table: dict[bytes, int] = {}
    anchor = 0
    i = 0
    # Keep five trailing bytes available as literals, as required by the LZ4
    # block format's conservative final-sequence rule.
    match_limit = max(0, n - 12)
    while i <= match_limit and i + 4 <= n:
        key = src[i:i + 4]
        ref = table.get(key)
        table[key] = i
        if ref is None or i - ref > 65535:
            i += 1
            continue
        match_len = 4
        max_len = n - 5 - i
        while match_len < max_len and src[ref + match_len] == src[i + match_len]:
            match_len += 1
        if match_len < 4:
            i += 1
            continue
        literal_len = i - anchor
        ml = match_len - 4
        token_pos = len(out)
        out.append((min(literal_len, 15) << 4) | min(ml, 15))
        if literal_len >= 15:
            _write_lz4_len(out, literal_len - 15)
        out.extend(src[anchor:i])
        offset = i - ref
        out.extend((offset & 0xFF, offset >> 8))
        if ml >= 15:
            _write_lz4_len(out, ml - 15)
        end = i + match_len
        # Populate intermediate positions so later matches can use them.
        p = i + 1
        while p < end and p + 4 <= n:
            table[src[p:p + 4]] = p
            p += 1
        i = end
        anchor = end
    literal_len = n - anchor
    out.append(min(literal_len, 15) << 4)
    if literal_len >= 15:
        _write_lz4_len(out, literal_len - 15)
    out.extend(src[anchor:])
    return bytes(out)


def _decompress(data: bytes, expected: int, compression: int) -> bytes:
    if compression == 0:
        if len(data) != expected:
            raise FormatError(f"raw block size {len(data)} != {expected}")
        return data
    if compression in (2, 3):
        return lz4_decompress_block(data, expected)
    if compression == 1:
        for fmt in (lzma.FORMAT_AUTO, lzma.FORMAT_ALONE):
            try:
                out = lzma.decompress(data, format=fmt)
                if len(out) == expected:
                    return out
            except (lzma.LZMAError, EOFError):
                pass
        raise FormatError("cannot decode UnityFS LZMA block")
    raise FormatError(f"unsupported UnityFS compression type {compression}")


def _compress(data: bytes, compression: int) -> bytes:
    if compression == 0:
        return data
    if compression in (2, 3):
        return lz4_compress_block(data)
    if compression == 1:
        return lzma.compress(data, format=lzma.FORMAT_ALONE)
    raise FormatError(f"unsupported UnityFS compression type {compression}")


def _parse_blocks_info(info: bytes) -> dict[str, Any]:
    if len(info) < 24:
        raise FormatError("UnityFS blocksInfo shorter than 24 bytes")
    block_hash = info[:16]
    p = 16
    block_count = _u32(info, p); p += 4
    if block_count > 1_000_000:
        raise FormatError(f"implausible UnityFS block count {block_count}")
    blocks = []
    for _ in range(block_count):
        if p + 10 > len(info):
            raise FormatError("truncated UnityFS block record")
        unpacked, packed = struct.unpack_from(">II", info, p)
        flags = _u16(info, p + 8)
        blocks.append({"uncompressed_size": unpacked, "compressed_size": packed, "flags": flags})
        p += 10
    if p + 4 > len(info):
        raise FormatError("truncated UnityFS directory count")
    directory_count = _u32(info, p); p += 4
    if directory_count > 1_000_000:
        raise FormatError(f"implausible UnityFS directory count {directory_count}")
    directories = []
    for _ in range(directory_count):
        if p + 20 > len(info):
            raise FormatError("truncated UnityFS directory entry")
        offset, size, flags = struct.unpack_from(">QQI", info, p)
        p += 20
        name, p = _read_cstr(info, p)
        directories.append({"offset": offset, "size": size, "flags": flags, "name": name})
    if p != len(info):
        raise FormatError(f"blocksInfo has {len(info)-p} trailing bytes")
    return {"block_hash": block_hash, "blocks": blocks, "directories": directories}


def parse_unityfs(data: bytes, *, decode_blocks: bool = True) -> dict[str, Any]:
    """Parse a UnityFS bundle and optionally materialize its concatenated data."""
    if data[:8] != b"UnityFS\0":
        raise FormatError(f"invalid UnityFS signature {data[:8]!r}")
    if len(data) < 32:
        raise FormatError("truncated UnityFS header")
    fmt = _u32(data, 8)
    if fmt < 6 or fmt > 8:
        raise FormatError(f"unsupported UnityFS format version {fmt}")
    unity_version, p = _read_cstr(data, 12)
    target_version, p = _read_cstr(data, p)
    if p + 20 > len(data):
        raise FormatError("truncated UnityFS size/flags fields")
    file_size, info_comp_size, info_uncomp_size, flags = struct.unpack_from(">QIII", data, p)
    header_end = p + 20
    if file_size not in (0, len(data)):
        raise FormatError(f"UnityFS fileSize {file_size} != actual {len(data)}")
    info_at_end = bool(flags & 0x80)
    header_aligned = align(header_end, 16) if fmt >= 7 else header_end
    if info_at_end:
        info_offset = len(data) - info_comp_size
        if info_offset < header_end:
            raise FormatError("blocksInfo-at-end overlaps UnityFS header")
        data_offset = header_aligned
    else:
        info_offset = header_aligned
        info_end = info_offset + info_comp_size
        data_offset = align(info_end, 16) if flags & 0x200 else info_end
    if info_offset + info_comp_size > len(data):
        raise FormatError("blocksInfo extends beyond bundle")
    comp_type = flags & 0x3F
    info_raw = _decompress(data[info_offset:info_offset + info_comp_size], info_uncomp_size, comp_type)
    directory = _parse_blocks_info(info_raw)
    blocks = directory["blocks"]
    packed_total = sum(b["compressed_size"] for b in blocks)
    raw_total = sum(b["uncompressed_size"] for b in blocks)
    data_end = data_offset + packed_total
    if info_at_end:
        if data_end > info_offset:
            raise FormatError("UnityFS blocks overlap trailing blocksInfo")
    elif data_end > len(data):
        raise FormatError("UnityFS data blocks extend beyond bundle")
    stream = bytearray()
    p = data_offset
    block_contents = []
    for block in blocks:
        end = p + block["compressed_size"]
        if end > (info_offset if info_at_end else len(data)):
            raise FormatError("truncated UnityFS data block")
        raw = _decompress(data[p:end], block["uncompressed_size"], block["flags"] & 0x3F)
        block_contents.append(raw)
        if decode_blocks:
            stream.extend(raw)
        p = end
    if decode_blocks and len(stream) != raw_total:
        raise FormatError(f"data stream size {len(stream)} != {raw_total}")
    for entry in directory["directories"]:
        if entry["offset"] + entry["size"] > raw_total:
            raise FormatError(f"directory entry out of data stream bounds: {entry['name']}")
    return {
        "format_version": fmt, "unity_version": unity_version,
        "target_version": target_version, "file_size": len(data),
        "header_end": header_end, "info_offset": info_offset,
        "info_compressed_size": info_comp_size,
        "info_uncompressed_size": info_uncomp_size, "flags": flags,
        "compression_type": comp_type, "info_at_end": info_at_end,
        "block_hash": directory["block_hash"], "blocks": blocks,
        "directories": directory["directories"],
        "data_offset": data_offset, "data_size": raw_total,
        "data_stream": bytes(stream) if decode_blocks else None,
        "block_contents": block_contents if decode_blocks else None,
        "trailing_size": (info_offset - data_end) if info_at_end else len(data) - data_end,
    }


def extract_cab(bundle: dict[str, Any], name: str | None = None) -> tuple[str, bytes]:
    if bundle.get("data_stream") is None:
        raise FormatError("bundle was parsed without data blocks")
    entries = bundle["directories"]
    entry = next((x for x in entries if name is None or x["name"] == name), None)
    if entry is None:
        raise KeyError(name)
    start = entry["offset"]
    return entry["name"], bundle["data_stream"][start:start + entry["size"]]


def _encode_blocks_info(block_hash: bytes, blocks: list[dict[str, Any]], directories: list[dict[str, Any]]) -> bytes:
    if len(block_hash) != 16:
        raise FormatError("UnityFS block hash must be 16 bytes")
    out = bytearray(block_hash)
    out.extend(struct.pack(">I", len(blocks)))
    for block in blocks:
        out.extend(struct.pack(">IIH", block["uncompressed_size"], block["compressed_size"], block["flags"]))
    out.extend(struct.pack(">I", len(directories)))
    for entry in directories:
        name = entry["name"].encode("utf-8")
        if b"\0" in name:
            raise FormatError("UnityFS directory name contains NUL")
        out.extend(struct.pack(">QQI", entry["offset"], entry["size"], entry["flags"]))
        out.extend(name + b"\0")
    return bytes(out)


def pack_unityfs(bundle: dict[str, Any], data_stream: bytes | None = None,
                 *, directories: list[dict[str, Any]] | None = None,
                 block_size: int | None = None) -> bytes:
    """Rebuild UnityFS using its original block boundaries and metadata."""
    original = bundle.get("data_stream")
    if data_stream is None:
        if original is None:
            raise FormatError("no data stream supplied")
        data_stream = original
    dirs = [dict(x) for x in (directories if directories is not None else bundle["directories"])]
    old_blocks = bundle["blocks"]
    if block_size is None and len(data_stream) == bundle["data_size"]:
        sizes = [x["uncompressed_size"] for x in old_blocks]
    else:
        chunk = block_size or (old_blocks[0]["uncompressed_size"] if old_blocks else max(1, len(data_stream)))
        sizes = [min(chunk, len(data_stream) - i) for i in range(0, len(data_stream), chunk)]
        if not sizes and data_stream == b"":
            sizes = []
    if sum(sizes) != len(data_stream):
        raise FormatError("new data stream length does not fit selected UnityFS block boundaries")
    packed_blocks = []
    new_block_records = []
    at = 0
    for i, size in enumerate(sizes):
        raw = data_stream[at:at + size]
        old_flags = old_blocks[i]["flags"] if i < len(old_blocks) else (bundle["compression_type"] & 0x3F)
        ctype = old_flags & 0x3F
        compressed = _compress(raw, ctype)
        new_block_records.append({"uncompressed_size": len(raw), "compressed_size": len(compressed), "flags": old_flags})
        packed_blocks.append(compressed)
        at += size
    flags = bundle["flags"]
    info_raw = _encode_blocks_info(bundle["block_hash"], new_block_records, dirs)
    info_comp = _compress(info_raw, flags & 0x3F)
    header = bytearray(b"UnityFS\0")
    header.extend(struct.pack(">I", bundle["format_version"]))
    for s in (bundle["unity_version"], bundle["target_version"]):
        header.extend(s.encode("utf-8") + b"\0")
    header.extend(b"\0" * 20)  # patched after layout calculation
    header_end = len(header)
    info_pos = align(header_end, 16) if bundle["format_version"] >= 7 else header_end
    if bundle.get("info_at_end"):
        data_pos = align(header_end, 16) if bundle["format_version"] >= 7 else header_end
        info_pos = data_pos + sum(map(len, packed_blocks))
        total_size = info_pos + len(info_comp)
    else:
        info_end = info_pos + len(info_comp)
        data_pos = align(info_end, 16) if flags & 0x200 else info_end
        total_size = data_pos + sum(map(len, packed_blocks))
    struct.pack_into(">QIII", header, header_end - 20, total_size, len(info_comp), len(info_raw), flags)
    out = bytearray(header)
    header_data_start = align(header_end, 16) if bundle["format_version"] >= 7 else header_end
    if len(out) < header_data_start:
        out.extend(b"\0" * (header_data_start - len(out)))
    if bundle.get("info_at_end"):
        out.extend(b"".join(packed_blocks))
        out.extend(info_comp)
    else:
        out.extend(info_comp)
        if len(out) < data_pos:
            out.extend(b"\0" * (data_pos - len(out)))
        out.extend(b"".join(packed_blocks))
    if len(out) != total_size:
        raise FormatError(f"internal repack size {len(out)} != expected {total_size}")
    return bytes(out)


class _Reader:
    def __init__(self, data: bytes, pos: int, endian: str, limit: int):
        self.data = data
        self.pos = pos
        self.endian = endian
        self.limit = min(limit, len(data))

    def take(self, n: int, what: str = "field") -> bytes:
        if self.pos + n > self.limit:
            raise FormatError(f"truncated SerializedFile {what} at 0x{self.pos:x}")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b

    def unpack(self, fmt: str, what: str = "field") -> tuple[Any, ...]:
        st = struct.Struct(self.endian + fmt)
        return st.unpack(self.take(st.size, what))

    def i8(self) -> int: return self.unpack("b")[0]
    def u8(self) -> int: return self.unpack("B")[0]
    def i16(self) -> int: return self.unpack("h")[0]
    def u16(self) -> int: return self.unpack("H")[0]
    def i32(self) -> int: return self.unpack("i")[0]
    def u32(self) -> int: return self.unpack("I")[0]
    def i64(self) -> int: return self.unpack("q")[0]
    def u64(self) -> int: return self.unpack("Q")[0]

    def cstr(self, what: str = "string") -> str:
        end = self.data.find(b"\0", self.pos, self.limit)
        if end < 0:
            raise FormatError(f"unterminated SerializedFile {what} at 0x{self.pos:x}")
        s = self.data[self.pos:end].decode("utf-8", "replace")
        self.pos = end + 1
        return s

    def align(self, n: int) -> None:
        self.pos = align(self.pos, n)
        if self.pos > self.limit:
            raise FormatError("SerializedFile alignment exceeds metadata")


def _resolve_tree_string(value: int, strings: bytes) -> str:
    if value & 0x80000000:
        offset = value & 0x7FFFFFFF
        return COMMON_STRINGS.get(offset, f"<common:{offset}>")
    if value >= len(strings):
        return f"<str:{value}>"
    end = strings.find(b"\0", value)
    if end < 0:
        return f"<str:{value}>"
    return strings[value:end].decode("utf-8", "replace")


def _read_type(reader: _Reader, version: int, enabled: bool, *, is_ref: bool = False) -> dict[str, Any]:
    typ: dict[str, Any] = {"class_id": reader.i32()}
    if version >= 16:
        typ["stripped"] = bool(reader.u8())
    if version >= 17:
        typ["script_type_index"] = reader.i16()
    if version >= 13:
        if ((is_ref and typ.get("script_type_index", -1) >= 0)
                or (version < 16 and typ["class_id"] < 0)
                or (version >= 16 and typ["class_id"] == 114)):
            typ["script_id"] = reader.take(16, "script hash").hex()
        typ["old_type_hash"] = reader.take(16, "type hash").hex()
    nodes: list[dict[str, Any]] = []
    if enabled:
        if version < 12 and version != 10:
            raise FormatError(f"legacy non-blob TypeTree version {version} is unsupported")
        node_count = reader.i32()
        string_size = reader.i32()
        if node_count < 0 or node_count > 2_000_000 or string_size < 0 or string_size > reader.limit - reader.pos:
            raise FormatError(f"implausible TypeTree sizes nodes={node_count}, strings={string_size}")
        for _ in range(node_count):
            fields = reader.unpack("hBBIIiii" + ("Q" if version >= 19 else ""), "TypeTree node")
            node = {"version": fields[0], "level": fields[1], "type_flags": fields[2],
                    "type_offset": fields[3], "name_offset": fields[4],
                    "byte_size": fields[5], "index": fields[6], "meta_flags": fields[7]}
            if version >= 19:
                node["ref_type_hash"] = fields[8]
            nodes.append(node)
        strings = reader.take(string_size, "TypeTree strings")
        for node in nodes:
            node["type"] = _resolve_tree_string(node["type_offset"], strings)
            node["name"] = _resolve_tree_string(node["name_offset"], strings)
        # Convert the serialized flat level-order list into nested children.
        stack: list[dict[str, Any]] = []
        for node in nodes:
            node["children"] = []
            level = node["level"]
            if level > len(stack):
                raise FormatError("invalid TypeTree level jump")
            stack = stack[:level]
            if level and len(stack) >= level:
                stack[level - 1]["children"].append(node)
            stack.append(node)
        typ["nodes"] = nodes
        typ["tree"] = nodes[0] if nodes else None
    if version >= 21:
        if is_ref:
            typ["class_name"] = reader.cstr("reference class name")
            typ["namespace"] = reader.cstr("reference namespace")
            typ["assembly_name"] = reader.cstr("reference assembly")
        else:
            dep_count = reader.i32()
            if dep_count < 0 or dep_count > 1_000_000:
                raise FormatError(f"invalid type dependency count {dep_count}")
            typ["type_dependencies"] = [reader.i32() for _ in range(dep_count)]
    return typ


def parse_serialized_file(data: bytes, *, decode_objects: bool = False) -> dict[str, Any]:
    """Parse a Unity SerializedFile, including v22 64-bit object offsets.

    Object payloads are returned as byte slices; TypeTree decoding is optional
    and deliberately best-effort because custom game classes can have fields
    newer than the published common TypeTree strings.
    """
    if len(data) < 20:
        raise FormatError("SerializedFile shorter than legacy header")
    metadata32, file32, version, data32 = struct.unpack_from(">IIII", data, 0)
    if version < 9 or version > 30:
        raise FormatError(f"unsupported SerializedFile version {version}")
    endian_flag = data[16]
    if endian_flag not in (0, 1):
        raise FormatError(f"invalid SerializedFile endian byte {endian_flag}")
    endian = ">" if endian_flag else "<"
    reserved = data[17:20]
    if version >= 22:
        if len(data) < 48:
            raise FormatError("truncated SerializedFile v22 extended header")
        metadata_size = _u32(data, 20, ">")
        file_size = _u64(data, 24, ">")
        data_offset = _u64(data, 32, ">")
        unknown = _u64(data, 40, ">")
        header_size = 48
    else:
        metadata_size, file_size, data_offset = metadata32, file32, data32
        unknown = 0
        header_size = 20
    if file_size != len(data):
        raise FormatError(f"SerializedFile size {file_size} != actual {len(data)}")
    if data_offset < header_size or data_offset > len(data):
        raise FormatError(f"invalid SerializedFile dataOffset {data_offset}")
    meta_end = header_size + metadata_size
    if meta_end > len(data) or meta_end > data_offset:
        raise FormatError(f"metadata extends past data area ({meta_end} > {data_offset})")
    r = _Reader(data, header_size, endian, meta_end)
    unity_version = r.cstr("Unity version") if version >= 7 else ""
    platform = r.i32() if version >= 8 else 0
    type_tree_enabled = bool(r.u8()) if version >= 13 else True
    type_count = r.i32()
    if type_count < 0 or type_count > 500_000:
        raise FormatError(f"invalid SerializedType count {type_count}")
    types = [_read_type(r, version, type_tree_enabled) for _ in range(type_count)]
    big_id_enabled = r.i32() if 7 <= version < 14 else 0
    object_count = r.i32()
    if object_count < 0 or object_count > 10_000_000:
        raise FormatError(f"invalid object count {object_count}")
    objects = []
    for index in range(object_count):
        if version >= 14:
            r.align(4)
            path_id = r.i64()
        else:
            path_id = r.i32() if big_id_enabled == 0 else r.i64()
        byte_start = r.u64() if version >= 22 else r.u32()
        byte_size = r.u32()
        type_index = r.i32()
        class_id = types[type_index]["class_id"] if 0 <= type_index < len(types) else None
        obj = {"index": index, "path_id": path_id, "byte_start": byte_start,
               "byte_size": byte_size, "type_index": type_index, "class_id": class_id}
        if version < 16:
            obj["class_id_legacy"] = r.u16()
        if 11 <= version < 17:
            obj["script_type_index"] = r.i16()
        if version == 15:
            obj["stripped"] = bool(r.u8())
        absolute = data_offset + byte_start
        if absolute + byte_size > len(data):
            raise FormatError(f"object pathID {path_id} data range is outside file")
        obj["file_offset"] = absolute
        obj["data"] = data[absolute:absolute + byte_size]
        if decode_objects and 0 <= type_index < len(types):
            try:
                obj["decoded"] = decode_object_data(types[type_index].get("tree"), obj["data"], endian)
            except Exception as exc:
                obj["decode_error"] = f"{type(exc).__name__}: {exc}"
        objects.append(obj)
    script_types = []
    if version >= 11:
        count = r.i32()
        if count < 0 or count > 1_000_000:
            raise FormatError(f"invalid script type count {count}")
        for _ in range(count):
            local_file = r.i32()
            if version < 14:
                local_id = r.i32()
            else:
                r.align(4)
                local_id = r.i64()
            script_types.append({"local_serialized_file_index": local_file,
                                 "local_identifier_in_file": local_id})
    external_count = r.i32()
    if external_count < 0 or external_count > 1_000_000:
        raise FormatError(f"invalid external count {external_count}")
    externals = []
    for _ in range(external_count):
        temp_empty = r.cstr("external temp string") if version >= 6 else None
        guid = r.take(16, "external GUID").hex() if version >= 5 else None
        ext_type = r.i32() if version >= 5 else None
        path = r.cstr("external path")
        externals.append({"temp_empty": temp_empty, "guid": guid, "type": ext_type, "path": path})
    ref_types = []
    if version >= 20:
        count = r.i32()
        if count < 0 or count > 1_000_000:
            raise FormatError(f"invalid reference type count {count}")
        ref_types = [_read_type(r, version, type_tree_enabled, is_ref=True) for _ in range(count)]
    user_information = r.cstr("user information") if version >= 5 else ""
    if r.pos > meta_end:
        raise FormatError("metadata parser passed metadata end")
    return {
        "version": version, "metadata_size": metadata_size,
        "file_size": file_size, "data_offset": data_offset,
        "header_size": header_size, "metadata_offset": header_size,
        "metadata_end": meta_end, "metadata_consumed": r.pos - header_size,
        "metadata_trailing": data[r.pos:meta_end].hex(),
        "endian": "big" if endian == ">" else "little",
        "reserved": reserved.hex(), "unknown_header_u64": unknown,
        "unity_version": unity_version, "target_platform": platform,
        "type_tree_enabled": type_tree_enabled, "types": types,
        "big_id_enabled": big_id_enabled, "objects": objects,
        "script_types": script_types, "externals": externals,
        "reference_types": ref_types, "user_information": user_information,
        "raw_data": data,
    }


_NUMERIC_FORMATS = {
    "bool": "?", "char": "b", "SInt8": "b", "UInt8": "B",
    "short": "h", "SInt16": "h", "unsigned short": "H", "UInt16": "H",
    "int": "i", "SInt32": "i", "unsigned int": "I", "UInt32": "I",
    "long long": "q", "SInt64": "q", "unsigned long long": "Q", "UInt64": "Q",
    "float": "f", "double": "d", "FileSize": "Q",
}


class _ObjectReader:
    def __init__(self, data: bytes, endian: str):
        self.data = data
        self.pos = 0
        self.endian = endian

    def unpack(self, code: str) -> Any:
        st = struct.Struct(self.endian + code)
        if self.pos + st.size > len(self.data):
            raise FormatError(f"object payload truncated at 0x{self.pos:x} reading {code}")
        value = st.unpack_from(self.data, self.pos)[0]
        self.pos += st.size
        return value

    def align(self, n: int = 4) -> None:
        self.pos = align(self.pos, n)
        if self.pos > len(self.data):
            raise FormatError("object alignment past payload")

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise FormatError(f"object payload range invalid at 0x{self.pos:x}, size {n}")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b


def _tree_children(node: dict[str, Any]) -> list[dict[str, Any]]:
    return node.get("children", [])


def _parse_tree_value(node: dict[str, Any], r: _ObjectReader) -> Any:
    typ = node.get("type", "")
    children = _tree_children(node)
    aligned = bool(node.get("meta_flags", 0) & 0x4000)
    if typ == "string":
        length = r.unpack("i")
        if length < 0 or length > len(r.data) - r.pos:
            raise FormatError(f"invalid string length {length}")
        value = r.take(length).decode("utf-8", "replace")
        # Serialized strings have a 4-byte aligned payload boundary; the child
        # Array node commonly carries AlignBytes as an additional guard.
        r.align(4)
    elif typ == "TypelessData":
        length = r.unpack("i")
        value_raw = r.take(length)
        value = {"length": length, "sha256": hashlib.sha256(value_raw).hexdigest(),
                 "hex_prefix": value_raw[:32].hex()}
    elif typ in _NUMERIC_FORMATS and not children:
        value = r.unpack(_NUMERIC_FORMATS[typ])
    elif typ in ("Array", "vector", "staticvector", "dynamic_array", "fixed_array", "set"):
        array = node if typ == "Array" else next((c for c in children if c.get("type") == "Array"), None)
        if array is not None:
            ac = _tree_children(array)
            if len(ac) >= 2:
                count = _parse_tree_value(ac[0], r)
                if not isinstance(count, int) or count < 0 or count > 2_000_000:
                    raise FormatError(f"invalid array count {count!r}")
                value = [_parse_tree_value(ac[1], r) for _ in range(count)]
            else:
                raise FormatError(f"array node {typ} has fewer than 2 children")
        elif children:
            value = {c.get("name", ""): _parse_tree_value(c, r) for c in children}
        else:
            raise FormatError(f"unsupported array TypeTree node {typ}")
    elif not children:
        value = {"unsupported_type": typ}
    elif len(children) == 1 and children[0].get("type") == "Array":
        value = _parse_tree_value(children[0], r)
    else:
        value = {}
        for child in children:
            value[child.get("name", f"field_{len(value)}")] = _parse_tree_value(child, r)
    if aligned:
        r.align(4)
    return value


def decode_object_data(tree: dict[str, Any] | None, payload: bytes, endian: str = "<") -> Any:
    if not tree:
        return {"raw_size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    r = _ObjectReader(payload, endian)
    value = _parse_tree_value(tree, r)
    return {"value": value, "bytes_consumed": r.pos, "payload_size": len(payload),
            "trailing_bytes": len(payload) - r.pos}


def summarize_serialized_file(parsed: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for obj in parsed["objects"]:
        key = str(obj.get("class_id"))
        counts[key] = counts.get(key, 0) + 1
    return {
        "version": parsed["version"], "unity_version": parsed["unity_version"],
        "target_platform": parsed["target_platform"],
        "type_tree_enabled": parsed["type_tree_enabled"],
        "type_count": len(parsed["types"]), "object_count": len(parsed["objects"]),
        "object_class_counts": counts, "script_type_count": len(parsed["script_types"]),
        "external_count": len(parsed["externals"]),
        "reference_type_count": len(parsed["reference_types"]),
        "data_offset": parsed["data_offset"], "metadata_size": parsed["metadata_size"],
    }
