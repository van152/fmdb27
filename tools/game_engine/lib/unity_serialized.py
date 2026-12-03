"""Unity 6.3 SerializedFile / UnityFS object-level parser (pure offline Python).

This module is the T11 reusable implementation.  It reads v22 SerializedFile
headers, TypeTree blobs, object tables, script/external/reference tables and
optionally decodes TypeTree-described objects.  It also unwraps UnityFS v8
bundles to their CAB SerializedFile payloads.

All offsets and values returned here are taken from the actual bytes on disk;
no field meaning is guessed from game documentation.
"""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path
from typing import Any

try:
    from unityfs_codec import (  # type: ignore
        COMMON_STRINGS,
        FormatError,
        extract_cab,
        parse_unityfs,
    )
except ImportError:  # pragma: no cover - module also works when copied alone
    COMMON_STRINGS: dict[int, str] = {}
    class FormatError(ValueError):  # type: ignore
        pass
    extract_cab = None  # type: ignore
    parse_unityfs = None  # type: ignore


class SerializedFormatError(FormatError):
    """Raised when a SerializedFile structure cannot be read from bytes."""


def align(value: int, boundary: int = 4) -> int:
    return (value + boundary - 1) & ~(boundary - 1)


class _Reader:
    def __init__(self, data: bytes, pos: int, endian: str, limit: int):
        self.data = data
        self.pos = pos
        self.endian = endian
        self.limit = min(limit, len(data))

    def take(self, n: int, what: str) -> bytes:
        if self.pos < 0 or n < 0 or self.pos + n > self.limit:
            raise SerializedFormatError(
                f"truncated {what} at 0x{self.pos:x} (need {n}, limit 0x{self.limit:x})")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def unpack(self, fmt: str, what: str) -> tuple[Any, ...]:
        st = struct.Struct(self.endian + fmt)
        return st.unpack(self.take(st.size, what))

    def i8(self) -> int: return self.unpack("b", "i8")[0]
    def u8(self) -> int: return self.unpack("B", "u8")[0]
    def i16(self) -> int: return self.unpack("h", "i16")[0]
    def u16(self) -> int: return self.unpack("H", "u16")[0]
    def i32(self) -> int: return self.unpack("i", "i32")[0]
    def u32(self) -> int: return self.unpack("I", "u32")[0]
    def i64(self) -> int: return self.unpack("q", "i64")[0]
    def u64(self) -> int: return self.unpack("Q", "u64")[0]

    def cstr(self, what: str) -> str:
        end = self.data.find(b"\0", self.pos, self.limit)
        if end < 0:
            raise SerializedFormatError(f"unterminated {what} at 0x{self.pos:x}")
        out = self.data[self.pos:end].decode("utf-8", "replace")
        self.pos = end + 1
        return out

    def align(self, n: int = 4) -> None:
        self.pos = align(self.pos, n)
        if self.pos > self.limit:
            raise SerializedFormatError("alignment exceeded metadata section")


def _tree_string(value: int, local_strings: bytes) -> str:
    """Resolve a TypeTree string offset from the real binary conventions.

    Bit 31 selects Unity's shared common-string buffer; otherwise the value is
    a byte offset into this SerializedFile's local TypeTree string blob.
    """
    if value & 0x80000000:
        off = value & 0x7FFFFFFF
        return COMMON_STRINGS.get(off, f"<common:{off}>")
    if value >= len(local_strings):
        return f"<str:{value}>"
    end = local_strings.find(b"\0", value)
    if end < 0:
        return local_strings[value:].decode("utf-8", "replace")
    return local_strings[value:end].decode("utf-8", "replace")


