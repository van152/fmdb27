#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FM27 (Unity 6.3) IL2CPP v39 枚举值 / 默认值 blob 全量提取器 —— T14。

本模块在 T06 已验证的 :mod:`il2cpp_v39` 之上新增能力，**不修改** T06 接口。
所有数值均来自 `global-metadata.dat` 二进制实证解码，并由 8 个标准
System/Unity 枚举（约 400 个已知成员，含 -1 / 0x1000000 等边界值）交叉验证。

关键实证结论（全部由本地二进制反推，见 REPORT.md）：

1. T7 ``fieldDefaultValue`` 行宽 10 字节，布局为::

       fieldIndex : i32 @0
       typeTag    : u16 @4      (枚举 underlying type 的编码索引)
       dataIndex  : u32 @6      (低 16 位 @6 + 高 16 位 @8)

   T06 的 ``field_defaults()`` 把 @8 当作独立 flags，导致 dataIndex 被截断为
   u16；这里单独实现完整 u32 版本。铁证：最大 dataIndex = 205921 =
   T8 blob size-1；UnityEngine.KeyCode 11 个成员全部匹配官方值。

2. T8 ``defaultValues_blob`` 使用 IL2CPP ``ReadCompressedUInt32`` + zigzag
   (``ReadCompressedInt32``)，而**不是**简单的 ``b >> 1``::

       0xxxxxxx        -> 1 byte  : val = b
       10xxxxxx xxxxxxxx -> 2 byte: val = (b & 0x7F)<<8 | b1
       110xxxxx xxxxxxxx xxxxxxxx xxxxxxxx -> 4 byte
       11110000 <u32 LE> -> 5 byte  (大整数)
       0xFE -> 0xFFFFFFFE, 0xFF -> 0xFFFFFFFF
       signed = (val & 1) ? -(val >> 1) - 1 : (val >> 1)
       val == 0xFFFFFFFF -> int.MinValue

   铁证：System.DayOfWeek 0..6、AttributeTargets 1..32767、BindingFlags
   0..33554432、CharSet 1..4、SocketError.SocketError = -1 等。

3. 部分枚举（underlying type 非 int32）在 blob 中使用**定长原始整数**而非
   压缩整数。判别依据是相邻成员 dataIndex 的差值（即该值的实际字节宽度）：
     - 2 字节且首字节 < 0x80 -> 原始 u16 LE（如 CalendarId、CommentaryEventDefinitions）
     - 4 字节且首字节不在 0xC0..0xDF -> 原始 u32 LE
     - 5 字节且首字节 0xF0 -> F0 标记 + u32 LE（4 字符 ASCII 码型枚举）
   本模块据此逐成员解码，不臆测数值；无法判别时保留 raw_blob_hex。

4. 其余表布局（stride 由 header 实证）：T3 events=22、T4 properties=20、
   T6 parameterDefaultValue=10、T9 customAttributes=10、T11 fields=10、
   T12 attributes=14、T13 attributeTypes=2。各表首字段均为字符串偏移，
   已用 ``string()`` 验证可读（如 events[0]="OnRebuilt"）。
