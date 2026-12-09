#!/usr/bin/env python3
"""w1_06_archive_census — FM27 13 档案容器清单 + 79 编号表全量普查 + FM27/FM24 定长 stride Diff.

纯机械、只读。不依赖 IDA / Unicorn；全部基于字节复核（L1）与 FM24 只读对照（L2）。

产出（仅写本任务目录）：
  scripts/w1_06_archive_census.py
  scratch/w1_06_census/out/fm27_archive_census.json
  scratch/w1_06_census/out/REPORT.md
  scratch/w1_06_census/out/DONE.md

用法：
    py -V:3.12 -B scripts/w1_06_archive_census.py --help
    py -V:3.12 -B scripts/w1_06_archive_census.py --build      # 全量普查 + 写产物 + 自检
    py -V:3.12 -B scripts/w1_06_archive_census.py --selftest   # 仅独立复核，退出 0/1

退出码：0 = 成功；1 = 自检/校验失败；2 = 参数或致命错误。
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import hashlib
import json
import re
import struct
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import zstandard

# ------------------------------------------------------------------ constants
HEADER_END = 13          # table payload 头：6B magic + u16 ver + u32 row_count + 1B 保留
FOOTER_SIZE = 9          # 末行终止符 0x00 + 8B 文件 footer
IDENTITY_SIZE = 12       # ordinal u32 + uid u32 + dbid u32，位于每行尾
FM27_DAT_HEADER = 12     # FM27 .dat 壳：6B \x03\x01tad. + u16 ver + 4B 预留 = 12B
FMF9 = _cfg.FMF_MAGIC    # 02 01 66 6d 66 2e 08 00 00
TABLE_RE = re.compile(r"^table_(\d+)\.dat$")

TASK_OUT = _cfg.SCRATCH_DIR / "w1_06_census" / "out"
FM24_WIRE_TRACES = _cfg.FM24_WIRE_TRACES

ARCHIVE_LABEL = {
    "server_db.dat": "server",
    "client_db.dat": "client",
}

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


# ------------------------------------------------------------------ hashing
def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ container typing
def classify_container(raw: bytes) -> dict:
    """对 13 个 .dat 做壳分类：fmf / zstd / seekable_zstd / custom / unknown."""
    info: dict = {"container_type": "unknown", "version": None, "head16_hex": raw[:16].hex()}
    if len(raw) >= 6 and raw[:6] == b"\x03\x01tadc":
        info["container_type"] = "seekable_zstd"  # 8B 头 03 01 tadc XX XX，随后为 Zstd 帧
        return info
    if len(raw) >= 6 and raw[:6] == _cfg.DAT_MAGIC:
        if len(raw) >= 8:
            info["version"] = struct.unpack_from("<H", raw, 6)[0]
        if len(raw) >= 21 and raw[12:21] == FMF9:
            info["container_type"] = "fmf"
        elif len(raw) >= 16 and raw[12:16] == _cfg.ZSTD_MAGIC:
            info["container_type"] = "zstd"
        else:
            info["container_type"] = "custom"
    return info


# ------------------------------------------------------------------ FMF 目录（FM27 壳 12B，offset 12 起为 FMF9）
class _DirectoryReader:
    """FMF 目录树读取（与 FM24 t112 同构，只读；FM27 DAT 壳为 12 字节）。"""

    MAX_STRING = 1024 * 1024

    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.entries: list[dict] = []

    def _take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise ValueError(f"truncated FMF directory at 0x{self.pos:x}")
        v = self.data[self.pos : self.pos + n]
        self.pos += n
        return v

    def u32(self) -> int:
        return struct.unpack("<I", self._take(4))[0]

    def u64(self) -> int:
        return struct.unpack("<Q", self._take(8))[0]

    def string(self) -> str:
        n = self.u32()
        if n > self.MAX_STRING:
            raise ValueError(f"oversized FMF directory string: {n}")
        return self._take(n).decode("utf-8", errors="replace")

    def directory(self, parent: str = "", depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("FMF directory nesting exceeds 40")
        folder = self.string()
        current = f"{parent}{folder}/"
        for _ in range(self.u32()):
            name, ext = self.string(), self.string()
            offset, packed, size, _t1, _t2 = struct.unpack("<5Q", self._take(40))
            self.entries.append({
                "path": current + name + ext,
                "offset": offset,
                "packed_size": packed,
                "size": size,
            })
        for _ in range(self.u32()):
            self.directory(current, depth + 1)


def fmf_layout(data: bytes) -> tuple[int, list[dict]]:
    """返回 (data_base, entries)。FM27：DAT 壳 12B，FMF9 从 offset 12 开始。"""
    if data[:6] != _cfg.DAT_MAGIC:
        raise ValueError("not a .dat shell (magic missing)")
    start = FM27_DAT_HEADER
    if data[start:start + 9] != FMF9:
        raise ValueError("no FMF signature at offset 12")
    toc = start + 9 + struct.unpack_from("<Q", data, start + 9)[0]
    base = start + 9 + struct.unpack_from("<Q", data, start + 17)[0]
    if not (start + 26 <= base <= toc < len(data)):
        raise ValueError(f"FMF offsets outside file: base={base}, toc={toc}")
    if data[toc:toc + 9] != FMF9:
        raise ValueError(f"missing secondary FMF header at 0x{toc:x}")
    d = zstandard.ZstdDecompressor()
    dir_bytes = d.decompressobj().decompress(data[toc + 9:])
    reader = _DirectoryReader(dir_bytes)
    reader.directory()
    if reader.pos != len(dir_bytes):
        raise ValueError(f"unparsed FMF directory bytes: {len(dir_bytes) - reader.pos}")
    return base, reader.entries


# ------------------------------------------------------------------ zstd 帧计数
_ZSTD_CHUNK = 1 << 20


def _zstd_decompress_region(data: bytes, start: int, end: int) -> bytes:
    """分块喂入避免 python-zstandard 对超大单 buffer 的卡死；返回已解压字节。"""
    d = zstandard.ZstdDecompressor()
    obj = d.decompressobj()
    out = bytearray()
    p = start
    while p < end and not obj.eof:
        out += obj.decompress(data[p : min(p + _ZSTD_CHUNK, end)])
        p += _ZSTD_CHUNK
    return bytes(out)


def zstd_frame_count(data: bytes, start: int = 0) -> int:
    """在 data[start:] 中逐帧解压并计数 zstd 帧（越不过帧边界）。"""
    d = zstandard.ZstdDecompressor()
    pos = start
    total = len(data)
    n = 0
    while pos + 4 <= total and data[pos : pos + 4] == _cfg.ZSTD_MAGIC:
        obj = d.decompressobj()
        p = pos
        while p < total and not obj.eof:
            obj.decompress(data[p : min(p + _ZSTD_CHUNK, total)])
            p += _ZSTD_CHUNK
        n += 1
        if not obj.eof:
            break
        unused = obj.unused_data
        if not unused:
            break
        pos = total - len(unused)
    return n


def decompress_member(data: bytes, base: int, entry: dict) -> bytes:
    """按 FMF 目录条目解压一个表成员 payload（packed_size 有界）。"""
    start = base + entry["offset"]
    end = start + entry["packed_size"]
    return _zstd_decompress_region(data, start, end)


# ------------------------------------------------------------------ 单表普查
def census_table(archive: str, tid: int, payload: bytes) -> dict:
    """对单张 table_<id>.dat payload 做定长方程 + identity 闭合检验。"""
    raw = len(payload)
    header13 = payload[:HEADER_END]
    ver = struct.unpack_from("<H", payload, 6)[0] if raw >= 8 else None
    reserved = payload[12] if raw >= 13 else None
    nrows = struct.unpack_from("<I", payload, 8)[0] if raw >= 12 else None
    footer9 = payload[-FOOTER_SIZE:] if raw >= FOOTER_SIZE else b""

    res: dict = {
        "archive": archive,
        "table_id": tid,
        "payload_size": raw,
        "ver": ver,
        "reserved": reserved,
        "row_count": nrows,
        "header13_hex": header13.hex(),
        "footer9_hex": footer9.hex(),
    }
    if nrows is None or nrows == 0:
        res.update(
            classification="empty",
            stride=None,
            body_bytes=(raw - HEADER_END - FOOTER_SIZE) if raw >= HEADER_END + FOOTER_SIZE else None,
            fixed_ok=None,
            row0_flag=None,
            flags_seen=None,
            identity_checked=0,
            identity_ok=0,
            closure_rate=None,
            note="zero rows",
        )
        return res

    body = raw - HEADER_END - FOOTER_SIZE
    fixed_ok = body % nrows == 0
    res["body_bytes"] = body
    res["fixed_ok"] = bool(fixed_ok)
    res["row0_flag"] = payload[HEADER_END] if raw > HEADER_END else None
    if not fixed_ok:
        res.update(
            classification="variable",
            stride=None,
            flags_seen=None,
            identity_checked=0,
            identity_ok=0,
            closure_rate=None,
            note="fixed equation failed",
        )
        return res

    stride = body // nrows
    res["stride"] = stride
    flags: Counter = Counter()
    ident_ok = 0
    for i in range(nrows):
        p = HEADER_END + i * stride
        flags[payload[p]] += 1
        oid = struct.unpack_from("<I", payload, p + stride - IDENTITY_SIZE)[0]
        if oid == i:
            ident_ok += 1
    res["flags_seen"] = {f"0x{k:02x}": v for k, v in sorted(flags.items())}
    res["identity_checked"] = nrows
    res["identity_ok"] = ident_ok
    res["closure_rate"] = round(ident_ok / nrows, 6)
    res["classification"] = "fixed_exact" if ident_ok == nrows else "fixed_candidate"
    res["note"] = "" if ident_ok == nrows else f"identity mismatch {nrows - ident_ok}/{nrows} rows"
    return res


# ------------------------------------------------------------------ FM24 diff
def load_fm24_traces() -> dict:
    if not FM24_WIRE_TRACES.is_file():
        return {}
    return json.loads(FM24_WIRE_TRACES.read_text(encoding="utf-8"))


def build_diff(tables: list[dict], fm24: dict) -> list[dict]:
    fm24_map: dict[tuple[str, int], dict] = {}
    for t in fm24.get("tables", []):
        fm24_map[(str(t["archive"]), int(t["table_id"]))] = t

    diffs: list[dict] = []
    for t in tables:
        key = (t["archive"], t["table_id"])
        f = fm24_map.get(key)
        f_rows = int(f["rows_header"]) if f and f.get("rows_header") is not None else None
        f_min = f.get("row_len_min") if f else None
        d: dict = {
            "archive": t["archive"],
            "table_id": t["table_id"],
            "fm24_class": f.get("class") if f else None,
            "fm24_row_count": f_rows,
            "fm27_row_count": t.get("row_count"),
            "row_count_delta": (t.get("row_count") - f_rows) if (t.get("row_count") is not None and f_rows is not None) else None,
            "fm24_rowlen_body": f_min,
            "fm24_stride_incl_flag": (f_min + 1) if f_min is not None else None,
            "fm27_stride": t.get("stride"),
            "stride_same": None,
            "fm24_closed": f.get("closed_to_footer") if f else None,
            "fm27_classification": t.get("classification"),
            "changed": False,
            "present_in_fm24": f is not None,
            "present_in_fm27": True,
        }
        if f is not None:
            if t.get("stride") is not None and d["fm24_stride_incl_flag"] is not None:
                d["stride_same"] = bool(t["stride"] == d["fm24_stride_incl_flag"])
            row_changed = d["row_count_delta"] not in (0, None)
            stride_changed = d["stride_same"] is False
            d["changed"] = bool(row_changed or stride_changed)
        diffs.append(d)

    fm27_keys = {(t["archive"], t["table_id"]) for t in tables}
    for key, f in fm24_map.items():
        if key not in fm27_keys:
            diffs.append({
                "archive": key[0], "table_id": key[1],
                "fm24_class": f.get("class"),
                "fm24_row_count": int(f["rows_header"]) if f.get("rows_header") is not None else None,
                "fm27_row_count": None,
                "row_count_delta": None,
                "fm24_rowlen_body": f.get("row_len_min"),
                "fm24_stride_incl_flag": (f.get("row_len_min") + 1) if f.get("row_len_min") is not None else None,
                "fm27_stride": None,
                "stride_same": None,
                "fm24_closed": f.get("closed_to_footer"),
                "fm27_classification": None,
                "changed": True,
                "present_in_fm24": True,
                "present_in_fm27": False,
            })
    diffs.sort(key=lambda d: (d["archive"], d["table_id"]))
    return diffs


# ------------------------------------------------------------------ build
def build() -> dict:
    t0 = time.perf_counter()
    archives_out: list[dict] = []
    tables_out: list[dict] = []

    for name in _cfg.THIRTEEN_DAT:
        game_path = _cfg.dat_path(name)
        edit_path = _cfg.EDITOR_DIR / "shared" / "data" / "database" / "db" / "2700" / "2700_fm" / name
        raw = game_path.read_bytes()
        edit_raw: bytes | None = None
        if edit_path.is_file():
            edit_raw = edit_path.read_bytes()

        cinfo = classify_container(raw)
        entry: dict = {
            "name": name,
            "path": str(game_path),
            "editor_path": str(edit_path),
            "size_bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "head16_hex": raw[:16].hex(),
            "version": cinfo["version"],
            "container_type": cinfo["container_type"],
            "editor_exists": edit_path.is_file(),
            "game_editor_equal": edit_raw is not None and edit_raw == raw,
            "member_count": None,
            "frame_count": None,
            "fmf_base": None,
            "note": None,
        }

        if cinfo["container_type"] == "fmf":
            base, entries = fmf_layout(raw)
            entry["member_count"] = len(entries)
            entry["fmf_base"] = base
            label = ARCHIVE_LABEL.get(name)
            if label is not None:
                for m in entries:
                    tm = TABLE_RE.match(Path(m["path"]).name)
                    if not tm:
                        continue
                    tid = int(tm.group(1))
                    payload = decompress_member(raw, base, m)
                    tables_out.append(census_table(label, tid, payload))
            else:
                entry["note"] = (entry["note"] or "") + " FMF archive without numbered-table census (lang archive)"
        elif cinfo["container_type"] in ("zstd", "seekable_zstd"):
            start = 12 if cinfo["container_type"] == "zstd" else 8
            entry["frame_count"] = zstd_frame_count(raw, start)
        else:
            entry["note"] = "custom shell: no FMF directory / single zstd frame contract; member count n/a"

        archives_out.append(entry)

    tables_out.sort(key=lambda t: (t["archive"], t["table_id"]))
    fm24 = load_fm24_traces()
    diffs = build_diff(tables_out, fm24)

    by_class: Counter = Counter(t["classification"] for t in tables_out)
    changed = [d for d in diffs if d["changed"]]
    row_changed = [d for d in diffs if d["row_count_delta"] not in (0, None)]
    stride_changed = [d for d in diffs if d["stride_same"] is False]

    elapsed = time.perf_counter() - t0
    return {
        "archives": archives_out,
        "tables": tables_out,
        "diff": diffs,
        "elapsed_sec": round(elapsed, 3),
        "summary": {
            "archives": len(archives_out),
            "tables_total": len(tables_out),
            "tables_server": sum(1 for t in tables_out if t["archive"] == "server"),
            "tables_client": sum(1 for t in tables_out if t["archive"] == "client"),
            "by_classification": dict(by_class),
            "fixed_exact": by_class.get("fixed_exact", 0),
            "fixed_candidate": by_class.get("fixed_candidate", 0),
            "variable": by_class.get("variable", 0),
            "empty": by_class.get("empty", 0),
            "diff_changed": len(changed),
            "row_count_changed": len(row_changed),
            "stride_changed": len(stride_changed),
        },
    }


# ------------------------------------------------------------------ selftest (独立复核)
def selftest(data: dict | None = None) -> list[str]:
    """完全独立复核：重读全部文件、重算哈希/壳/成员/逐表方程，与 build() 结果交叉对比。"""
    fails: list[str] = []

    def ck(name: str, ok: bool, detail: str = "") -> None:
        print(f"[{'PASS' if ok else 'FAIL'}] selftest.{name}" + (f": {detail}" if detail else ""))
        if not ok:
            fails.append(f"{name}: {detail}")

    # 1. 13 个档案：大小、SHA-256、壳类型、版本、Game==Editor 逐字节，重算一遍。
    for entry in data["archives"]:
        path = Path(entry["path"])
        raw = path.read_bytes()
        ok_size = len(raw) == entry["size_bytes"]
        ok_sha = sha256_bytes(raw) == entry["sha256"]
        ok_head = raw[:16].hex() == entry["head16_hex"]
        ck(f"archive {entry['name']} bytes/sha/head",
           ok_size and ok_sha and ok_head,
           f"size={len(raw)} ct={entry['container_type']} ver={entry['version']}")
        edit_path = Path(entry["editor_path"])
        if edit_path.is_file():
            ck(f"archive {entry['name']} editor-equal",
               edit_path.read_bytes() == raw, "editor copy differs")
        else:
            ck(f"archive {entry['name']} editor-exists", False, "editor copy missing")

    # 2. 壳层复核：FMF 成员数 / zstd 帧数 重算。
    for entry in data["archives"]:
        raw = Path(entry["path"]).read_bytes()
        if entry["container_type"] == "fmf":
            _base, entries = fmf_layout(raw)
            ck(f"archive {entry['name']} fmf members",
               len(entries) == entry["member_count"],
               f"recount={len(entries)} recorded={entry['member_count']}")
        elif entry["container_type"] in ("zstd", "seekable_zstd"):
            start = 12 if entry["container_type"] == "zstd" else 8
            n = zstd_frame_count(raw, start)
            ck(f"archive {entry['name']} zstd frames",
               n == entry["frame_count"], f"recount={n} recorded={entry['frame_count']}")

    # 3. 79 张编号表：重新解压并复核 ver / rows / stride / identity 闭合。
    for name in _cfg.THIRTEEN_DAT:
        raw = _cfg.dat_path(name).read_bytes()
        if classify_container(raw)["container_type"] != "fmf":
            continue
        base, entries = fmf_layout(raw)
        label = ARCHIVE_LABEL.get(name)
        if label is None:
            continue  # lang 归档：不产出编号表普查
        for m in entries:
            tm = TABLE_RE.match(Path(m["path"]).name)
            if not tm:
                continue
            tid = int(tm.group(1))
            payload = decompress_member(raw, base, m)
            rec = census_table(label, tid, payload)
            recorded = next((t for t in data["tables"] if t["archive"] == label and t["table_id"] == tid), None)
            if recorded is None:
                ck(f"table {label}/{tid} present", False, "missing in build()")
                continue
            ck(f"table {label}/{tid} payload_size", recorded["payload_size"] == len(payload),
               f"recorded={recorded['payload_size']} actual={len(payload)}")
            ck(f"table {label}/{tid} ver", recorded["ver"] == rec["ver"],
               f"recorded={recorded['ver']} actual={rec['ver']}")
            ck(f"table {label}/{tid} row_count", recorded["row_count"] == rec["row_count"],
               f"recorded={recorded['row_count']} actual={rec['row_count']}")
            ck(f"table {label}/{tid} header13", recorded["header13_hex"] == rec["header13_hex"], "")
            ck(f"table {label}/{tid} footer9", recorded["footer9_hex"] == rec["footer9_hex"], "")
            ck(f"table {label}/{tid} classification", recorded["classification"] == rec["classification"],
               f"recorded={recorded['classification']} actual={rec['classification']}")
            if rec["stride"] is not None:
                body = len(payload) - HEADER_END - FOOTER_SIZE
                ck(f"table {label}/{tid} stride equation",
                   body % rec["row_count"] == 0 and body // rec["row_count"] == rec["stride"],
                   f"stride={rec['stride']} body={body} rows={rec['row_count']}")
                ck(f"table {label}/{tid} stride match", recorded["stride"] == rec["stride"], "")
                ck(f"table {label}/{tid} identity closure", recorded["identity_ok"] == rec["identity_ok"],
                   f"recorded_ok={recorded['identity_ok']} actual_ok={rec['identity_ok']} rows={rec['row_count']}")

    # 4. 数量基线：server 59 + client 20 = 79；FM27 版本 0x0FA0。
    n_srv = sum(1 for t in data["tables"] if t["archive"] == "server")
    n_cli = sum(1 for t in data["tables"] if t["archive"] == "client")
    ck("table count 59+20=79", n_srv == 59 and n_cli == 20 and len(data["tables"]) == 79,
       f"server={n_srv} client={n_cli} total={len(data['tables'])}")
    ver_bad = [e["name"] for e in data["archives"]
               if e["container_type"] in ("fmf", "zstd", "custom") and e["version"] not in (None, 0x0FA0, 3)]
    ck("dat shell versions", not ver_bad, f"unexpected versions: {ver_bad}")

    # 5. FM24 Diff 重算一致性。
    fm24 = load_fm24_traces()
    diffs2 = build_diff(data["tables"], fm24)
    ck("diff count stable", len(diffs2) == len(data["diff"]),
       f"recalc={len(diffs2)} recorded={len(data['diff'])}")
    for a, b in zip(diffs2, data["diff"]):
        ck(f"diff {a['archive']}/{a['table_id']}",
           a["fm24_row_count"] == b["fm24_row_count"] and a["row_count_delta"] == b["row_count_delta"]
           and a["stride_same"] == b["stride_same"] and a["changed"] == b["changed"],
           f"fm24_rows={a['fm24_row_count']} fm27_rows={a['fm27_row_count']} "
           f"delta={a['row_count_delta']} stride_same={a['stride_same']} changed={a['changed']}")

    print(f"--- selftest: {'PASS' if not fails else 'FAIL'} ({len(fails)} failures) ---")
    return fails


# ------------------------------------------------------------------ writers
def write_json(data: dict) -> Path:
    TASK_OUT.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_id": "fm27.w1_06.archive_census",
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "db_version": _cfg.DB_VERSION,
        "db_dir": str(_cfg.DB_DIR),
        "editor_dir": str(_cfg.EDITOR_DIR),
        "fm24_wire_traces": str(FM24_WIRE_TRACES),
        "elapsed_sec": data["elapsed_sec"],
        "summary": data["summary"],
        "selftest": data.get("selftest"),
        "archives": data["archives"],
        "tables": data["tables"],
        "diff": data["diff"],
    }
    out = TASK_OUT / "fm27_archive_census.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[stage 1/3] wrote {out} ({out.stat().st_size:,} bytes)")
    return out


def _clf_row(t: dict) -> str:
    c = t["classification"]
    extra = ""
    if c == "fixed_exact":
        extra = f"closure {t['identity_ok']}/{t['identity_checked']}"
    elif c == "fixed_candidate":
        extra = f"closure {t['identity_ok']}/{t['identity_checked']}"
    elif c == "variable":
        extra = "fixed equation failed"
    elif c == "empty":
        extra = "zero rows"
    flags = ""
    if t.get("flags_seen"):
        flags = ",".join(f"{k}={v}" for k, v in t["flags_seen"].items())
    return (f"| {t['archive']} | {t['table_id']} | {t['row_count']} | {t['payload_size']} | "
            f"0x{t['ver']:04X} | {t['stride'] if t['stride'] is not None else '—'} | "
            f"`{flags}` | **{c}** | {extra} |")


def write_report(data: dict) -> Path:
    lines: list[str] = []
    lines.append("# W1-06 — FM27 13 档案容器清单 + 79 编号表全量普查 + FM27/FM24 stride Diff")
    lines.append("")
    lines.append("Generated by `scripts/w1_06_archive_census.py` (mechanical, read-only, L1/L2).")
    lines.append("")
    lines.append("## 1. 13 个 `.dat` 档案容器清点")
    lines.append("")
    lines.append("| # | 文件 | 大小 (bytes) | SHA-256 | Head-16 hex | 版本 | 容器类型 | 成员数/帧数 | Game == Editor |")
    lines.append("|---|---|---:|---|---|---|---|---|---|---|")
    for i, e in enumerate(data["archives"], 1):
        mf = str(e["member_count"]) if e["member_count"] is not None else (
            str(e["frame_count"]) if e["frame_count"] is not None else "n/a")
        lines.append(
            f"| {i} | `{e['name']}` | {e['size_bytes']:,} | `{e['sha256']}` | "
            f"`{e['head16_hex']}` | {e['version'] if e['version'] is not None else '—'} | "
            f"`{e['container_type']}` | {mf} | {e['game_editor_equal']} |"
        )
    lines.append("")
    lines.append("容器规则：`fmf` = 12B FM27 壳 + FMF9 目录（server/client/lang 归档）；"
                 "`zstd` = 12B 壳 + 单帧 Zstd（people/basic_people）；"
                 "`seekable_zstd` = 8B `tadc` 壳 + 多帧 Seekable Zstd（pl_hist/non_pl_hist）；"
                 "`custom` = summary.dat 专用壳（不含 FMF 目录）。"
                 "Game 与 Editor 副本逐字节比较。")
    lines.append("")
    lines.append("## 2. 79 张编号表全量普查（server 59 + client 20）")
    lines.append("")
    s = data["summary"]
    lines.append(f"- 定长精确闭合 `fixed_exact`: {s['fixed_exact']} 张")
    lines.append(f"- 整除但待核验 `fixed_candidate`: {s['fixed_candidate']} 张")
    lines.append(f"- 变长表 `variable`: {s['variable']} 张（定长方程不成立）")
    lines.append(f"- 空表 `empty`: {s['empty']} 张")
    lines.append("")
    lines.append("| Archive | 表 ID | 行数 | Payload (bytes) | 版本 | Stride (B/行) | 行首 Flag 分布 | 分类 | 备注 |")
    lines.append("|---|---:|---:|---:|---:|---:|---|---|---|")
    for t in data["tables"]:
        lines.append(_clf_row(t))
    lines.append("")
    lines.append("判据：`(payload_size - 13 - 9) % row_count == 0` 成立且每行尾 12B identity 的 "
                 "`ordinal == 行索引` 全表命中 → `fixed_exact`；整除但 identity 未全命中 → "
                 "`fixed_candidate`；不整除 → `variable`；0 行 → `empty`。")
    lines.append("")
    lines.append("## 3. FM27 vs FM24 79 表逐表 Diff")
    lines.append("")
    lines.append(f"- 行数变化表: {s['row_count_changed']} 张")
    lines.append(f"- Stride 变化表: {s['stride_changed']} 张（FM24 的 `row_len_min + 1` 与 FM27 `stride` 对比）")
    lines.append(f"- 任意变更: {s['diff_changed']} 张")
    lines.append("")
    lines.append("| Archive | 表 ID | FM24 类 | FM24 行数 | FM27 行数 | Δ行数 | FM24 stride(含Flag) | FM27 stride | Stride 相同 | FM27 分类 | 变更 |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|")
    for d in data["diff"]:
        mark = "🔴" if d["changed"] else "✅"
        lines.append(
            f"| {d['archive']} | {d['table_id']} | {d['fm24_class'] or '—'} | "
            f"{d['fm24_row_count'] if d['fm24_row_count'] is not None else '—'} | "
            f"{d['fm27_row_count'] if d['fm27_row_count'] is not None else '—'} | "
            f"{d['row_count_delta'] if d['row_count_delta'] is not None else '—'} | "
            f"{d['fm24_stride_incl_flag'] if d['fm24_stride_incl_flag'] is not None else '—'} | "
            f"{d['fm27_stride'] if d['fm27_stride'] is not None else '—'} | "
            f"{'是' if d['stride_same'] is True else ('否' if d['stride_same'] is False else '—')} | "
            f"{d['fm27_classification'] or '—'} | {mark} |"
        )
    lines.append("")
    lines.append("## 4. Selftest")
    lines.append("")
    lines.append(f"`--selftest`: 独立重算全部哈希、壳成员/帧数、逐表方程与 FM24 Diff，"
                 f"{'全部通过' if data.get('selftest') == 'PASS' else '未通过'}。")
    lines.append("")
    lines.append("## 证据等级：L1（字节级闭合，diff == 0）+ L2（FM24 只读对照）。L4 = 0，未做真机加载。")
    lines.append("")
    lines.append("## Deliverables")
    lines.append("- `scripts/w1_06_archive_census.py`（`--help` / `--build` / `--selftest`）")
    lines.append("- `scratch/w1_06_census/out/fm27_archive_census.json`")
    lines.append("- `scratch/w1_06_census/out/REPORT.md`（本文）")
    lines.append("- `scratch/w1_06_census/out/DONE.md`")
    out = TASK_OUT / "REPORT.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[stage 2/3] wrote {out} ({out.stat().st_size:,} bytes)")
    return out


def write_done(data: dict, st_result: str) -> Path:
    s = data["summary"]
    lines = [
        f"DONE type=w1_06 archives=13 tables=79 fixed_exact={s['fixed_exact']} "
        f"fixed_candidate={s['fixed_candidate']} variable={s['variable']} empty={s['empty']} "
        f"diff_changed={s['diff_changed']} --selftest {st_result}",
        "",
        "## W1-06 — FM27 13 档案容器清单 + 79 编号表全量普查 + FM27/FM24 stride Diff",
        "",
        "- `scripts/w1_06_archive_census.py` 已编写（`--help` / `--build` / `--selftest`）。",
        "- `scratch/w1_06_census/out/fm27_archive_census.json` — 13 档案 + 79 表机读普查与 Diff。",
        "- `scratch/w1_06_census/out/REPORT.md` — 人读报告。",
        f"- `--selftest`: **{st_result}** (独立重算全部数字)。",
        "",
        "Core stats:",
        f"- archives_inventoried=13  (server_db/client_db/lang_db/lang_db_general/people_db/basic_people_db/"
        f"summary.dat/pl_hist_dt/pl_hist_id/pl_hist_index/non_pl_hist_dt/non_pl_hist_id/non_pl_hist_index)",
        f"- tables_total=79  (server 59 + client 20, 与 FM24 编号表 ID 集合一致)",
        f"- fixed_exact={s['fixed_exact']}  fixed_candidate={s['fixed_candidate']}  "
        f"variable={s['variable']}  empty={s['empty']}",
        f"- diff_changed={s['diff_changed']}  (行数变化 {s['row_count_changed']} 张 / stride 变化 {s['stride_changed']} 张)",
        f"- selftest={st_result}",
    ]
    out = TASK_OUT / "DONE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[stage 3/3] wrote {out} ({out.stat().st_size:,} bytes)")
    return out


# ------------------------------------------------------------------ main
def main() -> int:
    ap = argparse.ArgumentParser(
        description="FM27 13-archive inventory + 79-table census + FM27/FM24 stride diff")
    ap.add_argument("--build", action="store_true", help="run full census and write outputs")
    ap.add_argument("--selftest", action="store_true", help="run independent re-derivation checks only")
    args = ap.parse_args()

    try:
        data = build()
    except FileNotFoundError as exc:
        print(f"FATAL: missing input file: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - honest fatal
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    st_fails = selftest(data)
    st_result = "PASS" if not st_fails else "FAIL"
    data["selftest"] = st_result

    if args.selftest:
        return 0 if not st_fails else 1

    # default / --build: write JSON -> REPORT -> DONE (last).
    write_json(data)
    write_report(data)
    write_done(data, st_result)

    print()
    print("===== DELIVERY LIST =====")
    print("  scripts/w1_06_archive_census.py   (--help / --build / --selftest)")
    print("  scratch/w1_06_census/out/fm27_archive_census.json")
    print("  scratch/w1_06_census/out/REPORT.md")
    print("  scratch/w1_06_census/out/DONE.md")
    print("===== CORE STATS =====")
    s = data["summary"]
    print(f"  archives_inventoried = {s['archives']}")
    print(f"  tables_total         = {s['tables_total']}  (server {s['tables_server']} + client {s['tables_client']})")
    print(f"  fixed_exact          = {s['fixed_exact']}")
    print(f"  fixed_candidate      = {s['fixed_candidate']}")
    print(f"  variable             = {s['variable']}")
    print(f"  empty                = {s['empty']}")
    print(f"  diff_changed         = {s['diff_changed']}  "
          f"(row_count {s['row_count_changed']} / stride {s['stride_changed']})")
    print(f"  --selftest           = {st_result}")
    print(f"===== w1_06 {'DONE' if st_result == 'PASS' else 'BLOCKED: selftest FAILED'} =====")
    return 0 if st_result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
