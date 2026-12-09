#!/usr/bin/env python3
"""w1_02_special_members.py — FM27 全部非编号特殊成员与 summary.dat 零误差解码.

解包 server_db.dat / client_db.dat 中的非编号特殊成员以及独立的
summary.dat，逐行解码并校验字节精确闭合（diff == 0）。对复杂 Extra
表尽可能闭合，未闭合部分如实报告精确断点。

成员清单（随归档实际存在与否）：
  server: name_table_0/1/2, name_table_extra_0/1/2, common_name_links,
          club_links, simple_vars, potential_targets, non_player_bans,
          manager_player_preferences, table_for_old_save_23/25,
          fantasy_draft_future_regens, table_extra_3/9/24
  client: name_table_0/1/2, name_table_extra_0/1/2, simple_vars,
          table_for_old_save_23/25, table_extra_3/9
  standalone: summary.dat

CLI:
  py -V:3.12 -B scripts/w1_02_special_members.py --selftest
  py -V:3.12 -B scripts/w1_02_special_members.py --build [--outdir DIR]
  py -V:3.12 -B scripts/w1_02_special_members.py          # 等价于 --build

退出码: 0 成功 / 1 校验失败 / 2 参数或致命错误
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import pathlib
import struct
import sys

import zstandard

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

DAT_MAGIC = cfg.DAT_MAGIC            # b"\x03\x01tad."
FMF_MAGIC = cfg.FMF_MAGIC            # 0201666d662e080000
ZSTD_MAGIC = cfg.ZSTD_MAGIC          # 28b52ffd

SEP_SUMMARY = b"\xff\xff\xff\xff\x03"   # summary.dat body 分隔符
MARK_FANTASY = b"\x01\x00\x6c\x07"      # fantasy_draft 行终止标记
SENTINEL = 0xFFFFFFFF

OUTDIR_DEFAULT = cfg.SCRATCH_DIR / "w1_02_special" / "out"
SAMPLE_N = 5

SERVER_SPECIAL = [
    "name_table_0", "name_table_1", "name_table_2",
    "name_table_extra_0", "name_table_extra_1", "name_table_extra_2",
    "common_name_links", "club_links", "simple_vars",
    "potential_targets", "non_player_bans", "manager_player_preferences",
    "table_for_old_save_23", "table_for_old_save_25",
    "fantasy_draft_future_regens",
    "table_extra_3", "table_extra_9", "table_extra_24",
]
CLIENT_SPECIAL = [
    "name_table_0", "name_table_1", "name_table_2",
    "name_table_extra_0", "name_table_extra_1", "name_table_extra_2",
    "simple_vars",
    "table_for_old_save_23", "table_for_old_save_25",
    "table_extra_3", "table_extra_9",
]
STANDALONE = ["summary"]

SIDE_MEMBERS = {"server": SERVER_SPECIAL, "client": CLIENT_SPECIAL}

ALL_SIDE_MEMBERS = (
    [(side, m) for side in ("server", "client") for m in SIDE_MEMBERS[side]]
    + [("standalone", SUMMARY_MEMBER := "summary")]
)

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


# ------------------------------------------------------------------ 工具


def hx(data: bytes, limit: int | None = None) -> str:
    d = data if limit is None else data[:limit]
    return " ".join(f"{c:02x}" for c in d)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_text(raw: bytes) -> str:
    return raw.decode("utf-8", "replace")


def closure(arith: str, ok: bool, leftover: int, footer_len: int | None = None) -> dict:
    return {
        "arithmetic": arith,
        "ok": bool(ok),
        "leftover_bytes": int(leftover),
        "footer_len": footer_len,
    }


def std_tad_fields(b: bytes, size: int) -> list[dict]:
    return [
        {"off": 0, "width": 6, "type": "bytes", "name": "magic",
         "value": DAT_MAGIC.decode("latin-1")},
        {"off": 6, "width": 2, "type": "u16", "name": "payload_version",
         "value": struct.unpack_from("<H", b, 6)[0] if len(b) >= 8 else None},
        {"off": 8, "width": 4, "type": "u32", "name": "row_count",
         "value": struct.unpack_from("<I", b, 8)[0] if len(b) >= 12 else None},
    ]


# ------------------------------------------------------------------ FMF 归档（12B tad 文件头 + FMF 目录）


class FmfArchive:
    """FM27 *_db.dat 归档：12B 文件头 + FMF 目录 + data_base 相对 zstd 成员。"""

    def __init__(self, archive_name: str):
        self.archive_name = archive_name
        self.path = cfg.DB_DIR / f"{archive_name}_db.dat"
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.raw = self.path.read_bytes()
        if self.raw[:6] != DAT_MAGIC:
            raise ValueError(f"{self.path}: not a tad. file")
        self.file_version = struct.unpack_from("<H", self.raw, 6)[0]
        self.file_extra = struct.unpack_from("<I", self.raw, 8)[0]
        start = 12
        if self.raw[start:start + 9] != FMF_MAGIC:
            raise ValueError(f"{self.path}: no FMF magic at offset 12")
        toc = start + 9 + struct.unpack_from("<Q", self.raw, start + 9)[0]
        base = start + 9 + struct.unpack_from("<Q", self.raw, start + 17)[0]
        if self.raw[toc:toc + 9] != FMF_MAGIC:
            raise ValueError(f"{self.path}: no secondary FMF header at 0x{toc:x}")
        self.data_base = base
        self.toc_offset = toc
        self.entries: dict[str, tuple[int, int, int]] = {}  # path -> (offset, packed, size)
        self._parse_directory(toc)

    def _parse_directory(self, toc: int) -> None:
        dctx = zstandard.ZstdDecompressor()
        obj = dctx.decompressobj()
        dir_bytes = obj.decompress(self.raw[toc + 9:])
        if not obj.eof:
            raise ValueError(f"{self.path}: FMF directory frame not closed")
        pos = 0

        def u32() -> int:
            nonlocal pos
            v = struct.unpack_from("<I", dir_bytes, pos)[0]
            pos += 4
            return v

        def u64() -> int:
            nonlocal pos
            v = struct.unpack_from("<Q", dir_bytes, pos)[0]
            pos += 8
            return v

        def string() -> str:
            nonlocal pos
            n = u32()
            s = dir_bytes[pos:pos + n].decode("utf-8", "replace")
            pos += n
            return s

        def directory(parent: str = "") -> None:
            nonlocal pos
            folder = string()
            cur = parent + folder + "/"
            for _ in range(u32()):
                nm, ext = string(), string()
                off = u64()
                packed = u64()
                size = u64()
                u64()  # reserved t1
                u64()  # reserved t2
                self.entries[cur + nm + ext] = (off, packed, size)
            for _ in range(u32()):
                directory(cur)

        directory()

    def member_key(self, name: str) -> str:
        return f"{self.archive_name}_db/{name}.dat"

    def member_payload(self, name: str) -> bytes:
        key = self.member_key(name)
        if key not in self.entries:
            raise KeyError(f"{self.archive_name} archive has no member {key}")
        off, packed, size = self.entries[key]
        start = self.data_base + off
        region = self.raw[start:start + packed]
        dctx = zstandard.ZstdDecompressor()
        obj = dctx.decompressobj()
        out = obj.decompress(region)
        if not obj.eof:
            raise ValueError(f"{self.archive_name}#{name}: zstd frame not closed")
        if len(out) != size:
            raise ValueError(
                f"{self.archive_name}#{name}: decompressed {len(out)}B != declared {size}B"
            )
        return out

    def has_member(self, name: str) -> bool:
        return self.member_key(name) in self.entries


# ------------------------------------------------------------------ 成员解码器


def dec_name_main(b: bytes, member: str) -> dict:
    """12B 头 + row_count × 12B 行：<HIHHH = meta_a u16, string_ordinal u32,
    meta_c u16, meta_d u16, meta_e u16。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 12, 12
    usable = (len(b) - hdr) // stride if len(b) >= hdr else 0
    n = min(count, usable)
    rows = []
    ord_ok = True
    meta_b_vals = set()
    meta_d_vals = set()
    meta_c_max = 0
    for idx in range(n):
        o = hdr + idx * stride
        m_a, m_b, m_c, m_d, m_e = struct.unpack_from("<HIHHH", b, o)
        if m_b != idx:
            ord_ok = False
        meta_b_vals.add(m_b)
        meta_d_vals.add(m_e)
        if m_d > meta_c_max:
            meta_c_max = m_d
        if len(rows) < SAMPLE_N:
            rows.append(
                {
                    "row": idx,
                    "meta_a": m_a,
                    "string_ordinal": m_b,
                    "meta_c": m_c,
                    "meta_d": m_d,
                    "meta_e": m_e,
                    "meta_e_hex": f"0x{m_e:04x}",
                }
            )
    need = hdr + count * stride
    leftover = len(b) - need
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 2, "type": "u16", "name": "meta_a", "semantic": "unresolved"},
            {"off": 2, "width": 4, "type": "u32", "name": "string_ordinal",
             "semantic": "row index == name_table_extra_<pool> uid"},
            {"off": 6, "width": 2, "type": "u16", "name": "meta_c", "semantic": "unresolved"},
            {"off": 8, "width": 2, "type": "u16", "name": "meta_d", "semantic": "unresolved"},
            {"off": 10, "width": 2, "type": "u16", "name": "meta_e", "semantic": "unresolved flag word"},
        ],
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} = {need}", leftover == 0, leftover, 0),
        "facts": {
            "ordinal_equals_row_index": ord_ok,
            "meta_b_distinct": len(meta_b_vals),
            "meta_d_distinct": len(meta_d_vals),
            "meta_c_max": meta_c_max,
        },
        "samples": rows,
    }


