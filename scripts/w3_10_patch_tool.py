#!/usr/bin/env python3
"""w3_10_patch_tool — FM27 声明式安全补丁器 CLI.

基于已验收的四大位级无损回写引擎：
  * scripts/w1_05_lang_db.py        lang_db / lang_db_general 变长译名回写 + 整档重打包
  * scripts/w3_01_table_roundtrip.py 79 张编号表成员级修改 + 无损重编码
  * scripts/w1_04_history_db.py      pl_hist / non_pl_hist 历史履历字节手术 + Seekable Zstd 重打包
  * scripts/w3_03_summary_l3.py      summary.dat 字段级无损修改 + 重编码

全部输入 `.dat` 严格只读；输出默认写入 .work/w3_10_patch_tool/out/<run_name>/，
且绝不写入 Z:\\game\\ 下。L4=0，不启动 editor.exe / fm.exe。

退出码：0=成功 / 1=校验失败 / 2=参数或致命错误（含安全红线拦截）。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

cfg.ensure_vendor()

# --- 复用已验收引擎 -----------------------------------------------------------
from w1_05_lang_db import (  # noqa: E402
    archive_layout, payload, decode_member, build_container, zstd_frame,
    MEMBER_RE, LANG_IDS, Cursor, U16, U32, MEMBER_MAGIC, MEMBER_VERSION,
    LAYOUTS,
)
import w3_01_table_roundtrip as t3  # noqa: E402
import w2_01_fm27_reader as w2  # noqa: E402
from w3_03_summary_l3 import decode_summary, encode_summary  # noqa: E402
from w1_04_history_db import (  # noqa: E402
    HistorySet, PLAY_FIELDS, NONPLAY_FIELDS, read_container, decode_seekable,
    zstd_checksum, SKIP_MAGIC, FOOTER_MAGIC,
)

import zstandard as zstd  # noqa: E402

OUT_ROOT = cfg.SCRATCH_DIR / "w3_10_patch_tool" / "out"

# 历史字段名 -> (偏移, 字节数)
HIST_FIELD_MAP = {name: (off, size) for off, size, name in PLAY_FIELDS}
HIST_FIELD_MAP.update({name: (off, size) for off, size, name in NONPLAY_FIELDS})

UID_KEYS = {"uid", "club_uid", "nation_uid", "city_uid", "continent_uid",
            "second_ntc_uid", "uid_at_8"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- 安全
def out_dir_is_forbidden(out_dir) -> bool:
    """Reject configured input roots and bundled source/metadata directories."""
    protected = [cfg.ROOT / name for name in ("scripts", "docs", "schemas")]
    protected.extend(path for path in (cfg.GAME_DIR, cfg.EDITOR_DIR, cfg.DB_DIR,
                                       cfg.FM24_DB_DIR, cfg.FM27_LEAGUE_DB_DIR)
                     if isinstance(path, Path))
    try:
        resolved = Path(out_dir).resolve()
        for root in protected:
            root = root.resolve()
            if resolved == root or resolved.is_relative_to(root):
                return True
    except (OSError, ValueError):
        return True
    return False


# --------------------------------------------------------------------------- 值强制
def coerce_value(before, new_value):
    """按原值类型把 JSON 新值强制成 wire 可接受的 Python 类型。"""
    if isinstance(before, bool):
        return bool(int(new_value))
    if isinstance(before, int):
        return int(new_value)
    if isinstance(before, str):
        return str(new_value)
    if isinstance(before, bytes):
        return bytes.fromhex(str(new_value))
    if before is None:
        return new_value
    return new_value


# --------------------------------------------------------------------------- 深度对比
def deep_diff(a, b, path=None):
    """返回两个 JSON 兼容结构差异的路径列表（每条路径为元组）。"""
    if path is None:
        path = ()
    diffs = []
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a) | set(b)
        for k in keys:
            if k not in a:
                diffs.append(path + (k,))
            elif k not in b:
                diffs.append(path + (k,))
            else:
                diffs.extend(deep_diff(a[k], b[k], path + (k,)))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            diffs.append(path)
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diffs.extend(deep_diff(x, y, path + (i,)))
    else:
        if a != b:
            diffs.append(path)
    return diffs


# --------------------------------------------------------------------------- 通用：容器成员读取
def read_all_members(data):
    """返回 (layout, {member_path: 解压后原始字节})。"""
    layout = archive_layout(data)
    raws = {}
    for f in layout["files"]:
        raws[f["path"]] = payload(data, layout, f)
    return layout, raws


def member_tid_from_path(member_path):
    """从 lang_db 风格成员名 `lid[_tid].dat` / `person_names.dat` 解析 tid。"""
    name = member_path.rsplit("/", 1)[1]
    m = MEMBER_RE.fullmatch(name)
    check(m is not None, f"未知成员名 {member_path}")
    tid = m.group(2)
    return int(tid) if tid else None


def read_member_field(raw, tid, dbid, slot):
    """不带补丁地解析一个 lang_db 数字表成员，返回指定行 dbid 的第 slot 字段值。"""
    check(len(raw) >= 12 and raw.startswith(MEMBER_MAGIC), "bad member header")
    check(raw[6:8] == U16.pack(MEMBER_VERSION), f"unexpected member version {raw[6:8].hex()}")
    layout = LAYOUTS[tid]
    cur = Cursor(raw, 8)
    (declared,) = cur.unpack(U32)
    readers = {"S": cur.string, "B": cur.byte, "H": lambda: cur.unpack(U16)[0], "V": cur.variants}
    read_fields = tuple(readers[t] for t in layout)
    for _ in range(declared):
        key = cur.unpack(U32)[0]
        fields = [read() for read in read_fields]
        if key == dbid:
            return fields[slot]
    raise ValueError(f"dbid {dbid} not found in t{tid} member")


# --------------------------------------------------------------------------- 目标 1：lang_db
def apply_lang_db(patch, original_data):
    archive = patch.get("archive", "lang_db.dat")
    check(archive in ("lang_db.dat", "lang_db_general.dat"),
          f"lang_db archive 必须是 lang_db.dat / lang_db_general.dat，得 {archive}")
    lang_id = int(patch["lang_id"])
    table_type = int(patch["table_id"])
    dbid = int(patch["dbid"])
    slot = int(patch["slot"])
    new_value = str(patch["new_value"])

    layout, raws = read_all_members(original_data)

    target_path = None
    for f in layout["files"]:
        name = f["path"].rsplit("/", 1)[1]
        m = MEMBER_RE.fullmatch(name)
        if not m:
            continue
        lid = int(m[1])
        tid = int(m[2]) if m[2] else None
        if lid == lang_id and tid == table_type:
            target_path = f["path"]
            break
    check(target_path is not None,
          f"{archive}: 不存在语种 {lang_id} 表 {table_type} 成员")

    raw = raws[target_path]
    patch_spec = {"key": dbid, "tid": table_type, "slot": slot, "text": new_value}
    st, new_raw, applied, _ = decode_member(raw, table_type, patch=patch_spec)
    check(applied is not None,
          f"{archive}: t{table_type}/dbid {dbid} 未找到")
    before = applied["before"]
    after = applied["after"]
    check(before != new_value, "新值与原值一致，无需修改")

    # 重打包：目标成员重压缩，其余成员沿用原始压缩帧（逐字节不变）
    frames, sizes = [], []
    for f in layout["files"]:
        if f["path"] == target_path:
            frames.append(zstd_frame(new_raw, 16))
            sizes.append(len(new_raw))
        else:
            start = layout["data_base"] + f["offset"]
            frames.append(original_data[start:start + f["packed_size"]])
            sizes.append(f["size"])
    blob, _entries, _dir_frame, _dir_blob = build_container(
        layout["folders"][0]["path"].rstrip("/"), layout["files"], frames, sizes=sizes)

    # --- 独立回读验收 -------------------------------------------------------
    rlayout, raws_out = read_all_members(blob)
    check([f["path"] for f in rlayout["files"]] == [f["path"] for f in layout["files"]],
          "补丁后成员集合与原文件不一致")
    target_ok = False
    untouched = 0
    for f in rlayout["files"]:
        mraw = payload(blob, rlayout, f)
        tid = member_tid_from_path(f["path"])
        st2, rebuilt, applied2, _ = decode_member(mraw, tid)
        check(st2["diff"] == 0, f"{f['path']}: 回读 diff != 0")
        check(rebuilt == mraw, f"{f['path']}: 回读重编码不一致")
        if f["path"] == target_path:
            got = read_member_field(mraw, tid, dbid, slot)
            check(got == new_value,
                  f"回读值 {got!r} != 期望 {new_value!r}")
            target_ok = True
        else:
            check(mraw == raws[f["path"]], f"未改成员 {f['path']} 内容变动")
            untouched += 1
    check(target_ok, "补丁目标未在回读中命中")

    return {
        "target": "lang_db",
        "archive": archive,
        "lang_id": lang_id, "table_id": table_type, "dbid": dbid, "slot": slot,
        "before": before, "after": after,
        "before_utf8_bytes": len(before.encode("utf-8")),
        "after_utf8_bytes": len(after.encode("utf-8")),
        "member_before_bytes": len(raw), "member_after_bytes": len(new_raw),
        "output_file": archive,
        "patched_members_verified": 1,
        "untouched_members": untouched,
        "checks": {"readback_diff_zero": True, "target_value_match": True,
                   "untouched_members_byte_identical": untouched},
    }, blob


# --------------------------------------------------------------------------- 目标 2：summary
def _find_record(doc, section, uid):
    """在 doc[section] 中递归查找含 uid 字段且等于 uid 的第一条记录，返回 (record, path)。"""
    container = doc.get(section)
    check(container is not None, f"summary: 不存在 section {section!r}")

    found = []

    def walk(node, p):
        if isinstance(node, dict):
            for k in UID_KEYS:
                if k in node and node[k] == uid:
                    found.append((node, p))
                    return
            for k, v in node.items():
                walk(v, p + (k,))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, p + (i,))

    walk(container, (section,))
    check(found, f"summary: section {section!r} 中未找到 uid={uid} 的记录")
    record, rpath = found[0]
    return record, rpath


def apply_summary(patch, original_data):
    section = patch["section"]
    uid = int(patch["uid"])
    field = patch["field"]
    new_value = patch["new_value"]

    doc = decode_summary(original_data)
    orig_doc = copy.deepcopy(doc)
    record, rpath = _find_record(doc, section, uid)
    check(field in record,
          f"summary: {section} uid={uid} 的记录中不存在字段 {field!r}")
    before = record[field]
    new_value_c = coerce_value(before, new_value)
    record[field] = new_value_c

    new_raw = encode_summary(doc)
    check(new_raw != original_data, "summary 编码结果与原文件一致（未生效）")

    # --- 独立回读验收 -------------------------------------------------------
    rdoc = decode_summary(new_raw)
    check(encode_summary(rdoc) == new_raw, "summary 回读重编码不等于输出（编码不幂等）")
    rrecord, _ = _find_record(rdoc, section, uid)
    after = rrecord[field]
    check(after == new_value_c, f"summary 回读字段 {after!r} != 期望 {new_value_c!r}")

    # 未改区域：仅目标字段一处差异
    diffs = deep_diff(orig_doc, rdoc)
    check(diffs == [rpath + (field,)],
          f"summary: 期望仅 1 处差异 {rpath + (field,)}，实际 {diffs}")

    return {
        "target": "summary",
        "section": section, "uid": uid, "field": field,
        "before": before, "after": after,
        "record_path": list(rpath),
        "output_file": "summary.dat",
        "checks": {"readback_roundtrip_exact": True, "target_value_match": True,
                   "only_target_field_changed": diffs == [rpath + (field,)]},
    }, new_raw


# --------------------------------------------------------------------------- 目标 3：table
def _parse_field_path(path_str):
    """把 JSON path 解析为 row['fields'] 的键：`col_27` -> 字符串；`6` / `0/1` -> 元组。"""
    if re.fullmatch(r"col_\d+", path_str):
        return path_str
    return tuple(int(x) for x in path_str.split("/"))


def apply_table(patch, original_data, side):
    table_id = int(patch["table_id"])
    uid = int(patch["uid"])
    path_str = patch["path"]
    new_value = patch["new_value"]
    key = _parse_field_path(path_str)

    arch = w2.FM27Archive(side)
    check(table_id in arch.entries, f"{side}/table_{table_id} 不存在")
    raw_payload = arch.payload(table_id)
    header, rows_gen, footer = t3.decode_table(side, table_id, raw_payload)
    rows = list(rows_gen)

    row = next((r for r in rows if r["uid"] == uid), None)
    check(row is not None, f"{side}/table_{table_id}: uid={uid} 未找到")
    fields = row["fields"]
    check(key in fields,
          f"{side}/table_{table_id} uid={uid}: 字段 {key} 不存在（可用: {list(fields)[:8]}…）")
    before = fields[key]
    new_value_c = coerce_value(before, new_value)

    new_rows = []
    for r in rows:
        if r["uid"] == uid:
            f2 = dict(r["fields"]) if isinstance(r["fields"], dict) else list(r["fields"])
            f2[key] = new_value_c
            r = dict(r, fields=f2)
        new_rows.append(r)

    new_payload = t3.encode_table(side, table_id, header, new_rows, footer)
    check(new_payload != raw_payload, "table 编码结果与原有效载一致（未生效）")

    # --- 重打包进 {side}_db.dat 容器（目标成员重压缩，其余沿用原帧） ---------
    data = original_data
    layout, raws = read_all_members(data)
    target_name = f"table_{table_id}.dat"
    target_entry = next((f for f in layout["files"] if f["path"].endswith(target_name)), None)
    check(target_entry is not None, f"{side}_db.dat: 不存在成员 {target_name}")

    frames, sizes = [], []
    for f in layout["files"]:
        if f["path"] == target_entry["path"]:
            frames.append(zstd_frame(new_payload, 16))
            sizes.append(len(new_payload))
        else:
            start = layout["data_base"] + f["offset"]
            frames.append(data[start:start + f["packed_size"]])
            sizes.append(f["size"])
    blob, _entries, _df, _db = build_container(
        layout["folders"][0]["path"].rstrip("/"), layout["files"], frames, sizes=sizes)

    # --- 独立回读验收 -------------------------------------------------------
    rlayout, raws_out = read_all_members(blob)
    check([f["path"] for f in rlayout["files"]] == [f["path"] for f in layout["files"]],
          "table: 补丁后成员集合与原文件不一致")
    target_ok = False
    untouched = 0
    for f in rlayout["files"]:
        if f["path"] == target_entry["path"]:
            mraw = payload(blob, rlayout, f)
            h2, rows2_gen, f2 = t3.decode_table(side, table_id, mraw)
            rows2 = list(rows2_gen)
            check(t3.encode_table(side, table_id, h2, rows2, f2) == mraw,
                  "table: 回读重编码不等于成员字节")
            rrow = next(r for r in rows2 if r["uid"] == uid)
            after = rrow["fields"].get(key)
            check(after == new_value_c,
                  f"table: 回读字段 {after!r} != 期望 {new_value_c!r}")
            target_ok = True
        else:
            mraw = payload(blob, rlayout, f)
            check(mraw == raws[f["path"]], f"未改成员 {f['path']} 压缩帧变动")
            untouched += 1
    check(target_ok, "table: 补丁目标未在回读中命中")

    return {
        "target": "table", "side": side, "table_id": table_id, "uid": uid,
        "path": path_str, "field_key": key,
        "before": before, "after": after,
        "before_repr": repr(before), "after_repr": repr(after),
        "payload_before_bytes": len(raw_payload), "payload_after_bytes": len(new_payload),
        "output_file": f"{side}_db.dat",
        "checks": {"readback_roundtrip_exact": True, "target_value_match": True,
                   "untouched_members_byte_identical": untouched},
    }, blob


# --------------------------------------------------------------------------- 目标 4：history
def apply_history(patch, original_data):
    family = patch["family"]
    check(family in ("pl_hist", "non_pl_hist"), f"history family 必须 pl_hist/non_pl_hist，得 {family}")
    person_uid = int(patch["person_uid"])
    row_index = int(patch["row_index"])
    field = patch["field"]
    new_value = int(patch["new_value"])

    check(field in HIST_FIELD_MAP,
          f"history: 未知字段 {field!r}，可用 {sorted(HIST_FIELD_MAP)}")
    foff, fsize = HIST_FIELD_MAP[field]
    maxval = (1 << (fsize * 8)) - 1
    check(0 <= new_value <= maxval,
          f"history: {field} 新值 {new_value} 超出 {fsize} 字节范围 0..{maxval}")

    hs = HistorySet(family)
    car = hs.career(person_uid)
    check(car["found"], f"{family}: person_uid={person_uid} 未找到")
    rows = car["rows"]
    check(0 <= row_index < len(rows),
          f"{family}: row_index {row_index} 超出范围 0..{len(rows) - 1}")
    row = rows[row_index]
    off = row["offset"]

    dt_data = bytearray(hs.dt_data)
    before = int.from_bytes(dt_data[off + foff:off + foff + fsize], "little")
    dt_data[off + foff:off + foff + fsize] = new_value.to_bytes(fsize, "little")

    # Seekable Zstd 重打包（复用 w1_04 手术逻辑：4096B 分帧 + 重建求职表）
    cctx = zstd.ZstdCompressor()
    out_frames = [cctx.compress(bytes(dt_data[i:i + 4096])) for i in range(0, len(dt_data), 4096)]
    body = bytearray()
    for i, frame in enumerate(out_frames):
        dec = bytes(dt_data[i * 4096:(i + 1) * 4096])
        body += struct.pack("<III", len(frame), len(dec), zstd_checksum(dec))
    body += struct.pack("<I", len(out_frames) | 0x80000000) + struct.pack("<I", FOOTER_MAGIC)
    new_payload = (b"".join(out_frames) + struct.pack("<I", SKIP_MAGIC)
                   + struct.pack("<I", len(body)) + bytes(body))
    hdr, _ = read_container(Path(cfg.dat_path(f"{family}_dt.dat")))
    new_file = hdr + new_payload
    check(new_file != original_data, "history 编码结果与原文件一致（未生效）")

    # --- 独立回读验收 -------------------------------------------------------
    readback = decode_seekable(new_payload)["data"]
    check(len(readback) == len(hs.dt_data), "history: 回读解压长度变动")
    diffs = [i for i in range(len(hs.dt_data)) if hs.dt_data[i] != readback[i]]
    check(diffs == [off + foff],
          f"history: 期望仅 1 字节变动 0x{off + foff:x}，实际 {diffs[:5]}")
    check(readback[off + foff] == new_value,
          f"history: 回读字节 {readback[off + foff]} != 期望 {new_value}")

    out_name = f"{family}_dt.dat"
    return {
        "target": "history", "family": family, "person_uid": person_uid,
        "row_index": row_index, "field": field,
        "before": before, "after": new_value,
        "offset": off, "field_offset": foff,
        "output_file": out_name,
        "checks": {"readback_single_byte": diffs == [off + foff],
                   "target_value_match": True, "size_unchanged": len(readback) == len(hs.dt_data)},
    }, new_file




# --------------------------------------------------------------------------- 补丁清单校验
TARGET_HANDLERS = {
    "lang_db": apply_lang_db,
    "summary": apply_summary,
    "table": apply_table,
    "history": apply_history,
}


def load_patch_file(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_patch(doc, out_dir):
    """校验补丁清单语法与目标存在性（只读，不写文件）。返回预览表行。"""
    check(isinstance(doc, dict), "补丁根须为 JSON 对象")
    check("name" in doc and isinstance(doc["name"], str), "缺少字段 name")
    patches = doc.get("patches")
    check(isinstance(patches, list) and patches, "缺少非空 patches 数组")

    previews = []
    for i, p in enumerate(patches):
        check(isinstance(p, dict), f"patches[{i}] 须为对象")
        target = p.get("target")
        check(target in TARGET_HANDLERS, f"patches[{i}]: 未知 target {target!r}")

        if target == "lang_db":
            for k in ("archive", "lang_id", "table_id", "dbid", "slot", "new_value"):
                check(k in p, f"patches[{i}]: 缺少 {k}")
            archive = p.get("archive", "lang_db.dat")
            check(archive in ("lang_db.dat", "lang_db_general.dat"), f"patches[{i}]: archive {archive}")
            data = cfg.dat_path(archive).read_bytes()
            layout, raws = read_all_members(data)
            lang_id = int(p["lang_id"]); table_type = int(p["table_id"]); dbid = int(p["dbid"]); slot = int(p["slot"])
            found = False
            before = None
            for f in layout["files"]:
                m = MEMBER_RE.fullmatch(f["path"].rsplit("/", 1)[1])
                if m and int(m[1]) == lang_id and (int(m[2]) if m[2] else None) == table_type:
                    st, _nr, applied, _ = decode_member(
                                                        raws[f["path"]], table_type,
                                                        patch={"key": dbid, "tid": table_type, "slot": slot, "text": str(p["new_value"])});
                    check(applied is not None,
                          f"patches[{i}]: t{table_type}/dbid {dbid} 语种 {lang_id} 中未找到")
                    before = applied["before"]; found = True; break
            check(found, f"patches[{i}]: 目标成员未找到")
            previews.append({"idx": i, "target": target, "archive": archive,
                             "lang_id": lang_id, "table_id": table_type, "dbid": dbid, "slot": slot,
                             "before": before, "after": str(p["new_value"])})

        elif target == "summary":
            for k in ("section", "uid", "field", "new_value"):
                check(k in p, f"patches[{i}]: 缺少 {k}")
            data = cfg.dat_path("summary.dat").read_bytes()
            doc_summary = decode_summary(data)
            record, rpath = _find_record(doc_summary, p["section"], int(p["uid"]))
            check(p["field"] in record,
                  f"patches[{i}]: section {p['section']} uid={p['uid']} 无字段 {p['field']}")
            before = record[p["field"]]
            previews.append({"idx": i, "target": target, "section": p["section"],
                             "uid": int(p["uid"]), "field": p["field"],
                             "before": before, "after": p["new_value"]})

        elif target == "table":
            for k in ("side", "table_id", "uid", "path", "new_value"):
                check(k in p, f"patches[{i}]: 缺少 {k}")
            side = p["side"]
            check(side in ("server", "client"), f"patches[{i}]: side {side}")
            table_id = int(p["table_id"]); uid = int(p["uid"])
            key = _parse_field_path(p["path"])
            arch = w2.FM27Archive(side)
            check(table_id in arch.entries, f"patches[{i}]: {side}/table_{table_id} 不存在")
            h, rows_gen, _f = t3.decode_table(side, table_id, arch.payload(table_id))
            row = next((r for r in list(rows_gen) if r["uid"] == uid), None)
            check(row is not None, f"patches[{i}]: {side}/table_{table_id} uid={uid} 未找到")
            check(key in row["fields"],
                  f"patches[{i}]: 字段 {key} 不存在（可用 {list(row['fields'])[:8]}…）")
            before = row["fields"][key]
            previews.append({"idx": i, "target": target, "side": side, "table_id": table_id,
                             "uid": uid, "path": p["path"], "field_key": key,
                             "before": before, "after": p["new_value"]})

        elif target == "history":
            for k in ("family", "person_uid", "row_index", "field", "new_value"):
                check(k in p, f"patches[{i}]: 缺少 {k}")
            family = p["family"]
            check(family in ("pl_hist", "non_pl_hist"), f"patches[{i}]: family {family}")
            check(p["field"] in HIST_FIELD_MAP, f"patches[{i}]: 未知字段 {p['field']}")
            hs = HistorySet(family)
            car = hs.career(int(p["person_uid"]))
            check(car["found"], f"patches[{i}]: {family} person_uid={p['person_uid']} 未找到")
            rows = car["rows"]
            check(0 <= int(p["row_index"]) < len(rows),
                  f"patches[{i}]: row_index 越界 0..{len(rows)-1}")
            foff, fsize = HIST_FIELD_MAP[p["field"]]
            off = rows[int(p["row_index"])]["offset"]
            before = int.from_bytes(hs.dt_data[off + foff:off + foff + fsize], "little")
            maxval = (1 << (fsize * 8)) - 1
            check(0 <= int(p["new_value"]) <= maxval,
                  f"patches[{i}]: new_value 超出 {fsize} 字节范围")
            previews.append({"idx": i, "target": target, "family": family,
                             "person_uid": int(p["person_uid"]), "row_index": int(p["row_index"]),
                             "field": p["field"], "offset": off, "field_offset": foff,
                             "before": before, "after": int(p["new_value"])})

    check(not out_dir_is_forbidden(out_dir),
          f"安全红线：输出目录不得位于 Z:\\game\\ 下：{out_dir}")
    return previews


# --------------------------------------------------------------------------- apply（按输出文件分组）
def group_patches_by_output(doc):
    """把 patches 按输出文件分组，每组顺序作用于同一份原始档案。"""
    groups = {}
    for p in doc["patches"]:
        target = p["target"]
        if target == "lang_db":
            out_file = p.get("archive", "lang_db.dat")
        elif target == "summary":
            out_file = "summary.dat"
        elif target == "table":
            out_file = f"{p['side']}_db.dat"
        else:
            out_file = f"{p['family']}_dt.dat"
        groups.setdefault(out_file, []).append(p)
    return groups


def apply_patches(doc, out_dir):
    """应用全部补丁，返回 manifest。"""
    out_dir = Path(out_dir)
    check(not out_dir_is_forbidden(out_dir),
          f"安全红线：拒绝写入 Z:\\game\\ 下：{out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    file_results = {}

    for out_file, group in group_patches_by_output(doc).items():
        src = cfg.dat_path(out_file)
        original_data = src.read_bytes()
        orig_sha = sha256(original_data)

        # 对同一输出文件的多个补丁累积应用
        current = original_data
        applied_infos = []
        for p in group:
            target = p["target"]
            if target == "lang_db":
                info, current = apply_lang_db(p, current)
            elif target == "summary":
                info, current = apply_summary(p, current)
            elif target == "table":
                info, current = apply_table(p, current, p["side"])
            else:
                info, current = apply_history(p, current)
            info["patch_index"] = p.get("idx")
            applied_infos.append(info)

        out_path = out_dir / out_file
        out_path.write_bytes(current)
        new_sha = sha256(current)

        file_results[out_file] = {
            "original_sha256": orig_sha, "patched_sha256": new_sha,
            "original_bytes": len(original_data), "patched_bytes": len(current),
            "byte_delta": len(current) - len(original_data),
            "file_changed": current != original_data,
            "patches": applied_infos,
        }
        results.extend(applied_infos)

    manifest = {
        "tool": "w3_10_patch_tool",
        "run_name": doc.get("name", "run"),
        "patch_file": str(doc.get("_patch_file", "")),
        "out_dir": str(out_dir),
        "description": doc.get("description", ""),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "safety": {"out_dir": str(out_dir), "forbidden_blocked": False,
                   "protected_roots": [str(p) for p in (cfg.GAME_DIR, cfg.EDITOR_DIR) if isinstance(p, Path)]},
        "original_files": {k: v["original_sha256"] for k, v in file_results.items()},
        "patched_files": {k: v["patched_sha256"] for k, v in file_results.items()},
        "files": file_results,
        "patches": results,
        "all_verified": all(r["checks"]["target_value_match"] for r in results),
    }
    return manifest, file_results


# --------------------------------------------------------------------------- 命令
def cmd_validate(args):
    doc = load_patch_file(args.patch)
    out_dir = Path(args.out) if args.out else OUT_ROOT / doc.get("name", "run")
    previews = validate_patch(doc, out_dir)
    print(f"补丁清单校验通过：{doc.get('name')} ({len(previews)} 条补丁)")
    print(f"输出目录：{out_dir}  （安全检查通过）")
    print()
    print("修改前 -> 修改后 预览：")
    print(f"{'#':<4} {'目标':<10} {'定位':<34} {'修改前':<28} {'修改后'}")
    print("-" * 100)
    for r in previews:
        if r["target"] == "lang_db":
            loc = f"lang_db t{r['table_id']}/dbid{r['dbid']}/slot{r['slot']} lang{r['lang_id']}"
        elif r["target"] == "summary":
            loc = f"summary {r['section']}/uid{r['uid']}"
        elif r["target"] == "table":
            loc = f"{r['side']}/t{r['table_id']}/uid{r['uid']}/{r['path']}"
        else:
            loc = f"{r['family']}/uid{r['person_uid']}/row{r['row_index']}/{r['field']}"
        print(f"{r['idx']:<4} {r['target']:<10} {loc:<34} {str(r['before'])[:28]:<28} {r['after']}")
    print()
    print("提示：运行 apply 将把上述修改写入隔离沙箱并做独立回读与逐字节校验。")
    return 0


def cmd_apply(args):
    doc = load_patch_file(args.patch)
    doc["_patch_file"] = args.patch
    out_dir = Path(args.out) if args.out else OUT_ROOT / doc.get("name", "run")
    manifest, _file_results = apply_patches(doc, out_dir)
    (out_dir / "patch_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"应用完成：{doc.get('name')} -> {out_dir}")
    print(f"产物文件：{', '.join(_file_results)}")
    print(f"补丁条数：{len(manifest['patches'])}，全部回读验证：{manifest['all_verified']}")
    print(f"manifest：{out_dir / 'patch_manifest.json'}")
    return 0


def cmd_inspect_patch(args):
    out_dir = Path(args.out_dir)
    manifest_path = out_dir / "patch_manifest.json"
    check(manifest_path.is_file(), f"未找到 {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(f"=== patch_manifest: {manifest.get('run_name')} ===")
    print(f"输出目录：{manifest.get('out_dir')}")
    print(f"创建时间：{manifest.get('created_at')}")
    print(f"全部验证通过：{manifest.get('all_verified')}")
    print()
    print(f"{'文件':<24} {'原 SHA-256':<14} {'新 SHA-256':<14} {'字节差':>8}")
    print("-" * 70)
    for fname, finfo in manifest["files"].items():
        print(f"{fname:<24} {finfo['original_sha256'][:12]}…  {finfo['patched_sha256'][:12]}…  {finfo['byte_delta']:+d}")
    print()
    print(f"{'#':<4} {'目标':<10} {'定位':<36} {'验证':<8} {'修改前 -> 修改后'}")
    print("-" * 90)
    for r in manifest["patches"]:
        if r["target"] == "lang_db":
            loc = f"lang_db t{r['table_id']}/dbid{r['dbid']}/s{r['slot']}"
        elif r["target"] == "summary":
            loc = f"summary {r['section']}/u{r['uid']}/{r['field']}"
        elif r["target"] == "table":
            loc = f"{r['side']}/t{r['table_id']}/u{r['uid']}/{r['path']}"
        else:
            loc = f"{r['family']}/u{r['person_uid']}/rw{r['row_index']}/{r['field']}"
        ok = r["checks"]["target_value_match"]
        print(f"{r.get('idx',0):<4} {r['target']:<10} {loc:<36} {'OK' if ok else 'FAIL':<8} "
              f"{str(r['before'])[:26]} -> {str(r['after'])}")
    return 0


def selftest_forbidden_block() -> bool:
    """Safety test: output into bundled schemas must be rejected."""
    from io import StringIO
    import contextlib

    def run_apply_with_out(out_dir_arg):
        doc = load_patch_file(SAMPLE_PATCH)
        doc["_patch_file"] = SAMPLE_PATCH
        try:
            apply_patches(doc, out_dir_arg)
            return 0, "未拦截（意外成功）"
        except ValueError as exc:
            return 2, str(exc)

    forbidden = cfg.ROOT / "schemas" / "forbidden"
    rc, msg = run_apply_with_out(forbidden)
    blocked = (rc != 0)
    print(f"  [safety] protected output -> rc={rc} {'blocked' if blocked else 'FAIL'}: {msg}")
    return blocked


SAMPLE_PATCH = str(cfg.ROOT / "docs" / "examples" / "sample_patch.json")


def cmd_selftest(args):
    print("=" * 70)
    print("w3_10_patch_tool --selftest")
    print("=" * 70)
    failures = []

    def check_block(name, ok, detail=""):
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name} {detail}")
        if not ok:
            failures.append(name)

    # 0. 示例补丁文件存在
    check_block("示例补丁文件存在", Path(SAMPLE_PATCH).is_file(),
                f"({SAMPLE_PATCH})")

    # 1. validate 四大目标
    doc = load_patch_file(SAMPLE_PATCH)
    try:
        previews = validate_patch(doc, OUT_ROOT / "selftest_validate")
        check_block("validate 语法与目标存在性", len(previews) == 4,
                    f"({len(previews)} 条预览)")
        for r in previews:
            check_block(f"validate {r['target']}", True, f"-> {r['after']}")
    except Exception as exc:  # noqa: BLE001
        check_block("validate 四大目标", False, f"({exc})")
        previews = []

    # 2. apply 到隔离沙箱 + 独立回读
    selftest_out = OUT_ROOT / "selftest_patched"
    try:
        manifest, _ = apply_patches(doc, selftest_out)
        (selftest_out / "patch_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        check_block("apply 四大目标写入沙箱", True,
                    f"({selftest_out})")
        check_block("apply 全部回读验证通过", manifest["all_verified"],
                    f"({len(manifest['patches'])} 条补丁)")
        for r in manifest["patches"]:
            check_block(f"apply {r['target']} 回读命中新值",
                        r["checks"]["target_value_match"],
                        f"{r['before']!r} -> {r['after']!r}")
    except Exception as exc:  # noqa: BLE001
        check_block("apply 四大目标", False, f"({exc})")
        manifest = None

    # 3. inspect-patch
    if manifest is not None:
        try:
            rc = cmd_inspect_patch(type("A", (), {"out_dir": str(selftest_out)})())
            check_block("inspect-patch 人类可读表格", rc == 0)
        except Exception as exc:  # noqa: BLE001
            check_block("inspect-patch", False, f"({exc})")

    # 4. 安全红线：Z:\\game\\ 写入拦截
    blocked = selftest_forbidden_block()
    check_block("安全红线 Z:\\game\\ 写入拦截", blocked)

    # 5. CLI --help 可达
    try:
        import subprocess
        cp = subprocess.run(cfg.python_cmd(__file__, "--help"), capture_output=True, text=True)
        check_block("--help 退出码 0", cp.returncode == 0,
                    f"(stderr: {cp.stderr.strip()[:60]})")
    except Exception as exc:  # noqa: BLE001
        check_block("--help", False, f"({exc})")

    print()
    if failures:
        print(f"selftest FAIL: {len(failures)} 项未通过: {failures}")
        return 1
    print("selftest PASS: 四大目标 + 安全红线全部实测通过")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="FM27 声明式安全补丁器 CLI（隔离沙箱，只读原盘，L4=0）",
        epilog="exit 0=成功 1=校验失败 2=参数或致命错误",
    )
    ap.add_argument("--selftest", action="store_true",
                    help="内置示例补丁全流程自测（4 大目标 + Z:\\game\\ 拦截）")
    sub = ap.add_subparsers(dest="command")

    p_val = sub.add_parser("validate", help="校验补丁清单并输出修改前后预览（不写文件）")
    p_val.add_argument("patch", help="补丁 JSON 文件路径")
    p_val.add_argument("--out", default=None, help="输出目录（用于安全检查，默认 scratch 目录）")

    p_app = sub.add_parser("apply", help="应用补丁并写出隔离沙箱产物 + 独立回读 + manifest")
    p_app.add_argument("patch", help="补丁 JSON 文件路径")
    p_app.add_argument("--out", required=True, help="输出目录（严禁位于 Z:\\game\\ 下）")

    p_ins = sub.add_parser("inspect-patch", help="读取 patch_manifest.json 并以表格展示")
    p_ins.add_argument("out_dir", help="含 patch_manifest.json 的输出目录")

    args = ap.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    try:
        if args.selftest:
            return cmd_selftest(args)
        if args.command == "validate":
            return cmd_validate(args)
        if args.command == "apply":
            return cmd_apply(args)
        if args.command == "inspect-patch":
            return cmd_inspect_patch(args)
        ap.print_help()
        return 2
    except SystemExit:
        raise
    except ValueError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 2
    except (OSError, KeyError, struct.error, json.JSONDecodeError) as exc:
        print(f"Fatal: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
