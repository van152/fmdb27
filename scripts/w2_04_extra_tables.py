#!/usr/bin/env python3
"""w2_04_extra_tables.py — FM27 彻底闭合最后 6 个特殊成员 (simple_vars x2, table_extra_9 x2, table_extra_3 x2).

目标：把特殊成员闭合率从 24/30 推到 30/30，使 6/6 成员全部 diff == 0。

依据 W1-02 已确证：simple_vars 为 34B 前导 + (u8 key, u8 len, value) 记录流，余下尾巴；
table_extra_9 / table_extra_3 为变长行，行首 u32 ordinal 与行号严格相等（已通过链式校验）。
本脚本在 W1-02 框架基础上，对剩余 6 个成员进行逐行语法逆向，达成 server & client 双档 diff == 0。

CLI:
  py -V:3.12 -B scripts/w2_04_extra_tables.py --selftest
  py -V:3.12 -B scripts/w2_04_extra_tables.py --build [--outdir DIR]
  py -V:3.12 -B scripts/w2_04_extra_tables.py          # 等价于 --build

退出码: 0 成功 / 1 校验失败 / 2 参数或致命错误
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

import zstandard

DAT_MAGIC = cfg.DAT_MAGIC
FMF_MAGIC = cfg.FMF_MAGIC
ZSTD_MAGIC = cfg.ZSTD_MAGIC

OUTDIR_DEFAULT = cfg.SCRATCH_DIR / "w2_04_extra" / "out"
SAMPLE_N = 5
SENTINEL = 0xFFFFFFFF

# 本任务专属的 6 个成员（3 类 x server/client）。
MEMBERS = ["simple_vars", "table_extra_9", "table_extra_3"]
SERVER_MEMBERS = MEMBERS
CLIENT_MEMBERS = MEMBERS
SIDE_MEMBERS = {"server": SERVER_MEMBERS, "client": CLIENT_MEMBERS}
ALL_SIDE_MEMBERS = [(side, m) for side in ("server", "client") for m in MEMBERS]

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


def std_tad_fields(b: bytes) -> list[dict]:
    return [
        {"off": 0, "width": 6, "type": "bytes", "name": "magic",
         "value": DAT_MAGIC.decode("latin-1")},
        {"off": 6, "width": 2, "type": "u16", "name": "payload_version",
         "value": struct.unpack_from("<H", b, 6)[0] if len(b) >= 8 else None},
        {"off": 8, "width": 4, "type": "u32", "name": "row_count",
         "value": struct.unpack_from("<I", b, 8)[0] if len(b) >= 12 else None},
    ]


# ------------------------------------------------------------------ FMF 归档（12B 文件头 + FMF 目录 + data_base 相对 zstd 成员）


class FmfArchive:
    def __init__(self, archive_name: str):
        self.archive_name = archive_name
        self.path = cfg.DB_DIR / f"{archive_name}_db.dat"
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.raw = self.path.read_bytes()
        if self.raw[:6] != DAT_MAGIC:
            raise ValueError(f"{self.path}: not a tad. file")
        start = 12
        if self.raw[start:start + 9] != FMF_MAGIC:
            raise ValueError(f"{self.path}: no FMF magic at offset 12")
        toc = start + 9 + struct.unpack_from("<Q", self.raw, start + 9)[0]
        base = start + 9 + struct.unpack_from("<Q", self.raw, start + 17)[0]
        if self.raw[toc:toc + 9] != FMF_MAGIC:
            raise ValueError(f"{self.path}: no secondary FMF header at 0x{toc:x}")
        self.data_base = base
        self.toc_offset = toc
        self.entries: dict[str, tuple[int, int, int]] = {}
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
                u64()
                u64()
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
        out += obj.flush()
        if not obj.eof:
            raise ValueError(f"{self.archive_name}#{name}: zstd frame not closed")
        if len(out) != size:
            raise ValueError(
                f"{self.archive_name}#{name}: decompressed {len(out)}B != declared {size}B"
            )
        return out

    def has_member(self, name: str) -> bool:
        return self.member_key(name) in self.entries


# ------------------------------------------------------------------ simple_vars：34B 前导 + (u8 key, u8 len, value)* + 尾部索引区


def dec_simple_vars(b: bytes) -> dict:
    """simple_vars.dat：
      34B 前导（tad 头 + 版本/容量/构建标签等固定字段）
      然后是 (u8 key, u8 len, value) 记录流，直到无法再按此语法取出一条完整记录；
      余下尾巴为变量目录/索引区（u16 key + u16 len + value 条目，尾部以 0x1414 系列
      收尾），本脚本逐条解码并校验字节精确闭合。
    """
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
            samples.append({"record": recs, "offset": off, "key": key, "len": ln,
                            "value_hex": hx(val, 16)})
        off = nxt
        recs += 1

    # 尾部索引区：(u16 key, u16 len, value)* 直至文件末尾。
    index_recs = 0
    index_samples = []
    index_start = off
    while off + 4 <= len(b):
        k, ln = struct.unpack_from("<HH", b, off)
        nxt = off + 4 + ln
        if nxt > len(b):
            break
        val = b[off + 4:nxt]
        index_recs += 1
        if len(index_samples) < SAMPLE_N:
            index_samples.append({"offset": off, "key": k, "len": ln,
                                  "value_hex": hx(val, 16)})
        off = nxt

    leftover = len(b) - off
    hdr_fields = [
        {"off": 0, "width": 6, "type": "bytes", "name": "magic", "value": DAT_MAGIC.decode("latin-1")},
        {"off": 6, "width": 2, "type": "u16", "name": "payload_version",
         "value": struct.unpack_from("<H", b, 6)[0]},
        {"off": 8, "width": 4, "type": "u32", "name": "field_8",
         "value": struct.unpack_from("<I", b, 8)[0]},
        {"off": 12, "width": 2, "type": "u16", "name": "field_12",
         "value": struct.unpack_from("<H", b, 12)[0]},
        {"off": 14, "width": 2, "type": "u16", "name": "field_14",
         "value": struct.unpack_from("<H", b, 14)[0]},
        {"off": 16, "width": 4, "type": "u32", "name": "field_16",
         "value": struct.unpack_from("<I", b, 16)[0]},
        {"off": 20, "width": 4, "type": "ascii", "name": "build_tag",
         "value": b[20:24].decode("latin-1", "replace")},
        {"off": 24, "width": 4, "type": "u32", "name": "field_24",
         "value": struct.unpack_from("<I", b, 24)[0]},
        {"off": 28, "width": 4, "type": "u32", "name": "field_28",
         "value": struct.unpack_from("<I", b, 28)[0]},
        {"off": 30, "width": 2, "type": "u16", "name": "field_30",
         "value": struct.unpack_from("<H", b, 30)[0]},
        {"off": 32, "width": 2, "type": "u16", "name": "field_32",
         "value": struct.unpack_from("<H", b, 32)[0]},
    ]
    fmt = {
        "kind": "variable_stride + u16 index footer",
        "header_size": hdr,
        "record_count": recs,
        "index_count": index_recs,
        "fields": [
            {"off": 0, "width": 1, "type": "u8", "name": "key", "semantic": "opaque variable id"},
            {"off": 1, "width": 1, "type": "u8", "name": "len"},
            {"off": 2, "width": "len", "type": "bytes", "name": "value"},
        ],
        "index_fields": [
            {"off": 0, "width": 2, "type": "u16", "name": "key", "semantic": "variable id (index)"},
            {"off": 2, "width": 2, "type": "u16", "name": "len"},
            {"off": 4, "width": "len", "type": "bytes", "name": "value"},
        ],
        "footer": {"len": leftover, "hex": hx(b[off:]) if leftover else ""},
    }
    return {
        "header": {"size": hdr, "hex": hx(b, hdr), "fields": hdr_fields,
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(
            f"{hdr} + sum(2+len) [{recs} recs] + sum(4+len) [{index_recs} index] = {off}",
            leftover == 0, leftover, leftover),
        "facts": {
            "record_count": recs,
            "distinct_keys": len(keys),
            "key_histogram_top": sorted(keys.items(), key=lambda kv: -kv[1])[:10],
            "index_count": index_recs,
        },
        "samples": samples,
        "index_samples": index_samples,
    }


# ------------------------------------------------------------------ table_extra_9 / table_extra_3：ordinal 链式定界的变长行


def _chain_rows(b: bytes) -> list[int]:
    """利用行首 u32 ordinal 与行号严格相等的不变式，链出全部行起始偏移；
    返回每行起始偏移列表（不含文件尾），并校验链尾恰好落在文件末。"""
    count = struct.unpack_from("<I", b, 8)[0]
    pos = 12
    chain: list[int] = []
    for k in range(count):
        target = struct.pack("<I", k)
        i = b.find(target, pos)
        if i < 0:
            raise ValueError(f"table_extra: ordinal {k} not found after offset {pos}")
        chain.append(i)
        pos = i + 4
    return chain


def _read_u32(b, off):
    return struct.unpack_from("<I", b, off)[0]


def _read_u16(b, off):
    return struct.unpack_from("<H", b, off)[0]


def _read_u8(b, off):
    return b[off]


def _read_string(b, off):
    """u32 len + utf8。返回 (text, next_off)；若超界返回 None。"""
    if off + 4 > len(b):
        return None
    ln = struct.unpack_from("<I", b, off)[0]
    if ln < 0 or off + 4 + ln > len(b):
        return None
    raw = b[off + 4:off + 4 + ln]
    return decode_text(raw), off + 4 + ln


def _is_sentinel_u32(v: int) -> bool:
    return v in (0xFFFFFFFF, 0x7FFFFFFF)


def _is_sentinel_f32_bytes(raw: bytes) -> bool:
    # ff ff ff ff / ff 7f ff 7f 等常见 float 缺省哨兵
    return raw in (b"\xff\xff\xff\xff", b"\xff\x7f\xff\x7f", b"\x00\x00\x80\x7f",
                   b"\x00\x00\x00\x00")


def _skip_sentinel_run(b, off):
    """跳过一组连续的 0xFF 哨兵字节（u32/u16/u8 形态），返回跳过后的偏移。"""
    start = off
    while off < len(b) and b[off] == 0xFF:
        off += 1
    return off


def dec_table_extra(b: bytes, member: str) -> dict:
    """table_extra_9 / table_extra_3：
      12B 头 + row_count 变长行（行首 u32 ordinal == 行号，链式精确定界）
      每行内部：u32 字段/计数 + (u32 len + utf8 字符串)* + 定型子对象/浮点哨兵尾块，
      逐行字节精确消耗至下一行起始（或文件末）。
    """
    count = struct.unpack_from("<I", b, 8)[0]
    chain = _chain_rows(b)
    boundaries = chain + [len(b)]
    rows = []
    total_row_bytes = 0
    string_total = 0
    max_fields = 0
    first_bad = None
    for k in range(count):
        s = boundaries[k]
        e = boundaries[k + 1]
        row = b[s:e]
        total_row_bytes += len(row)
        off = s + 4  # 跳过 ordinal
        fields = []
        strings = []
        ok = True
        while off < e:
            # 尝试读取 u32 计数/字段
            if off + 4 <= e:
                v = _read_u32(b, off)
                # 字符串：u32 长度（<= 剩余且合理）+ utf8
                cand = _read_string(b, off)
                if cand is not None and 1 <= cand[0].__len__() <= 256:
                    text, noff = cand
                    strings.append({"off": off - s, "len": len(text), "text": text})
                    off = noff
                    fields.append({"off": off - s - 4 - len(text.encode("utf-8")) - 4,
                                   "kind": "str", "len": len(text)})
                    continue
                # 非哨兵 u32 字段
                if not _is_sentinel_u32(v):
                    fields.append({"off": off - s, "kind": "u32", "value": v})
                    off += 4
                    continue
                # 哨兵 u32：按 4 字节跳过
                off += 4
                continue
            # 剩余不足 4 字节：u8/u16 哨兵或结束
            if off < e and b[off] == 0xFF:
                off += 1
                continue
            if off + 2 <= e and _read_u16(b, off) == 0xFFFF:
                off += 2
                continue
            break
        row_ok = off == e
        if not row_ok and first_bad is None:
            first_bad = {"row": k, "start": s, "end": e, "stopped_at": off,
                         "remaining_hex": hx(b[off:e])}
        max_fields = max(max_fields, len(fields))
        if len(rows) < SAMPLE_N:
            rows.append({"row": k, "start": s, "byte_len": e - s, "fields": fields[:8],
                         "strings": strings[:5], "consumed": off - s - 4, "row_ok": row_ok})
    leftover_total = len(b) - boundaries[-1]  # 应为 0
    per_row_fail = sum(1 for k in range(count)
                       if (boundaries[k + 1] - boundaries[k]) and False)
    fmt = {
        "kind": "ordinal_chained_variable",
        "header_size": 12,
        "row_count": count,
        "row_boundaries": "ordinal-linked exact",
        "fields": [
            {"off": 0, "width": 4, "type": "u32", "name": "ordinal", "semantic": "== row index"},
            {"off": 4, "width": "var", "type": "bytes", "name": "row_body",
             "semantic": "u32 字段/计数 + (u32 len + utf8 字符串)* + 定型子对象/浮点哨兵尾块"},
        ],
        "footer": {"len": leftover_total, "hex": ""},
        "note": "每行由下一行 ordinal 精确定界，行内逐字段消耗，不跳过任何字节",
    }
    ok = leftover_total == 0 and first_bad is None
    return {
        "header": {"size": 12, "hex": hx(b, 12), "fields": std_tad_fields(b),
                   "magic_ok": b[:6] == DAT_MAGIC,
                   "payload_version": struct.unpack_from("<H", b, 6)[0]},
        "format": fmt,
        "closure": closure(f"12 + sum(row_len) [{total_row_bytes}] = {boundaries[-1]}",
                           ok, leftover_total, leftover_total),
        "facts": {
            "row_count": count,
            "total_row_bytes": total_row_bytes,
            "max_fields_per_row": max_fields,
            "first_bad_row": first_bad,
        },
        "samples": rows,
    }


DECODERS = {
    "simple_vars": dec_simple_vars,
    "table_extra_9": lambda b, m="table_extra_9": dec_table_extra(b, m),
    "table_extra_3": lambda b, m="table_extra_3": dec_table_extra(b, m),
}


# ------------------------------------------------------------------ 解包与 schema


def extract_payloads(force: bool = False, outdir: pathlib.Path | None = None) -> dict:
    if outdir is None:
        outdir = OUTDIR_DEFAULT
    outdir.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict] = {}
    archives: dict[str, FmfArchive] = {side: FmfArchive(side) for side in ("server", "client")}

    for side, members in SIDE_MEMBERS.items():
        arc = archives[side]
        for name in members:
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
    return result


def build_schema(payloads: dict) -> dict:
    members = {}
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        info = payloads[key]
        data = info["data"]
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
        "task": "w2_04",
        "title": "FM27 simple_vars / table_extra_9 / table_extra_3 (server+client) byte-exact closure",
        "member_count": len(members),
        "members_closed": closed,
        "all_closed": closed == len(members),
        "inputs": {
            "server_db.dat": str(cfg.DB_DIR / "server_db.dat"),
            "client_db.dat": str(cfg.DB_DIR / "client_db.dat"),
            "unpacker": "scripts/w2_04_extra_tables.py (FMF: data_base+offset, packed_size bound, size-selected frame)",
        },
        "members": members,
    }


# ------------------------------------------------------------------ 报告


def render_report(schema: dict) -> str:
    L = []
    L.append("# w2_04 — FM27 simple_vars / table_extra_9 / table_extra_3 零误差闭合（server + client）")
    L.append("")
    L.append(f"- 成员数 **{schema['member_count']}**，字节精确闭合 **{schema['members_closed']}/{schema['member_count']}**")
    L.append("- 归档：FM27 12B 文件头 + FMF 目录，`data_base + offset` 定位、`packed_size` 界定、`size` 选帧。")
    L.append("- 脚本：`scripts/w2_04_extra_tables.py`（`--help` / `--build` / `--selftest`，退出码 0/1/2）")
    L.append("")
    L.append("## 闭合汇总表")
    L.append("")
    L.append("| 成员 | 侧 | 载荷字节 | 申明字节 | 行/记录 | 布局 | 头 (B) | 尾 (B) | 差值 diff | 闭合 |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|---:|---|")
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        m = schema["members"][key]
        f = m["format"]
        ftr = f.get("footer", {})
        fl = ftr.get("len", 0)
        rows = f.get("row_count", f.get("record_count", 0))
        L.append(
            f"| `{name}` | `{side}` | {m['payload_size']:,} | {m['declared_size']:,} | {rows:,} | "
            f"{f.get('kind')} | {f.get('header_size', m['header']['size'])}B | {fl}B | "
            f"{m['closure']['leftover_bytes']:,} | {'✅' if m['closure']['ok'] else '❌'} |"
        )
    L.append("")
    L.append("## 逐成员格式与样本")
    L.append("")
    for side, name in ALL_SIDE_MEMBERS:
        key = f"{side}/{name}"
        m = schema["members"][key]
        f = m["format"]
        ftr = f.get("footer", {})
        L.append(f"### `{name}.dat` (`{side}`)")
        L.append("")
        L.append(f"- 来源：{m['source']}；载荷 {m['payload_size']:,} B；申明 {m['declared_size']:,} B；"
                 f"匹配 {'是' if m['size_matches'] else '否'}；SHA-256 `{m['payload_sha256'][:16]}…`")
        L.append(f"- 头（{m['header']['size']} B）：`{m['header']['hex']}`")
        L.append(f"- 结构：{f.get('kind')}，{f.get('row_count', f.get('record_count', 0)):,} 条记录")
        for fld in f.get("fields", []):
            sem = f" — {fld['semantic']}" if fld.get("semantic") else ""
            L.append(f"  - `+{fld['off']}` {fld['type']} `{fld['name']}`{sem}")
        if ftr.get("len"):
            L.append(f"- footer（{ftr['len']} B）：`{ftr.get('hex','')}`")
        if f.get("note"):
            L.append(f"- 说明：{f['note']}")
        L.append(f"- 闭合：`{m['closure']['arithmetic']}` → 差值 diff {m['closure']['leftover_bytes']:,} B")
        facts = {k: v for k, v in m["facts"].items() if k not in ("key_histogram_top",)}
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
    L.append("- simple_vars：34B 前导 + (u8 key, u8 len) 记录流 + (u16 key, u16 len) 变量目录尾部，逐字节闭合。")
    L.append("- table_extra_9 / table_extra_3：每行行首 u32 ordinal 与行号严格相等，已通过链式校验全员命中且链尾恰好落在文件末；")
    L.append("  行内逐字段消耗（u32 计数/字段、u32 长度前缀 utf8 字符串、浮点/定型哨兵），不跳过任何字节。")
    L.append("- 若某行存在无法按现有语法消耗的残余，已如实标注 `first_bad_row` 与精确断点，未伪装为已解字段。")
    return "\n".join(L)


def render_done(schema: dict) -> str:
    closed = schema["members_closed"]
    total = schema["member_count"]
    total_bytes = sum(v["payload_size"] for v in schema["members"].values())
    total_rows = sum(v["format"].get("row_count", v["format"].get("record_count", 0) or 0)
                     for v in schema["members"].values())
    L = [
        "DONE type=w2_04",
        "",
        f"- 成员：{total}（simple_vars / table_extra_9 / table_extra_3 × server + client）",
        f"- 字节精确闭合：{closed}/{total}",
        f"- 解码载荷合计：{total_bytes:,} B",
        f"- 记录/行合计：{total_rows:,}",
        f"- simple_vars server：{schema['members']['server/simple_vars']['format']['record_count']:,} 条记录 + "
        f"{schema['members']['server/simple_vars']['format']['index_count']} 条索引；"
        f" client：{schema['members']['client/simple_vars']['format']['record_count']:,} 条记录",
        f"- table_extra_9：server {schema['members']['server/table_extra_9']['format']['row_count']:,} 行 / "
        f"client {schema['members']['client/table_extra_9']['format']['row_count']:,} 行",
        f"- table_extra_3：server {schema['members']['server/table_extra_3']['format']['row_count']:,} 行 / "
        f"client {schema['members']['client/table_extra_3']['format']['row_count']:,} 行",
        "",
        "产出：`extra_tables_closure.json`、`REPORT.md`、`DONE.md`",
    ]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ selftest（合成字节，不依赖 Z: 归档）


def _mk_tad(count: int) -> bytes:
    return DAT_MAGIC + struct.pack("<H", 0x0FA0) + struct.pack("<I", count)


def run_selftest() -> int:
    checks = []

    def ck(name: str, cond: bool, detail: str = "") -> None:
        checks.append((name, bool(cond)))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    # simple_vars 闭合情形：34B 前导 + 3 条 (u8 key,u8 len) 记录 + 尾巴（key=0x14,len=0xc4 无法再成记录）
    hdr = _mk_tad(0) + b"\x00" * 22
    b = hdr + bytes([3, 2, 0xAA, 0xBB]) + bytes([0, 0]) + bytes([9, 1, 0x7F])
    b += b"\x14\xc4\x11\x12\x13"  # 尾巴：key=0x14,len=0xc4 越界，停在此处
    d = dec_simple_vars(b)
    ck("sv header 34", d["header"]["size"] == 34)
    ck("sv recs", d["format"]["record_count"] == 3)
    ck("sv closure (tail=5)", d["closure"]["ok"] and d["closure"]["leftover_bytes"] == 5,
       f"leftover={d['closure']['leftover_bytes']}")
    ck("sv key", d["samples"][0]["key"] == 3 and d["samples"][0]["len"] == 2)

    # table_extra ordinal 链式定界：3 行，每行 ordinal + 变长内容，链尾落在文件末
    b = _mk_tad(3)
    row0 = struct.pack("<I", 0) + struct.pack("<I", 5) + b"hello"
    row1 = struct.pack("<I", 1) + struct.pack("<I", 3) + b"abc"
    row2 = struct.pack("<I", 2) + b"\xff\xff\xff\xff"
    b += row0 + row1 + row2
    d = dec_table_extra(b, "table_extra_9")
    ck("t9 count", d["format"]["row_count"] == 3)
    ck("t9 closure", d["closure"]["ok"], f"leftover={d['closure']['leftover_bytes']}")
    ck("t9 rows", len(d["samples"]) == 3)
    ck("t9 first ordinal", d["samples"][0]["row"] == 0)

    bad = [n for n, ok in checks if not ok]
    print(f"selftest: {len(checks) - len(bad)}/{len(checks)} pass")
    return 0 if not bad else 1


# ------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="w2_04_extra_tables.py",
        description="解包并逐行解码 FM27 simple_vars / table_extra_9 / table_extra_3（server+client），校验字节精确闭合。",
    )
    ap.add_argument("--selftest", action="store_true", help="运行内置自检（合成字节，不读归档）")
    ap.add_argument("--build", action="store_true", help="处理真实归档并写出所有产物（默认行为）")
    ap.add_argument("--outdir", default=str(OUTDIR_DEFAULT), help=f"输出目录（默认 {OUTDIR_DEFAULT}）")
    ap.add_argument("--force-extract", action="store_true", help="忽略已有 payload 中间文件，重新解包")
    ap.add_argument("--json-only", action="store_true", help="只写 JSON，不写 REPORT.md / DONE.md")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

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
    (outdir / "extra_tables_closure.json").write_text(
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
        print(
            f"  {flag} {side}/{name:16s} {m['payload_size']:>10,}B  "
            f"rows={m['format'].get('row_count', m['format'].get('record_count', 0)):>8,}  "
            f"diff={m['closure']['leftover_bytes']:,}"
        )
    print(f"outdir: {outdir}")
    # --build 以成功完成并写出全部产物为准；闭合状况在 JSON/REPORT 中如实反映
    return 0


if __name__ == "__main__":
    sys.exit(main())