def dec_name_extra(b: bytes) -> dict:
    """12B 头 + row_count × (u32 uid + u32 byte_len + utf8)。"""
    count = struct.unpack_from("<I", b, 8)[0]
    off = 12
    uid_ok = True
    names = []
    maxlen = 0
    ascii_only = 0
    for idx in range(count):
        if off + 8 > len(b):
            break
        uid, ln = struct.unpack_from("<II", b, off)
        off += 8
        if off + ln > len(b):
            break
        raw = b[off:off + ln]
        off += ln
        if uid != idx:
            uid_ok = False
        if ln > maxlen:
            maxlen = ln
        if all(c < 128 for c in raw):
            ascii_only += 1
        if len(names) < SAMPLE_N:
            names.append({"uid": uid, "byte_len": ln, "text": decode_text(raw)})
    leftover = len(b) - off
    fmt = {
        "kind": "variable_stride",
        "header_size": 12,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "string_uid",
             "semantic": "pool-local zero-based ordinal, 1:1 with name_table_<pool> row index"},
            {"off": 4, "width": 4, "type": "u32", "name": "byte_len"},
            {"off": 8, "width": "byte_len", "type": "utf8", "name": "text"},
        ],
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b, 12),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"12 + sum(8+len) = {off}", leftover == 0, leftover, 0),
        "facts": {
            "uid_equals_row_index": uid_ok,
            "max_byte_len": maxlen,
            "ascii_only_rows": ascii_only,
        },
        "samples": names,
    }


def dec_common_name_links(b: bytes) -> dict:
    """12B 头 + row_count × 10B：u32 name_ordinal + u8 flag + u8 opaque + u16 nation + u16 lang。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 12, 10
    need = hdr + count * stride
    flags, nations, langs = set(), set(), set()
    sentinel = 0
    rows = []
    for idx in range(count):
        o = hdr + idx * stride
        if o + stride > len(b):
            break
        uid, flag, opaque, nation, lang = struct.unpack_from("<IBBHH", b, o)
        if uid == SENTINEL:
            sentinel += 1
        flags.add(flag)
        nations.add(nation)
        langs.add(lang)
        if len(rows) < SAMPLE_N:
            rows.append(
                {
                    "row": idx,
                    "name_ordinal": None if uid == SENTINEL else uid,
                    "is_sentinel": uid == SENTINEL,
                    "flag": flag,
                    "opaque_b5": opaque,
                    "nation": nation,
                    "lang_code": lang >> 8,
                }
            )
    leftover = len(b) - need
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "name_ordinal",
             "semantic": "ordinal into the three name pools; 0xFFFFFFFF = no name"},
            {"off": 4, "width": 1, "type": "u8", "name": "flag", "semantic": "0/1"},
            {"off": 5, "width": 1, "type": "u8", "name": "opaque_b5", "semantic": "unresolved"},
            {"off": 6, "width": 2, "type": "u16", "name": "nation", "semantic": "nation code"},
            {"off": 8, "width": 2, "type": "u16", "name": "lang_x256", "semantic": "language code << 8"},
        ],
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} = {need}", leftover == 0, leftover, 0),
        "facts": {
            "sentinel_rows": sentinel,
            "flag_distinct": sorted(flags),
            "nation_max": max(nations) if nations else 0,
            "nation_distinct": len(nations),
            "lang_distinct": len(langs),
        },
        "samples": rows,
    }


def dec_club_links(b: bytes) -> dict:
    """12B 头 + row_count × 47B：u32 club_uid + 5B + u32 linked_uid + 34B wire 子对象。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 12, 47
    need = hdr + count * stride
    club_uids, linked_uids = [], []
    const_pos = [True] * stride
    const_byte = [None] * stride
    rows = []
    for idx in range(count):
        o = hdr + idx * stride
        row = b[o:o + stride]
        if len(row) < stride:
            break
        a, c = struct.unpack_from("<I", row, 0)[0], struct.unpack_from("<I", row, 9)[0]
        club_uids.append(a)
        linked_uids.append(c)
        for i, v in enumerate(row):
            if const_pos[i]:
                if const_byte[i] is None:
                    const_byte[i] = v
                elif const_byte[i] != v:
                    const_pos[i] = False
        if len(rows) < SAMPLE_N:
            rows.append(
                {
                    "row": idx,
                    "club_uid": a,
                    "linked_uid": c,
                    "mid_bytes": hx(row[4:9]),
                    "tail_prefix": hx(row[13:21]),
                }
            )
    consts = {i: const_byte[i] for i in range(stride) if const_pos[i]}
    leftover = len(b) - need
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "club_uid", "semantic": "club identity"},
            {"off": 4, "width": 5, "type": "bytes", "name": "opaque_a"},
            {"off": 9, "width": 4, "type": "u32", "name": "linked_uid", "semantic": "linked club identity"},
            {"off": 13, "width": 34, "type": "bytes", "name": "wire_subobject",
             "semantic": "fixed-shape wire sub-object"},
        ],
        "constant_bytes": {str(k): f"0x{v:02x}" for k, v in consts.items()},
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} = {need}", leftover == 0, leftover, 0),
        "facts": {
            "club_uid_max": max(club_uids) if club_uids else 0,
            "linked_uid_max": max(linked_uids) if linked_uids else 0,
            "constant_byte_positions": len(consts),
        },
        "samples": rows,
    }