def _read_type(reader: _Reader, version: int, enabled: bool,
               *, is_ref: bool = False) -> dict[str, Any]:
    typ: dict[str, Any] = {"class_id": reader.i32()}
    if version >= 16:
        typ["stripped"] = bool(reader.u8())
    if version >= 17:
        typ["script_type_index"] = reader.i16()
    if version >= 13:
        needs_script_id = (
            (is_ref and typ.get("script_type_index", -1) >= 0)
            or (version < 16 and typ["class_id"] < 0)
            or (version >= 16 and typ["class_id"] == 114)
        )
        if needs_script_id:
            typ["script_id"] = reader.take(16, "script hash").hex()
        typ["old_type_hash"] = reader.take(16, "type hash").hex()
    nodes: list[dict[str, Any]] = []
    if enabled:
        if version < 12 and version != 10:
            raise SerializedFormatError(f"legacy TypeTree version {version} unsupported")
        node_count = reader.i32()
        string_size = reader.i32()
        if node_count < 0 or node_count > 2_000_000:
            raise SerializedFormatError(f"implausible TypeTree node count {node_count}")
        if string_size < 0 or string_size > reader.limit - reader.pos:
            raise SerializedFormatError(f"implausible TypeTree string size {string_size}")
        for _ in range(node_count):
            fields = reader.unpack("hBBIIiiiQ" if version >= 19 else "hBBIIiii",
                                   "TypeTree node")
            node = {
                "version": fields[0], "level": fields[1],
                "type_flags": fields[2], "type_offset": fields[3],
                "name_offset": fields[4], "byte_size": fields[5],
                "index": fields[6], "meta_flags": fields[7],
            }
            if version >= 19:
                node["ref_type_hash"] = fields[8]
            nodes.append(node)
        strings = reader.take(string_size, "TypeTree strings")
        for node in nodes:
            node["type"] = _tree_string(node["type_offset"], strings)
            node["name"] = _tree_string(node["name_offset"], strings)
        stack: list[dict[str, Any]] = []
        for node in nodes:
            node["children"] = []
            level = node["level"]
            if level > len(stack):
                raise SerializedFormatError("invalid TypeTree level jump")
            stack = stack[:level]
            if level and stack:
                stack[level - 1]["children"].append(node)
            stack.append(node)
        typ["nodes"] = nodes
        typ["tree"] = nodes[0] if nodes else None
        typ["string_table"] = strings
    if version >= 21:
        if is_ref:
            # Reference types carry the three C strings only when TypeTree blobs
            # are embedded.  With enable_type_tree=0 the observed global files
            # store exactly 39 bytes/type (class/stripped/script/scriptHash/hash),
            # and the metadata ends immediately after the last type.
            if enabled:
                typ["class_name"] = reader.cstr("reference class name")
                typ["namespace"] = reader.cstr("reference namespace")
                typ["assembly_name"] = reader.cstr("reference assembly")
        elif enabled:
            dep_count = reader.i32()
            if dep_count < 0 or dep_count > 1_000_000:
                raise SerializedFormatError(f"invalid type dependency count {dep_count}")
            typ["type_dependencies"] = [reader.i32() for _ in range(dep_count)]
    return typ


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
            raise SerializedFormatError(
                f"object payload truncated at 0x{self.pos:x} reading {code}")
        value = st.unpack_from(self.data, self.pos)[0]
        self.pos += st.size
        return value

    def align(self, n: int = 4) -> None:
        self.pos = align(self.pos, n)
        if self.pos > len(self.data):
            raise SerializedFormatError("object alignment past payload")

    def take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise SerializedFormatError(f"object range invalid at 0x{self.pos:x}")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out