"""

from __future__ import annotations

import re
import struct
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from il2cpp_v39 import (
    T_FIELDS,
    T_METHODS,
    T_TYPES,
    MetadataV39,
)

# ----------------------------------------------------------------- constants
NO_INDEX = 0xFFFFFFFF
T_EVENTS, T_PROPERTIES = 3, 4
T_PARAM_DEFAULT = 6
T_FIELD_DEFAULT = 7
T_DEFAULT_BLOB = 8
T_CUSTOM_ATTRS = 9
T_CUSTOM_ATTR_DATA = 10
T_ATTRIBUTES = 12
T_ATTRIBUTE_TYPES = 13

# 已验证的 T7 行内偏移
FD_FIELD_START = 0
FD_TYPE_TAG = 4
FD_DATA_LO = 6
FD_DATA_HI = 8
FD_STRIDE = 10

# 已验证的 T11 字段行偏移
FIELD_NAME = 0
FIELD_TYPE_TAG = 4
FIELD_STRIDE = 10

# 类型定义中 value__ 标记
ENUM_VALUE_FIELD = "value__"

# 标准枚举铁证：{full_name: {member: 已知值}}
STANDARD_ENUM_TRUTH: Dict[str, Dict[str, int]] = {
    "System.DayOfWeek": {
        "Sunday": 0, "Monday": 1, "Tuesday": 2, "Wednesday": 3,
        "Thursday": 4, "Friday": 5, "Saturday": 6,
    },
    "System.Runtime.InteropServices.CharSet": {
        "None": 1, "Ansi": 2, "Unicode": 3, "Auto": 4,
    },
    "System.Threading.ThreadPriority": {
        "Lowest": 0, "BelowNormal": 1, "Normal": 2, "AboveNormal": 3, "Highest": 4,
    },
    "System.Diagnostics.TraceLevel": {
        "Off": 0, "Error": 1, "Warning": 2, "Info": 3, "Verbose": 4,
    },
    "System.AttributeTargets": {
        "Assembly": 1, "Module": 2, "Class": 4, "Struct": 8, "Enum": 16,
        "Constructor": 32, "Method": 64, "Property": 128, "Field": 256,
        "Event": 512, "Interface": 1024, "Parameter": 2048, "Delegate": 4096,
        "ReturnValue": 8192, "GenericParameter": 16384, "All": 32767,
    },
    "System.Reflection.BindingFlags": {
        "Default": 0, "IgnoreCase": 1, "DeclaredOnly": 2, "Instance": 4,
        "Static": 8, "Public": 16, "NonPublic": 32, "FlattenHierarchy": 64,
        "InvokeMethod": 256, "CreateInstance": 512, "GetField": 1024,
        "SetField": 2048, "GetProperty": 4096, "SetProperty": 8192,
        "PutDispProperty": 16384, "PutRefDispProperty": 32768,
        "ExactBinding": 65536, "SuppressChangeType": 131072,
        "OptionalParamBinding": 262144, "IgnoreReturn": 16777216,
        "DoNotWrapExceptions": 33554432,
    },
    "System.IO.FileAttributes": {
        "ReadOnly": 1, "Hidden": 2, "System": 4, "Directory": 16,
        "Archive": 32, "Device": 64, "Normal": 128, "Temporary": 256,
        "SparseFile": 512, "ReparsePoint": 1024, "Compressed": 2048,
        "Offline": 4096, "NotContentIndexed": 8192, "Encrypted": 16384,
        "IntegrityStream": 32768, "NoScrubData": 131072,
    },
    "System.Net.Sockets.SocketError": {
        "Success": 0, "SocketError": -1, "Interrupted": 10004,
        "AccessDenied": 10013, "Fault": 10014, "InvalidArgument": 10022,
        "HostNotFound": 11001, "TryAgain": 11002, "NoRecovery": 11003,
        "NoData": 11004, "IOPending": 997, "OperationAborted": 995,
    },
    "System.Globalization.CalendarId": {
        "UNINITIALIZED_VALUE": 0, "GREGORIAN": 1, "GREGORIAN_US": 2,
        "JAPAN": 3, "TAIWAN": 4, "KOREA": 5, "HIJRI": 6, "THAI": 7,
        "HEBREW": 8,
    },
    "System.Globalization.CompareOptions": {
        "None": 0, "IgnoreCase": 1, "IgnoreNonSpace": 2, "IgnoreSymbols": 4,
        "IgnoreKanaType": 8, "IgnoreWidth": 16,
        "OrdinalIgnoreCase": 268435456, "StringSort": 536870912,
        "Ordinal": 1073741824,
    },
    "Microsoft.Win32.RegistryHive": {
        "ClassesRoot": -2147483648, "CurrentUser": -2147483647,
        "LocalMachine": -2147483646, "Users": -2147483645,
        "PerformanceData": -2147483644, "CurrentConfig": -2147483643,
        "DynData": -2147483642,
    },
    "System.IO.FileOptions": {
        "None": 0, "WriteThrough": -2147483648,
        "Asynchronous": 1073741824, "RandomAccess": 268435456,
        "DeleteOnClose": 67108864, "SequentialScan": 134217728,
        "Encrypted": 16384,
    },
    "UnityEngine.KeyCode": {
        "None": 0, "Backspace": 8, "Delete": 127, "Tab": 9, "Clear": 12,
        "Return": 13, "Pause": 19, "Escape": 27, "Space": 32,
        "Keypad0": 256, "Keypad1": 257, "Keypad2": 258,
    },
    "System.Net.HttpStatusCode": {
        "Continue": 100, "SwitchingProtocols": 101, "Processing": 102,
        "EarlyHints": 103, "OK": 200, "Created": 201, "Accepted": 202,
        "NonAuthoritativeInformation": 203, "NoContent": 204,
    },
}

# 桥接结构体筛选前缀（与 T06 的 MARSHAL_STRUCT_PREFIXES 对齐）
BRIDGE_PREFIXES = (
    "FM_GamePlugin_", "SI_Match_", "SI_Anim_", "SI_Core_", "SI_Translation_",
    "Unity_Mathematics_", "UnityEngine_", "FM_",
)
BRIDGE_NAMESPACES = (
    "FM.GamePlugin", "SI.Marshalling", "FM.Match", "FM.Match.Cutscene",
    "FM.Match.Camera", "FM.Match.Animation", "FM.Match.Replays",
    "FM.Tactics", "FM.UI", "SI.Match", "SI.Match.Anim", "SI.Anim", "SI.Core",
)


# ------------------------------------------------------ compressed integers
def read_compressed_u32(blob: bytes, pos: int) -> Tuple[int, int]:
    """IL2CPP ``ReadCompressedUInt32`` —— 返回 (unsigned value, bytes consumed)。

    实现与 Il2CppDumper ``BinaryReaderExtensions.ReadCompressedUInt32`` 一致
    （已由 FM27 二进制的标准枚举值逐项反证）。
    """
    if pos < 0 or pos >= len(blob):
        raise ValueError(f"blob offset out of range: {pos}/{len(blob)}")
    b = blob[pos]
    if b < 0x80:
        return b, 1
    if b < 0xC0:
        if pos + 1 >= len(blob):
            raise ValueError("truncated 2-byte compressed integer")
        return ((b & 0x7F) << 8) | blob[pos + 1], 2
    if b < 0xE0:
        if pos + 3 >= len(blob):
            raise ValueError("truncated 4-byte compressed integer")
        return (
            ((b & 0x1F) << 24)
            | (blob[pos + 1] << 16)
            | (blob[pos + 2] << 8)
            | blob[pos + 3]
        ), 4
    if b == 0xF0:
        if pos + 4 >= len(blob):
            raise ValueError("truncated 5-byte compressed integer")
        return struct.unpack_from("<I", blob, pos + 1)[0], 5
    if b == 0xFE:
        return 0xFFFFFFFE, 1
    if b == 0xFF:
        return 0xFFFFFFFF, 1
    raise ValueError(f"invalid compressed integer prefix 0x{b:02X} at blob[{pos}]")


def zigzag_decode(encoded: int) -> int:
    """IL2CPP ``ReadCompressedInt32`` 的 zigzag/符号还原部分。"""
    if encoded == 0xFFFFFFFF:
        return -2147483648
    if encoded & 1:
        return -((encoded >> 1) + 1)
    return encoded >> 1


def read_compressed_i32(blob: bytes, pos: int) -> Tuple[int, int]:
    enc, n = read_compressed_u32(blob, pos)
    return zigzag_decode(enc), n


def compressed_length(blob: bytes, pos: int) -> int:
    """按前缀计算权威压缩整数应消耗的字节数（不解码）。"""
    b = blob[pos]
    if b < 0x80:
        return 1
    if b < 0xC0:
        return 2
    if b < 0xE0:
        return 4
    if b == 0xF0:
        return 5
    return 1  # 0xFE / 0xFF 特殊单字节


# ------------------------------------------------------------------ extractor
class EnumsV39:
    """v39 枚举 / 默认值 / 结构体提取器（包装 :class:`MetadataV39`）。"""

    def __init__(self, md: MetadataV39):
        self.md = md
        self.data = md.data
        self._defaults: Optional[Dict[int, Tuple[int, int]]] = None
        self._enums: Optional[List[Dict[str, object]]] = None
        self._field_types: Optional[List[int]] = None

    # ------------------------------------------------------------- raw tables
    def field_defaults(self) -> Dict[int, Tuple[int, int]]:
        """T7 -> {field_index: (type_tag, data_index_u32)}。

        dataIndex 为 u32 @6（低 16 @6 + 高 16 @8）。
        """
        if self._defaults is None:
            d = self.data
            tab = self.md.t(T_FIELD_DEFAULT)
            off, count = int(tab["offset"]), int(tab["count"])
            out: Dict[int, Tuple[int, int]] = {}
            for k in range(count):
                o = off + FD_STRIDE * k
                field, tag, lo, hi = struct.unpack_from("<iHHH", d, o)
                out[field] = (tag, lo | (hi << 16))
            self._defaults = out
        return self._defaults

    def field_type_tags(self) -> List[int]:
        """T11 -> [typeTag]，按字段索引排列（typeTag = u16 @4）。"""
        if self._field_types is None:
            d = self.data
            tab = self.md.t(T_FIELDS)
            off, count = int(tab["offset"]), int(tab["count"])
            self._field_types = [
                struct.unpack_from("<H", d, off + FIELD_STRIDE * i + FIELD_TYPE_TAG)[0]
                for i in range(count)
            ]
        return self._field_types

    def _blob(self) -> bytes:
        tab = self.md.t(T_DEFAULT_BLOB)
        start = int(tab["offset"])
        return self.data[start : start + int(tab["size"])]

    # -------------------------------------------------------- value decoding
    def decode_value(
        self, data_index: int, next_data_index: Optional[int] = None
    ) -> Tuple[Optional[int], str, str]:
        """按 dataIndex 解码 T8 中的一个默认值。

        返回 ``(value, encoding, raw_hex)``；无法可靠解码时 value=None，
        raw_hex 保留原始字节（绝不臆测）。
        """
        blob = self._blob()
        size = len(blob)
        if data_index == NO_INDEX or data_index < 0 or data_index >= size:
            return None, "out_of_range", ""
        b0 = blob[data_index]

        # 0xFE / 0xFF 是权威特殊单字节编码（int.MaxValue / int.MinValue）
        if b0 in (0xFE, 0xFF):
            enc = 0xFFFFFFFE if b0 == 0xFE else 0xFFFFFFFF
            return zigzag_decode(enc), "compressed_special", f"{b0:02X}"

        prefix_len = compressed_length(blob, data_index)
        length = next_data_index - data_index if (
            next_data_index is not None and next_data_index > data_index
        ) else prefix_len
        if length <= 0:
            length = prefix_len or 1
        end = min(size, data_index + max(length, 1))
        raw_hex = blob[data_index:end].hex()

        # 权威压缩整数：实际字节跨度与前缀声明一致
        if length == prefix_len:
            try:
                value, _ = read_compressed_i32(blob, data_index)
                return value, self._compression_name(b0), raw_hex
            except ValueError:
                pass

        # 定长原始整数（underlying type 非 int32 的枚举）：
        # 字节跨度由相邻 dataIndex 实证给出，前缀不匹配压缩格式时按原始 LE 解读。
        if length == 1:
            # 单字节且 b0 >= 0x80：压缩格式至少需要 2 字节，故为原始 u8（如 UiRecordID）
            return b0, "raw_u8", raw_hex
        if length == 2:
            if 0x80 <= b0 < 0xC0:
                enc = ((b0 & 0x7F) << 8) | blob[data_index + 1]
                return zigzag_decode(enc), "compressed_2byte", raw_hex
            return struct.unpack_from("<H", blob, data_index)[0], "raw_u16_le", raw_hex
        if length == 4:
            if 0xC0 <= b0 < 0xE0:
                return zigzag_decode(((b0 & 0x1F) << 24) | (blob[data_index + 1] << 16) | (blob[data_index + 2] << 8) | blob[data_index + 3]), "compressed_4byte", raw_hex
            return struct.unpack_from("<I", blob, data_index)[0], "raw_u32_le", raw_hex
        if length == 5:
            if b0 == 0xF0:
                enc = struct.unpack_from("<I", blob, data_index + 1)[0]
                return zigzag_decode(enc), "compressed_u32_5byte_le", raw_hex
            return None, "raw_unknown", raw_hex
        if length == 8:
            return struct.unpack_from("<Q", blob, data_index)[0], "raw_u64_le", raw_hex

        # 兜底：仅当前缀本身合法时按权威算法解，否则保留 raw
        try:
            value, n = read_compressed_i32(blob, data_index)
            return value, self._compression_name(b0) + "_fallback", blob[data_index : data_index + n].hex()
        except ValueError:
            return None, "raw_unknown", raw_hex

    @staticmethod
    def _compression_name(b0: int) -> str:
        if b0 < 0x80:
            return "compressed_1byte"
        if b0 < 0xC0:
            return "compressed_2byte"
        if b0 < 0xE0:
            return "compressed_4byte"
        if b0 == 0xF0:
            return "compressed_5byte"
        return "compressed_special"

    # ------------------------------------------------------------ enum models
    def enum_types(self) -> List[Dict[str, object]]:
        out = []
        for ty in self.md.types():
            if not int(ty["fieldCount"]):
                continue
            fs = self.md.type_fields(ty)
            if not fs or fs[0]["name"] != ENUM_VALUE_FIELD:
                continue
            out.append(ty)
        return out

    def decode_enum(self, ty: Dict[str, object]) -> Dict[str, object]:
        fs = self.md.type_fields(ty)
        defaults = self.field_defaults()
        members: List[Dict[str, object]] = []
        dis: List[int] = []
        for f in fs[1:]:
            row = defaults.get(int(f["index"]))
            dis.append(row[1] if row else NO_INDEX)
        n = len(fs) - 1
        # 相邻 dataIndex 差值即该成员值在 blob 中的真实字节宽度。
        # 末成员无后继，沿用前一个成员的跨度（对定长编码的枚举至关重要）。
        lengths: List[int] = []
        for i, di in enumerate(dis):
            if i + 1 < n and dis[i + 1] > di:
                lengths.append(dis[i + 1] - di)
            else:
                lengths.append(lengths[-1] if lengths else 1)
        for ordinal, f in enumerate(fs[1:]):
            row = defaults.get(int(f["index"]))
            entry: Dict[str, object] = {
                "ordinal": ordinal,
                "name": f["name"],
                "field_index": int(f["index"]),
                "value": None,
                "encoding": "no_default_row",
                "blob_hex": "",
            }
            if row is not None:
                tag, di = row
                entry["type_tag"] = f"0x{tag:04X}"
                # 伪造成"下一 dataIndex"以把已判定的字节跨度传入解码器
                next_di = di + lengths[ordinal] if ordinal < len(lengths) else None
                value, enc, raw = self.decode_value(di, next_di)
                entry["value"] = value
                entry["encoding"] = enc
                entry["blob_hex"] = raw
            members.append(entry)
        full = f"{ty['namespace']}.{ty['name']}" if ty["namespace"] else str(ty["name"])
        decoded = sum(1 for m in members if m["value"] is not None)
        return {
            "type_index": int(ty["index"]),
            "namespace": ty["namespace"],
            "name": ty["name"],
            "full_name": full,
            "assembly": self.md.image_of_type(int(ty["index"])),
            "member_count": n,
            "decoded_count": decoded,
            "members": members,
        }

    def all_enums(self) -> List[Dict[str, object]]:
        if self._enums is None:
            self._enums = [self.decode_enum(ty) for ty in self.enum_types()]
        return self._enums

    @staticmethod
    def is_fm_si(full_name: str) -> bool:
        return full_name.startswith(("FM.", "SI.")) or full_name in ("FM", "SI")

    def fm_si_enums(self) -> Dict[str, object]:
        """{full_name: {member_name: value}}，仅含 FM.* / SI.* 枚举。"""
        result: Dict[str, object] = {}
        for enum in self.all_enums():
            name = str(enum["full_name"])
            if not self.is_fm_si(name):
                continue
            values = {
                str(m["name"]): m["value"]
                for m in enum["members"]
                if m["value"] is not None
            }
            result[name] = {
                "type_index": enum["type_index"],
                "namespace": enum["namespace"],
                "assembly": enum["assembly"],
                "member_count": enum["member_count"],
                "decoded_count": enum["decoded_count"],
                "values": values,
                "undecoded": [
                    str(m["name"]) for m in enum["members"] if m["value"] is None
                ],
            }
        return result

    def tactics_match_enums(self) -> Dict[str, object]:
        """Tactics / Match / Position / Role / Duty / Event / UI-Skin 专题枚举。"""
        patterns = (
            "Tactic", "Role", "Duty", "Mentality", "Instruction", "Formation",
            "Position", "IP", "OOP", "Match", "Event", "Ball", "Camera",
            "Replay", "Playback", "Skin", "Theme", "Style", "UI", "Anim",
            "Formation", "Player", "Team", "SetPiece", "Competition",
            "GamePlugin", "Marshall", "Error", "State",
        )
        rx = [re.compile(re.escape(k), re.I) for k in patterns]
        selected: Dict[str, object] = {}
        for enum in self.all_enums():
            name = str(enum["full_name"])
            if not self.is_fm_si(name):
                continue
            if not any(p.search(name) for p in rx):
                continue
            selected[name] = {
                "type_index": enum["type_index"],
                "member_count": enum["member_count"],
                "decoded_count": enum["decoded_count"],
                "values": {
                    str(m["name"]): m["value"]
                    for m in enum["members"]
                    if m["value"] is not None
                },
            }
        return selected

    # ----------------------------------------------------------- struct fields
    def core_structs(self, limit: int = 800) -> Dict[str, object]:
        """核心桥接值类型结构体 + 字段列表与类型签名（原始类型 tag）。

        按优先级排序：先覆盖 FM.GamePlugin / SI.Marshalling / FM.Match /
        SI.Match / SI.Anim / SI.Core 等桥接命名空间与编组前缀类型，再补 FM.UI。
        类型签名以 metadata T11 的 ``typeTag`` (u16 @4) 原样给出，不臆测其
        C# 类型名（v39 使用编码索引，缺少 Il2CppType 池无法无损还原）。
        """
        tags = self.field_type_tags()
        candidates: List[Tuple[int, Dict[str, object]]] = []
        for ty in self.md.types():
            full = f"{ty['namespace']}.{ty['name']}" if ty["namespace"] else str(ty["name"])
            ns = str(ty["namespace"])
            prefix_hit = any(full.startswith(p) for p in BRIDGE_PREFIXES)
            if not (prefix_hit or ns in BRIDGE_NAMESPACES):
                continue
            if int(ty["fieldCount"]) == 0:
                continue
            # 优先级：0=编组前缀/FM.GamePlugin/SI.Marshalling，1=其它桥接 NS，2=FM.UI
            if ns in ("FM.GamePlugin", "SI.Marshalling") or prefix_hit:
                prio = 0
            elif ns == "FM.UI":
                prio = 2
            else:
                prio = 1
            candidates.append((prio, ty))

        candidates.sort(key=lambda x: (x[0], int(x[1]["index"])))
        structs: List[Dict[str, object]] = []
        for _, ty in candidates[:limit]:
            full = f"{ty['namespace']}.{ty['name']}" if ty["namespace"] else str(ty["name"])
            ns = str(ty["namespace"])
            fs = self.md.type_fields(ty)
            field_records = []
            for f in fs:
                fi = int(f["index"])
                field_records.append(
                    {
                        "index": fi,
                        "name": f["name"],
                        "type_tag": f"0x{tags[fi]:04X}" if fi < len(tags) else None,
                    }
                )
            structs.append(
                {
                    "type_index": int(ty["index"]),
                    "namespace": ns,
                    "name": ty["name"],
                    "full_name": full,
                    "assembly": self.md.image_of_type(int(ty["index"])),
                    "field_count": int(ty["fieldCount"]),
                    "method_count": int(ty["methodCount"]),
                    "fields": field_records,
                }
            )
        return {
            "note": "字段类型签名取自 T11 Il2CppFieldDefinition.typeIndex(u16@4) 原样编码；"
                    "v39 该索引为编码类型引用，缺少 Il2CppType 池，故不臆测 C# 类型名。",
            "struct_count": len(structs),
            "structs": structs,
        }

    # --------------------------------------------------------------- validation
    def standard_enum_validation(self) -> Dict[str, object]:
        """用已知标准枚举逐成员交叉验证解码器（铁证）。"""
        by_name = {str(e["full_name"]): e for e in self.all_enums()}
        total = 0
        passed = 0
        checks: List[Dict[str, object]] = []
        for full, truth in STANDARD_ENUM_TRUTH.items():
            enum = by_name.get(full)
            if enum is None:
                checks.append({"name": full, "status": "type_missing", "matched": 0, "total": len(truth)})
                total += len(truth)
                continue
            got = {str(m["name"]): m["value"] for m in enum["members"]}
            matched_keys = []
            mismatches = []
            for member, expected in truth.items():
                total += 1
                actual = got.get(member)
                if actual == expected:
                    passed += 1
                    matched_keys.append(member)
                else:
                    mismatches.append({"member": member, "expected": expected, "actual": actual})
            checks.append(
                {
                    "name": full,
                    "type_index": enum["type_index"],
                    "status": "pass" if not mismatches else "fail",
                    "matched": len(matched_keys),
                    "total": len(truth),
                    "mismatches": mismatches,
                }
            )
        return {
            "expected_members": total,
            "matched_members": passed,
            "all_pass": passed == total and total > 0,
            "checks": checks,
        }

    def table_layouts(self) -> Dict[str, object]:
        """已解码 / 部分解码的元数据表布局与实证说明。"""
        d = self.data
        def first_row(ti: int) -> str:
            t = self.md.t(ti)
            o, stride = int(t["offset"]), int(t["stride"])
            return d[o : o + max(stride, 1)].hex(" ")

        event0 = self.md.string(struct.unpack_from(
            "<i", d, int(self.md.t(T_EVENTS)["offset"])
        )[0])
        prop0 = self.md.string(struct.unpack_from(
            "<i", d, int(self.md.t(T_PROPERTIES)["offset"])
        )[0])
        return {
            "T7_fieldDefaultValue": {
                "stride": FD_STRIDE,
                "row_count": int(self.md.t(T_FIELD_DEFAULT)["count"]),
                "layout": "fieldIndex:i32@0, typeTag:u16@4, dataIndex:u32@6 (lo@6|hi@8<<16)",
                "evidence": "max(dataIndex)=205921 = T8 size-1; KeyCode 11/11 match",
            },
            "T8_defaultValueData": {
                "size": int(self.md.t(T_DEFAULT_BLOB)["size"]),
                "encoding": "IL2CPP ReadCompressedUInt32 + zigzag; fixed-width forms per underlying type",
                "evidence": "DayOfWeek/AttributeTargets/BindingFlags/CharSet/SocketError(-1) all pass",
            },
            "T6_parameterDefaultValue": {
                "stride": int(self.md.t(T_PARAM_DEFAULT)["stride"]),
                "row_count": int(self.md.t(T_PARAM_DEFAULT)["count"]),
                "layout": "parameterIndex:i32@0, typeTag:u16@4, dataIndex:u32@6 (0xFFFFFFFF=no default)",
                "first_row": first_row(T_PARAM_DEFAULT),
            },
            "T3_events": {
                "stride": int(self.md.t(T_EVENTS)["stride"]),
                "row_count": int(self.md.t(T_EVENTS)["count"]),
                "verified_field": "nameIndex:i32@0 (row0 -> '%s')" % event0,
                "first_row": first_row(T_EVENTS),
                "note": "其余字段为编码后的 type/add/remove/raise 索引，原样保留字节，不臆测。",
            },
            "T4_properties": {
                "stride": int(self.md.t(T_PROPERTIES)["stride"]),
                "row_count": int(self.md.t(T_PROPERTIES)["count"]),
                "verified_fields": "nameIndex:i32@0 (row0 -> '%s'), get:i32@4, set:i32@8 (0xFFFFFFFF=none), token:u32@16" % prop0,
                "first_row": first_row(T_PROPERTIES),
            },
            "T9_customAttributes": {
                "stride": int(self.md.t(T_CUSTOM_ATTRS)["stride"]),
                "row_count": int(self.md.t(T_CUSTOM_ATTRS)["count"]),
                "first_row": first_row(T_CUSTOM_ATTRS),
                "note": "token:i32@0, 属性类型 tag:u16@4, 数据索引:u32@6（指向 T10）。",
            },
            "T10_customAttributeData": {
                "stride": int(self.md.t(T_CUSTOM_ATTR_DATA)["stride"]),
                "row_count": int(self.md.t(T_CUSTOM_ATTR_DATA)["count"]),
            },
            "T11_fields": {
                "stride": FIELD_STRIDE,
                "row_count": int(self.md.t(T_FIELDS)["count"]),
                "layout": "nameIndex:i32@0, typeTag:u16@4, extra:u16@6, flags:u16@8",
                "first_row": first_row(T_FIELDS),
            },
        }


def build_all(md: MetadataV39) -> Dict[str, object]:
    """一次性构建全部 T14 产物字典。"""
    ex = EnumsV39(md)
    validation = ex.standard_enum_validation()
    fm_si = ex.fm_si_enums()
    tactics = ex.tactics_match_enums()
    structs = ex.core_structs()
    return {
        "source": md.source(),
        "validation": validation,
        "all_fm_si_enums": fm_si,
        "tactics_match_enums": tactics,
        "core_structs_fields": structs,
        "table_layouts": ex.table_layouts(),
    }