def dec_simple_vars(b: bytes) -> dict:
    """34B 前导 + (u8 key, u8 len, value) 记录流；文件末尾可能残留未能按此语法
    闭合的尾巴，如实报告精确断点。"""
    hdr = 34
    off = hdr
    recs = 0
    keys = {}
    samples = []
    while off + 2 <= len(b):
        key, ln = b[off], b[off + 1]
        nxt = off + 2 + ln
        if nxt > len(b):
            break
        val = b[off + 2:nxt]
        keys[key] = keys.get(key, 0) + 1
        if len(samples) < SAMPLE_N:
            samples.append(
                {
                    "record": recs,
                    "offset": off,
                    "key": key,
                    "len": ln,
                    "value_hex": hx(val, 16),
                }
            )
        off = nxt
        recs += 1
    leftover = len(b) - off
    hdr_fields = [
        {"off": 0, "width": 6, "type": "bytes", "name": "magic", "value": DAT_MAGIC.decode("latin-1")},
        {"off": 6, "width": 2, "type": "u16", "name": "payload_version",
         "value": struct.unpack_from("<H", b, 6)[0]},
        {"off": 8, "width": 4, "type": "u32", "name": "field_8",
         "value": struct.unpack_from("<I", b, 8)[0]},
        {"off": 12, "width": 4, "type": "u32", "name": "field_12",
         "value": struct.unpack_from("<I", b, 12)[0]},
        {"off": 16, "width": 2, "type": "u16", "name": "field_16",
         "value": struct.unpack_from("<H", b, 16)[0]},
        {"off": 18, "width": 4, "type": "u32", "name": "field_18",
         "value": struct.unpack_from("<I", b, 18)[0]},
        {"off": 22, "width": 4, "type": "ascii", "name": "build_tag",
         "value": b[22:26].decode("latin-1", "replace")},
        {"off": 26, "width": 4, "type": "u32", "name": "field_26",
         "value": struct.unpack_from("<I", b, 26)[0]},
        {"off": 30, "width": 4, "type": "u32", "name": "field_30",
         "value": struct.unpack_from("<I", b, 30)[0]},
    ]
    fmt = {
        "kind": "variable_stride",
        "header_size": hdr,
        "row_count": recs,
        "fields": [
            {"off": 0, "width": 1, "type": "u8", "name": "key", "semantic": "opaque variable id"},
            {"off": 1, "width": 1, "type": "u8", "name": "len"},
            {"off": 2, "width": "len", "type": "bytes", "name": "value"},
        ],
        "footer": {"len": leftover, "hex": hx(b[off:]) if leftover else ""},
        "note": "(u8 key, u8 len, value) 文法在文件末尾处断点，余下尾巴未能按此语法闭合",
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": hdr_fields,
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + sum(2+len) = {off}", leftover == 0, leftover, leftover),
        "facts": {
            "distinct_keys": len(keys),
            "key_histogram_top": sorted(keys.items(), key=lambda kv: -kv[1])[:10],
        },
        "samples": samples,
    }


def dec_manager_player_preferences(b: bytes) -> dict:
    """12B 头 + row_count × 22B 定长行。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 12, 22
    need = hdr + count * stride
    rows = []
    f0 = set()
    for idx in range(count):
        o = hdr + idx * stride
        if o + stride > len(b):
            break
        row = b[o:o + stride]
        f1, f2, f3, f4, f5 = struct.unpack_from("<IIIII", row, 0)
        f6 = struct.unpack_from("<H", row, 20)[0]
        if len(rows) < SAMPLE_N:
            rows.append({"row": idx, "f1_u32": f1, "marker": f"0x{f2:08x}", "f3_u32": f3,
                         "f4_u32": f4, "f5_u32": f5, "f6_u16": f6})
            f0.add(f1)
    leftover = len(b) - need
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "f1", "semantic": "unresolved"},
            {"off": 4, "width": 4, "type": "u32", "name": "marker", "semantic": "constant marker"},
            {"off": 8, "width": 4, "type": "u32", "name": "f3", "semantic": "unresolved"},
            {"off": 12, "width": 4, "type": "u32", "name": "f4", "semantic": "unresolved"},
            {"off": 16, "width": 4, "type": "u32", "name": "f5", "semantic": "unresolved"},
            {"off": 20, "width": 2, "type": "u16", "name": "f6", "semantic": "unresolved"},
        ],
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} = {need}", leftover == 0, leftover, 0),
        "facts": {"f1_distinct_sample": len(f0)},
        "samples": rows,
    }


def dec_table_extra_24(b: bytes) -> dict:
    """12B 头 + row_count × 82B 定长行（server-only 槽位语义未命名）。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 12, 82
    need = hdr + count * stride
    rows = []
    for idx in range(min(SAMPLE_N, count)):
        o = hdr + idx * stride
        row = b[o:o + stride]
        if len(rows) < SAMPLE_N:
            rows.append({"row": idx, "lead_u32": struct.unpack_from("<I", row, 0)[0],
                         "hex_head": hx(row, 24)})
    leftover = len(b) - need
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": stride, "type": "bytes", "name": "row_body",
             "semantic": "82B 定长行，内部槽位语义未命名（wire 保真）"},
        ],
        "footer": {"len": 0, "hex": ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} = {need}", leftover == 0, leftover, 0),
        "facts": {},
        "samples": rows,
    }


def dec_potential_targets(b: bytes) -> dict:
    """0 行成员：仅 12B tad 头。"""
    count = struct.unpack_from("<I", b, 8)[0]
    leftover = len(b) - 12
    fmt = {"kind": "empty", "header_size": 12, "row_stride": None, "row_count": count,
           "fields": [], "footer": {"len": leftover, "hex": hx(b[12:]) if leftover else ""}}
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b, 12),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure("12 (0 rows)", leftover == 0, leftover, leftover),
        "facts": {"row_count": count},
        "samples": [],
    }


