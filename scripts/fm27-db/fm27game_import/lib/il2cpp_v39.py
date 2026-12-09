#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FM27 Unity 6 frontend: IL2CPP v39 metadata + PE + USYM joint query API.

Everything here is pure offline static analysis of read-only files:

* ``global-metadata.dat`` v39 (tables verified in T03; reused here)
* ``GameAssembly.dll`` (PE32+ sections / exports / imports)
* ``il2cpp.usym`` (sym- v2, parsed by :mod:`usym_parser`)

The three are joined through the USYM ``method_index`` field, which is an
index into the metadata method table (empirically cross-validated), giving
``native RVA -> C# method name -> source file -> line``.

This module does not launch or debug the game and does not touch Denuvo.
"""

from __future__ import annotations

import hashlib
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from usym_parser import USymParser, sha256

# ---------------------------------------------------------------- metadata v39
SANITY = 0xFAB11BAF
VERSION = 39
HEADER_TABLES = 31
HEADER_BYTES = 8 + HEADER_TABLES * 12  # 380

TABLE_ROLES = {
    0: "stringLiteral", 1: "stringLiteralData", 2: "string", 3: "events",
    4: "properties", 5: "methods", 6: "parameterDefaultValue",
    7: "fieldDefaultValue", 8: "defaultValues_blob", 9: "customAttributes",
    10: "customAttributeData_blob", 11: "fields", 12: "attributes",
    13: "attributeTypes", 14: "unknown_T14", 15: "nestedTypes",
    16: "interfaces", 17: "vtableMethods", 18: "interfaceOffsets",
    19: "typeDefinitions", 20: "images", 21: "assemblies",
    22: "unknown_T22", 23: "unknown_T23", 24: "genericData_blob",
    25: "unknown_T25", 26: "unknown_T26", 27: "unknown_T27",
    28: "empty_T28", 29: "empty_T29", 30: "referencedClasses",
}
T_STRING, T_METHODS, T_FIELDS = 2, 5, 11
T_FIELD_DEFAULT, T_DEFAULT_BLOB = 7, 8
T_TYPES, T_IMAGES, T_ASSEMBLIES = 19, 20, 21
T_EVENTS, T_PROPS = 3, 4

TYPE_STRIDE = 76
TYPE_NAME, TYPE_NAMESPACE = 0, 4
TYPE_FIELD_START, TYPE_METHOD_START = 20, 24
TYPE_METHOD_COUNT, TYPE_PROP_COUNT, TYPE_FIELD_COUNT = 52, 54, 56
TYPE_EVENT_COUNT, TYPE_NESTED_COUNT, TYPE_VTABLE_COUNT = 58, 60, 62
TYPE_IFACE_COUNT, TYPE_IFACE_OFF_COUNT = 64, 66
TYPE_TOKEN = 72

NO_INDEX = 0xFFFFFFFF


class MetadataV39:
    """IL2CPP metadata v39 reader (struct layout verified in T03)."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.sanity, self.version = struct.unpack_from("<II", self.data, 0)
        if self.sanity != SANITY:
            raise ValueError(f"bad metadata sanity: {self.sanity:#x}")
        if self.version != VERSION:
            raise ValueError(f"unexpected metadata version: {self.version}")
        raw = struct.unpack_from(f"<{HEADER_TABLES * 3}i", self.data, 8)
        self.tables: List[Dict[str, object]] = []
        for i in range(HEADER_TABLES):
            off, size, count = raw[i * 3 : i * 3 + 3]
            self.tables.append(
                {
                    "index": i,
                    "role": TABLE_ROLES.get(i, f"unknown_T{i}"),
                    "offset": off,
                    "size": size,
                    "count": count,
                    "stride": size // count if count else 0,
                }
            )
        self.str_off = int(self.tables[T_STRING]["offset"])
        self.str_size = int(self.tables[T_STRING]["size"])
        self._str_cache: Dict[int, str] = {}
        self._types: Optional[List[Dict[str, object]]] = None
        self._methods: Optional[List[str]] = None
        self._fields: Optional[List[str]] = None
        self._images: Optional[List[Dict[str, object]]] = None
        self._field_defaults: Optional[Dict[int, Tuple[int, int, int]]] = None

    def t(self, i: int) -> Dict[str, object]:
        return self.tables[i]

    def source(self) -> Dict[str, object]:
        return {
            "file": str(self.path),
            "size": len(self.data),
            "sha256": sha256(self.path),
            "sanity": f"0x{self.sanity:08X}",
            "version": self.version,
            "header_bytes": HEADER_BYTES,
            "table_count": HEADER_TABLES,
            "tables": self.tables,
        }

    def string(self, offset: int) -> str:
        """Strings are byte offsets into the string blob, not array indices."""
        if offset is None or offset < 0 or offset >= self.str_size:
            return ""
        if offset in self._str_cache:
            return self._str_cache[offset]
        end = self.data.find(b"\x00", self.str_off + offset, self.str_off + self.str_size)
        if end < 0:
            end = self.str_off + self.str_size
        value = self.data[self.str_off + offset : end].decode("utf-8", "replace")
        self._str_cache[offset] = value
        return value

    def _name_of(self, table: int, index: int) -> str:
        t = self.t(table)
        off = int(t["offset"]) + index * int(t["stride"])
        return self.string(struct.unpack_from("<i", self.data, off)[0])

    def methods(self) -> List[str]:
        if self._methods is None:
            self._methods = [
                self._name_of(T_METHODS, i) for i in range(int(self.t(T_METHODS)["count"]))
            ]
        return self._methods

    def fields(self) -> List[str]:
        if self._fields is None:
            self._fields = [
                self._name_of(T_FIELDS, i) for i in range(int(self.t(T_FIELDS)["count"]))
            ]
        return self._fields

    def types(self) -> List[Dict[str, object]]:
        if self._types is None:
            out: List[Dict[str, object]] = []
            d = self.data
            for i in range(int(self.t(T_TYPES)["count"])):
                o = int(self.t(T_TYPES)["offset"]) + i * TYPE_STRIDE
                out.append(
                    {
                        "index": i,
                        "namespace": self.string(struct.unpack_from("<i", d, o + TYPE_NAMESPACE)[0]),
                        "name": self.string(struct.unpack_from("<i", d, o + TYPE_NAME)[0]),
                        "methodStart": struct.unpack_from("<i", d, o + TYPE_METHOD_START)[0],
                        "methodCount": struct.unpack_from("<H", d, o + TYPE_METHOD_COUNT)[0],
                        "fieldStart": struct.unpack_from("<i", d, o + TYPE_FIELD_START)[0],
                        "fieldCount": struct.unpack_from("<H", d, o + TYPE_FIELD_COUNT)[0],
                        "propertyCount": struct.unpack_from("<H", d, o + TYPE_PROP_COUNT)[0],
                        "eventCount": struct.unpack_from("<H", d, o + TYPE_EVENT_COUNT)[0],
                        "nestedCount": struct.unpack_from("<H", d, o + TYPE_NESTED_COUNT)[0],
                        "vtableCount": struct.unpack_from("<H", d, o + TYPE_VTABLE_COUNT)[0],
                        "token": struct.unpack_from("<I", d, o + TYPE_TOKEN)[0],
                    }
                )
            self._types = out
        return self._types

    def images(self) -> List[Dict[str, object]]:
        """v39 Il2CppImageDefinition: nameIndex:i32@0, assemblyIndex:i32@4,
        typeStart:u16@8, typeCount:u16@10 (sum of typeCount == 20,104)."""
        if self._images is None:
            d = self.data
            tab = self.t(T_IMAGES)
            out: List[Dict[str, object]] = []
            for i in range(int(tab["count"])):
                o = int(tab["offset"]) + 36 * i
                name_idx, asm_idx = struct.unpack_from("<ii", d, o)
                type_start, type_count = struct.unpack_from("<HH", d, o + 8)
                name = self.string(name_idx)
                out.append(
                    {
                        "index": i,
                        "assembly_index": asm_idx,
                        "name": name,
                        "assembly": name[:-4] if name.endswith(".dll") else name,
                        "typeStart": type_start,
                        "typeCount": type_count,
                    }
                )
            self._images = out
        return self._images

    def image_of_type(self, type_index: int) -> str:
        for img in self.images():
            start = int(img["typeStart"])
            if start <= type_index < start + int(img["typeCount"]):
                return str(img["assembly"])
        return ""

    def type_methods(self, ty: Dict[str, object]) -> List[Dict[str, object]]:
        names = self.methods()
        ms, mc = int(ty["methodStart"]), int(ty["methodCount"])
        if ms < 0 or mc == 0:
            return []
        end = min(ms + mc, len(names))
        return [{"index": i, "name": names[i]} for i in range(ms, end)]

    def type_fields(self, ty: Dict[str, object]) -> List[Dict[str, object]]:
        names = self.fields()
        fs, fc = int(ty["fieldStart"]), int(ty["fieldCount"])
        if fs < 0 or fc == 0:
            return []
        end = min(fs + fc, len(names))
        return [{"index": i, "name": names[i]} for i in range(fs, end)]

    def method_owner(self) -> Dict[int, int]:
        """method definition index -> declaring type definition index."""
        owner: Dict[int, int] = {}
        for ty in self.types():
            ms, mc = int(ty["methodStart"]), int(ty["methodCount"])
            if ms < 0 or mc == 0:
                continue
            for mi in range(ms, min(ms + mc, len(self.methods()))):
                owner[mi] = int(ty["index"])
        return owner

    def method_namespace(self) -> Dict[int, str]:
        owner = self.method_owner()
        ns_by_type = {int(t["index"]): str(t["namespace"]) for t in self.types()}
        return {mi: ns_by_type.get(ti, "") for mi, ti in owner.items()}

    # -------------------------------------------------------- enum default data
    def field_defaults(self) -> Dict[int, Tuple[int, int, int]]:
        """Parse T7 fieldDefaultValue rows: field:i32@0, type:u16@4,
        dataIndex:u16@6, flags:u16@8 -> {field_index: (type, dataIndex, flags)}.

        Verified: T7 row 400 = field 1896 (``TacticMentalities.None``) with
        dataIndex 1785; blob T8[1785] = 0x00 -> compressed integer 0.
        """
        if self._field_defaults is None:
            d = self.data
            tab = self.t(T_FIELD_DEFAULT)
            off, count = int(tab["offset"]), int(tab["count"])
            out: Dict[int, Tuple[int, int, int]] = {}
            for k in range(count):
                o = off + 10 * k
                field, tu, data_idx, flags = struct.unpack_from("<iHHH", d, o)
                out[field] = (tu, data_idx, flags)
            self._field_defaults = out
        return self._field_defaults

    def decode_enum(self, ty: Dict[str, object]) -> Dict[str, object]:
        """Decode an enum's members and (where representable) constant values.

        Values in T8 are IL2CPP compressed integers: for a single byte ``b``
        with ``b < 0x80`` the value is ``b >> 1``.  Other encodings (multi-byte
        or string/hash typed defaults) are reported as raw bytes rather than
        guessed, so no value is fabricated.
        """
        fs = self.type_fields(ty)
        if not fs or fs[0]["name"] != "value__":
            return {}
        defaults = self.field_defaults()
        blob_tab = self.t(T_DEFAULT_BLOB)
        bstart, bsize = int(blob_tab["offset"]), int(blob_tab["size"])
        members: List[Dict[str, object]] = []
        decodable = 0
        for ordinal, f in enumerate(fs[1:]):
            row = defaults.get(int(f["index"]))
            entry: Dict[str, object] = {
                "ordinal": ordinal,
                "name": f["name"],
                "field_index": f["index"],
                "value": None,
                "encoding": "unknown",
            }
            if row is not None:
                tu, data_idx, flags = row
                entry["type_index_raw"] = f"0x{tu:04X}"
                if data_idx < bsize:
                    b = self.data[bstart + data_idx]
                    if b < 0x80:
                        entry["value"] = b >> 1
                        entry["encoding"] = "compressed_i32_1byte"
                        decodable += 1
                    else:
                        entry["encoding"] = "non_trivial"
                        entry["raw_blob_hex"] = self.data[
                            bstart + data_idx : bstart + min(data_idx + 8, bsize)
                        ].hex()
            members.append(entry)
        return {
            "type_index": ty["index"],
            "assembly": self.image_of_type(int(ty["index"])),
            "namespace": ty["namespace"],
            "name": ty["name"],
            "full_name": f"{ty['namespace']}.{ty['name']}" if ty["namespace"] else str(ty["name"]),
            "member_count": len(fs) - 1,
            "decoded_values": decodable,
            "members": members,
        }

    def enums(self, matches: Optional[Iterable[str]] = None) -> List[Dict[str, object]]:
        patterns = [re.compile(p, re.I) for p in (matches or (".*",))]
        out: List[Dict[str, object]] = []
        for ty in self.types():
            full = f"{ty['namespace']}.{ty['name']}"
            if not any(p.search(full) for p in patterns):
                continue
            if not int(ty["fieldCount"]):
                continue
            first = self.type_fields(ty)[0]["name"]
            if first != "value__":
                continue
            out.append(self.decode_enum(ty))
        return out

    def key_string_constants(self, keywords: Iterable[str]) -> Dict[str, List[str]]:
        blob = self.data[self.str_off : self.str_off + self.str_size]
        result: Dict[str, List[str]] = {}
        for kw in keywords:
            needle = kw.encode("utf-8")
            vals: List[str] = []
            pos = 0
            while len(vals) < 30:
                p = blob.find(needle, pos)
                if p < 0:
                    break
                start = p
                while start > 0 and blob[start - 1] != 0:
                    start -= 1
                end = blob.find(b"\x00", p)
                if end < 0:
                    end = len(blob)
                s = blob[start:end].decode("utf-8", "replace")
                if s not in vals:
                    vals.append(s)
                pos = p + 1
            result[kw] = vals
        return result

    def contains_string(self, needle: str) -> bool:
        return needle.encode("utf-8") in self.data[self.str_off : self.str_off + self.str_size]


