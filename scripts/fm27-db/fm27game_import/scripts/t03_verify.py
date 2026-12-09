#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T03 — FM27 Unity 6 IL2CPP 元数据 / 原生桥接 / UI 皮肤管线 纯静态解析器与验证器.

用法:
    py -V:3.12 -B scripts/t03_verify.py --build
    py -V:3.12 -B scripts/t03_verify.py --selftest

所有输入均来自 Z: 只读源目录；所有输出仅写入 tracks/t03_il2cpp_unity_bridge/out/。
"""

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import fm27_config as cfg

REPO = cfg.REPO_ROOT
GAME = cfg.GAME_DIR
OUT = REPO / "tracks" / "t03_il2cpp_unity_bridge" / "out"

MD_PATH = GAME / "fm_Data" / "il2cpp_data" / "Metadata" / "global-metadata.dat"
USYM_PATH = GAME / "fm_Data" / "il2cpp_data" / "il2cpp.usym"
GA_PATH = GAME / "GameAssembly.dll"
AA_DIR = GAME / "fm_Data" / "StreamingAssets" / "aa"
BUNDLE_DIR = AA_DIR / "StandaloneWindows64"
SETTINGS_PATH = AA_DIR / "settings.json"
CATALOG_PATH = AA_DIR / "catalog.bin"
CATALOG_HASH_PATH = AA_DIR / "catalog.hash"
SCRIPTING_ASSEMBLIES = GAME / "fm_Data" / "ScriptingAssemblies.json"
RUNTIME_INIT = GAME / "fm_Data" / "RuntimeInitializeOnLoads.json"
LINK_XML = AA_DIR / "AddressablesLink" / "link.xml"

# ---- 经验证的 IL2CPP metadata v39 常量 ----
SANITY = 0xFAB11BAF
VERSION = 39
HEADER_TABLES = 31
HEADER_BYTES = 8 + HEADER_TABLES * 12  # 380

# 表角色（依据字节内容/计数交叉校验得出；不确定者标为 unknown）
TABLE_ROLES = {
    0: "stringLiteral", 1: "stringLiteralData", 2: "string", 3: "events",
    4: "properties", 5: "methods", 6: "parameterDefaultValue",
    7: "unknown_T7", 8: "customAttributeData_blob", 9: "unknown_T9",
    10: "unknown_T10", 11: "fields", 12: "attributes", 13: "unknown_T13",
    14: "unknown_T14", 15: "nestedTypes", 16: "interfaces",
    17: "vtableMethods", 18: "interfaceOffsets", 19: "typeDefinitions",
    20: "images", 21: "assemblies", 22: "unknown_T22", 23: "unknown_T23",
    24: "genericData_blob", 25: "unknown_T25", 26: "unknown_T26",
    27: "unknown_T27", 28: "empty_T28", 29: "empty_T29", 30: "referencedClasses",
}
T_STRING_LITERAL, T_STRING_LIT_DATA, T_STRING = 0, 1, 2
T_EVENTS, T_PROPS, T_METHODS, T_FIELDS, T_TYPES, T_IMAGES, T_ASSEMBLIES = 3, 4, 5, 11, 19, 20, 21
T_NESTED, T_INTERFACES, T_VTABLE, T_IFACE_OFF = 15, 16, 17, 18

# typeDefinition 结构（76 字节）经验偏移
TYPE_STRIDE = 76
TYPE_NAME = 0
TYPE_NAMESPACE = 4
TYPE_FIELD_START = 20
TYPE_METHOD_START = 24
TYPE_METHOD_COUNT = 52
TYPE_PROP_COUNT = 54
TYPE_FIELD_COUNT = 56
TYPE_EVENT_COUNT = 58
TYPE_NESTED_COUNT = 60
TYPE_VTABLE_COUNT = 62
TYPE_IFACE_COUNT = 64
TYPE_IFACE_OFF_COUNT = 66
TYPE_BITFIELD = 68
TYPE_TOKEN = 72

BRIDGE_KEYS = (
    "MarshallingWrappers", "GamePlugin", "EventToPlugin", "InteropChannels",
    "InteropDataHandler", "GameUISkin", "GameUISkinManager", "SIStylesheetParser",
    "FileSkinAssetLoader", "ConfinedSkinResolver", "ReloadSkinEvent",
    "PluginContextMenuContributor", "PluginLogger", "InteropEventIDs",
)
NATIVE_ENTRYPOINTS = (
    "game_plugin_plugin_build_timestamp",
    "marshalling_init_game_plugin",
    "marshalling_shutdown_game_plugin",
)


def sha256(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if limit is None:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        else:
            h.update(f.read(limit))
    return h.hexdigest()


class Metadata:
    """IL2CPP metadata v39 纯 Python 静态读取器。"""

    def __init__(self, path=MD_PATH):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        self.sanity, self.version = struct.unpack_from("<II", d, 0)
        if self.sanity != SANITY:
            raise ValueError(f"bad sanity: {self.sanity:#x}")
        if self.version != VERSION:
            raise ValueError(f"unexpected version: {self.version}")
        raw = struct.unpack_from(f"<{HEADER_TABLES * 3}i", d, 8)
        self.tables = []
        for i in range(HEADER_TABLES):
            off, size, count = raw[i * 3], raw[i * 3 + 1], raw[i * 3 + 2]
            stride = size // count if count else 0
            self.tables.append({
                "index": i, "role": TABLE_ROLES.get(i, f"unknown_T{i}"),
                "offset": off, "size": size, "count": count, "stride": stride,
            })
        so, ss = self.tables[T_STRING]["offset"], self.tables[T_STRING]["size"]
        self.str_off, self.str_size = so, ss
        self._str_cache = {}

    def t(self, i):
        return self.tables[i]

    def string(self, off):
        """字符串索引为 string blob 内的字节偏移（非数组下标）。"""
        if off is None or off < 0 or off >= self.str_size:
            return ""
        if off in self._str_cache:
            return self._str_cache[off]
        e = self.data.find(b"\x00", self.str_off + off, self.str_off + self.str_size)
        if e < 0:
            e = self.str_off + self.str_size
        s = self.data[self.str_off + off:e].decode("utf-8", "replace")
        self._str_cache[off] = s
        return s

    def i32(self, table, index, field=0):
        t = self.t(table)
        return struct.unpack_from("<i", self.data, t["offset"] + index * t["stride"] + field)[0]

    def u16(self, table, index, field):
        t = self.t(table)
        return struct.unpack_from("<H", self.data, t["offset"] + index * t["stride"] + field)[0]

    def name_of(self, table, index):
        return self.string(self.i32(table, index, 0))

    # ---- 高层解析 ----
    def images(self):
        return [self.name_of(T_IMAGES, i) for i in range(self.t(T_IMAGES)["count"])]

    def types(self):
        out = []
        for i in range(self.t(T_TYPES)["count"]):
            o = self.t(T_TYPES)["offset"] + i * TYPE_STRIDE
            d = self.data
            out.append({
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
            })
        return out

    def methods(self):
        return [self.name_of(T_METHODS, i) for i in range(self.t(T_METHODS)["count"])]

    def fields(self):
        return [self.name_of(T_FIELDS, i) for i in range(self.t(T_FIELDS)["count"])]

    def namespace_counter(self, types=None):
        types = types if types is not None else self.types()
        return Counter(t["namespace"] for t in types)

    def type_methods(self, ty, method_names=None):
        method_names = method_names if method_names is not None else self.methods()
        ms, mc = ty["methodStart"], ty["methodCount"]
        if ms < 0 or mc == 0:
            return []
        end = min(ms + mc, len(method_names))
        return [{"index": i, "name": method_names[i]} for i in range(ms, end)]

    def type_fields(self, ty, field_names=None):
        field_names = field_names if field_names is not None else self.fields()
        fs, fc = ty["fieldStart"], ty["fieldCount"]
        if fs < 0 or fc == 0:
            return []
        end = min(fs + fc, len(field_names))
        return [{"index": i, "name": field_names[i]} for i in range(fs, end)]

    def string_literals(self, limit=200):
        """T0 = 4 字节 dataIndex 表；T1 = 字面量 blob。

        实证：T1 共 854027 字节但仅 52 个 NUL 字节，说明它并非普通
        NUL 结尾 UTF-8 串，而是 IL2CPP 的字典/压缩编码 blob。此处仅返回
        前若干 dataIndex 的短字节片段（hex），不做臆测性解码。
        """
        t0, t1 = self.t(T_STRING_LITERAL), self.t(T_STRING_LIT_DATA)
        out = []
        for i in range(min(limit, t0["count"])):
            di = struct.unpack_from("<I", self.data, t0["offset"] + 4 * i)[0]
            if di >= t1["size"]:
                continue
            raw = self.data[t1["offset"] + di:t1["offset"] + di + 16]
            out.append({"index": i, "dataIndex": di, "head_hex": raw.hex()})
        return out

    def key_string_constants(self, keywords):
        """从主字符串 blob(T2) 中按关键字提取可读常量。"""
        blob = self.data[self.str_off:self.str_off + self.str_size]
        found = {}
        for kw in keywords:
            needle = kw.encode("utf-8")
            vals = []
            pos = 0
            while len(vals) < 40:
                p = blob.find(needle, pos)
                if p < 0:
                    break
                st = p
                while st > 0 and blob[st - 1] != 0:
                    st -= 1
                e = blob.find(b"\x00", p)
                if e < 0:
                    e = len(blob)
                s = blob[st:e].decode("utf-8", "replace")
                if s not in vals:
                    vals.append(s)
                pos = p + 1
            found[kw] = vals
        return found

    def contains_string(self, needle):
        return needle.encode("utf-8") in self.data[self.str_off:self.str_off + self.str_size]


# ---- USYM ----
def parse_usym():
    d = USYM_PATH.read_bytes()
    magic, version = d[:4], struct.unpack_from("<I", d, 4)[0]
    if magic != b"sym-" or version != 2:
        raise ValueError(f"unexpected USYM header: {magic!r} {version}")
    strings = [m.group().decode("ascii", "replace")
               for m in re.finditer(rb"[ -~]{8,}", d)]
    cs = [s for s in strings if ".cs" in s]
    rel = [s for s in cs if "TeamCity" in s]
    gp = [s for s in cs if "gameplugin" in s.lower() or "GamePlugin" in s]
    ui = [s for s in cs if "/UI/" in s or "Skin" in s or "/uss/" in s.lower()]
    return {
        "file": str(USYM_PATH), "size": len(d), "magic": magic.decode("ascii"),
        "version": version, "sha256": sha256(USYM_PATH),
        "ascii_string_count": len(strings), "source_file_count": len(cs),
        "teamcity_source_count": len(rel),
        "build_root": "C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/",
        "unity_version_from_path": "6000.3.18f1",
        "gameplugin_paths": sorted(set(gp))[:60],
        "ui_skin_paths": sorted(set(ui))[:80],
    }


# ---- PE 导入表 ----
def parse_pe_imports():
    d = GA_PATH.read_bytes()
    pe = struct.unpack_from("<I", d, 0x3c)[0]
    nsec, optsz = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", d, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    imp_rva, imp_size = struct.unpack_from("<II", d, dd + 8)
    secs = []
    for i in range(nsec):
        o = pe + 24 + optsz + 40 * i
        vs, va, rs, pr = struct.unpack_from("<IIII", d, o + 8)
        secs.append((va, vs, pr, rs))

    def rva2off(r):
        for va, vs, pr, rs in secs:
            if va <= r < va + max(vs, rs):
                return pr + (r - va)
        return None

    names = []
    o = rva2off(imp_rva)
    while o is not None:
        oft, _, _, nm, _ = struct.unpack_from("<IIIII", d, o)
        if (oft, nm) == (0, 0):
            break
        no = rva2off(nm)
        if no is None:
            break
        names.append(d[no:d.find(b"\x00", no)].decode("ascii", "replace"))
        o += 20
    return names


# ---- Addressables ----
def parse_addressables():
    st = json.loads(SETTINGS_PATH.read_text("utf-8"))
    cat = CATALOG_PATH.read_bytes()
    bundles = sorted(p.name for p in BUNDLE_DIR.glob("*.bundle"))
    groups = Counter()
    for b in bundles:
        groups[re.sub(r"_assets_.*$", "", b)] += 1
    cat_strings = [m.group().decode("ascii", "replace")
                   for m in re.finditer(rb"[ -~]{12,}", cat)]
    ui_assets = [s for s in cat_strings
                 if s.lower().startswith(("ui-", "gamemodules")) or ".uxml" in s.lower() or ".uss" in s.lower()]
    link = LINK_XML.read_bytes() if LINK_XML.exists() else b""
    return {
        "settings": {
            "m_buildTarget": st.get("m_buildTarget"),
            "m_AddressablesVersion": st.get("m_AddressablesVersion"),
            "m_SettingsHash": st.get("m_SettingsHash"),
            "m_IsLocalCatalogInBundle": st.get("m_IsLocalCatalogInBundle"),
            "m_DisableCatalogUpdateOnStart": st.get("m_DisableCatalogUpdateOnStart"),
            "m_maxConcurrentWebRequests": st.get("m_maxConcurrentWebRequests"),
        },
        "catalog": {
            "file": str(CATALOG_PATH), "size": len(cat),
            "sha256": sha256(CATALOG_PATH),
            "hash_file": CATALOG_HASH_PATH.read_text("utf-8").strip(),
            "ascii_string_count": len(cat_strings),
        },
        "bundles": {
            "directory": str(BUNDLE_DIR), "count": len(bundles),
            "group_count": len(groups),
            "groups": [{"group": k, "count": v} for k, v in groups.most_common()],
            "ui_related_assets": sorted(set(ui_assets))[:120],
        },
        "link_xml": {
            "file": str(LINK_XML), "size": len(link),
            "assembly_count": link.count(b"<assembly"),
            "type_count": link.count(b"<type"),
        },
        "scripting_assemblies_count": len(json.loads(SCRIPTING_ASSEMBLIES.read_text("utf-8"))["names"]),
        "runtime_initialize_count": len(json.loads(RUNTIME_INIT.read_text("utf-8"))["root"]),
    }


# ---- 构建产物 ----
def build():
    OUT.mkdir(parents=True, exist_ok=True)
    md = Metadata()
    types = md.types()
    methods = md.methods()
    fields = md.fields()
    images = md.images()
    nsc = md.namespace_counter(types)
    usym = parse_usym()
    imports = parse_pe_imports()
    aa = parse_addressables()

    # ---- 1) metadata_summary.json ----
    summary = {
        "source": {
            "file": str(MD_PATH), "size": len(md.data),
            "sha256": sha256(MD_PATH),
            "read_only_source_root": str(GAME),
        },
        "header": {
            "sanity": f"0x{md.sanity:08X}", "version": md.version,
            "header_bytes": HEADER_BYTES, "table_count": HEADER_TABLES,
            "layout": "sanity:u32 + version:u32 + 31 x (offset:i32, size:i32, count:i32)",
            "string_index_semantics": "byte offset into string blob (T2), NOT array index",
        },
        "tables": md.tables,
        "counts": {
            "assemblies": len(images), "types": len(types), "methods": len(methods),
            "fields": len(fields), "properties": md.t(T_PROPS)["count"],
            "events": md.t(T_EVENTS)["count"],
            "string_literals": md.t(T_STRING_LITERAL)["count"],
            "string_literal_data_bytes": md.t(T_STRING_LIT_DATA)["size"],
            "strings": md.t(T_STRING)["count"],
        },
        "string_literal_encoding_note": "T1 854027 字节仅含 52 个 NUL，非 NUL 结尾 UTF-8；"
                                        "为 IL2CPP 字典/压缩编码，故仅给出 dataIndex 与头部 hex 片段",
        "string_literal_samples": md.string_literals(20),
        "key_string_constants": md.key_string_constants((
            "game_plugin", "marshalling_init_game_plugin", "DllImportAttribute",
            "MonoPInvokeCallbackAttribute", "GameUISkin", "Skinning", "ThemeStyleSheet",
            "VisualTreeAsset", "UxmlAttribute", "Addressables", "ReloadSkinEvent",
        )),
        "assemblies": {"count": len(images), "names": images},
        "namespace_top": [{"namespace": k, "count": v} for k, v in nsc.most_common(40)],
        "si_fm_namespace_top": [
            {"namespace": k, "count": v} for k, v in nsc.most_common()
            if k.startswith(("SI.", "FM.", "Match.", "UI.", "Skin.", "Tactics.", "Database."))
        ][:40],
        "core_types": [
            {"index": t["index"], "namespace": t["namespace"], "name": t["name"],
             "methodCount": t["methodCount"], "fieldCount": t["fieldCount"],
             "propertyCount": t["propertyCount"]}
            for t in types if t["name"] in {
                "GameUISkin", "GameUISkinManager", "MarshallingWrappers", "EventToPlugin",
                "EventToPluginContext", "InteropChannels", "InteropDataHandler",
                "SIStylesheetParser", "FileSkinAssetLoader", "ConfinedSkinResolver",
                "ReloadSkinEvent", "PluginContextMenuContributor",
            }
        ],
    }
    (OUT / "metadata_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), "utf-8")

    # ---- 2) game_plugin_bridge_api.json ----
    bridge_types = []
    bridge_methods = []
    for t in types:
        full = f'{t["namespace"]}.{t["name"]}'
        if not any(k.lower() in full.lower() for k in BRIDGE_KEYS):
            continue
        ms = md.type_methods(t, methods)
        bridge_types.append({
            "index": t["index"], "namespace": t["namespace"], "name": t["name"],
            "methodStart": t["methodStart"], "methodCount": t["methodCount"],
            "methods": [m["name"] for m in ms],
            "fields": [f["name"] for f in md.type_fields(t, fields)],
        })
        for m in ms:
            if (m["name"].startswith("Marshal_")
                    or m["name"] in NATIVE_ENTRYPOINTS
                    or m["name"] in ("InitialisePlugin", "ShutdownPlugin",
                                     "SetManagedCallbacks", "FreeCsharpObject_SetFuncPtr",
                                     "ReportNativeError_SetFuncPtr")):
                bridge_methods.append({
                    "name": m["name"], "index": m["index"], "declaringType": full,
                })
    bridge = {
        "native_library": {
            "name": "game_plugin.dll",
            "present_in_game_directory": False,
            "evidence": "FM.GamePlugin.dll 程序集存在；GameAssembly.dll 导入 baselib.dll；"
                        "USYM 含 com.fm.gameplugin/Runtime/GamePlugin.cs 与 FM.GamePlugin.AutogenBindings.cs",
        },
        "gameassembly_imports": imports,
        "metadata_evidence": {
            "DllImportAttribute": md.contains_string("DllImportAttribute"),
            "MonoPInvokeCallbackAttribute": md.contains_string("MonoPInvokeCallbackAttribute"),
            "game_plugin_plugin_build_timestamp": md.contains_string("game_plugin_plugin_build_timestamp"),
            "marshalling_init_game_plugin": md.contains_string("marshalling_init_game_plugin"),
            "marshalling_shutdown_game_plugin": md.contains_string("marshalling_shutdown_game_plugin"),
        },
        "usym_source_evidence": usym,
        "bridge_types": bridge_types,
        "bridge_methods": bridge_methods,
        "native_entrypoints": list(NATIVE_ENTRYPOINTS),
    }
    (OUT / "game_plugin_bridge_api.json").write_text(
        json.dumps(bridge, ensure_ascii=False, indent=2), "utf-8")

    # ---- 3) ui_skin_architecture.json ----
    skin_types = []
    for t in types:
        full = f'{t["namespace"]}.{t["name"]}'
        low = full.lower()
        if any(k in low for k in ("skin", "stylesheet", "uxml", "uss", "theme",
                                  "visualtree", "addressable", "uielements")) \
                and (t["namespace"].startswith(("FM.", "SI.", "SIShared"))):
            skin_types.append({
                "index": t["index"], "namespace": t["namespace"], "name": t["name"],
                "methodCount": t["methodCount"], "fieldCount": t["fieldCount"],
            })
    ui = {
        "addressables": aa,
        "ui_framework": {
            "scripting_assemblies": [
                x for x in json.loads(SCRIPTING_ASSEMBLIES.read_text("utf-8"))["names"]
                if x.startswith(("FM.UI", "SI.UI", "SIShared.Skinning", "UXML", "SI.Lattice", "SI.Addressables"))
            ],
            "runtime_initialize_samples": [
                x for x in json.loads(RUNTIME_INIT.read_text("utf-8"))["root"]
                if x.get("assemblyName", "").startswith(("FM.", "SI."))
            ][:60],
            "skin_and_asset_classes": skin_types[:150],
            "skin_class_count": len(skin_types),
        },
        "conclusion": {
            "ui_stack": "Unity UI Toolkit (UIElements) + UXML 布局 + USS 样式表 + ThemeStyleSheet + Addressables 2.7.0 热加载",
            "替换路径": "ui-styles / ui-visualtreeassets / ui-fonts / ui-icons / ui-backgrounds bundle 为可替换资源；"
                        "逻辑位于 IL2CPP 中的 FM.UI / SI.UI / SIShared.Skinning，不可直接修改",
            "skin_loader": "SI.Lattice.uss.FileSkinAssetLoader / ConfinedSkinResolver / SIStylesheetParser",
            "skin_manager": "FM.UI.GameUISkinManager (Skin 属性、Initialise/Deinitialise、输入设备切换)",
            "bridge": "FM.GamePlugin.Bindings.MarshallingWrappers (78 个原生编组方法)",
        },
    }
    (OUT / "ui_skin_architecture.json").write_text(
        json.dumps(ui, ensure_ascii=False, indent=2), "utf-8")
    return summary, bridge, ui


# ---- 自测 ----
def selftest():
    failures = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    for name in ("metadata_summary.json", "game_plugin_bridge_api.json", "ui_skin_architecture.json"):
        p = OUT / name
        check(p.is_file(), f"missing artifact: {name}")

    md = Metadata()
    summary = json.loads((OUT / "metadata_summary.json").read_text("utf-8"))
    bridge = json.loads((OUT / "game_plugin_bridge_api.json").read_text("utf-8"))
    ui = json.loads((OUT / "ui_skin_architecture.json").read_text("utf-8"))

    check(md.sanity == SANITY, "sanity mismatch")
    check(md.version == VERSION, "version mismatch")
    check(len(md.tables) == HEADER_TABLES, "table count mismatch")
    check(summary["header"]["sanity"] == f"0x{SANITY:08X}", "JSON sanity mismatch")
    check(summary["header"]["version"] == VERSION, "JSON version mismatch")
    check(summary["header"]["header_bytes"] == HEADER_BYTES, "JSON header size mismatch")
    check(summary["source"]["size"] == len(md.data), "metadata size mismatch")
    check(summary["source"]["sha256"] == sha256(MD_PATH), "metadata sha256 mismatch")
    for t in md.tables:
        j = summary["tables"][t["index"]]
        check(all(j[k] == t[k] for k in ("offset", "size", "count", "stride")),
              f"table {t['index']} mismatch")

    types = md.types()
    methods = md.methods()
    fields = md.fields()
    images = md.images()
    nsc = md.namespace_counter(types)
    c = summary["counts"]
    check(c["assemblies"] == len(images), "assembly count mismatch")
    check(c["types"] == len(types), "type count mismatch")
    check(c["methods"] == len(methods), "method count mismatch")
    check(c["fields"] == len(fields), "field count mismatch")
    check(c["properties"] == md.t(T_PROPS)["count"], "property count mismatch")
    check(c["events"] == md.t(T_EVENTS)["count"], "event count mismatch")
    check(summary["assemblies"]["names"] == images, "assembly names mismatch")
    top = summary["namespace_top"]
    expect_top = nsc.most_common(40)
    check([(x["namespace"], x["count"]) for x in top] == expect_top, "namespace top mismatch")

    # 结构不变量：所有类型的 methodStart / fieldStart 范围合法
    check(all((t["methodCount"] == 0 and t["methodStart"] in (0, -1))
              or (0 <= t["methodStart"] < len(methods)
                  and t["methodStart"] + t["methodCount"] <= len(methods))
              for t in types), "methodStart invariant failed")
    check(all((t["fieldCount"] == 0 and t["fieldStart"] in (0, -1))
              or (0 <= t["fieldStart"] < len(fields)
                  and t["fieldStart"] + t["fieldCount"] <= len(fields))
              for t in types), "fieldStart invariant failed")

    # 桥接 API 一致性
    check(bridge["native_library"]["name"] == "game_plugin.dll", "bridge dll name")
    check(all(bridge["metadata_evidence"].values()), "bridge metadata evidence missing")
    check(all(x in methods for x in NATIVE_ENTRYPOINTS), "native entrypoints absent from method table")
    check(all(any(bm["name"] == x for bm in bridge["bridge_methods"]) for x in NATIVE_ENTRYPOINTS),
          "native entrypoints absent from bridge_methods JSON")
    bm_names = {bm["name"] for bm in bridge["bridge_methods"]}
    check(len(bm_names) >= 70, f"bridge method count too low: {len(bm_names)}")
    check(all(n in methods for n in bm_names), "some bridge methods not in metadata method table")
    mw = [b for b in bridge["bridge_types"] if b["name"] == "MarshallingWrappers"]
    check(len(mw) == 1 and mw[0]["methodCount"] == 78, "MarshallingWrappers method count != 78")
    check("baselib.dll" in bridge["gameassembly_imports"], "baselib.dll import missing")
    check(any("GamePlugin" in s for s in bridge["usym_source_evidence"]["gameplugin_paths"]),
          "USYM gameplugin source paths missing")

    # USYM / Addressables 一致性
    usym = parse_usym()
    check(usym == bridge["usym_source_evidence"], "USYM evidence mismatch")
    aa = parse_addressables()
    check(aa == ui["addressables"], "Addressables evidence mismatch")
    check(aa["settings"]["m_AddressablesVersion"] == "2.7.0", "Addressables version unexpected")
    groups = {g["group"]: g["count"] for g in aa["bundles"]["groups"]}
    check(groups.get("ui-styles", 0) >= 8, "ui-styles bundle group missing")
    check(groups.get("ui-visualtreeassets", 0) >= 6, "ui-visualtreeassets bundle group missing")
    check(ui["ui_framework"]["skin_class_count"] > 0, "skin class list empty")

    if failures:
        print("T03 SELFTEST FAILED:")
        for f in failures:
            print("  -", f)
        return 1
    print("T03 SELFTEST PASS")
    print(f"  metadata v{md.version}: {len(images)} assemblies / {len(types)} types / "
          f"{len(methods)} methods / {len(fields)} fields")
    print(f"  bridge methods: {len(bm_names)}; USYM source files: "
          f"{usym['source_file_count']}; Addressables bundles: {aa['bundles']['count']}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="T03 FM27 IL2CPP static verifier")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true", help="rebuild JSON artifacts")
    g.add_argument("--selftest", action="store_true", help="verify artifacts against source")
    args = ap.parse_args()
    if args.build:
        build()
        print(f"T03 BUILD OK -> {OUT}")
        return 0
    return selftest()


if __name__ == "__main__":
    sys.exit(main())