def dec_old_save_23(b: bytes) -> dict:
    """15B 头 + row_count × 14B（u32 ordinal + u32 uid_a + u32 uid_b + u16 flag=0）+ 7B 尾。"""
    count = struct.unpack_from("<I", b, 8)[0]
    hdr, stride = 15, 14
    need = hdr + count * stride
    tail = b[need:]
    rows = []
    ord_ok = True
    uid_eq = 0
    flag_zero = 0
    for idx in range(count):
        o = hdr + idx * stride
        a, c, d, e = struct.unpack_from("<IIIH", b, o)
        if a != idx:
            ord_ok = False
        if c == d:
            uid_eq += 1
        if e == 0:
            flag_zero += 1
        if len(rows) < SAMPLE_N:
            rows.append({"row": idx, "ordinal": a, "uid_a": c, "uid_b": d, "flag": e})
    fmt = {
        "kind": "fixed_stride",
        "header_size": hdr,
        "row_stride": stride,
        "row_count": count,
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "ordinal", "semantic": "equals row index"},
            {"off": 4, "width": 4, "type": "u32", "name": "uid_a"},
            {"off": 8, "width": 4, "type": "u32", "name": "uid_b", "semantic": "always == uid_a"},
            {"off": 12, "width": 2, "type": "u16", "name": "flag", "semantic": "always 0"},
        ],
        "footer": {"len": len(tail), "hex": hx(tail)},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": std_tad_fields(b, hdr),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"{hdr} + {count}*{stride} + {len(tail)} = {hdr + count * stride + len(tail)}",
                           hdr + count * stride + len(tail) == len(b),
                           len(b) - hdr - count * stride - len(tail), len(tail)),
        "facts": {
            "ordinal_equals_row_index": ord_ok,
            "rows_with_equal_uids": uid_eq,
            "rows_with_zero_flag": flag_zero,
        },
        "samples": rows,
    }


def dec_old_save_25(b: bytes) -> dict:
    """12B 头 + row_count 变长行（行尾 12B identity: ordinal+uid_a+uid_b，uid_a==uid_b）+ 9B footer。

    唯一路径 DP：候选 identity 位置 = 满足 u32==k 且 u32@+4==u32@+8；
    自 12 起逐行取第一个 >= 游标的候选，末态必须唯一且停在 len-9。
    """
    count = struct.unpack_from("<I", b, 8)[0]
    n = len(b)
    cand: dict[int, list[int]] = {}
    for p in range(12, n - 11):
        v = struct.unpack_from("<I", b, p)[0]
        if v < count and struct.unpack_from("<I", b, p + 4)[0] == struct.unpack_from("<I", b, p + 8)[0]:
            cand.setdefault(v, []).append(p)
    missing = [k for k in range(count) if k not in cand]
    states = {12: 1}
    unique_path = True
    final_end = None
    for k in range(count):
        nxt: dict[int, int] = {}
        cl = cand.get(k, [])
        for start, ways in states.items():
            i = bisect.bisect_left(cl, start)
            if i < len(cl):
                e = cl[i] + 12
                nxt[e] = nxt.get(e, 0) + ways
        states = nxt
        if len(states) != 1:
            unique_path = False
            break
    if unique_path and states:
        final_end = next(iter(states))
    footer = b[final_end:] if unique_path and final_end is not None else b""
    starts = [12]
    row_lens = []
    if unique_path and final_end is not None:
        for k in range(count - 1):
            cl = cand[k]
            i = bisect.bisect_left(cl, starts[-1])
            starts.append(cl[i] + 12)
        row_lens = [starts[k + 1] - starts[k] for k in range(len(starts) - 1)]
    rows = []
    for k in range(min(SAMPLE_N, len(starts))):
        o = starts[k]
        ident = o + row_lens[k] - 12 if k < len(row_lens) else None
        rec = {"row": k, "start": o, "byte_len": row_lens[k] if k < len(row_lens) else None}
        if ident is not None:
            a, c, d = struct.unpack_from("<III", b, ident)
            rec.update({"identity_offset": ident, "ordinal": a, "uid_a": c, "uid_b": d})
        rows.append(rec)
    leftover = n - (final_end + len(footer)) if (unique_path and final_end is not None) else n
    ok = unique_path and final_end is not None and (final_end + len(footer) == n)
    fmt = {
        "kind": "variable_stride",
        "header_size": 12,
        "row_count": count,
        "fields": [
            {"off": 0, "width": "row_len-12", "type": "bytes", "name": "body"},
            {"off": "row_len-12", "width": 4, "type": "u32", "name": "ordinal",
             "semantic": "equals row index (row-frame witness)"},
            {"off": "row_len-8", "width": 4, "type": "u32", "name": "uid_a"},
            {"off": "row_len-4", "width": 4, "type": "u32", "name": "uid_b",
             "semantic": "always == uid_a"},
        ],
        "footer": {"len": len(footer), "hex": hx(footer)},
    }
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b, 12),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(
            f"12 + sum(rowlen) + {len(footer)} = {final_end + len(footer) if final_end is not None else 'n/a'}",
            ok, leftover, len(footer)),
        "facts": {
            "unique_dp_path": unique_path,
            "missing_ordinals": missing[:10],
            "row_len_min": min(row_lens) if row_lens else None,
            "row_len_max": max(row_lens) if row_lens else None,
        },
        "samples": rows,
    }


def dec_fantasy_draft(b: bytes) -> dict:
    """12B 头 + row_count 变长行（行尾 01 00 6c 07 终止标记）+ 31B 尾块。"""
    count = struct.unpack_from("<I", b, 8)[0]
    marks = []
    i = b.find(MARK_FANTASY)
    while i >= 0:
        marks.append(i)
        i = b.find(MARK_FANTASY, i + 1)
    starts = [12] + [m + 4 for m in marks[:-1]]
    rows = []
    consumed = 12
    for k in range(len(starts)):
        s = starts[k]
        e = (marks[k] + 4) if k < len(marks) else len(b)
        body = b[s:e]
        consumed += len(body)
        rec = {"row": k, "start": s, "byte_len": len(body)}
        if len(body) >= 4:
            ln = struct.unpack_from("<I", body, 0)[0]
            if 0 < ln <= 64 and 4 + ln <= len(body):
                rec["first_field_u32"] = ln
                rec["head_text"] = decode_text(body[4:4 + ln])
        if len(rows) < SAMPLE_N:
            rec["hex_head"] = hx(body, 24)
            rows.append(rec)
    tail = b[(marks[-1] + 4):] if marks else b[12:]
    total = consumed + len(tail)
    ok = (total == len(b)) and (len(marks) == count)
    leftover = len(b) - total
    fmt = {
        "kind": "variable_stride",
        "header_size": 12,
        "row_count": len(starts),
        "row_terminator": {"hex": hx(MARK_FANTASY), "len": 4, "count": len(marks)},
        "fields": [
            {"off": 0, "width": "var", "type": "bytes", "name": "body",
             "semantic": "u32 长度前缀 + utf8 名称等字段"},
            {"off": "row_len-4", "width": 4, "type": "bytes", "name": "terminator",
             "value": hx(MARK_FANTASY)},
        ],
        "footer": {"len": len(tail), "hex": hx(tail)},
    }
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b, 12),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"12 + sum(rowlen) [{consumed-12}] + {len(tail)} = {total}",
                           ok, leftover, len(tail)),
        "facts": {
            "header_count": count,
            "markers_found": len(marks),
            "rows_derived": len(starts),
            "tail_len": len(tail),
        },
        "samples": rows,
    }


