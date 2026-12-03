"""Recursive Unity TypeTree object deserializer for SerializedFile v22 / Unity 6.x.

No third-party dependencies.  Tree nodes are the nested ``tree`` structures
produced by :mod:`unityfs_codec`; this module never changes that T10 API.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Any

import unityfs_codec as u

ALIGN_BYTES_FLAG = 0x4000
_MAX_CONTAINER_ITEMS = 2_000_000
_MAX_BLOB_BYTES = 1 << 30

PRIMITIVES: dict[str, str] = {
    "bool": "?", "char": "b", "SInt8": "b", "UInt8": "B",
    "short": "h", "SInt16": "h", "unsigned short": "H", "UInt16": "H",
    "int": "i", "SInt32": "i", "unsigned int": "I", "UInt32": "I",
    "long long": "q", "SInt64": "q", "unsigned long long": "Q", "UInt64": "Q",
    "float": "f", "double": "d", "FileSize": "Q",
}
_CONTAINER_TYPES = {"Array", "vector", "staticvector", "dynamic_array", "fixed_array", "set", "map", "pair"}


class TypeTreeError(ValueError):
    """Malformed tree, unsupported value type, or truncated object payload."""


class Reader:
    def __init__(self, data: bytes | bytearray | memoryview, endian: str = "<"):
        if endian not in ("<", ">"):
            raise ValueError("endian must be '<' or '>'")
        self.data = memoryview(data)
        self.endian = endian
        self.pos = 0

    def take(self, size: int, what: str = "value") -> bytes:
        if size < 0 or size > _MAX_BLOB_BYTES or self.pos + size > len(self.data):
            raise TypeTreeError(f"invalid/truncated {what} at 0x{self.pos:x} (size={size}, remaining={len(self.data)-self.pos})")
        start = self.pos
        self.pos += size
        return bytes(self.data[start:self.pos])

    def unpack(self, fmt: str, what: str = "scalar") -> Any:
        st = struct.Struct(self.endian + fmt)
        if self.pos + st.size > len(self.data):
            raise TypeTreeError(f"truncated {what} at 0x{self.pos:x}")
        out = st.unpack_from(self.data, self.pos)[0]
        self.pos += st.size
        return out

    def align(self, boundary: int = 4) -> None:
        if boundary <= 0 or boundary & (boundary - 1):
            raise ValueError("alignment boundary must be a positive power of two")
        newpos = (self.pos + boundary - 1) & ~(boundary - 1)
        if newpos > len(self.data):
            raise TypeTreeError(f"alignment to {boundary} exceeds payload at 0x{self.pos:x}")
        self.pos = newpos


def _children(node: dict[str, Any]) -> list[dict[str, Any]]:
    return node.get("children") or []


def _field_name(node: dict[str, Any], fallback: str) -> str:
    name = node.get("name")
    return name if isinstance(name, str) and name else fallback


def _managed_data_tree(node: dict[str, Any]) -> dict[str, Any]:
    """Managed-reference payload trees omit the enclosing registry trailer."""
    copied = {key: value for key, value in node.items() if key != "children"}
    copied["children"] = [_managed_data_tree(child) for child in _children(node)
                          if child.get("type") != "ManagedReferencesRegistry"
                          and child.get("name") != "references"]
    return copied


def _as_struct(children: list[dict[str, Any]], reader: Reader,
               reference_types: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for child in children:
        name = _field_name(child, f"field_{len(value)}")
        # Duplicate serialized field names are kept deterministically rather
        # than silently replacing data in the resulting mapping.
        if name in value:
            suffix = 2
            while f"{name}#{suffix}" in value:
                suffix += 1
            name = f"{name}#{suffix}"
        value[name] = _read_node(child, reader, reference_types)
    return value


def _read_array(node: dict[str, Any], reader: Reader,
                reference_types: list[dict[str, Any]] | None = None) -> list[Any]:
    children = _children(node)
    if len(children) < 2:
        raise TypeTreeError(f"Array node needs size and data children (got {len(children)})")
    count_value = _read_node(children[0], reader, reference_types)
    if isinstance(count_value, bool) or not isinstance(count_value, int):
        raise TypeTreeError(f"array size is not an integer: {count_value!r}")
    if count_value < 0 or count_value > _MAX_CONTAINER_ITEMS:
        raise TypeTreeError(f"implausible array size {count_value}")
    data_node = children[1]
    min_bytes = _minimum_size(data_node)
    if min_bytes and count_value > (len(reader.data) - reader.pos) // min_bytes:
        raise TypeTreeError(f"array count {count_value} cannot fit remaining payload")
    values = [_read_node(data_node, reader, reference_types) for _ in range(count_value)]
    if node.get("meta_flags", 0) & ALIGN_BYTES_FLAG:
        reader.align(4)
    return values


def _minimum_size(node: dict[str, Any]) -> int:
    typ = node.get("type", "")
    if typ in PRIMITIVES:
        return struct.calcsize(PRIMITIVES[typ])
    if typ == "string" or typ == "TypelessData":
        return 4
    children = _children(node)
    if typ == "Array":
        return 4
    if typ in ("vector", "staticvector", "dynamic_array", "fixed_array", "set", "map"):
        arr = next((c for c in children if c.get("type") == "Array"), None)
        return _minimum_size(arr) if arr else 0
    if typ == "pair":
        return sum(_minimum_size(c) for c in children)
    return sum(_minimum_size(c) for c in children)


def _read_node(node: dict[str, Any], reader: Reader,
               reference_types: list[dict[str, Any]] | None = None) -> Any:
    typ = node.get("type", "")
    children = _children(node)
    if typ == "string":
        size = reader.unpack("i", "string length")
        if size < 0 or size > _MAX_BLOB_BYTES:
            raise TypeTreeError(f"invalid string byte length {size}")
        value = reader.take(size, "string bytes").decode("utf-8", "replace")
        reader.align(4)
    elif typ == "TypelessData":
        size = reader.unpack("i", "TypelessData length")
        if size < 0 or size > _MAX_BLOB_BYTES:
            raise TypeTreeError(f"invalid TypelessData length {size}")
        raw = reader.take(size, "TypelessData")
        value = {"length": size, "sha256": hashlib.sha256(raw).hexdigest(),
                 "hex_prefix": raw[:64].hex()}
    elif typ in PRIMITIVES and not children:
        value = reader.unpack(PRIMITIVES[typ], typ)
        if isinstance(value, float) and not math.isfinite(value):
            # JSON has no interoperable NaN/Infinity representation.
            value = str(value)
    elif typ == "Array":
        value = _read_array(node, reader, reference_types)
    elif typ in ("vector", "staticvector", "dynamic_array", "fixed_array", "set", "map"):
        arr = next((c for c in children if c.get("type") == "Array"), None)
        if arr is not None:
            value = _read_array(arr, reader, reference_types)
        elif children:
            value = _as_struct(children, reader, reference_types)
        else:
            raise TypeTreeError(f"container {typ} has no Array child")
    elif typ == "ReferencedObject":
        # Managed-reference payloads use a runtime TypeTree in the file's
        # reference_types table; the static tree's data node is intentionally
        # an empty placeholder.
        rid_node = next((c for c in children if c.get("name") == "rid"), None)
        type_node = next((c for c in children if c.get("name") == "type"), None)
        if rid_node is None or type_node is None:
            raise TypeTreeError("ReferencedObject is missing rid/type fields")
        rid = _read_node(rid_node, reader, reference_types)
        runtime_type = _read_node(type_node, reader, reference_types)
        matched = next((candidate for candidate in (reference_types or [])
                        if candidate.get("class_name") == runtime_type.get("class")
                        and candidate.get("namespace") == runtime_type.get("ns")
                        and candidate.get("assembly_name") == runtime_type.get("asm")), None)
        dynamic_tree = matched.get("tree") if matched else None
        if dynamic_tree is None:
            raise TypeTreeError(f"managed reference type tree not found for {runtime_type!r}")
        value = {"rid": rid, "type": runtime_type,
                 "data": _read_node(_managed_data_tree(dynamic_tree), reader, reference_types)}
    elif typ == "ReferencedObjectData":
        raise TypeTreeError("ReferencedObjectData requires its enclosing ReferencedObject type")
    elif typ == "pair":
        if len(children) < 2:
            raise TypeTreeError(f"pair node has {len(children)} children")
        value = [_read_node(children[0], reader, reference_types),
                 _read_node(children[1], reader, reference_types)]
    elif not children:
        raise TypeTreeError(f"unsupported leaf type {typ!r} (field {_field_name(node, '?')})")
    elif len(children) == 1 and children[0].get("type") == "Array":
        # Unity's STL vector node may wrap its canonical Array child.
        value = _read_node(children[0], reader, reference_types)
    else:
        value = _as_struct(children, reader, reference_types)
    if node.get("meta_flags", 0) & ALIGN_BYTES_FLAG:
        reader.align(4)
    return value


def deserialize(tree: dict[str, Any] | None, payload: bytes | bytearray | memoryview,
                endian: str = "<", *, strict: bool = True,
                reference_types: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Decode one serialized object and report exact consumption.

    With ``strict=True`` any unconsumed tail is an error, making successful
    results suitable for byte-accurate verification. Set strict=False to
    inspect objects whose class tree intentionally describes only a prefix.
    """
    raw = bytes(payload)
    if not tree:
        raise TypeTreeError("object type has no embedded TypeTree")
    reader = Reader(raw, endian)
    value = _read_node(tree, reader, reference_types)
    consumed = reader.pos
    trailing = len(raw) - consumed
    if strict and trailing:
        raise TypeTreeError(f"TypeTree consumed {consumed}/{len(raw)} bytes ({trailing} trailing)")
    return {"value": value, "bytes_consumed": consumed,
            "payload_size": len(raw), "trailing_bytes": trailing}