def _parse_tree_value(node: dict[str, Any], r: _ObjectReader) -> Any:
    typ = node.get("type", "")
    children = node.get("children", [])
    if typ == "string":
        length = r.unpack("i")
        if length < 0 or length > len(r.data) - r.pos:
            raise SerializedFormatError(f"invalid string length {length}")
        value = r.take(length).decode("utf-8", "replace")
        r.align(4)
    elif typ == "TypelessData":
        length = r.unpack("i")
        raw = r.take(length)
        value = {"length": length, "sha256": hashlib.sha256(raw).hexdigest(),
                 "hex_prefix": raw[:32].hex()}
    elif typ in _NUMERIC_FORMATS and not children:
        value = r.unpack(_NUMERIC_FORMATS[typ])
    elif typ in ("Array", "vector", "staticvector", "dynamic_array",
                 "fixed_array", "set"):
        array = node if typ == "Array" else next(
            (c for c in children if c.get("type") == "Array"), None)
        if array is not None:
            ac = array.get("children", [])
            if len(ac) >= 2:
                count = _parse_tree_value(ac[0], r)
                if not isinstance(count, int) or count < 0 or count > 2_000_000:
                    raise SerializedFormatError(f"invalid array count {count!r}")
                value = [_parse_tree_value(ac[1], r) for _ in range(count)]
            else:
                raise SerializedFormatError(f"array node {typ} has too few children")
        elif children:
            value = {c.get("name", f"field_{i}"): _parse_tree_value(c, r)
                     for i, c in enumerate(children)}
        else:
            raise SerializedFormatError(f"unsupported array node {typ}")
    elif not children:
        value = {"unsupported_type": typ}
    elif len(children) == 1 and children[0].get("type") == "Array":
        value = _parse_tree_value(children[0], r)
    else:
        value = {}
        for child in children:
            value[child.get("name", f"field_{len(value)}")] = _parse_tree_value(child, r)
    if node.get("meta_flags", 0) & 0x4000:
        r.align(4)
    return value


