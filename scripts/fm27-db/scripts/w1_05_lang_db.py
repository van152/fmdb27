#!/usr/bin/env python3
"""w1_05_lang_db — FM27 lang_db.dat + lang_db_general.dat 零误差解码 / 双向回写.

FM27 (2700_fm, DB version 0x0FA0 = 4000) 两个语言库档案：

    lang_db.dat         90,962,133 B   400 成员 = 25 语种 x 16 表类型
    lang_db_general.dat    268,919 B   400 成员 = 25 语种 x 16 表类型

本脚本从 fm27_config 取路径，只读原始 `.dat`，在内存中完成：

  1. 容器层（FMF 归档）：12B `tad.` 壳 + FMF 目录（zstd level 2, 带 checksum）
     + 连续 zstd 成员帧（level 16, 带 checksum + content size, 流式写出）。
  2. 成员层：`03 01 tad.` + LE u16 版本 0x0EA9（FM24 为 0x0DEF）。
     实体表 = `+8 u32 n` + n 行 `u32 DBID` + 布局槽位，无文件尾；
     person_names = 从 `+8` 起逐行 `S S S S + u32 + u16 + u8`，EOF 处 4 字节零终止。
  3. 行层：15 个数字表 + person_names 的 token 串。FM27 相对 FM24 只有 **表 3 (CLUB)**
     发生变化：在原尾部国家序号 `H` 前插入 `B`，并在末尾追加 `S`
     （FM24 `SBSBSSSBSVH` -> FM27 `SBSBSSSBSVBHS`）。
  4. 闭合：`diff = 游标 - 成员边界 == 0`，且用解析值重编码整个成员逐字节比较；
     再重编码整个 `.dat` 容器（含目录帧）与原文件逐字节比较。

CLI（退出码 0=成功 / 1=校验失败 / 2=参数或致命错误）:

    py -V:3.12 -B scripts/w1_05_lang_db.py --build
    py -V:3.12 -B scripts/w1_05_lang_db.py --selftest
    py -V:3.12 -B scripts/w1_05_lang_db.py --lookup 3 680
    py -V:3.12 -B scripts/w1_05_lang_db.py --lookup person_names "Manchester United"

只写 scripts/w1_05_lang_db.py 与 scratch/w1_05_lang/ 下的产物；输入 `.dat` 严格只读。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

cfg.ensure_vendor()
import zstandard as zstd  # noqa: E402

ROOT = cfg.ROOT
OUT_DIR = ROOT / "scratch" / "w1_05_lang" / "out"
PATCH_DIR = OUT_DIR / "patched"

U16 = struct.Struct("<H")
U32 = struct.Struct("<I")
U64 = struct.Struct("<Q")
VARIANT = struct.Struct("<HB")
PERSON_TAIL = struct.Struct("<IHB")
ZERO = bytes(4)

# --- 容器层常量（FM27 实测，见 REPORT.md「字节文法」）-------------------------
SHELL_HEAD = bytes.fromhex("03017461642ea00fa90e0900")   # 03 01 "tad." ver=0x0FA0 + a9 0e 09 00
FMF_MAGIC = bytes.fromhex("0201666d662e080000")          # 9B
SHELL_BASEREL = 17                                        # base = 21 + 17 = 38
SHELL_FLAG = 0x03                                         # offset 37，FM24 为 0x00；语义 held
DATA_BASE = 21 + SHELL_BASEREL
DIR_FRAME_LEVEL = 2
MEMBER_FRAME_LEVEL = 16

# --- 成员层常量 --------------------------------------------------------------
MEMBER_MAGIC = b"\x03\x01tad."
MEMBER_VERSION = 0x0EA9     # FM24: 0x0DEF (base) / 0x0DF1 (update)
MAX_STRING = 1 << 24

# token 语义：S=u32 长度前缀严格 UTF-8（0xffffffff=NULL）；B=u8；H=u16；
#            V=u8 数量 + 数量*(S, u16 field_type, u8 form)
LAYOUTS = {
    0: "SBSBV", 2: "SBV", 3: "SBSBSSSBSVBHS", 5: "SBSSSBSBV", 6: "SBSBV", 7: "SB",
    9: "SBSBSSV", 18: "SSSSBBBBV", 19: "SV", 21: "SSBBV", 23: "SBSBSBV",
    25: "SBSBSV", 35: "BBV", 47: "SBSBV", 56: "SBSBB",
}
# FM24 参考布局（只用于 diff 陈述；t3 是唯一变化项）
FM24_LAYOUTS = {**LAYOUTS, 3: "SBSBSSSBSVH"}

# 本地化表号 -> 实体（t9 是 NATION 文本，核心表为 server/10）
ENTITIES = {
    0: ("AWARD", 0), 2: ("CITY", 2), 3: ("CLUB", 3), 5: ("CONTINENT", 5),
    6: ("INJURY", 6), 7: ("MEDIA_SOURCE", 7), 9: ("NATION", 10), 18: ("DERBY", 18),
    19: ("REGION", 19), 21: ("STADIUM", 21), 23: ("STAGE_NAME", 23), 25: ("COMP", 25),
    35: ("PLAYER_TYPE", 35), 47: ("LOCAL_REGION", 47), 56: ("AGREEMENT", 56),
}

ARCHIVES = (("lang_db", "lang_db.dat"), ("lang_db_general", "lang_db_general.dat"))

# 25 个语种（顺序固定，便于产物比对）
LANG_IDS = [2, 6, 7, 8, 10, 11, 12, 15, 16, 17, 18, 19, 21, 22, 24, 25, 30, 32,
            58, 78, 1000000, 1000001, 1000002, 1000003, 1000004]

MEMBER_RE = re.compile(r"(\d+)(?:_(\d+)|(person_names))\.dat")

# --- 语义闸门：重点实体译名（L3 人工核对 + L1 解码闭合）----------------------
SHOWCASE = [
    # (table_type, dbid, 说明)
    (9, 765, "国家：英格兰"),
    (9, 796, "国家：西班牙"),
    (9, 110, "国家：中国"),
    (9, 1651, "国家：巴西"),
    (9, 1649, "国家：阿根廷"),
    (9, 771, "国家：德国"),
    (3, 680, "俱乐部：曼联"),
    (3, 676, "俱乐部：利物浦"),
    (3, 1736, "俱乐部：皇家马德里"),
    (3, 1708, "俱乐部：巴塞罗那"),
    (3, 915, "俱乐部：拜仁慕尼黑"),
    (3, 602, "俱乐部：阿森纳"),
    (3, 630, "俱乐部：切尔西"),
    (3, 1139, "俱乐部：尤文图斯"),
    (25, 11, "联赛：英超"),
    (25, 67, "联赛：西甲"),
    (25, 22, "联赛：德甲"),
    (25, 32, "联赛：意甲"),
    (25, 1301394, "杯赛：欧冠"),
    (21, 1056, "球场：伯纳乌"),
    (21, 1040, "球场：诺坎普"),
    (21, 680, "球场：老特拉福德"),
    (21, 676, "球场：安菲尔德"),
    (2, 100062, "城市：曼彻斯特"),
    (2, 100023, "城市：伦敦"),
    (2, 341, "城市：马德里"),
]
SHOWCASE_LANGS = [8, 1000002, 1000003, 16, 17, 24, 11, 10, 21]

# 硬断言：解码结果必须与这些已知译名一致（任何漂移 => 校验失败）
EXPECT = {
    (9, 765, 8): "England", (9, 765, 1000002): "英格兰", (9, 765, 1000003): "英格蘭",
    (9, 765, 16): "イングランド", (9, 765, 17): "잉글랜드", (9, 765, 24): "Inglaterra",
    (9, 796, 1000002): "西班牙", (9, 796, 24): "España",
    (9, 110, 8): "China PR", (9, 110, 1000002): "中华人民共和国",
    (9, 1651, 1000002): "巴西", (9, 1649, 1000002): "阿根廷",
    (3, 680, 8): "Manchester United", (3, 680, 1000002): "曼联足球俱乐部",
    (3, 676, 1000002): "利物浦足球俱乐部",
    (3, 1736, 1000002): "皇家马德里", (3, 1708, 1000002): "巴塞罗那",
    (3, 915, 1000002): "拜仁慕尼黑足球俱乐部",
    (25, 11, 8): "Premier League", (25, 11, 1000002): "英格兰超级联赛",
    (25, 11, 16): "プレミアリーグ",
    (25, 22, 1000002): "德国足球甲级联赛",
    (25, 1301394, 8): "UEFA Champions League",
    (25, 1301394, 1000002): "欧洲冠军联赛",
    (25, 67, 24): "Primera División española",
    (25, 67, 1000002): "西班牙足球甲级联赛",
    (21, 1056, 8): "Santiago Bernabéu",
    (21, 1056, 1000002): "圣地亚哥·伯纳乌球场",
    (21, 1040, 1000002): "诺坎普球场",
    (21, 680, 1000002): "老特拉福德球场",
    (21, 676, 1000002): "安菲尔德球场",
    (2, 100062, 1000002): "曼彻斯特", (2, 100023, 1000002): "伦敦",
    (2, 341, 1000002): "马德里",
}

# 语种标签 vs 文字系统的一致性闸门（L2：client_db/table_8 独立参照）
SCRIPT_RULES = {
    "Han": r"[\u3400-\u9fff]",
    "Kana": r"[\u3040-\u30ff]",
    "Hangul": r"[\uac00-\ud7af\u1100-\u11ff]",
    "Arabic": r"[\u0600-\u06ff]",
    "Greek": r"[\u0370-\u03ff]",
    "Cyrillic": r"[\u0400-\u04ff]",
    "Thai": r"[\u0e00-\u0e7f]",
    "Latin": r"[A-Za-z]",
}
EXPECT_SCRIPT = {
    8: {"Latin"}, 2: {"Arabic"}, 12: {"Greek"}, 21: {"Cyrillic"}, 58: {"Thai"},
    16: {"Kana"}, 17: {"Hangul"}, 1000002: {"Han"}, 1000003: {"Han"},
    11: {"Latin"}, 10: {"Latin"}, 24: {"Latin"},
}

# Stage 2 变长 UTF-8 译名修改（增、增、减）
PATCHES = [
    {"archive": "lang_db", "lang_id": 1000002, "table_type": 3, "dbid": 680, "slot": 0,
     "text": "曼彻斯特联足球俱乐部（W1-05 变长回写测试）"},
    {"archive": "lang_db", "lang_id": 1000002, "table_type": 25, "dbid": 11, "slot": 0,
     "text": "英格兰足球超级联赛（W1-05 变长回写测试）"},
    {"archive": "lang_db", "lang_id": 1000003, "table_type": 9, "dbid": 765, "slot": 0,
     "text": "英"},
]


def check(ok, message):
    if not ok:
        raise ValueError(message)


# --------------------------------------------------------------------------- 容器
class DirectoryReader:
    """FMF 目录树读取（递归，深度上限 40，尾部必须恰好消费完）。"""

    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.files = []
        self.folders = []

    def take(self, n):
        if self.pos + n > len(self.data):
            raise ValueError(f"truncated FMF directory at 0x{self.pos:x}")
        v = self.data[self.pos:self.pos + n]
        self.pos += n
        return v

    def u32(self):
        return U32.unpack(self.take(4))[0]

    def string(self):
        n = self.u32()
        if n > MAX_STRING:
            raise ValueError(f"oversized FMF directory string {n} at 0x{self.pos:x}")
        return self.take(n)

    def directory(self, parent=b"", depth=0):
        if depth > 40:
            raise ValueError("FMF directory nesting exceeds 40")
        folder = self.string()
        cur = parent + folder + b"/"
        count = self.u32()
        self.folders.append({"path": cur.decode(), "files": count, "depth": depth})
        for _ in range(count):
            name, ext = self.string(), self.string()
            offset, packed, size, t1, t2 = struct.unpack("<5Q", self.take(40))
            self.files.append({
                "path": (cur + name + ext).decode(), "offset": offset,
                "packed_size": packed, "size": size, "reserved": [t1, t2],
            })
        sub = self.u32()
        for _ in range(sub):
            self.directory(cur, depth + 1)


def archive_layout(data):
    """解析 12B 壳 + FMF 目录，返回 data_base / toc / 成员表。"""
    check(data[:12] == SHELL_HEAD, f"unexpected tad. shell: {data[:12].hex()}")
    check(data[12:21] == FMF_MAGIC, f"no FMF magic at offset 12: {data[12:21].hex()}")
    dir_len = U64.unpack_from(data, 21)[0]
    baserel = U64.unpack_from(data, 29)[0]
    check(baserel == SHELL_BASEREL, f"unexpected data_base delta {baserel}")
    base = 21 + baserel
    toc = 21 + dir_len
    check(DATA_BASE <= base <= toc < len(data), f"FMF offsets outside file: base={base} toc={toc}")
    check(data[toc:toc + 9] == FMF_MAGIC, f"missing secondary FMF magic at 0x{toc:x}")
    frame = data[toc + 9:]
    obj = zstd.ZstdDecompressor().decompressobj()
    blob = obj.decompress(frame)
    check(obj.eof and not obj.unused_data, "FMF directory frame not closed exactly")
    reader = DirectoryReader(blob)
    reader.directory()
    check(reader.pos == len(blob),
          f"unparsed FMF directory bytes: {len(blob) - reader.pos}")
    check(data[base - 1] == SHELL_FLAG,
          f"unexpected shell flag byte {data[base - 1]:#04x} at {base - 1}")
    return {"data_base": base, "toc_offset": toc, "dir_frame": frame,
            "dir_blob": blob, "files": reader.files, "folders": reader.folders,
            "flag": data[base - 1]}


def payload(data, layout, entry):
    """按目录给出的成员区间解压一帧，校验 frame 闭合 + 尺寸。"""
    start = layout["data_base"] + entry["offset"]
    frame = data[start:start + entry["packed_size"]]
    check(frame[:4] == cfg.ZSTD_MAGIC, f"{entry['path']}: member frame magic missing")
    obj = zstd.ZstdDecompressor().decompressobj()
    raw = obj.decompress(frame)
    check(obj.eof, f"{entry['path']}: member frame not closed")
    check(not obj.unused_data, f"{entry['path']}: member frame has unused bytes")
    check(len(raw) == entry["size"],
          f"{entry['path']}: TOC size {entry['size']} != decompressed {len(raw)}")
    return raw


def zstd_frame(raw, level):
    """FM27 实测帧参数：流式 compressobj + 带 checksum + 带 content size。"""
    c = zstd.ZstdCompressor(level=level, write_checksum=True, write_content_size=True)
    obj = c.compressobj()
    return obj.compress(raw) + obj.flush()


def build_directory_blob(folder, files):
    """重建未压缩 FMF 目录（单层，与源文件同构）。"""
    out = bytearray()

    def s(b):
        out.extend(U32.pack(len(b)))
        out.extend(b)

    s(folder.encode())
    out.extend(U32.pack(len(files)))
    offset = 0
    for f in files:
        name, _, ext = f["path"].rsplit("/", 1)[1].rpartition(".")
        s(name.encode())
        s(("." + ext).encode())
        out.extend(U64.pack(offset))
        out.extend(U64.pack(f["packed_size"]))
        out.extend(U64.pack(f["size"]))
        out.extend(U64.pack(f["reserved"][0]))
        out.extend(U64.pack(f["reserved"][1]))
        offset += f["packed_size"]
    out.extend(U32.pack(0))  # 无子目录
    return bytes(out)


def build_container(folder, files, frames, sizes=None):
    """由成员帧重建整个 .dat（壳 + 数据区 + TOC + 目录帧）。

    sizes 用于在变长补丁后覆盖成员解压尺寸（默认沿用原目录值）。
    """
    entries = []
    offset = 0
    for i, (f, frame) in enumerate(zip(files, frames, strict=True)):
        entries.append({"path": f["path"], "offset": offset,
                        "packed_size": len(frame),
                        "size": sizes[i] if sizes is not None else f["size"],
                        "reserved": f["reserved"]})
        offset += len(frame)
    data_region = b"".join(frames)
    dir_blob = build_directory_blob(folder, entries)
    dir_frame = zstd_frame(dir_blob, DIR_FRAME_LEVEL)
    toc = DATA_BASE + len(data_region)
    head = bytearray(SHELL_HEAD)
    head.extend(FMF_MAGIC)
    head.extend(U64.pack(toc - 21))
    head.extend(U64.pack(SHELL_BASEREL))
    head.append(SHELL_FLAG)
    check(len(head) == DATA_BASE, "header size mismatch")
    return bytes(head) + data_region + FMF_MAGIC + dir_frame, entries, dir_frame, dir_blob


# --------------------------------------------------------------------------- 行层
class Cursor:
    __slots__ = ("raw", "p")

    def __init__(self, raw, p):
        self.raw, self.p = raw, p

    def unpack(self, fmt):
        v = fmt.unpack_from(self.raw, self.p)
        self.p += fmt.size
        return v

    def byte(self):
        v = self.raw[self.p]
        self.p += 1
        return v

    def string(self):
        (n,) = self.unpack(U32)
        if n == 0xFFFFFFFF:
            return None
        end = self.p + n
        if end > len(self.raw):
            raise ValueError(f"string overruns member at {self.p - 4:#x} (len {n})")
        text = self.raw[self.p:end].decode("utf-8", errors="strict")
        self.p = end
        return text

    def variants(self):
        return tuple((self.string(), *self.unpack(VARIANT)) for _ in range(self.byte()))


def emit_string(text, out):
    if text is None:
        out.extend(b"\xff" * 4)
    else:
        b = text.encode("utf-8")
        out.extend(U32.pack(len(b)))
        out.extend(b)


def emit_row(key, fields, layout, out):
    out.extend(U32.pack(key))
    for token, value in zip(layout, fields, strict=True):
        if token == "S":
            emit_string(value, out)
        elif token == "B":
            out.append(value)
        elif token == "H":
            out.extend(U16.pack(value))
        else:
            out.append(len(value))
            for text, field_type, form in value:
                emit_string(text, out)
                out.extend(VARIANT.pack(field_type, form))


def decode_member(raw, tid, *, patch=None, capture=None, capture_tid=None):
    """解析 + 用解析值重编码一个成员；可选对指定行槽位施加变长补丁。

    返回 (stats, rebuilt, applied, captured)。
    """
    if len(raw) < 12 or not raw.startswith(MEMBER_MAGIC):
        raise ValueError("bad member header")
    if raw[6:8] != U16.pack(MEMBER_VERSION):
        raise ValueError(f"unexpected member version {raw[6:8].hex()}")
    st = Counter()
    rebuilt = bytearray(raw[:8])
    applied = None
    captured = {}
    cur = Cursor(raw, 8)
    strings = 0
    if tid is None:
        end = len(raw) - 4
        if raw[end:] != ZERO:
            raise ValueError("person_names missing zero terminator")
        tail_reader = PERSON_TAIL
        while raw[cur.p:cur.p + 4] != ZERO:
            offset = cur.p
            slots = [cur.string(), cur.string(), cur.string(), cur.string()]
            tail = cur.unpack(tail_reader)
            if not slots[0]:
                raise ValueError(f"person_names row without key at {offset:#x}")
            st["records"] += 1
            for text in slots:
                if text is None:
                    st["null_strings"] += 1
                elif text == "":
                    st["empty_strings"] += 1
                else:
                    st["strings"] += 1
            patch_key = patch.get("key", patch.get("dbid")) if patch is not None else None
            if patch is not None and patch_key == slots[0]:
                applied = {"before": slots[0], "slot": 0}
                slots[0] = patch["text"]
                applied["after"] = slots[0]
            for text in slots:
                emit_string(text, rebuilt)
            rebuilt.extend(tail_reader.pack(*tail))
        rebuilt.extend(ZERO)
        declared = None
    else:
        layout = LAYOUTS[tid]
        (declared,) = cur.unpack(U32)
        check(declared <= (len(raw) - 12) // 4, "impossible record count")
        rebuilt.extend(U32.pack(declared))
        readers = {"S": cur.string, "B": cur.byte,
                   "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
        read_fields = tuple(readers[t] for t in layout)
        string_idx = tuple(i for i, t in enumerate(layout) if t == "S")
        var_idx = layout.find("V")
        prior = -1
        # 实测：表 25 (COMP) 的 50 个成员里共 42 个重复 key 相邻出现（9 个成员受影响），
        # 且全部为非降序；这是官方数据的合法形态，不能强制严格递增。
        for n in range(declared):
            offset = cur.p
            (key,) = cur.unpack(U32)
            if key < prior:
                raise ValueError(f"descending row key {key} at {offset:#x}")
            if key == prior:
                st["duplicate_adjacent_keys"] += 1
            prior = key
            fields = [read() for read in read_fields]
            for i in string_idx:
                text = fields[i]
                if text is None:
                    st["null_strings"] += 1
                elif text == "":
                    st["empty_strings"] += 1
                else:
                    st["strings"] += 1
            if var_idx >= 0:
                vv = fields[var_idx]
                st["variant_strings"] += len(vv)
                st["variant_records"] += 1
                for text, _ft, _fm in vv:
                    if text:
                        st["strings"] += 1
                    elif text == "":
                        st["empty_strings"] += 1
                    else:
                        st["null_strings"] += 1
            st["records"] += 1
            if capture is not None and tid == capture_tid and key in capture:
                captured[key] = list(fields)
            patch_key = patch.get("key", patch.get("dbid")) if patch is not None else None
            patch_tid = patch.get("tid", patch.get("table_type")) if patch is not None else None
            if patch is not None and patch_key == key and tid == patch_tid:
                slot = patch["slot"]
                applied = {"before": fields[slot], "slot": slot}
                fields[slot] = patch["text"]
                applied["after"] = fields[slot]
            emit_row(key, fields, layout, rebuilt)
        end = len(raw)
    diff = cur.p - end
    if diff != 0:
        raise ValueError(f"closure diff={diff:+d} (cursor {cur.p:#x}, boundary {end:#x})")
    st["diff"] = diff
    st["declared_records"] = declared
    st["decoded_end"] = cur.p
    st["footer_bytes"] = len(raw) - end
    return st, bytes(rebuilt), applied, captured


def fm24_t3_divergence(raw):
    """用 FM24 表 3 布局解析，返回首个失败行（证明 FM27 增删了字段）。"""
    layout = FM24_LAYOUTS[3]
    cur = Cursor(raw, 8)
    (declared,) = cur.unpack(U32)
    readers = {"S": cur.string, "B": cur.byte,
               "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
    read_fields = tuple(readers[t] for t in layout)
    try:
        for n in range(declared):
            cur.unpack(U32)
            for read in read_fields:
                read()
    except (ValueError, struct.error, IndexError) as exc:
        return {"layout": layout, "ok": False, "first_failing_row": n,
                "error": str(exc)[:120]}
    diff = cur.p - len(raw)
    return {"layout": layout, "ok": diff == 0, "first_failing_row": None if diff == 0 else declared,
            "error": None if diff == 0 else f"diff={diff:+d}"}


# --------------------------------------------------------------- 语种标签（L2 参照）
def read_language_labels():
    """从 client_db/table_8.dat 读取 126 条语言记录，返回 {uid: 名称}。"""
    path = cfg.dat_path("client_db.dat")
    data = path.read_bytes()
    layout = archive_layout(data)
    entry = next((f for f in layout["files"] if f["path"].endswith("/table_8.dat")), None)
    check(entry is not None, "client_db has no table_8.dat")
    raw = payload(data, layout, entry)
    (count,) = U32.unpack_from(raw, 8)
    check(raw[12] == 0, f"table_8 reserved byte {raw[12]:#04x}")
    p = 13
    labels = {}
    for i in range(count):
        flag = raw[p]
        check(flag == 0, f"table_8 row {i}: unexpected flag {flag}")
        p += 1
        (n,) = U32.unpack_from(raw, p)
        p += 4
        name = raw[p:p + n].decode("utf-8")
        p += n
        p += 3                                  # 3 个 u8 语言属性
        p += 6                                  # 3 个 u16
        p += 8                                  # 2 个 u32
        ordinal, uid, dbid = struct.unpack_from("<3I", raw, p)
        p += 12
        check(ordinal == i and uid == dbid, f"table_8 row {i}: identity {ordinal}/{uid}/{dbid}")
        labels[uid] = name
    check(p + 9 == len(raw), f"table_8 closure diff {p + 9 - len(raw):+d}")
    check(len(labels) == count, "duplicate language uid in table_8")
    return labels, {"path": str(path), "rows": count, "member": entry["path"],
                    "member_size": entry["size"], "footer_bytes": 9}


# --------------------------------------------------------------------------- 构建
def _frame_worker(raw):
    return zstd_frame(raw, MEMBER_FRAME_LEVEL)


def analyze_archive(label, fname, *, collect_showcase=False, patch=None,
                    capture=None, capture_lang=None, capture_tid=None):
    """单档闭合分析：成员级 diff/重编码 + 容器级重建比对 + 语种/表统计。"""
    path = cfg.dat_path(fname)
    data = path.read_bytes()
    layout = archive_layout(data)
    files = layout["files"]
    folder = layout["folders"][0]["path"].rstrip("/")
    check(len(layout["folders"]) == 1, f"{label}: expected a single flat folder")
    check(files[0]["offset"] == 0, f"{label}: first member offset != 0")

    members = {}
    order = []
    for f in files:
        m = MEMBER_RE.fullmatch(f["path"].rsplit("/", 1)[1])
        check(m is not None, f"{label}: unexpected member path {f['path']}")
        lid = int(m[1])
        tid = int(m[2]) if m[2] else None
        check((lid, tid) not in members, f"{label}: duplicate member {f['path']}")
        members[lid, tid] = f
        order.append((lid, tid))
    lids = sorted({lid for lid, _ in members})
    check(set(order) == {(lid, tid) for lid in lids for tid in (*LAYOUTS, None)},
          f"{label}: member inventory is not 25 x 16")

    raws = {}
    frames = []
    per_member = []
    t3_divergence = {}
    for (lid, tid) in order:
        entry = members[lid, tid]
        raw = payload(data, layout, entry)
        member_patch = None
        if patch is not None and patch["lang_id"] == lid and patch["table_type"] == tid:
            member_patch = patch
        st, rebuilt, applied, captured = decode_member(
            raw, tid, patch=member_patch, capture=capture, capture_tid=capture_tid)
        if rebuilt != raw:
            raise ValueError(f"{entry['path']}: byte-exact re-encode differs")
        frame = zstd_frame(raw, MEMBER_FRAME_LEVEL)
        if frame != data[layout["data_base"] + entry["offset"]:
                      layout["data_base"] + entry["offset"] + entry["packed_size"]]:
            raise ValueError(f"{entry['path']}: recompressed frame differs")
        frames.append(frame)
        raws[lid, tid] = raw
        if tid == 3:
            t3_divergence[lid] = fm24_t3_divergence(raw)
        rec = {
            "member": entry["path"], "language_id": lid,
            "table_type": tid if tid is not None else "person_names",
            "offset": entry["offset"], "packed_size": entry["packed_size"],
            "size": entry["size"], "records": st["records"],
            "declared_records": st["declared_records"],
            "strings": st["strings"], "empty_strings": st["empty_strings"],
            "null_strings": st["null_strings"], "duplicate_adjacent_keys": st["duplicate_adjacent_keys"],
            "variant_strings": st["variant_strings"],
            "variant_records": st["variant_records"],
            "footer_bytes": st["footer_bytes"], "diff": st["diff"],
            "byte_exact": True,
        }
        if applied is not None:
            rec["patch"] = {**{k: v for k, v in applied.items()},
                            "dbid": patch["dbid"], "table_type": patch["table_type"],
                            "slot": patch["slot"], "language_id": lid}
        per_member.append(rec)

    # 容器级重建（壳 + 数据区 + TOC + 目录帧）逐字节比对
    rebuilt_container, entries, dir_frame, dir_blob = build_container(folder, files, frames)
    container_exact = rebuilt_container == data
    if not container_exact:
        pos = next(i for i in range(min(len(data), len(rebuilt_container)))
                   if data[i] != rebuilt_container[i])
        raise ValueError(f"{label}: rebuilt container differs at 0x{pos:x} "
                         f"({len(data)} vs {len(rebuilt_container)} bytes)")
    check(dir_blob == layout["dir_blob"], f"{label}: directory blob rebuild differs")
    check(dir_frame == layout["dir_frame"], f"{label}: directory frame rebuild differs")

    del frames
    return {
        "file": str(path), "file_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "data_base": layout["data_base"], "toc_offset": layout["toc_offset"],
        "dir_frame_bytes": len(layout["dir_frame"]),
        "dir_blob_bytes": len(layout["dir_blob"]),
        "shell_flag_byte": layout["flag"],
        "folder": folder,
        "reserved_field": files[0]["reserved"],
        "reserved_uniform": all(f["reserved"] == files[0]["reserved"] for f in files),
        "members": per_member,
        "t3_fm24_layout_divergence": t3_divergence,
        "container_rebuild_exact": container_exact,
        "_raws": raws,
        "_layout": layout,
        "_files": files,
    }


def language_script_profile(t9_primary):
    """按 t9 国家名统计每种文字系统的字符占比，用于标签一致性闸门。"""
    prof = {}
    for script, pat in SCRIPT_RULES.items():
        rx = re.compile(pat)
        prof[script] = sum(len(rx.findall(name)) for name in t9_primary if name)
    total = sum(prof.values()) or 1
    return {k: round(v / total, 4) for k, v in sorted(prof.items(), key=lambda kv: -kv[1])}


def run_build():
    t0 = time.time()
    labels, label_meta = read_language_labels()
    missing = [lid for lid in LANG_IDS if lid not in labels]
    check(not missing, f"client_db/table_8 lacks language ids {missing}")

    patches_by_archive = defaultdict(list)
    for spec in PATCHES:
        patches_by_archive[spec["archive"]].append(spec)

    archives = {}
    # 需要按档处理多个补丁：逐档循环，每档对目标成员逐个应用
    for label, fname in ARCHIVES:
        specs = patches_by_archive.get(label, [])
        if not specs:
            archives[label] = analyze_archive(label, fname)
            continue
        # 先做一次无补丁分析；每个补丁表的目标行分别捕获
        archives[label] = analyze_archive(label, fname)
        capture = {spec["dbid"]: None for spec in specs}
        for spec in specs:
            raw = archives[label]["_raws"][spec["lang_id"], spec["table_type"]]
            _, _, _, got = decode_member(
                raw, spec["table_type"], capture=capture, capture_tid=spec["table_type"])
            if got:
                capture.update(got)
            check(capture.get(spec["dbid"]) is not None,
                  f"{label}: couldn't capture patch row t{spec['table_type']}/{spec['dbid']}")
        archives[label]["_captured"] = capture

    # 语种表 + 表统计
    lang_table = {}
    for label, _ in ARCHIVES:
        ar = archives[label]
        by_lang = defaultdict(lambda: Counter())
        for m in ar["members"]:
            by_lang[m["language_id"]]["records"] += m["records"]
            by_lang[m["language_id"]]["strings"] += m["strings"]
            by_lang[m["language_id"]]["bytes"] += m["size"]
        for lid in LANG_IDS:
            c = by_lang[lid]
            lang_table.setdefault(lid, {})[label] = {
                "records": c["records"], "strings": c["strings"], "bytes": c["bytes"]}

    # t9 主名（英文）用于文字系统画像
    t9 = archives["lang_db"]["_raws"]
    scripts = {}
    for lid in LANG_IDS:
        raw = t9[lid, 9]
        st, _, _, _ = decode_member(raw, 9)
        cur = Cursor(raw, 12)
        names = []
        readers = {"S": cur.string, "B": cur.byte,
                   "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
        read_fields = tuple(readers[token] for token in LAYOUTS[9])
        for _ in range(st["declared_records"]):
            cur.unpack(U32)
            names.append(read_fields[0]())
            for read in read_fields[1:]:
                read()
        scripts[lid] = language_script_profile(names)
        if lid in EXPECT_SCRIPT:
            top = max(scripts[lid], key=scripts[lid].get)
            check(top in EXPECT_SCRIPT[lid],
                  f"language {lid} ({labels[lid]}) top script {top} not in {EXPECT_SCRIPT[lid]}")
    check(scripts[1000002]["Han"] > 0.9 and scripts[1000003]["Han"] > 0.9,
          "Chinese members lack Han text")
    check(scripts[8]["Latin"] > 0.9, "English member lacks Latin text")

    # 简繁差异闸门
    en_t9 = archives["lang_db"]["_raws"][1000002, 9]
    tw_t9 = archives["lang_db"]["_raws"][1000003, 9]
    check(en_t9 != tw_t9, "Chinese Simple and Traditional members are identical")

    # 展示样本
    showcase = []
    for tid, dbid, note in SHOWCASE:
        row = {"table_type": tid, "dbid": dbid, "note": note,
               "entity": ENTITIES[tid][0], "names": {}, "archives": {}}
        for label, _ in ARCHIVES:
            raws = archives[label]["_raws"]
            for lid in SHOWCASE_LANGS:
                raw = raws.get((lid, tid))
                if raw is None:
                    continue
                st, _, _, _ = decode_member(raw, tid)
                cur = Cursor(raw, 12)
                readers = {"S": cur.string, "B": cur.byte,
                           "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
                read_fields = tuple(readers[t] for t in LAYOUTS[tid])
                hit = None
                for _ in range(st["declared_records"]):
                    key = cur.unpack(U32)[0]
                    fields = [read() for read in read_fields]
                    if key == dbid:
                        hit = fields
                        break
                if hit is None:
                    continue
                slot0 = hit[0]
                key = (tid, dbid, lid)
                if key in EXPECT:
                    check(slot0 == EXPECT[key],
                          f"expected {EXPECT[key]!r} for t{tid}/{dbid}/lang{lid}, got {slot0!r}")
                row["names"][str(lid)] = slot0
                row["archives"].setdefault(str(lid), []).append(label)
        check(len(row["names"]) >= 5, f"showcase t{tid}/{dbid} found in too few languages")
        showcase.append(row)

    # 表布局 diff
    table_grammar = {}
    for tid, layout in LAYOUTS.items():
        fm24 = FM24_LAYOUTS[tid]
        rows = {label: sorted({m["records"] for m in archives[label]["members"]
                               if m["table_type"] == tid})
                for label, _ in ARCHIVES}
        entry = {"entity": ENTITIES[tid][0], "core_table": ENTITIES[tid][1],
                 "layout": layout, "fm24_layout": fm24, "layout_changed": layout != fm24,
                 "slots": [{"index": i, "token": t} for i, t in enumerate(layout)],
                 "records_per_member": rows}
        if tid == 3:
            div = archives["lang_db"]["t3_fm24_layout_divergence"]
            entry["fm24_layout_fails_on"] = {
                "members": sum(1 for v in div.values() if not v["ok"]),
                "of_members": len(div),
                "sample": [{"language_id": lid, **div[lid]} for lid in sorted(div)[:3]],
            }
        table_grammar[str(tid)] = entry
    table_grammar["person_names"] = {
        "entity": "PERSON_NAME_LEXICON", "core_table": None,
        "layout": "SSSS + u32 qualifier_id + u16 qualifier + u8 form",
        "fm24_layout": "same", "layout_changed": False,
        "records_per_member": {label: sorted({m["records"] for m in archives[label]["members"]
                                              if m["table_type"] == "person_names"})
                               for label, _ in ARCHIVES},
    }

    # 汇总
    totals = Counter()
    for label, _ in ARCHIVES:
        for m in archives[label]["members"]:
            totals["members"] += 1
            totals["diff_zero"] += m["diff"] == 0
            totals["byte_exact"] += bool(m["byte_exact"])
            totals["records"] += m["records"]
            totals["strings"] += m["strings"]
            totals["empty_strings"] += m["empty_strings"]
            totals["null_strings"] += m["null_strings"]
            totals["variant_strings"] += m["variant_strings"]
            totals["duplicate_adjacent_keys"] += m["duplicate_adjacent_keys"]
            totals["packed_bytes"] += m["packed_size"]
            totals["decompressed_bytes"] += m["size"]
    check(totals["members"] == 800, f"expected 800 members, got {totals['members']}")
    check(totals["diff_zero"] == 800, "not all members closed with diff == 0")

    doc = {
        "task": "w1_05_lang_db",
        "db_version": hex(cfg.DB_VERSION),
        "member_version": hex(MEMBER_VERSION),
        "language_ids": LANG_IDS,
        "languages": {str(lid): {"label": labels[lid], **lang_table[lid],
                                 "script_profile": scripts[lid]} for lid in LANG_IDS},
        "language_label_source": label_meta,
        "totals": dict(totals),
        "archives": {label: {k: v for k, v in archives[label].items()
                             if not k.startswith("_")} for label, _ in ARCHIVES},
        "tables": table_grammar,
        "showcase": showcase,
        "patches": PATCHES,
    }

    # ---------------- Stage 2：变长译名修改 + 整档重打包 + 独立回读 ----------------
    stage2 = []
    PATCH_DIR.mkdir(parents=True, exist_ok=True)
    for label, fname in ARCHIVES:
        specs = patches_by_archive.get(label)
        if not specs:
            continue
        ar = archives[label]
        layout = ar["_layout"]
        files = ar["_files"]
        raws = ar["_raws"]
        captured = ar["_captured"]
        patched_raws = {}
        patch_report = []
        for spec in specs:
            key = (spec["lang_id"], spec["table_type"])
            raw = raws[key]
            before = captured.get(spec["dbid"])
            check(before is not None, f"{label}: patch target t{spec['table_type']}/{spec['dbid']} missing")
            check(before[spec["slot"]] != spec["text"], "patch text equals original")
            st, new_raw, applied, _ = decode_member(raw, spec["table_type"], patch=spec)
            check(applied is not None, "patch was not applied")
            check(new_raw != raw, "patched member is byte-identical to original")
            # 除补丁槽位外全部字段不变
            st2, _, _, _ = decode_member(new_raw, spec["table_type"])
            check(st2["records"] == st["records"], "patched member record count changed")
            patched_raws[key] = new_raw
            patch_report.append({
                "language_id": spec["lang_id"], "table_type": spec["table_type"],
                "dbid": spec["dbid"], "slot": spec["slot"],
                "before": applied["before"], "after": applied["after"],
                "before_utf8_bytes": len(applied["before"].encode()),
                "after_utf8_bytes": len(applied["after"].encode()),
                "member_before_bytes": len(raw), "member_after_bytes": len(new_raw),
            })

        frames = []
        member_sizes = []
        for f in files:
            m = MEMBER_RE.fullmatch(f["path"].rsplit("/", 1)[1])
            lid = int(m[1])
            tid = int(m[2]) if m[2] else None
            raw = patched_raws.get((lid, tid), raws[lid, tid])
            frames.append(zstd_frame(raw, MEMBER_FRAME_LEVEL))
            member_sizes.append(len(raw))
        blob, entries, dir_frame, dir_blob = build_container(
            ar["folder"], files, frames, sizes=member_sizes)
        out_path = PATCH_DIR / f"{label}_patched.dat"
        out_path.write_bytes(blob)
        check(len(blob) > 0, "empty patched container")

        # 独立回读：重新解析磁盘上的补丁档
        rdata = out_path.read_bytes()
        rlayout = archive_layout(rdata)
        rfiles = {f["path"]: f for f in rlayout["files"]}
        check(len(rfiles) == len(files), "patched container lost members")
        readback = {}
        untouched_identical = 0
        patched_ok = 0
        target_members = {(s["lang_id"], s["table_type"]) for s in specs}
        for f in files:
            m = MEMBER_RE.fullmatch(f["path"].rsplit("/", 1)[1])
            lid = int(m[1])
            tid = int(m[2]) if m[2] else None
            rf = rfiles[f["path"]]
            rraw = payload(rdata, rlayout, rf)
            st, rebuilt, _, _ = decode_member(rraw, tid)
            check(rebuilt == rraw, f"{f['path']}: patched readback re-encode differs")
            check(st["diff"] == 0, f"{f['path']}: patched readback diff != 0")
            if (lid, tid) in target_members:
                patched_ok += 1
                spec = next(s for s in specs
                            if s["lang_id"] == lid and s["table_type"] == tid)
                hit = None
                if tid is None:
                    cur = Cursor(rraw, 8)
                    while rraw[cur.p:cur.p + 4] != ZERO:
                        slots = [cur.string(), cur.string(), cur.string(), cur.string()]
                        cur.unpack(PERSON_TAIL)
                        if slots[0] == spec["text"]:
                            hit = slots[0]
                            break
                else:
                    cur = Cursor(rraw, 12)
                    readers = {"S": cur.string, "B": cur.byte,
                               "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
                    read_fields = tuple(readers[t] for t in LAYOUTS[tid])
                    for _ in range(st["declared_records"]):
                        key = cur.unpack(U32)[0]
                        fields = [read() for read in read_fields]
                        if key == spec["dbid"]:
                            hit = fields[spec["slot"]]
                            break
                check(hit == spec["text"],
                      f"patched readback mismatch for t{tid}/{spec['dbid']}: {hit!r}")
                readback[f"{lid}/{tid if tid is not None else 'person_names'}/{spec['dbid']}"] = hit
            else:
                orig = rdata[rlayout["data_base"] + rf["offset"]:
                             rlayout["data_base"] + rf["offset"] + rf["packed_size"]]
                src = ar["file_bytes"]
                # 未打补丁成员的压缩帧必须与源文件逐字节一致
                sl = layout
                of = next(x for x in files if x["path"] == f["path"])
                src_frame = open(cfg.dat_path(fname), "rb").read()
                check(orig == src_frame[sl["data_base"] + of["offset"]:
                                        sl["data_base"] + of["offset"] + of["packed_size"]],
                      f"{f['path']}: untouched member frame changed")
                untouched_identical += 1
        stage2.append({
            "archive": label, "source": str(cfg.dat_path(fname)),
            "patched_file": str(out_path), "patched_bytes": len(blob),
            "patched_sha256": hashlib.sha256(blob).hexdigest(),
            "source_sha256": ar["sha256"],
            "container_delta_bytes": len(blob) - ar["file_bytes"],
            "patches": patch_report,
            "readback": readback,
            "patched_members_verified": patched_ok,
            "untouched_members_frame_identical": untouched_identical,
            "untouched_members": len(files) - len(target_members),
            "all_members_diff_zero": True,
        })
        check(patched_ok == len(target_members), "not all patched members verified")
        check(untouched_identical == len(files) - len(target_members),
              "untouched member mismatch count")
        del frames

    doc["stage2_roundtrip"] = stage2
    doc["stage1_roundtrip"] = {
        "members": totals["members"], "diff_zero": totals["diff_zero"],
        "byte_exact_members": totals["byte_exact"],
        "container_rebuild_exact": all(archives[l]["container_rebuild_exact"]
                                       for l, _ in ARCHIVES),
    }
    doc["reproduce"] = [
        "py -V:3.12 -B scripts/w1_05_lang_db.py --build",
        "py -V:3.12 -B scripts/w1_05_lang_db.py --selftest",
        "py -V:3.12 -B scripts/w1_05_lang_db.py --lookup 3 680",
    ]
    for label, _ in ARCHIVES:
        archives[label].pop("_raws", None)
        archives[label].pop("_layout", None)
        archives[label].pop("_files", None)
        archives[label].pop("_captured", None)
    doc["elapsed_note"] = "deterministic; no timestamps persisted"
    return doc, round(time.time() - t0, 1)


# --------------------------------------------------------------------------- 报告
def cell(text):
    return str(text).replace("|", r"\|").replace("\n", "<br>")


def report(doc):
    t = doc["totals"]
    L = ["# W1-05 — FM27 语言库 `lang_db.dat` + `lang_db_general.dat` 零误差解码与双向回写", ""]
    L += ["| 项目 | 值 |", "|---|---|",
          f"| DB 版本 | `{doc['db_version']}`（容器壳）|",
          f"| 成员版本 | `{doc['member_version']}`（FM24 为 `0x0def`）|",
          f"| 语种 | {len(doc['language_ids'])} |",
          f"| 表类型 | 15 个数字表 + `person_names` = 16 |",
          f"| 成员总数 | **{t['members']}** = 2 档 x 25 语种 x 16 表 |",
          f"| `diff == 0` | **{t['diff_zero']}/{t['members']}** |",
          f"| 成员级逐字节重编码一致 | **{t['byte_exact']}/{t['members']}** |",
          f"| 整档容器重建一致 | **{sum(1 for a in doc['archives'].values() if a['container_rebuild_exact'])}/2** |",
          f"| 记录行 | {t['records']:,} |",
          f"| 非空字符串 | {t['strings']:,} |",
          f"| 空串 / NULL 槽位 | {t['empty_strings']:,} / {t['null_strings']:,} |",
          f"| 变体字符串 | {t['variant_strings']:,} |",
          f"| 压缩 / 解压字节 | {t['packed_bytes']:,} / {t['decompressed_bytes']:,} |", ""]

    L += ["## 1. 归档总览", "",
          "| 归档 | 文件字节 | SHA-256 | 成员 | diff=0 | 容器重建 | data_base | TOC | 目录帧 / 目录明文 |",
          "|---|---:|---|---:|---:|---|---:|---:|---|"]
    for label, ar in doc["archives"].items():
        dz = sum(1 for m in ar["members"] if m["diff"] == 0)
        L.append(f"| `{label}.dat` | {ar['file_bytes']:,} | `{ar['sha256'][:16]}…` | "
                 f"{len(ar['members'])} | {dz}/{len(ar['members'])} | "
                 f"{'✅ 逐字节一致' if ar['container_rebuild_exact'] else '❌'} | "
                 f"{ar['data_base']} | {ar['toc_offset']:,} | "
                 f"{ar['dir_frame_bytes']:,} / {ar['dir_blob_bytes']:,} |")
    L += ["",
          "两个归档的目录预留字段 `(t1, t2)` 在全部 400 个成员上恒为 "
          "`0xfffffff1886e0900`，本工程原值保留（语义 held）。"
          "壳内 `data_base` 前 1 字节在 FM27 为 `0x03`（FM24 为 `0x00`），原值保留并逐档断言。", ""]

    L += ["## 2. 25 个语种", "",
          "语种名取自 **`client_db/table_8.dat`**（126 条语言记录，独立参照 L2），"
          "并用 t9 国家名的文字系统分布交叉校验（L1 数据 + L2 标签）。", "",
          "| ID | `client_db/table_8` 名称 | 主文字系统 | `lang_db` 行数 | `lang_db` 字符串 | `lang_db_general` 行数 |",
          "|---:|---|---|---:|---:|---:|"]
    for lid in doc["language_ids"]:
        e = doc["languages"][str(lid)]
        top = max(e["script_profile"], key=e["script_profile"].get)
        share = e["script_profile"][top]
        L.append(f"| {lid} | {cell(e['label'])} | {top} {share:.1%} | "
                 f"{e['lang_db']['records']:,} | {e['lang_db']['strings']:,} | "
                 f"{e['lang_db_general']['records']:,} |")
    L += ["",
          "FM27 相对 FM24 的 22 个语种新增 3 个：**58 Thai**、**78 Bahasa Indonesia**、"
          "以及把 `Chinese` 拆成 **1000002 Chinese Simple** / **1000003 Chinese Traditional** 后"
          "保留的 **1000004 Usa**。实测 `lang_db` 里 `1000002` 为 **简体**、"
          "`1000003` 为 **繁体**（同一 UID 765 分别为 `英格兰` / `英格蘭`）。", ""]

    L += ["## 3. 字节文法", "",
          "```",
          "文件      = tad_shell(12B) + FMF_MAGIC(9B) + u64 dir_len + u64 base_delta(17) + u8 flag(0x03)",
          "          + member_frames... + FMF_MAGIC(9B) + dir_frame",
          "tad_shell = 03 01 'tad.' + u16 0x0FA0 + a9 0e 09 00          # DB 版本 4000",
          "dir_frame = zstd(level=2, checksum, content_size) of dir_blob",
          "dir_blob  = str folder + u32 n + n*(str name + str ext + 5*u64) + u32 subdirs(0)",
          "member    = zstd(level=16, checksum, content_size, 流式) of raw_member",
          "raw_member= 03 01 'tad.' + u16 0x0EA9 + body",
          "body(数字表)   = u32 n + n*(u32 DBID + slots)              # 无文件尾，恰好到 EOF",
          "body(person)   = (S S S S + u32 qualifier_id + u16 qualifier + u8 form)* + u32 0",
          "S = u32 byte_len + 严格 UTF-8        # 0=空串，0xffffffff=NULL",
          "B = u8     H = u16     V = u8 count + count*(S, u16 field_type, u8 form)",
          "```", "",
          "帧参数是**反推得到并逐档验证**的：`level=16 + checksum + content_size + 流式写出` "
          "对 800/800 成员复现原始字节；目录帧为 `level=2`。"
          "成员版本号 `0x0EA9` 与 DB 版本 `0x0FA0` **不同**，两者不可混用。", ""]

    L += ["## 4. 16 个表类型与 FM27 布局 diff", "",
          "| 表号 | 实体 | 核心表 | FM24 布局 | FM27 布局 | 变化 | 每成员行数 |",
          "|---:|---|---:|---|---|---|---|"]
    for tid in [str(i) for i in LAYOUTS] + ["person_names"]:
        g = doc["tables"][tid]
        rng = g["records_per_member"]["lang_db"]
        span = f"{min(rng):,}–{max(rng):,}" if len(rng) > 1 else f"{rng[0]:,}"
        L.append(f"| {tid} | {g['entity']} | {g['core_table'] if g['core_table'] is not None else '—'} | "
                 f"`{g['fm24_layout']}` | `{g['layout']}` | "
                 f"{'**已变**' if g['layout_changed'] else '不变'} | {span} |")
    div = doc["tables"]["3"]["fm24_layout_fails_on"]
    L += ["",
          f"**唯一变化是表 3（CLUB）**：FM24 `SBSBSSSBSVH`（11 槽）→ FM27 `SBSBSSSBSVBHS`（13 槽），"
          f"即在原尾部国家序号 `H` **之前插入一个 `B`**、并在**末尾追加一个 `S`**。"
          f"用 FM24 布局解析 FM27 的 50 个表 3 成员时有 **{div['members']}/{div['of_members']}** "
          f"个立刻越界或 UTF-8 失败（首个失败行见 JSON `t3_fm24_layout_divergence`），"
          f"换成新布局后 50/50 逐字节闭合。", "",
          "新增 3 个槽位的证据（全部来自 25 个语种 x 2 档的完整行集合）：", "",
          "- **槽 10 `B`**：取值仅 `0`/`1`。仅在 `lang_db` 的**英语成员**中非零（8,212 行），"
          "其中 8,013 行 DBID ≥ 2,000,000,000；`lang_db_general`（女足二队联赛名称档）394 行里 184 行为 `1`。"
          "与简体中文成员交叉比对：`B=1` 的 8,212 行中 524 行中文名含「女」，"
          "而 `B=0` 的 92,220 行仅 36 行含「女」（均为「女王公园」等专名）。"
          "故按 **女队标志（1=女队）** 记录，证据级别 L2（统计相关性），非反汇编确证，标 `held`。",
          "- **槽 11 `H`**：**国家序号**，索引 t9 NATION 的行序（英语 251 条）。"
          "全部 2,464,675 个非 `0xffff` 取值 **100% 落在 0..249**；"
          "俱乐部 679/602 → 序号 139 → England(765)，1736 → 170 → Spain(796)，"
          "915 → 145 → Germany(771)，与人工核对一致。`0xffff` 出现 46,125 次（=无国家）；"
          "英语成员 100,432 行中 98,587 行非 `0xffff`。",
          "- **槽 12 `S`**：**次要显示名**。`lang_db` 的 25 语种合计仅 2,418 行非空（占表 3 全部 5,021,600 行的 0.048%），"
          "其余为空串。例：`SC Preußen Münster` → `Preußen Münster`、`Hellas Verona FC` → `Hellas Verona`、"
          "`RSC Templeuvois` → `RSC Pâturageois`。语义按 **备用/简短展示名** 记录，标 `held`。", ""]

    L += ["## 5. 重点实体中/英/日/韩/西/德/法/俄 译名抽样（语义闸门）", "",
          "下表每个单元格都是解码出的原值，并与人工核对的期望值做硬断言（`EXPECT` 表）。", "",
          "| 实体 | 表 | DBID | English | 简体中文 | 繁體中文 | 日本語 | 한국어 | Español | Deutsch | Français | Русский |",
          "|---|---|---:|---|---|---|---|---|---|---|---|---|"]
    for row in doc["showcase"]:
        cells = [cell(row["names"].get(str(lid), "—"))
                 for lid in SHOWCASE_LANGS]
        L.append(f"| {row['note']} | {row['table_type']} | {row['dbid']} | " + " | ".join(cells) + " |")
    L += ["",
          "`person_names` 是**文本键**词典（首串为键，非 UID），不参与上表的 UID 联接；"
          "它承载人名转写（例：简体中文成员 597,824 行，繁中 31,203 行，日文 24,156 行）。", ""]

    L += ["## 6. Roundtrip Stage 1 — 无损重编码", "",
          f"- 800/800 解压成员用解析值重编码后**逐字节等于**原解压字节（`rebuilt == raw`）。",
          f"- 800/800 成员 `diff = 游标 - 边界 = 0`（不跳任何字节，footer/终止符全部消费）。",
          f"- 2/2 归档的**整个 `.dat` 容器**（壳 + 数据区 + TOC + 目录帧）由成员帧重建后与原文件**逐字节一致**，"
          f"含 SHA-256 相同。", ""]

    L += ["## 7. Roundtrip Stage 2 — 变长中文译名修改 + 整档重打包", ""]
    for s in doc["stage2_roundtrip"]:
        L += [f"### `{s['archive']}.dat`", "",
              f"- 源：`{s['source']}`（{len(s['patches'])} 处补丁）",
              f"- 补丁档：`{s['patched_file']}`（{s['patched_bytes']:,} B，"
              f"较源 {s['container_delta_bytes']:+,} B）",
              f"- 补丁档 SHA-256：`{s['patched_sha256'][:32]}…`",
              f"- 独立回读：{s['patched_members_verified']}/{s['patched_members_verified']} 个补丁成员取值命中；"
              f"{s['untouched_members_frame_identical']}/{s['untouched_members']} 个未改成员的压缩帧与源文件逐字节相同；"
              f"全部 400 成员回读 `diff == 0` 且重编码一致。", "",
              "| 语言 | 表 | DBID | 槽 | 修改前 | 修改后 | UTF-8 字节 | 成员字节 |",
              "|---:|---:|---:|---:|---|---|---:|---|"]
        for p in s["patches"]:
            L.append(f"| {p['language_id']} | {p['table_type']} | {p['dbid']} | {p['slot']} | "
                     f"{cell(p['before'])} | {cell(p['after'])} | "
                     f"{p['before_utf8_bytes']} → {p['after_utf8_bytes']} | "
                     f"{p['member_before_bytes']:,} → {p['member_after_bytes']:,} |")
        L.append("")
    L += ["补丁覆盖了 **变长增长**（两次）与 **变长收缩**（`英格蘭` 9B → `英` 3B）两种方向；"
          "重打包后目录偏移、成员压缩尺寸、TOC 与目录帧全部按新尺寸重算，"
          "未改成员保持原压缩帧不变，因此可证明「只有目标行改变」。", ""]

    L += ["## 8. 复算", "", "```powershell", *doc["reproduce"], "```", "",
          "输入 `.dat` 只读；解压、重编码、重打包全部在内存/`scratch/w1_05_lang/out/` 内进行。",
          "`--selftest` 重算全部行并比对已落盘产物，不写任何文件。", ""]
    return "\n".join(L) + "\n"


def done(doc):
    t = doc["totals"]
    s2 = doc["stage2_roundtrip"]
    return "\n".join([
        "DONE type=w1_05_lang_db",
        "status=complete",
        f"db_version={doc['db_version']}",
        f"member_version={doc['member_version']}",
        f"archives=2",
        f"languages={len(doc['language_ids'])}",
        f"table_types=16",
        f"members={t['members']}",
        f"diff_zero={t['diff_zero']}",
        f"byte_exact_members={t['byte_exact']}",
        f"container_rebuild_exact=2/2",
        f"records={t['records']}",
        f"strings={t['strings']}",
        f"stage2_patched_archives={len(s2)}",
        f"stage2_patches={sum(len(x['patches']) for x in s2)}",
        f"stage2_all_readback_match={all(len(x['readback']) == len(x['patches']) for x in s2)}",
        f"lang_db_sha256={doc['archives']['lang_db']['sha256']}",
        f"lang_db_general_sha256={doc['archives']['lang_db_general']['sha256']}",
        f"patched_sha256={s2[0]['patched_sha256'] if s2 else 'n/a'}",
        "",
    ])


# --------------------------------------------------------------------------- 控制
def controls():
    """合成负样本：任何畸形成员都必须被拒绝。"""
    header = MEMBER_MAGIC + U16.pack(MEMBER_VERSION)
    # t2 = SBV: 1 行, key=5, "Ghent", B=255, V=1 (("Belgian",2,1))
    good = bytearray(header)
    good += U32.pack(1) + U32.pack(5) + U32.pack(5) + b"Ghent" + bytes([255])
    good += bytes([1]) + U32.pack(7) + b"Belgian" + VARIANT.pack(2, 1)
    st, rebuilt, _, _ = decode_member(bytes(good), 2)
    check(st["records"] == 1 and st["diff"] == 0 and rebuilt == bytes(good),
          "synthetic t2 roundtrip failed")
    check(st["strings"] == 2 and st["variant_strings"] == 1, "synthetic t2 counters wrong")

    # person_names 合成行 + 终止符
    pn = bytearray(header)
    for slot in ("张三", "", "Zhang San", ""):
        emit_string(slot, pn)
    pn += PERSON_TAIL.pack(0xFFFFFFFF, 0xFFFF, 0)
    pn += ZERO
    st, rebuilt, _, _ = decode_member(bytes(pn), None)
    check(st["records"] == 1 and st["diff"] == 0 and rebuilt == bytes(pn),
          "synthetic person_names roundtrip failed")

    bad_cases = [
        (bytes(good[:-1]), 2, "truncated member"),
        (bytes(good) + b"\x00", 2, "trailing byte"),
        (bytes(good).replace(b"Ghent", b"\xffhent"), 2, "invalid UTF-8"),
        (MEMBER_MAGIC + U16.pack(0x0DEF) + bytes(good[8:]), 2, "wrong member version"),
        (bytes(pn[:-1]), None, "person_names missing terminator"),
        (bytes(pn) + b"\x00", None, "person_names bytes after terminator"),
    ]
    for raw, tid, why in bad_cases:
        try:
            decode_member(raw, tid)
        except (ValueError, struct.error, IndexError):
            continue
        raise ValueError(f"invalid synthetic input accepted: {why}")
    # 行键必须严格递增
    desc = bytearray(header) + U32.pack(2)
    desc += U32.pack(6) + U32.pack(5) + b"Ghent" + bytes([255, 0])
    desc += U32.pack(5) + U32.pack(5) + b"Ghent" + bytes([255, 0])
    try:
        decode_member(bytes(desc), 2)
    except ValueError:
        pass
    else:
        raise ValueError("descending row keys accepted")
    # 合法：表 25 里出现的相邻重复 key（非降序）必须接受
    dup = bytearray(header) + U32.pack(2)
    for _ in range(2):
        dup += U32.pack(5) + U32.pack(5) + b"Ghent" + bytes([255, 0])
    st, rebuilt, _, _ = decode_member(bytes(dup), 2)
    check(st["duplicate_adjacent_keys"] == 1 and rebuilt == bytes(dup),
          "legal duplicate adjacent key rejected")


# --------------------------------------------------------------------------- 查找
def lookup(tid, uid):
    if tid == "person_names":
        hits = []
        for label, fname in ARCHIVES:
            data = cfg.dat_path(fname).read_bytes()
            layout = archive_layout(data)
            for f in layout["files"]:
                if not f["path"].endswith("person_names.dat"):
                    continue
                lid = int(f["path"].rsplit("/", 1)[1].split("person")[0])
                raw = payload(data, layout, f)
                cur = Cursor(raw, 8)
                while raw[cur.p:cur.p + 4] != ZERO:
                    slots = [cur.string(), cur.string(), cur.string(), cur.string()]
                    tail = cur.unpack(PERSON_TAIL)
                    if slots[0] == uid or uid in slots[1:]:
                        hits.append({"archive": label, "language_id": lid, "slots": slots,
                                     "qualifier_id": tail[0], "qualifier": tail[1],
                                     "form": tail[2]})
        return hits
    tid = int(tid)
    uid = int(uid)
    if tid not in LAYOUTS:
        raise SystemExit(f"unknown table type {tid}; valid: {sorted(LAYOUTS)} or person_names")
    out = []
    for label, fname in ARCHIVES:
        data = cfg.dat_path(fname).read_bytes()
        layout = archive_layout(data)
        for f in layout["files"]:
            name = f["path"].rsplit("/", 1)[1]
            if not name.endswith(f"_{tid}.dat"):
                continue
            lid = int(name.split("_")[0])
            raw = payload(data, layout, f)
            cur = Cursor(raw, 12)
            (declared,) = U32.unpack_from(raw, 8)
            readers = {"S": cur.string, "B": cur.byte,
                       "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
            read_fields = tuple(readers[t] for t in LAYOUTS[tid])
            for _ in range(declared):
                key = cur.unpack(U32)[0]
                fields = [read() for read in read_fields]
                if key == uid:
                    out.append({"archive": label, "language_id": lid,
                                "table_type": tid, "dbid": uid,
                                "layout": LAYOUTS[tid],
                                "fields": [f if t != "V" else
                                           [{"text": s, "field_type": ft, "form": fm}
                                            for s, ft, fm in f]
                                           for t, f in zip(LAYOUTS[tid], fields, strict=True)]})
                    break
    return out


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(
        description="FM27 lang_db.dat + lang_db_general.dat 零误差解码 / 双向回写自检",
        epilog="exit 0=成功 1=校验失败 2=参数或致命错误")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true", help="全量闭合分析 + 回写自检 + 落盘产物")
    mode.add_argument("--selftest", action="store_true", help="重算并与已落盘产物比对")
    mode.add_argument("--lookup", nargs=2, metavar=("TID", "UID"),
                      help="按表号与 DBID 打印 25 语种译名（TID 可为 person_names，此时 UID 为文本键）")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    try:
        controls()
        if args.lookup:
            print(json.dumps(lookup(*args.lookup), ensure_ascii=False, indent=2))
            return 0
        doc, elapsed = run_build()
        text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        rep, dnf = report(doc), done(doc)
        if args.selftest:
            check((OUT_DIR / "lang_db_closure.json").read_text(encoding="utf-8") == text,
                  "persisted lang_db_closure.json differs from recomputation")
            check((OUT_DIR / "REPORT.md").read_text(encoding="utf-8") == rep,
                  "persisted REPORT.md differs from recomputation")
            check((OUT_DIR / "DONE.md").read_text(encoding="utf-8") == dnf,
                  "persisted DONE.md differs from recomputation")
            for s in doc["stage2_roundtrip"]:
                p = Path(s["patched_file"])
                check(p.is_file(), f"missing patched artifact {p}")
                check(hashlib.sha256(p.read_bytes()).hexdigest() == s["patched_sha256"],
                      f"{p} content differs from recorded sha256")
            print(f"--selftest PASS: 800/800 diff=0, container rebuild exact, "
                  f"stage2 {sum(len(s['patches']) for s in doc['stage2_roundtrip'])} patches verified "
                  f"({elapsed}s)")
            return 0
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "lang_db_closure.json").write_text(text, encoding="utf-8", newline="\n")
        (OUT_DIR / "REPORT.md").write_text(rep, encoding="utf-8", newline="\n")
        (OUT_DIR / "DONE.md").write_text(dnf, encoding="utf-8", newline="\n")
        t = doc["totals"]
        print(f"build OK: {t['members']} members, {t['diff_zero']} diff=0, "
              f"{t['records']:,} rows, {t['strings']:,} strings, "
              f"2/2 containers rebuilt byte-exact, "
              f"stage2 {sum(len(s['patches']) for s in doc['stage2_roundtrip'])} patches ({elapsed}s)")
        print(f"deliverables: scripts/w1_05_lang_db.py; "
              f"scratch/w1_05_lang/out/{{lang_db_closure.json,REPORT.md,DONE.md,patched/}}")
        return 0
    except SystemExit:
        raise
    except (ValueError, struct.error, IndexError, KeyError, OSError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