def jsonable(value: Any) -> Any:
    """Convert decoder output to standards-compliant JSON values."""
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def decode_serialized_file(data: bytes, *, source: str = "", strict: bool = False) -> dict[str, Any]:
    """Parse a CAB SerializedFile and recursively decode every typed object."""
    parsed = u.parse_serialized_file(data, decode_objects=False)
    endian = "<" if parsed["endian"] == "little" else ">"
    errors: list[dict[str, Any]] = []
    for obj in parsed["objects"]:
        type_index = obj["type_index"]
        tree = parsed["types"][type_index].get("tree") if 0 <= type_index < len(parsed["types"]) else None
        try:
            obj["decoded"] = deserialize(tree, obj["data"], endian, strict=strict,
                                         reference_types=parsed.get("reference_types", []))
        except (TypeTreeError, u.FormatError) as exc:
            obj["decode_error"] = f"{type(exc).__name__}: {exc}"
            errors.append({"path_id": obj["path_id"], "class_id": obj["class_id"],
                           "byte_size": obj["byte_size"], "error": obj["decode_error"]})
    parsed["source"] = source
    parsed["decode_errors"] = errors
    return parsed


def decode_bundle(data: bytes, *, source: str = "", strict: bool = False) -> dict[str, Any]:
    """Decode all SerializedFile CAB entries in a UnityFS bundle.

    Resource-stream entries remain raw and are reported by name/size. The
    parsed UnityFS metadata is returned alongside decoded CAB object records.
    """
    bundle = u.parse_unityfs(data)
    cabs: list[dict[str, Any]] = []
    for entry in bundle["directories"]:
        name, cab = u.extract_cab(bundle, entry["name"])
        if name.lower().endswith((".ress", ".resource", ".resources")):
            cabs.append({"name": name, "kind": "resource_stream", "size": len(cab),
                         "directory_offset": entry["offset"], "data": cab})
            continue
        try:
            parsed = decode_serialized_file(cab, source=f"{source}::{name}", strict=strict)
            parsed.update({"name": name, "kind": "serialized_file", "size": len(cab),
                           "directory_offset": entry["offset"]})
            cabs.append(parsed)
        except (u.FormatError, TypeTreeError) as exc:
            cabs.append({"name": name, "kind": "unparsed", "size": len(cab),
                         "directory_offset": entry["offset"], "error": f"{type(exc).__name__}: {exc}"})
    return {"unityfs": {k: v for k, v in bundle.items()
                         if k not in ("data_stream", "block_contents")},
            "cabs": cabs, "source": source}


def decode_bundle_path(path: str | Path, *, strict: bool = False) -> dict[str, Any]:
    p = Path(path)
    return decode_bundle(p.read_bytes(), source=str(p), strict=strict)


def object_value(obj: dict[str, Any]) -> Any:
    decoded = obj.get("decoded")
    return decoded.get("value") if isinstance(decoded, dict) else None


def class_name(class_id: int | None) -> str:
    return {1: "GameObject", 21: "Material", 28: "Texture2D", 43: "Mesh",
            48: "Shader", 49: "TextAsset", 83: "AudioClip", 114: "MonoBehaviour",
            115: "MonoScript", 128: "Font", 142: "AssetBundle", 213: "Sprite"}.get(class_id, "Unknown")


def dump_json(path: str | Path, value: Any) -> None:
    Path(path).write_text(json.dumps(jsonable(value), ensure_ascii=False, indent=2,
                                     allow_nan=False) + "\n", encoding="utf-8")