def decode_object_data(tree: dict[str, Any] | None, payload: bytes,
                       endian: str = "<") -> dict[str, Any]:
    """Decode an object payload using its TypeTree when available."""
    if not tree:
        return {"raw_size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    r = _ObjectReader(payload, endian)
    try:
        value = _parse_tree_value(tree, r)
    except Exception as exc:  # keep object-level evidence even on unsupported fields
        return {"decode_error": f"{type(exc).__name__}: {exc}",
                "raw_size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes_consumed": r.pos}
    return {"value": value, "bytes_consumed": r.pos, "payload_size": len(payload),
            "trailing_bytes": len(payload) - r.pos}


def parse_serialized_file(data: bytes, *, decode_objects: bool = True,
                          include_object_data: bool = False,
                          source: str = "") -> dict[str, Any]:
    """Parse a SerializedFile (v22 header layout used by Unity 6.3)."""
    if len(data) < 48:
        raise SerializedFormatError(f"SerializedFile too short: {len(data)} bytes")
    version = struct.unpack_from(">I", data, 8)[0]
    if version < 9 or version > 30:
        raise SerializedFormatError(f"unsupported SerializedFile version {version}")
    metadata_size = struct.unpack_from(">I", data, 20)[0]
    file_size = struct.unpack_from(">Q", data, 24)[0]
    data_offset = struct.unpack_from(">Q", data, 32)[0]
    unknown_header = struct.unpack_from(">Q", data, 40)[0]
    # The endian flag is byte 16: 0 = little-endian, 1 = big-endian.  The v22
    # files observed here all use the little-endian metadata layout.
    endian_flag = data[16]
    endian = ">" if endian_flag else "<"
    if file_size != len(data):
        raise SerializedFormatError(
            f"SerializedFile fileSize {file_size} != actual {len(data)}")
    meta_start = 48
    meta_end = meta_start + metadata_size
    if meta_end > len(data) or meta_end > data_offset:
        raise SerializedFormatError(
            f"metadata end 0x{meta_end:x} outside data area (dataOffset 0x{data_offset:x})")
    r = _Reader(data, meta_start, endian, meta_end)
    unity_version = r.cstr("Unity version") if version >= 7 else ""
    platform = r.i32() if version >= 8 else 0
    type_tree_enabled = bool(r.u8()) if version >= 13 else True
    type_count = r.i32()
    if type_count < 0 or type_count > 500_000:
        raise SerializedFormatError(f"invalid type count {type_count}")
    types = [_read_type(r, version, type_tree_enabled) for _ in range(type_count)]
    big_id_enabled = r.i32() if 7 <= version < 14 else 0
    object_count = r.i32()
    if object_count < 0 or object_count > 10_000_000:
        raise SerializedFormatError(f"invalid object count {object_count}")
    objects: list[dict[str, Any]] = []
    if version >= 14:
        r.align(4)
    object_table_offset = r.pos
    for index in range(object_count):
        if version >= 14:
            path_id = r.i64()
        else:
            path_id = r.i32() if big_id_enabled == 0 else r.i64()
        byte_start = r.u64() if version >= 22 else r.u32()
        byte_size = r.u32()
        type_index = r.i32()
        if byte_start < 0 or byte_size < 0:
            raise SerializedFormatError(
                f"object {index} byte range 0x{byte_start:x}+{byte_size:x} invalid")
        absolute = data_offset + byte_start
        if absolute + byte_size > len(data):
            raise SerializedFormatError(
                f"object {index} payload 0x{absolute:x}+{byte_size:x} outside file")
        payload = data[absolute:absolute + byte_size]
        cls = types[type_index]["class_id"] if 0 <= type_index < len(types) else None
        obj: dict[str, Any] = {
            "index": index, "path_id": path_id, "byte_start": byte_start,
            "byte_size": byte_size, "type_index": type_index, "class_id": cls,
            "file_offset": absolute, "sha256": hashlib.sha256(payload).hexdigest(),
        }
        if version < 16:
            obj["class_id_legacy"] = r.u16()
        if 11 <= version < 17:
            obj["script_type_index"] = r.i16()
        if version == 15:
            obj["stripped"] = bool(r.u8())
        if include_object_data:
            obj["data_hex"] = payload.hex()
        if decode_objects and 0 <= type_index < len(types):
            obj["decoded"] = decode_object_data(types[type_index].get("tree"),
                                                payload, endian)
        objects.append(obj)
    object_table_end = r.pos
    script_types: list[dict[str, Any]] = []
    if version >= 11:
        count = r.i32()
        if count < 0 or count > 1_000_000:
            raise SerializedFormatError(f"invalid script type count {count}")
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
        raise SerializedFormatError(f"invalid external count {external_count}")
    externals: list[dict[str, Any]] = []
    for _ in range(external_count):
        temp_empty = r.cstr("external temp string") if version >= 6 else None
        guid = r.take(16, "external GUID").hex() if version >= 5 else None
        ext_type = r.i32() if version >= 5 else None
        path = r.cstr("external path")
        externals.append({"temp_empty": temp_empty, "guid": guid,
                          "type": ext_type, "path": path})
    reference_types: list[dict[str, Any]] = []
    if version >= 20:
        count = r.i32()
        if count < 0 or count > 1_000_000:
            raise SerializedFormatError(f"invalid reference type count {count}")
        for i in range(count):
            try:
                reference_types.append(_read_type(r, version, type_tree_enabled,
                                                  is_ref=True))
            except SerializedFormatError as exc:
                reference_types.append({"index": i, "error": str(exc),
                                        "offset": r.pos})
                break
    user_information = r.cstr("user information") if version >= 5 else ""
    trailing = data[r.pos:meta_end]
    return {
        "version": version, "metadata_size": metadata_size, "file_size": file_size,
        "data_offset": data_offset, "header_size": meta_start,
        "metadata_offset": meta_start, "metadata_end": meta_end,
        "metadata_consumed": r.pos - meta_start,
        "metadata_trailing": trailing.hex(),
        "endian": "big" if endian == ">" else "little",
        "endian_flag": endian_flag, "reserved": data[:8].hex(),
        "unknown_header_u64": unknown_header,
        "unity_version": unity_version, "target_platform": platform,
        "type_tree_enabled": type_tree_enabled, "types": types,
        "big_id_enabled": big_id_enabled, "objects": objects,
        "object_table_offset": object_table_offset,
        "object_table_end": object_table_end,
        "script_types": script_types, "externals": externals,
        "reference_types": reference_types, "user_information": user_information,
        "source": source, "raw_data": data,
    }


def parse_unity_bundle(data: bytes, *, source: str = "",
                       decode_objects: bool = True) -> dict[str, Any]:
    """Parse a UnityFS v8 bundle and every CAB SerializedFile it contains."""
    if parse_unityfs is None or extract_cab is None:
        raise SerializedFormatError("unityfs_codec helpers are unavailable")
    bundle = parse_unityfs(data)
    cabs: list[dict[str, Any]] = []
    for entry in bundle["directories"]:
        name, cab_bytes = extract_cab(bundle, entry["name"])
        # .resource/.resS directory entries are raw stream data, not a
        # SerializedFile.  Record them as resource entries so callers can tell
        # them apart from genuine CAB metadata blobs.
        if name.lower().endswith((".resources", ".resource", ".ress")):
            cabs.append({"name": name, "size": len(cab_bytes),
                         "kind": "external_resource_stream",
                         "directory_offset": entry["offset"],
                         "directory_flags": entry["flags"],
                         "sha256": hashlib.sha256(cab_bytes).hexdigest()})
            continue
        try:
            parsed = parse_serialized_file(cab_bytes, decode_objects=decode_objects,
                                           source=f"{source}::{name}")
        except SerializedFormatError as exc:
            cabs.append({"name": name, "size": len(cab_bytes), "error": str(exc)})
            continue
        summary = summarize_serialized_file(parsed)
        summary.update({"name": name, "size": len(cab_bytes),
                        "kind": "serialized_file",
                        "directory_offset": entry["offset"],
                        "directory_flags": entry["flags"]})
        cabs.append(summary)
    out = {k: v for k, v in bundle.items()
           if k not in ("data_stream", "block_contents")}
    out["cabs"] = cabs
    out["source"] = source
    return out


def summarize_serialized_file(parsed: dict[str, Any]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for obj in parsed["objects"]:
        key = str(obj.get("class_id"))
        counts[key] = counts.get(key, 0) + 1
    return {
        "version": parsed["version"], "unity_version": parsed["unity_version"],
        "target_platform": parsed["target_platform"],
        "type_tree_enabled": parsed["type_tree_enabled"],
        "endian": parsed["endian"],
        "type_count": len(parsed["types"]), "object_count": len(parsed["objects"]),
        "object_class_counts": counts,
        "script_type_count": len(parsed["script_types"]),
        "external_count": len(parsed["externals"]),
        "reference_type_count": len(parsed["reference_types"]),
        "data_offset": parsed["data_offset"], "metadata_size": parsed["metadata_size"],
        "file_size": parsed["file_size"], "metadata_end": parsed["metadata_end"],
        "object_table_offset": parsed["object_table_offset"],
        "object_table_end": parsed["object_table_end"],
        "metadata_consumed": parsed["metadata_consumed"],
        "metadata_trailing": parsed["metadata_trailing"],
        "source": parsed["source"],
    }


def extract_strings(payload: bytes, min_len: int = 4,
                    max_items: int = 200) -> list[str]:
    """Collect printable ASCII strings from an object payload."""
    out: list[str] = []
    cur = bytearray()
    for b in payload:
        if 32 <= b < 127:
            cur.append(b)
        else:
            if len(cur) >= min_len:
                out.append(cur.decode("ascii"))
                if len(out) >= max_items:
                    return out
            cur.clear()
    if len(cur) >= min_len:
        out.append(cur.decode("ascii"))
    return out[:max_items]


def parse_file(path: str | Path, *, decode_objects: bool = True) -> dict[str, Any]:
    """Read a local file and dispatch SerializedFile vs UnityFS bundle."""
    p = Path(path)
    data = p.read_bytes()
    if data[:8] == b"UnityFS\0":
        return {"kind": "unityfs_bundle", "path": str(p),
                "bundle": parse_unity_bundle(data, source=str(p),
                                             decode_objects=decode_objects)}
    parsed = parse_serialized_file(data, decode_objects=decode_objects, source=str(p))
    return {"kind": "serialized_file", "path": str(p),
            "summary": summarize_serialized_file(parsed), "serialized": parsed}