# ------------------------------------------------------------------------- PE
class PEImage:
    """PE32+ reader for GameAssembly.dll (sections, exports, imports)."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        d = self.data
        self.pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[self.pe : self.pe + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file")
        (
            self.machine,
            self.section_count,
            self.timestamp,
        ) = struct.unpack_from("<HHI", d, self.pe + 4)
        self.opt_size = struct.unpack_from("<H", d, self.pe + 20)[0]
        self.characteristics = struct.unpack_from("<H", d, self.pe + 22)[0]
        self.opt = self.pe + 24
        self.magic = struct.unpack_from("<H", d, self.opt)[0]
        if self.magic != 0x20B:
            raise ValueError(f"not PE32+: {self.magic:#x}")
        self.image_base = struct.unpack_from("<Q", d, self.opt + 24)[0]
        self.section_alignment, self.file_alignment = struct.unpack_from("<II", d, self.opt + 32)
        self.size_of_image = struct.unpack_from("<I", d, self.opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", d, self.opt + 60)[0]
        self.data_dirs = self.opt + 112
        self.directory_count = struct.unpack_from("<I", d, self.opt + 108)[0]
        self.sections: List[Dict[str, object]] = []
        for i in range(self.section_count):
            o = self.opt + self.opt_size + 40 * i
            name = d[o : o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vs, va, rs, pr = struct.unpack_from("<IIII", d, o + 8)
            sc = struct.unpack_from("<I", d, o + 36)[0]
            self.sections.append(
                {
                    "name": name,
                    "virtual_address": va,
                    "virtual_size": vs,
                    "raw_offset": pr,
                    "raw_size": rs,
                    "characteristics": f"0x{sc:08X}",
                }
            )

    def rva_to_offset(self, rva: int) -> Optional[int]:
        for sec in self.sections:
            va, vs = int(sec["virtual_address"]), int(sec["virtual_size"])
            pr, rs = int(sec["raw_offset"]), int(sec["raw_size"])
            if va <= rva < va + max(vs, rs):
                return pr + (rva - va)
        return None

    def directory(self, index: int) -> Tuple[int, int]:
        return struct.unpack_from("<II", self.data, self.data_dirs + 8 * index)

    def _cstr(self, offset: Optional[int]) -> str:
        if offset is None:
            return ""
        end = self.data.find(b"\x00", offset)
        if end < 0:
            end = len(self.data)
        return self.data[offset:end].decode("ascii", "replace")

    def exports(self) -> List[Dict[str, object]]:
        rva, size = self.directory(0)
        if not rva:
            return []
        o = self.rva_to_offset(rva)
        if o is None:
            return []
        (
            _chars, _ts, _maj, _min, name_rva, base,
            n_func, n_names, a_func, a_names, a_ords,
        ) = struct.unpack_from("<IIHHIIIIIII", self.data, o)
        fo, no, oo = (self.rva_to_offset(x) for x in (a_func, a_names, a_ords))
        if fo is None or no is None or oo is None:
            return []
        dll_name = self._cstr(self.rva_to_offset(name_rva)) if name_rva else ""
        out: List[Dict[str, object]] = []
        for i in range(n_names):
            nr = struct.unpack_from("<I", self.data, no + 4 * i)[0]
            ordinal = struct.unpack_from("<H", self.data, oo + 2 * i)[0]
            frva = struct.unpack_from("<I", self.data, fo + 4 * ordinal)[0]
            out.append(
                {
                    "name": self._cstr(self.rva_to_offset(nr)),
                    "ordinal": base + ordinal,
                    "rva": frva,
                    "rva_hex": f"0x{frva:X}",
                }
            )
        return {"dll_name": dll_name, "ordinal_base": base, "count": n_func, "named_exports": out}

    def imports(self) -> List[Dict[str, object]]:
        rva, size = self.directory(1)
        o = self.rva_to_offset(rva)
        if o is None:
            return []
        out: List[Dict[str, object]] = []
        while o is not None:
            oft, _ts, _fwd, name_rva, ft = struct.unpack_from("<IIIII", self.data, o)
            if (oft, name_rva) == (0, 0):
                break
            dll = self._cstr(self.rva_to_offset(name_rva))
            tbl = self.rva_to_offset(oft or ft)
            by_name: List[str] = []
            by_ordinal: List[int] = []
            j = 0
            while tbl is not None:
                v = struct.unpack_from("<Q", self.data, tbl + 8 * j)[0]
                if v == 0:
                    break
                if v & (1 << 63):
                    by_ordinal.append(v & 0xFFFF)
                else:
                    no = self.rva_to_offset(v)
                    # IMAGE_IMPORT_BY_NAME: 2-byte hint followed by name.
                    by_name.append(self._cstr(no + 2) if no is not None else "")
                j += 1
            out.append(
                {
                    "dll": dll,
                    "by_name_count": len(by_name),
                    "by_ordinal_count": len(by_ordinal),
                    "by_name": by_name,
                    "by_ordinal": by_ordinal,
                }
            )
            o += 20
        return out

    def summary(self) -> Dict[str, object]:
        return {
            "file": str(self.path),
            "size": len(self.data),
            "sha256": sha256(self.path),
            "machine": f"0x{self.machine:04X}",
            "pe_offset": self.pe,
            "optional_magic": f"0x{self.magic:03X}",
            "image_base": f"0x{self.image_base:X}",
            "section_count": self.section_count,
            "size_of_image": f"0x{self.size_of_image:X}",
            "directory_count": self.directory_count,
            "sections": self.sections,
        }


# -------------------------------------------------------------- joined facade
NATIVE_ENTRYPOINTS = (
    "game_plugin_plugin_build_timestamp",
    "marshalling_init_game_plugin",
    "marshalling_shutdown_game_plugin",
)
LIFECYCLE_METHODS = (
    "InitialisePlugin", "ShutdownPlugin", "SetManagedCallbacks",
    "FreeCsharpObject_SetFuncPtr", "ReportNativeError_SetFuncPtr",
)
BRIDGE_KEYS = (
    "MarshallingWrappers", "GamePlugin", "EventToPlugin", "InteropChannels",
    "InteropDataHandler", "GameInteropSubsystem", "GameUISkin", "GameUISkinManager",
    "SIStylesheetParser", "FileSkinAssetLoader", "ConfinedSkinResolver",
    "ReloadSkinEvent", "PluginLogger", "PluginContextMenuContributor",
)
TACTICS_KEYWORDS = (
    "Tactic", "RoleID", "DutyID", "PositionID", "Formation", "Mentality",
    "PlayerInstruction", "TeamInstruction", "TacticalStyle", "TacticalTweak",
    "PositionMask", "VerticalPositionAdjustment", "HorizontalPositionAdjustment",
    "PlayerRole", "TeamSelectionDropdown", "ModifyTactic", "TacticSection",
)
MATCH_KEYWORDS = (
    "FM.Match", "SI.Match", "SI.Anim", "Playback", "SIAnim", "Ball",
    "Cutscene", "Replay", "Hawkeye", "Offside", "FocalPoint",
)
UI_SKIN_KEYWORDS = (
    "Skin", "Stylesheet", "StyleSheet", "USS", "UXML", "Uxml", "Theme",
    "VisualTree", "Addressable", "UIElements", "BindingDriven", "PanelDriven",
)
DATABASE_KEYWORDS = (
    "Database", "FMF", "Save", "Network", "Licens", "Serialization",
    "Addressables", "Catalog", "AssetBundle", "Json", "FileStorage",
)
MARSHAL_STRUCT_PREFIXES = (
    "FM_GamePlugin_", "SI_Match_", "SI_Anim_", "SI_Core_", "SI_Translation_",
    "Unity_Mathematics_", "UnityEngine_", "FM_",
)


class UnityFrontend:
    """Joint query object over metadata v39 + PE + USYM."""

    def __init__(self, md_path: Path | str, pe_path: Path | str, usym_path: Path | str):
        self.md = MetadataV39(md_path)
        self.pe = PEImage(pe_path)
        self.usym = USymParser(usym_path, self.md.methods())
        self.types = self.md.types()
        self.methods = self.md.methods()
        self.fields = self.md.fields()
        self._owner = self.md.method_owner()
        self._ns = self.md.method_namespace()
        self._method_rva: Optional[Dict[int, int]] = None

    # ------------------------------------------------------------- RVA mapping
    def method_rva(self) -> Dict[int, int]:
        """First native RVA observed for each metadata method index (from USYM)."""
        if self._method_rva is None:
            out: Dict[int, int] = {}
            mi_arr = self.usym.method_indices
            addr_arr = self.usym.addresses
            for i in range(len(mi_arr)):
                mi = mi_arr[i]
                if mi != NO_INDEX and mi not in out:
                    out[mi] = addr_arr[i]
            self._method_rva = out
        return self._method_rva

    def type_full_name(self, ty: Dict[str, object]) -> str:
        ns = str(ty["namespace"])
        return f"{ns}.{ty['name']}" if ns else str(ty["name"])

    def find_types(self, keywords: Iterable[str], namespaces: Optional[Iterable[str]] = None) -> List[Dict[str, object]]:
        pats = [re.compile(re.escape(k), re.I) for k in keywords]
        ns_set = set(namespaces or ())
        out = []
        for ty in self.types:
            full = self.type_full_name(ty)
            if ns_set and str(ty["namespace"]) not in ns_set:
                continue
            if any(p.search(full) for p in pats):
                out.append(ty)
        return out

    def type_record(self, ty: Dict[str, object], include_members: bool = True) -> Dict[str, object]:
        full = self.type_full_name(ty)
        rva = self.method_rva()
        rec: Dict[str, object] = {
            "type_index": ty["index"],
            "namespace": ty["namespace"],
            "name": ty["name"],
            "full_name": full,
            "assembly": self.md.image_of_type(int(ty["index"])),
            "token": f"0x{int(ty['token']):08X}",
            "method_count": ty["methodCount"],
            "field_count": ty["fieldCount"],
            "property_count": ty["propertyCount"],
        }
        if include_members:
            methods = []
            for m in self.md.type_methods(ty):
                mi = int(m["index"])
                methods.append(
                    {
                        "index": mi,
                        "name": m["name"],
                        "native_rva": f"0x{rva[mi]:X}" if mi in rva else None,
                    }
                )
            rec["methods"] = methods
            rec["fields"] = [
                {"index": int(f["index"]), "name": f["name"]}
                for f in self.md.type_fields(ty)
            ]
        return rec

    def resolved_samples(self, method_indices: Sequence[int], limit: int = 40) -> List[Dict[str, object]]:
        """Resolve method indices to RVA + source location using USYM."""
        mi_arr = self.usym.method_indices
        rva = self.method_rva()
        out: List[Dict[str, object]] = []
        seen = set(method_indices)
        for i in range(len(mi_arr)):
            mi = mi_arr[i]
            if mi not in seen:
                continue
            if mi in {s["method_index"] for s in out}:
                continue
            rec = self.usym.record(i)
            out.append(
                {
                    "method_index": mi,
                    "symbol": self.methods[mi] if 0 <= mi < len(self.methods) else "",
                    "native_rva": f"0x{rec['address']:X}",
                    "source_file": rec["source_file"],
                    "line": rec["line"],
                }
            )
            if len(out) >= limit:
                break
        return out

    # -------------------------------------------------------------- subsystem dumps
    def tactics_dump(self) -> Dict[str, object]:
        enums = self.md.enums(TACTICS_KEYWORDS)
        core_types = [
            self.type_record(ty)
            for ty in self.find_types(
                ("TacticData", "TacticTeam", "TacticWidget", "Substitute", "SquadSelection", "TacticPreset"),
                namespaces=("FM.UI", "SI.Match", "FM.Match"),
            )[:40]
        ]
        return {
            "note": "枚举值来自 metadata T7 fieldDefaultValue + T8 defaultValues blob；"
                    "非单字节压缩整数编码的成员以 raw_blob_hex 原样给出，不臆测数值。",
            "enum_count": len(enums),
            "enums": enums,
            "core_data_types": core_types,
            "cross_validation": self.resolved_samples(
                [i for i, n in enumerate(self.methods) if any(
                    re.search(k, n, re.I) for k in ("Tactic", "Role", "Instruction")
                )][:60]
            ),
        }

    def match_dump(self) -> Dict[str, object]:
        bridge_ns = {
            "FM.GamePlugin", "FM.GamePlugin.Bindings", "FM.UI", "FM.Match",
            "FM.Match.Cutscene", "FM.Match.Camera", "FM.Match.Animation",
            "FM.Match.Replays", "SI.Match", "SI.Match.Anim", "SI.Anim",
            "SI.Marshalling", "",
        }
        bridge_keywords = (
            "GameInteropSubsystem", "InteropChannels", "InteropDataHandler",
            "EventToPlugin", "MarshallingWrappers", "MatchState",
            "MatchEventsUpdate", "PluginMatchSetup", "MatchBallData",
            "HawkeyeReplayInfo", "OffsideReplayInfo", "CameraFocalPoint",
            "MatchPlayback", "Playback", "CharacterID", "HeldObjects",
            "MatchEntitySetup", "MatchEvent", "MatchInfo", "AnimationPack",
        )
        bridge = [
            self.type_record(ty)
            for ty in self.find_types(bridge_keywords, namespaces=bridge_ns)[:80]
        ]
        namespace_types = [
            self.type_record(ty, include_members=False)
            for ty in self.find_types(("Match", "Anim", "Playback", "Ball", "Replay"), namespaces=(
                "FM.Match", "SI.Match", "FM.Match.Cutscene", "FM.Match.Camera",
                "FM.Match.Animation", "FM.Match.Replays", "SI.Anim", "SI.Match.Anim",
            ))[:200]
        ]
        return {
            "bridge_types": bridge,
            "namespace_types": namespace_types,
            "namespace_type_count": len(namespace_types),
            "pkm_bridge_evidence": {
                "usym_source_paths": sorted({
                    r["source_file"] for r in (
                        self.usym.record(i) for i in range(0, len(self.usym.addresses), 97)
                    ) if ".pkm" in r["source_file"].lower() or "playback" in r["source_file"].lower()
                })[:60],
                "metadata_strings": self.md.key_string_constants(
                    (".pkm", "PKM", "Playback", "MatchState", "MatchEventsUpdate")
                ),
            },
            "cross_validation": self.resolved_samples(
                [i for i, n in enumerate(self.methods) if any(
                    re.search(k, n, re.I) for k in ("Match", "Playback", "Replay")
                )][:60]
            ),
        }

    def ui_skin_dump(self) -> Dict[str, object]:
        types = [
            self.type_record(ty)
            for ty in self.find_types(UI_SKIN_KEYWORDS)[:160]
        ]
        return {
            "type_count": len(types),
            "types": types,
            "addressables_source_paths": sorted({
                r["source_file"] for r in (
                    self.usym.record(i) for i in range(0, len(self.usym.addresses), 101)
                ) if "Addressable" in r["source_file"] or "Skin" in r["source_file"]
            })[:80],
            "metadata_strings": self.md.key_string_constants(
                ("ui-styles", "ui-visualtreeassets", "ReloadSkinEvent", "ThemeStyleSheet", "Addressables")
            ),
        }

    def database_dump(self) -> Dict[str, object]:
        types = [
            self.type_record(ty, include_members=False)
            for ty in self.find_types(DATABASE_KEYWORDS)[:200]
        ]
        return {
            "type_count": len(types),
            "types": types,
            "metadata_strings": self.md.key_string_constants(
                (".fmf", "SaveGame", "Database", "Licensing", "catalog.bin")
            ),
        }

    def native_bridge_dump(self) -> Dict[str, object]:
        rva = self.method_rva()
        exports = self.pe.exports()
        imports = self.pe.imports()
        # Marshalling wrappers and native entrypoints, with optional RVA.
        native_methods: List[Dict[str, object]] = []
        for i, name in enumerate(self.methods):
            if (
                name.startswith("Marshal_")
                or name in NATIVE_ENTRYPOINTS
                or name in LIFECYCLE_METHODS
            ):
                owner_ty = self.types[self._owner[i]] if i in self._owner else None
                native_methods.append(
                    {
                        "method_index": i,
                        "name": name,
                        "declaring_type": self.type_full_name(owner_ty) if owner_ty else "",
                        "assembly": self.md.image_of_type(int(owner_ty["index"])) if owner_ty else "",
                        "native_rva": f"0x{rva[i]:X}" if i in rva else None,
                    }
                )
        bridge_types = [
            self.type_record(ty, include_members=False)
            for ty in self.find_types(BRIDGE_KEYS)[:80]
        ]
        marshal_structs = [
            {
                "type_index": ty["index"],
                "full_name": self.type_full_name(ty),
                "assembly": self.md.image_of_type(int(ty["index"])),
                "field_count": ty["fieldCount"],
                "fields_in_declaration_order": [
                    f["name"] for f in self.md.type_fields(ty)
                ],
            }
            for ty in self.types
            if any(self.type_full_name(ty).startswith(p) for p in MARSHAL_STRUCT_PREFIXES)
            and int(ty["fieldCount"]) > 0
        ][:200]
        # 自动生成的 blittable 编组辅助类型：*_Extras / *_NativeWrapper / *_Delegate
        # 以及 SI.Marshalling 下的运行时支撑类型。这些是 metadata 中可实证的
        # 编组边界类型（FM_GamePlugin_* / SI_Match_* 等 C++ 侧结构体的 C# 对应物）。
        autogen_marshalling = [
            {
                "type_index": ty["index"],
                "full_name": self.type_full_name(ty),
                "assembly": self.md.image_of_type(int(ty["index"])),
                "method_count": ty["methodCount"],
                "field_count": ty["fieldCount"],
                "methods": [m["name"] for m in self.md.type_methods(ty)][:24],
                "fields_in_declaration_order": [
                    f["name"] for f in self.md.type_fields(ty)
                ][:24],
            }
            for ty in self.types
            if (
                self.type_full_name(ty).endswith(("_Extras", "_NativeWrapper", "_Delegate"))
                or str(ty["namespace"]) == "SI.Marshalling"
            )
        ][:300]
        callback_types = [
            self.type_record(ty, include_members=False)
            for ty in self.find_types(("Callback", "Delegate", "FuncPtr", "IPluginDataReceiver", "ICrashReporter", "IPluginLogger"))[:80]
        ]
        evidence = self.md.key_string_constants(
            (
                "DllImportAttribute", "MonoPInvokeCallbackAttribute", "UnmanagedFunctionPointer",
                "MarshalAs", "PreserveSig", "CallingConvention", "NativeArray",
                "game_plugin_plugin_build_timestamp", "marshalling_init_game_plugin",
                "marshalling_shutdown_game_plugin",
            )
        )
        return {
            "pe": {
                "summary": self.pe.summary(),
                "exports": exports,
                "imports": imports,
            },
            "native_library": {
                "name": "game_plugin.dll",
                "present_in_game_directory": False,
                "evidence": "GameAssembly.dll imports baselib.dll (not game_plugin.dll); "
                            "FM.GamePlugin.dll assembly and USYM com.fm.gameplugin source paths exist.",
            },
            "metadata_evidence": {
                k: (len(v) > 0 or self.md.contains_string(k)) for k, v in evidence.items()
            },
            "metadata_evidence_samples": evidence,
            "native_entrypoints": list(NATIVE_ENTRYPOINTS),
            "lifecycle_methods": list(LIFECYCLE_METHODS),
            "native_methods": native_methods,
            "native_method_count": len(native_methods),
            "marshal_method_count": sum(1 for m in self.methods if m.startswith("Marshal_")),
            "bridge_types": bridge_types,
            "marshalling_structs": marshal_structs,
            "autogen_marshalling_types": autogen_marshalling,
            "autogen_marshalling_type_count": len(autogen_marshalling),
            "callback_types": callback_types,
            "limitations": [
                "metadata 中的 custom attribute 表无法仅凭名称把每个 DllImport 精确归属到方法；"
                "此处以原生入口点 / Marshal_* 命名族 / 相关字符串证据给出可核实边界。",
                "game_plugin.dll 本体不在可见文件集中，不声称其导出函数清单。",
                "StructLayout 字段偏移需要完整类型信息（含字段类型索引）才能计算，"
                "故此处给出字段声明顺序，不臆测偏移。",
            ],
        }

    def usym_architecture(self) -> Dict[str, object]:
        ns_stats = self.usym.namespace_stats(self._ns)
        full_ns: Counter = Counter()
        for mi in self.usym.method_indices:
            full_ns[self._ns.get(mi, "<unmapped>")] += 1
        namespace_top = [
            {"namespace": ns, "records": count} for ns, count in full_ns.most_common(40)
        ]
        files = self.usym.source_files()
        core_paths = [p for p, _ in files.most_common() if p.startswith(
            ("C:/TeamCity/work/fm27-", "./Library/PackageCache/com.fm.")
        )]
        header = self.usym.header()
        header["record_layout"] = {
            "address": "u64 @0 (RVA relative to GameAssembly.dll image base)",
            "method_index": "u32 @8 (index into global-metadata.dat method table)",
            "file_offset": "u32 @12 (byte offset into USYM string table)",
            "line": "u32 @16",
            "parent": "u32 @20 (0xFFFFFFFF = no inlined parent)",
        }
        return {
            "format": header,
            "cross_validation": {
                "method": "USYM record 0: method_index 143619 -> metadata method "
                          "'<ApplyAlternateStyle>b__0', source AlternateStyleContainerComponent.cs:52",
                "verified": (
                    self.usym.record(0)["method_index"] == 143619
                    and self.methods[143619] == "<ApplyAlternateStyle>b__0"
                ),
            },
            "distribution": self.usym.method_index_distribution(),
            "namespace_stats": ns_stats,
            "namespace_top": namespace_top,
            "source_tree_top": self.usym.source_tree(200),
            "core_source_paths": core_paths[:200],
            "sample_address_mappings": [self.usym.record(i) for i in (0, 1, 2, 3, 100, 1000, 100000, 1000000, 3000000, self.usym.record_count - 1)],
        }