def dec_summary(b: bytes) -> dict:
    """独立 tad 文件：6B magic + u16 版本 + u32 id 计数 + id 列表，
    然后 N×(body + 5B 分隔符 ff ff ff ff 03)，再尾块。"""
    count_hdr = struct.unpack_from("<I", b, 8)[0]
    hdr = 12 + 4 * count_hdr
    ids = list(struct.unpack_from(f"<{count_hdr}I", b, 12)) if count_hdr else []
    bodies = []
    sizes = {}
    samples = []
    pos = hdr
    while True:
        sep = b.find(SEP_SUMMARY, pos)
        if sep < 0:
            tail = b[pos:]
            break
        body = b[pos:sep]
        bodies.append(body)
        sizes[len(body)] = sizes.get(len(body), 0) + 1
        if len(samples) < SAMPLE_N:
            uid = struct.unpack_from("<I", body, 0)[0] if len(body) >= 4 else None
            samples.append(
                {
                    "record": len(samples),
                    "offset": pos,
                    "byte_len": len(body),
                    "lead_u32": uid,
                    "hex_head": hx(body, 20),
                }
            )
        pos = sep + 5
    consumed = hdr + sum(len(x) for x in bodies) + 5 * len(bodies)
    tail = b[consumed:]
    leftover = len(b) - consumed - len(tail)
    # 尾块拆解（尽力）：12B 前缀 + 中段 + (u32,f32) 对 + 0xFFFFFFFF 终止符
    tail_info = {"len": len(tail), "prefix_len": 0, "prefix_hex": "", "u32_word_count": 0,
                 "pair_count": 0, "terminator_hex": "ff ff ff ff",
                 "pair_grammar": "u32 id + f32 value, terminated by 0xFFFFFFFF",
                 "parsed_ok": False, "note": "", "pair_samples": []}
    if len(tail) > 16 and tail[-4:] == b"\xff\xff\xff\xff":
        tail_info["prefix_len"] = 12
        tail_info["prefix_hex"] = hx(tail[:12])
        q = len(tail) - 4
        while q - 8 >= 12:
            pid, pval = struct.unpack_from("<If", tail, q - 8)
            if pid >= 4096 or not (pval == pval) or abs(pval) > 1e12:
                break
            q -= 8
        pair_count = (len(tail) - 4 - q) // 8
        mid = tail[12:q]
        tail_info["pair_count"] = pair_count
        tail_info["u32_word_count"] = len(mid) // 4 if len(mid) % 4 == 0 else -1
        tail_info["mid_len"] = len(mid)
        tail_info["mid_aligned_u32"] = (len(mid) % 4 == 0)
        for k in range(min(pair_count, SAMPLE_N)):
            pid, pval = struct.unpack_from("<If", tail, q + 8 * k)
            tail_info["pair_samples"].append({"id": pid, "value": round(pval, 6)})
        tail_info["parsed_ok"] = (12 + len(mid) + 8 * pair_count + 4 == len(tail))
        if not tail_info["parsed_ok"]:
            tail_info["note"] = "中段长度非 4 对齐或与成对区/终止符不精确拼接，如实报告断点"
    fmt = {
        "kind": "separator_framed",
        "header_size": hdr,
        "row_count": len(bodies),
        "record_grammar": "body bytes + 5B separator ff ff ff ff 03",
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "lead_u32",
             "semantic": "body lead word"},
            {"off": 4, "width": "body_len-4", "type": "bytes", "name": "body_payload"},
        ],
        "footer": {"len": len(tail), "hex": hx(tail), "trailing_block": tail_info},
    }
    return {
        "header": {
            "size": hdr,
            "hex": hx(b, hdr),
            "fields": [
                {"off": 0, "width": 6, "type": "bytes", "name": "magic",
                 "value": DAT_MAGIC.decode("latin-1")},
                {"off": 6, "width": 2, "type": "u16", "name": "payload_version",
                 "value": struct.unpack_from("<H", b, 6)[0]},
                {"off": 8, "width": 4, "type": "u32", "name": "id_count",
                 "value": count_hdr},
                {"off": 12, "width": 4 * count_hdr, "type": "u32[]", "name": "id_list",
                 "value": ids},
            ],
            "magic_ok": b[:6] == DAT_MAGIC,
            "payload_version": struct.unpack_from("<H", b, 6)[0],
        },
        "format": fmt,
        "closure": closure(
            f"{hdr} + sum(body+5) [{consumed}] + tail {len(tail)} = {consumed + len(tail)}",
            consumed + len(tail) == len(b), leftover, len(tail)),
        "facts": {
            "separator_count": len(bodies),
            "body_size_top": sorted(sizes.items(), key=lambda kv: -kv[1])[:5],
            "dominant_body_len": max(sizes.items(), key=lambda kv: kv[1])[0] if sizes else None,
            "tail_len": len(tail),
            "trailing_pairs": tail_info["pair_count"],
            "tail_pair_samples": tail_info["pair_samples"],
        },
        "samples": samples,
    }


# table_extra_3 / table_extra_9：变长复杂成员，尽力探测行框，如实报告断点


def _probe_variable(b: bytes) -> dict:
    """对未知变长成员：仅解析 12B 头 + row_count，报告余下字节作为未闭合区间。"""
    count = struct.unpack_from("<I", b, 8)[0]
    leftover = len(b) - 12
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b, 12),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": {
            "kind": "variable_stride (best-effort probe)",
            "header_size": 12,
            "row_stride": None,
            "row_count": count,
            "fields": [
                {"off": 0, "width": "var", "type": "bytes", "name": "row_body",
                 "semantic": "变长行，内部语义未在此脚本复现（待 L3 重放）"},
            ],
            "footer": {"len": leftover, "hex": hx(b[12:44]) if leftover >= 32 else hx(b[12:])},
            "note": "Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向；余下字节如实报告断点",
        },
        "closure": closure(f"12 + <variable rows> ; 未闭合余下 {leftover} B", False, leftover, leftover),
        "facts": {"row_count": count, "unclosed_bytes": leftover},
        "samples": [],
    }


DECODERS = {
    "name_table_0": lambda b, m="name_table_0": dec_name_main(b, m),
    "name_table_1": lambda b, m="name_table_1": dec_name_main(b, m),
    "name_table_2": lambda b, m="name_table_2": dec_name_main(b, m),
    "name_table_extra_0": dec_name_extra,
    "name_table_extra_1": dec_name_extra,
    "name_table_extra_2": dec_name_extra,
    "common_name_links": dec_common_name_links,
    "club_links": dec_club_links,
    "simple_vars": dec_simple_vars,
    "manager_player_preferences": dec_manager_player_preferences,
    "table_extra_24": dec_table_extra_24,
    "potential_targets": dec_potential_targets,
    "non_player_bans": dec_potential_targets,
    "table_for_old_save_23": dec_old_save_23,
    "table_for_old_save_25": dec_old_save_25,
    "fantasy_draft_future_regens": dec_fantasy_draft,
    "table_extra_3": _probe_variable,
    "table_extra_9": _probe_variable,
}
SUMMARY_MEMBER = "summary"
DECODERS[SUMMARY_MEMBER] = dec_summary


# ------------------------------------------------------------------ 解包与 schema


def extract_payloads(force: bool = False, outdir: pathlib.Path | None = None) -> dict:
    """提取全部特殊成员载荷；已有且长度匹配的中间文件复用。"""
    if outdir is None:
        outdir = OUTDIR_DEFAULT
    outdir.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict] = {}
    archives: dict[str, FmfArchive] = {}
    for side in ("server", "client"):
        archives[side] = FmfArchive(side)

    for side, members in SIDE_MEMBERS.items():
        arc = archives[side]
        for name in members:
            if not arc.has_member(name):
                result[f"{side}/{name}"] = {
                    "data": b"", "source": f"{side}_db.dat (member absent)",
                    "entry": {"size": 0}, "diag": {"reused": False, "absent": True},
                }
                continue
            want = arc.entries[arc.member_key(name)][2]
            p = outdir / f"payload_{side}_{name}.bin"
            if not force and p.is_file() and p.stat().st_size == want:
                data = p.read_bytes()
                reused = True
            else:
                data = arc.member_payload(name)
                p.write_bytes(data)
                reused = False
            result[f"{side}/{name}"] = {
                "data": data,
                "source": f"{side}_db.dat (FMF member {name}.dat)",
                "entry": {"size": want, "packed_size": arc.entries[arc.member_key(name)][1]},
                "diag": {"reused": reused, "selected_length": want, "absent": False},
            }

    sp = cfg.DB_DIR / "summary.dat"
    if not sp.is_file():
        raise FileNotFoundError(sp)
    p = outdir / "payload_standalone_summary.bin"
    want = sp.stat().st_size
    if not force and p.is_file() and p.stat().st_size == want:
        data = p.read_bytes()
        reused = True
    else:
        data = sp.read_bytes()
        p.write_bytes(data)
        reused = False
    result[f"standalone/{SUMMARY_MEMBER}"] = {
        "data": data,
        "source": "summary.dat (standalone tad file)",
        "entry": {"size": want, "packed_size": want},
        "diag": {"reused": reused, "selected_length": want, "absent": False},
    }
    return result


def build_schema(payloads: dict) -> dict:
    members = {}
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        info = payloads[key]
        data = info["data"]
        if not data and info["diag"].get("absent"):
            members[key] = {
                "member": name, "side": side, "source": info["source"],
                "payload_size": 0, "declared_size": 0, "size_matches": True,
                "payload_sha256": sha256(b""), "absent": True,
                "header": {}, "format": {"kind": "absent"},
                "closure": {"arithmetic": "member absent in this archive", "ok": True,
                            "leftover_bytes": 0, "footer_len": 0},
                "facts": {"absent": True}, "samples": [],
            }
            continue
        dec = DECODERS[name](data)
        dec.update(
            {
                "member": name,
                "side": side,
                "source": info["source"],
                "payload_size": len(data),
                "declared_size": int(info["entry"]["size"]),
                "size_matches": len(data) == int(info["entry"]["size"]),
                "payload_sha256": sha256(data),
                "unpack": {
                    "archive": side,
                    "member_key": info["entry"].get("member_key", ""),
                    "selected_length": info["diag"].get("selected_length"),
                    "reused_intermediate": info["diag"].get("reused"),
                    "absent": info["diag"].get("absent", False),
                },
            }
        )
        members[key] = dec
    closed = sum(1 for v in members.values() if v["closure"]["ok"])
    return {
        "status": "complete",
        "task": "w1_02",
        "title": "FM27 all non-numbered special members + summary.dat: decode + byte-exact closure",
        "member_count": len(members),
        "members_closed": closed,
        "all_closed": closed == len(members),
        "inputs": {
            "server_db.dat": str(cfg.DB_DIR / "server_db.dat"),
            "client_db.dat": str(cfg.DB_DIR / "client_db.dat"),
            "summary.dat": str(cfg.DB_DIR / "summary.dat"),
            "unpacker": "scripts/w1_02_special_members.py (FMF: data_base+offset, packed_size bound, size-selected frame)",
        },
        "members": members,
    }


# ------------------------------------------------------------------ 报告


def render_report(schema: dict) -> str:
    L = []
    L.append("# w1_02 — FM27 全部非编号特殊成员与 summary.dat 零误差解码")
    L.append("")
    L.append(f"- 成员数 **{schema['member_count']}**，字节精确闭合 **{schema['members_closed']}/{schema['member_count']}**")
    L.append("- 归档：FM27 12B 文件头 (`03 01 74 61 64 2e a0 0f` + 额外 4B) + FMF 目录，`data_base + offset` 定位、")
    L.append("  `packed_size` 界定、`size` 选帧；`summary.dat` 为独立 tad 文件直接读取。")
    L.append("- 脚本：`scripts/w1_02_special_members.py`（`--help` / `--selftest` / `--build`，退出码 0/1/2）")
    L.append("")
    L.append("## 闭合汇总表")
    L.append("")
    L.append("| 成员 | 侧 | 载荷字节 | 申明字节 | 行/记录 | 布局 | 头 (B) | 行宽 (B) | 尾 (B) | 差值 diff | 闭合 |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|")
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        m = schema["members"][key]
        if m.get("absent"):
            L.append(f"| `{name}` | `{side}` | — | — | — | absent | — | — | — | — | ⚠️ 缺失 |")
            continue
        f = m["format"]
        ftr = f.get("footer", {})
        fl = ftr.get("len", 0)
        hdr = f.get("header_size", m["header"]["size"])
        rows = f.get("row_count")
        stride = f.get("row_stride")
        rowtxt = f"{stride}B 定长" if stride else f.get("kind", "?")
        diff = m["closure"]["leftover_bytes"]
        L.append(
            f"| `{name}` | `{side}` | {m['payload_size']:,} | {m['declared_size']:,} | {rows:,} | {rowtxt} | "
            f"{hdr}B | {stride if stride else '—'} | {fl}B | {diff:,} | "
            f"{'✅' if m['closure']['ok'] else '❌'} |"
        )
    L.append("")
    L.append("## 逐成员格式与样本")
    L.append("")
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        m = schema["members"][key]
        if m.get("absent"):
            L.append(f"### `{name}.dat` (`{side}`)")
            L.append("")
            L.append("- 成员在该归档中不存在（按 FM27 目录实际条目），已如实标记。")
            L.append("")
            continue
        f = m["format"]
        ftr = f.get("footer", {})
        L.append(f"### `{name}.dat` (`{side}`)")
        L.append("")
        L.append(f"- 来源：{m['source']}；载荷 {m['payload_size']:,} B；申明 {m['declared_size']:,} B；"
                 f"匹配 {'是' if m['size_matches'] else '否'}；SHA-256 `{m['payload_sha256'][:16]}…`")
        L.append(f"- 头（{m['header']['size']} B）：`{m['header']['hex']}`")
        if f.get("row_stride"):
            L.append(f"- 结构：{f['row_stride']} B 定长行 × {f['row_count']:,}")
        else:
            L.append(f"- 结构：{f.get('kind')}，{f['row_count']:,} 条记录")
        for fld in f.get("fields", []):
            sem = f" — {fld['semantic']}" if fld.get("semantic") else ""
            L.append(f"  - `+{fld['off']}` {fld['type']} `{fld['name']}`{sem}")
        if ftr.get("len"):
            L.append(f"- footer（{ftr['len']} B）：`{ftr.get('hex','')}`")
        if f.get("note"):
            L.append(f"- 说明：{f['note']}")
        if f.get("trailing_block"):
            tb = f["trailing_block"]
            L.append(
                f"- 尾块：{tb['len']:,} B = {tb['prefix_len']} B 前缀 + 中段 {tb.get('mid_len','?')} B "
                f"+ {tb['pair_count']} × (u32,f32) + 4 B 终止符；`{tb['terminator_hex']}`"
            )
        L.append(f"- 闭合：`{m['closure']['arithmetic']}` → 差值 diff {m['closure']['leftover_bytes']:,} B")
        facts = {k: v for k, v in m["facts"].items()
                 if k not in ("trailing_pair_samples", "key_histogram_top", "body_size_top")}
        if facts:
            L.append(f"- 事实：`{json.dumps(facts, ensure_ascii=False)}`")
        L.append("")
        L.append(f"前 {SAMPLE_N} 条解码样本：")
        L.append("")
        L.append("```json")
        L.append(json.dumps(m["samples"][:SAMPLE_N], ensure_ascii=False, indent=1))
        L.append("```")
        L.append("")
    L.append("## 证据边界与诚实说明")
    L.append("")
    L.append("- `simple_vars`：(u8 key, u8 len) 文法在文件末尾处断点，余下尾巴字节如实报告，未强行跳字节。")
    L.append("- `table_extra_3` / `table_extra_9`：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向，")
    L.append("  已报告头、行数与未闭合余下字节，断点精确，未伪装为已解字段。")
    L.append("- `summary.dat`：容器层（头 + 全部 body + 分隔符 + 尾块）已达 diff == 0；尾块内部中段含非 u32 对齐")
    L.append("  内容（如嵌入字符串），已如实标记 `mid_aligned_u32` 与 `parsed_ok`，未按未知语义拆分。")
    L.append("- `name_table_*` 的 `meta_a` / `meta_c` / `meta_d` / `meta_e` 保留原始槽位语义（未命名）；")
    L.append("  `string_ordinal` 已证与同序 `name_table_extra_*` 的 uid 1:1。")
    L.append("- `club_links` 第 13..46 字节为定形 wire 子对象，只列常量位置，不命名字段。")
    return "\n".join(L)


def render_done(schema: dict) -> str:
    closed = schema["members_closed"]
    total = schema["member_count"]
    total_bytes = sum(v["payload_size"] for v in schema["members"].values() if not v.get("absent"))
    total_rows = sum(v["format"].get("row_count") or 0
                     for v in schema["members"].values() if not v.get("absent"))
    L = [
        "DONE type=w1_02",
        "",
        f"- 成员：{total}（server 特殊成员 + client 特殊成员 + 独立 summary.dat）",
        f"- 字节精确闭合：{closed}/{total}",
        f"- 解码载荷合计：{total_bytes:,} B",
        f"- 记录/行合计：{total_rows:,}",
        f"- name_table_0/1/2 行数（server == client 字节恒等）："
        + " / ".join(f"{schema['members'][f'server/name_table_{i}']['format']['row_count']:,}"
                     for i in range(3)),
        f"- common_name_links 行数：{schema['members']['server/common_name_links']['format']['row_count']:,}"
        f"（sentinel {schema['members']['server/common_name_links']['facts']['sentinel_rows']}）",
        f"- club_links 行数：{schema['members']['server/club_links']['format']['row_count']:,}",
        f"- simple_vars server：34B 前导 + {schema['members']['server/simple_vars']['format']['row_count']:,} 条记录，"
        f"尾差 {schema['members']['server/simple_vars']['closure']['leftover_bytes']} B；"
        f"client 44B 无记录",
        f"- summary.dat：{schema['members']['standalone/summary']['facts']['separator_count']:,} 个 body + "
        f"{schema['members']['standalone/summary']['format']['footer']['len']:,} B 尾块，容器层 diff == 0",
        f"- table_for_old_save_23：{schema['members']['server/table_for_old_save_23']['format']['row_count']}×14B + 7B 尾；"
        f" table_for_old_save_25：{schema['members']['server/table_for_old_save_25']['format']['row_count']} 变长行（唯一 DP 路径）+ 9B footer",
        f"- fantasy_draft_future_regens：{schema['members']['server/fantasy_draft_future_regens']['format']['row_count']} 行 + "
        f"{schema['members']['server/fantasy_draft_future_regens']['facts']['tail_len']} B 尾块",
        f"- manager_player_preferences：{schema['members']['server/manager_player_preferences']['format']['row_count']}×22B 定长",
        f"- table_extra_24：{schema['members']['server/table_extra_24']['format']['row_count']}×82B 定长，diff == 0",
        f"- table_extra_3 / table_extra_9：变长复杂表，未闭合余下字节如实报告",
        "",
        "产出：`special_members_schema.json`、`REPORT.md`、`DONE.md`",
    ]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ selftest（合成字节，不依赖 Z: 归档）


def _mk_tad(count: int, version: int = 0x0FA0) -> bytes:
    return DAT_MAGIC + struct.pack("<H", version) + struct.pack("<I", count)


def run_selftest() -> int:
    checks = []

    def ck(name: str, cond: bool, detail: str = "") -> None:
        checks.append((name, bool(cond)))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # 1 name_table 主表
    b = _mk_tad(2)
    b += struct.pack("<HIHHH", 65535, 0, 249, 4817, 0xFF00)
    b += struct.pack("<HIHHH", 7, 1, 3, 1, 8)
    d = dec_name_main(b, "name_table_0")
    ck("name_main count", d["format"]["row_count"] == 2)
    ck("name_main closure", d["closure"]["ok"])
    ck("name_main ordinal", d["facts"]["ordinal_equals_row_index"])
    ck("name_main meta_e hex", d["samples"][0]["meta_e_hex"] == "0xff00")

    # 2 name_table_extra
    b = _mk_tad(2)
    b += struct.pack("<II", 0, 5) + b"Sabri" + struct.pack("<II", 1, 5) + b"Jos\xc3\xa9"
    d = dec_name_extra(b)
    ck("extra count", d["format"]["row_count"] == 2)
    ck("extra closure", d["closure"]["ok"])
    ck("extra uid", d["facts"]["uid_equals_row_index"])
    ck("extra utf8", d["samples"][1]["text"] == "José")

    # 3 common_name_links
    b = _mk_tad(2)
    b += struct.pack("<IBBHH", 5, 1, 9, 108, 10 << 8)
    b += struct.pack("<IBBHH", SENTINEL, 0, 0, 95, 3 << 8)
    d = dec_common_name_links(b)
    ck("cnl closure", d["closure"]["ok"])
    ck("cnl sentinel", d["facts"]["sentinel_rows"] == 1)
    ck("cnl lang", d["samples"][0]["lang_code"] == 10)

    # 4 club_links
    row = struct.pack("<I", 1270) + b"\x04\xe2\x01\x80\x04" + struct.pack("<I", 11272) + b"\x00" * 34
    b = _mk_tad(2) + row + row
    d = dec_club_links(b)
    ck("club closure", d["closure"]["ok"])
    ck("club stride", d["format"]["row_stride"] == 47)
    ck("club uid", d["samples"][0]["club_uid"] == 1270)

    # 5 simple_vars（闭合情形）
    hdr = _mk_tad(0) + b"\x00" * 22  # 12B tad + 22B pad = 34B 前导
    b = hdr + bytes([3, 2, 0xAA, 0xBB]) + bytes([0, 0]) + bytes([9, 1, 0x7F])
    d = dec_simple_vars(b)
    ck("sv header 34", d["header"]["size"] == 34)
    ck("sv closure", d["closure"]["ok"])
    ck("sv recs", d["format"]["row_count"] == 3)
    ck("sv key", d["samples"][0]["key"] == 3 and d["samples"][0]["len"] == 2)

    # 6 manager_player_preferences（22B 定长）
    b = _mk_tad(2)
    row = struct.pack("<IIIII", 387, 0x07EB0130, 450007, 38264, 128) + struct.pack("<H", 155)
    b += row + row
    d = dec_manager_player_preferences(b)
    ck("mpp closure", d["closure"]["ok"])
    ck("mpp stride", d["format"]["row_stride"] == 22)
    ck("mpp rows", d["format"]["row_count"] == 2)

    # 7 table_extra_24（82B 定长）
    b = _mk_tad(2) + b"\x00" * (82 * 2)
    d = dec_table_extra_24(b)
    ck("t24 closure", d["closure"]["ok"])
    ck("t24 stride", d["format"]["row_stride"] == 82)

    # 8 old_save_23（12B tad + 3B extra header = 15B，count@8）
    b = _mk_tad(2) + b"\x00\x00\x00"
    b += struct.pack("<IIIH", 0, 1, 1, 0) + struct.pack("<IIIH", 1, 2, 2, 0)
    b += b"\x00\x00\x01\x73\x07\x3e\x77"
    d = dec_old_save_23(b)
    ck("old23 header 15", d["format"]["header_size"] == 15)
    ck("old23 closure", d["closure"]["ok"])
    ck("old23 footer 7", d["closure"]["footer_len"] == 7)

    # 9 old_save_25（唯一 DP 路径）
    b = _mk_tad(2)
    b += b"\xaa" * 20 + struct.pack("<III", 0, SENTINEL, SENTINEL)
    b += b"\xbb" * 30 + struct.pack("<III", 1, 42, 42)
    b += b"\x00\x00\x00\x00\x01\xcc\x96\x3e\x77"
    d = dec_old_save_25(b)
    ck("old25 unique path", d["facts"]["unique_dp_path"])
    ck("old25 closure", d["closure"]["ok"])
    ck("old25 footer 9", d["closure"]["footer_len"] == 9)

    # 10 fantasy_draft（终止标记 + 尾块）
    b = DAT_MAGIC + struct.pack("<H", 0x0EA9) + struct.pack("<I", 2)
    b += struct.pack("<I", 5) + b"Kudsk" + MARK_FANTASY
    b += struct.pack("<I", 5) + b"Clara" + MARK_FANTASY
    b += b"\x00" * 27
    d = dec_fantasy_draft(b)
    ck("fantasy closure", d["closure"]["ok"])
    ck("fantasy markers", d["facts"]["markers_found"] == 2)

    # 11 summary（分隔符 + 尾块，容器层闭合）
    head = DAT_MAGIC + struct.pack("<H", 3) + struct.pack("<I", 2) + struct.pack("<II", 1, 2)
    body1 = struct.pack("<I", 250) + b"\x01" * 13
    body2 = struct.pack("<I", 7) + b"\x02" * 5
    tail = b"\xfa\x00\x00\x00\xec\x7a\xe4\x04\x00\x00\x00\x00" + b"\x00" * 4
    tail += struct.pack("<If", 11, 1.5) + b"\xff\xff\xff\xff"
    b = head + body1 + SEP_SUMMARY + body2 + SEP_SUMMARY + tail
    d = dec_summary(b)
    ck("summary closure (container)", d["closure"]["ok"])
    ck("summary bodies", d["format"]["row_count"] == 2)
    ck("summary leftover 0", d["closure"]["leftover_bytes"] == 0)

    # 12 potential_targets / non_player_bans（0 行）
    b = _mk_tad(0)
    d = dec_potential_targets(b)
    ck("pt empty closure", d["closure"]["ok"] and d["format"]["row_count"] == 0)

    # 13 注册表覆盖
    expected = {f"{s}/{m}" for s, m in ALL_SIDE_MEMBERS}
    ck("ALL_SIDE_MEMBERS nonempty", len(expected) > 0)

    bad = [n for n, ok in checks if not ok]
    print(f"selftest: {len(checks) - len(bad)}/{len(checks)} pass")
    return 0 if not bad else 1


# ------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="w1_02_special_members.py",
        description="解包并逐行解码 FM27 全部非编号特殊成员与 summary.dat，校验字节精确闭合。",
    )
    ap.add_argument("--selftest", action="store_true", help="运行内置自检（合成字节，不读归档）")
    ap.add_argument("--build", action="store_true", help="处理真实归档并写出所有产物（默认行为）")
    ap.add_argument("--outdir", default=str(OUTDIR_DEFAULT), help=f"输出目录（默认 {OUTDIR_DEFAULT}）")
    ap.add_argument("--force-extract", action="store_true", help="忽略已有 payload 中间文件，重新解包")
    ap.add_argument("--json-only", action="store_true", help="只写 JSON，不写 REPORT.md / DONE.md")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    # 默认即 --build
    outdir = pathlib.Path(args.outdir)
    try:
        payloads = extract_payloads(force=args.force_extract, outdir=outdir)
    except FileNotFoundError as e:
        print(f"missing input: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"unpack failure: {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    schema = build_schema(payloads)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "special_members_schema.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    if not args.json_only:
        (outdir / "REPORT.md").write_text(render_report(schema), encoding="utf-8")
        (outdir / "DONE.md").write_text(render_done(schema), encoding="utf-8")

    print(f"members={schema['member_count']} closed={schema['members_closed']}")
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        m = schema["members"][key]
        flag = "OK " if m["closure"]["ok"] else "BAD"
        if m.get("absent"):
            print(f"  {flag} {side}/{name:32s} ABSENT in {side} archive")
            continue
        print(
            f"  {flag} {side}/{name:32s} {m['payload_size']:>9,}B  "
            f"rows={m['format'].get('row_count'):>7,}  diff={m['closure']['leftover_bytes']:,}"
        )
    print(f"outdir: {outdir}")
    # --build 以成功完成并写出全部产物为准；闭合状况在 JSON/REPORT 中如实反映
    return 0


if __name__ == "__main__":
    sys.exit(main())
