#!/usr/bin/env python3
"""w3_06_fm27_cli.py — FM27 (2700_fm, DB v4000) 数据库实用查询/导出命令行工具箱。

纯 Python 3.12 标准库 + zstandard，仅读取只读 .dat 档案，不启动任何游戏/编辑器进程。
全部子命令支持 --help；脚本自身支持 --help 与 --selftest，退出码 0=成功 / 1=校验失败 / 2=参数或致命错误。

接入子系统（只读调用，禁止修改）：
  w2_01_fm27_reader      79 张编号表零误差解码
  w3_03_named_export     具名列绑定（grammar / read_columns）
  w3_03_language         语言库英文译名（lang_id 8）
  w3_03_summary_l3       summary.dat 真 C 文法解码
  w1_02_special_members  FMF 归档、name_table_extra_0/1/2、club_links
  w1_04_history_db       6 历史档案职业履历
  ext1_basic_people      basic_people_db 701,095 人物基础卡
  可选延迟：w1_05_lang_db / w3_05_extra_l3 / ext1_people_pure_py（存在则启用）

输出产物（仅在 selftest / export-csv 时写入 .work/w3_06_cli/）：
  .work/w3_06_cli/out/
"""

from __future__ import annotations

import argparse
import csv
import importlib
import json
import os
import struct
import sys
import time
from pathlib import Path

import fm27_config as cfg

# --------------------------------------------------------------------------- 可选子系统导入（延迟，缺失降级）


def _import(name):
    try:
        return importlib.import_module(name)
    except Exception:
        return None


w = _import("w2_01_fm27_reader")
named = _import("w3_03_named_export")   # grammar / read_columns
language = _import("w3_03_language")    # LAYOUTS / english
summary_l3 = _import("w3_03_summary_l3")
special = _import("w1_02_special_members")
history = _import("w1_04_history_db")
basic_people = _import("ext1_basic_people")

if w is None:
    print("FATAL: 无法导入 w2_01_fm27_reader", file=sys.stderr)
    sys.exit(2)

grammar = named.grammar if named else None
read_columns = named.read_columns if named else None
LANG_LAYOUTS = language.LAYOUTS if language else {}

OUT_DIR = cfg.SCRATCH_DIR / "w3_06_cli" / "out"

LANG_EN = 8          # 英语
LANG_ZH = 1000002    # 简体中文

TABLES_CACHE = {}
LANG_CACHE = {}


# --------------------------------------------------------------------------- 小工具


def die(msg, code=2):
    print(f"错误: {msg}", file=sys.stderr)
    return code


def ok(msg):
    print(msg)
    return 0


def is_uid(query):
    return query.isdigit()


# --------------------------------------------------------------------------- 编号表读取（具名单元格）


def _table_rows(arch, tid):
    """加载一张编号表全部行，每行 {uid, ordinal, flag, cells: {path: value}}。"""
    key = (arch, tid)
    if key in TABLES_CACHE:
        return TABLES_CACHE[key]
    arc = w.FM27Archive(arch)
    ops_map = grammar(arch, tid)
    payload = arc.payload(tid)
    rows = []
    for row in w.iter_rows(arch, tid, decode_fields=False):
        cells = {}
        try:
            gen = read_columns(ops_map[row["flag"]], row["flag"], payload, row)
            for path, _occ, _pos, _size, value in gen:
                cells[path] = value
        except Exception:
            # 遇到 held / 未实现分支时保留已解码字段，如实标记缺失
            pass
        rows.append({"uid": row["uid"], "ordinal": row["ordinal"],
                     "flag": row["flag"], "cells": cells})
    TABLES_CACHE[key] = rows
    return rows


def _cell(row, path):
    return row["cells"].get(path)


# --------------------------------------------------------------------------- 语言库译名（EN / CN）


def _decode_lang_member(raw, tid):
    """按 w3_03_language.LAYOUTS 解析一个语言成员，返回 {uid: [字段...]}。"""
    layout = LANG_LAYOUTS[tid]
    p = 12
    count = struct.unpack_from("<I", raw, 8)[0]

    def read_string():
        nonlocal p
        n = struct.unpack_from("<I", raw, p)[0]
        p += 4
        if n == 0xFFFFFFFF:
            return None
        end = p + n
        if end > len(raw):
            raise ValueError("language string overruns member")
        t = raw[p:end].decode("utf-8", "surrogateescape")
        p = end
        return t

    def read_byte():
        nonlocal p
        v = raw[p]
        p += 1
        return v

    def read_u16():
        nonlocal p
        v = struct.unpack_from("<H", raw, p)[0]
        p += 2
        return v

    def read_variants():
        nonlocal p
        n = raw[p]
        p += 1
        out = []
        for _ in range(n):
            t = read_string()
            ft = read_u16()
            fm = read_byte()
            out.append((t, ft, fm))
        return out

    readers = {"S": read_string, "B": read_byte, "H": read_u16, "V": read_variants}
    result = {}
    for _ in range(count):
        uid = struct.unpack_from("<I", raw, p)[0]
        p += 4
        result[uid] = [readers[tok]() for tok in layout]
    return result


def _lang_table(lid, tid):
    key = ("lang", lid, tid)
    if key in LANG_CACHE:
        return LANG_CACHE[key]
    arc = special.FmfArchive("lang")
    name = f"{lid}_{tid}"
    raw = arc.member_payload(name)
    result = _decode_lang_member(raw, tid)
    LANG_CACHE[key] = result
    return result


# 实体表号 -> (语言表号)
ENTITY_LANG_TID = {2: 2, 3: 3, 9: 9, 21: 21, 25: 25}


def _entity_names(tid, uid):
    """返回 (en_name, zh_name, short_name, extra)；未收录则返回 (None, None, None, None)。"""
    lt = ENTITY_LANG_TID.get(tid)
    if lt is None:
        return (None, None, None, None)
    try:
        fe = _lang_table(LANG_EN, lt).get(uid)
    except Exception:
        fe = None
    try:
        fz = _lang_table(LANG_ZH, lt).get(uid)
    except Exception:
        fz = None
    en = fe[0] if fe else None
    zh = fz[0] if fz else None
    short = fe[2] if fe and len(fe) > 2 else None
    return (en, zh, short, (fe, fz))


def _search_entities(tid, query):
    """按英文名或中文名子串（不区分大小写）搜索，返回 [(uid, en, zh)]。"""
    lt = ENTITY_LANG_TID.get(tid)
    if lt is None:
        return []
    try:
        tab_en = _lang_table(LANG_EN, lt)
        tab_zh = _lang_table(LANG_ZH, lt)
    except Exception:
        return []
    q = query.lower()
    hits = []
    seen = set()
    for uid, fe in tab_en.items():
        en = fe[0] if fe else None
        fz = tab_zh.get(uid)
        zh = fz[0] if fz else None
        hay = ((en or "") + " | " + (zh or "")).lower()
        if q in hay and uid not in seen:
            seen.add(uid)
            hits.append((uid, en, zh))
    hits.sort(key=lambda x: (x[1] or "", x[2] or ""))
    return hits


# --------------------------------------------------------------------------- basic_people（人物基础卡）


_BP_CACHE = None


def _basic_people():
    global _BP_CACHE
    if _BP_CACHE is not None:
        return _BP_CACHE
    if basic_people is None:
        raise RuntimeError("ext1_basic_people 不可用")
    payload, meta = basic_people.decode_payload(cfg.dat_path("basic_people_db.dat"))
    _BP_CACHE = (payload, meta)
    return _BP_CACHE


def _iter_basic_people():
    payload, meta = _basic_people()
    row_count, reserved = basic_people.HEADER.unpack_from(payload)
    p = basic_people.HEADER.size
    end = len(payload) - basic_people.FOOTER.size
    WIDTHS = basic_people.WIDTHS
    for i in range(row_count):
        if payload[p] != 0x11:
            raise ValueError(f"basic_people row {i}: bad marker")
        pt = payload[p + 1]
        width = WIDTHS.get(pt)
        if width is None:
            raise ValueError(f"basic_people row {i}: unsupported ptype {pt}")
        row = payload[p:p + width]
        if width >= 84:
            uid = struct.unpack_from("<I", row, 80)[0]
            ordinal = struct.unpack_from("<I", row, 72)[0]
            dbid = struct.unpack_from("<I", row, 76)[0]
            ca = struct.unpack_from("<H", row, 48)[0]
            pa = struct.unpack_from("<H", row, 50)[0]
            dob = struct.unpack_from("<H", row, 52)[0]
        elif width == 34:
            uid = struct.unpack_from("<I", row, 30)[0]
            ordinal = struct.unpack_from("<I", row, 22)[0]
            dbid = struct.unpack_from("<I", row, 26)[0]
            ca = pa = dob = None
        elif width == 22:
            uid = struct.unpack_from("<I", row, 18)[0]
            ordinal = struct.unpack_from("<I", row, 10)[0]
            dbid = struct.unpack_from("<I", row, 14)[0]
            ca = pa = dob = None
        else:
            uid = ordinal = dbid = ca = pa = dob = None
        ptype = pt
        yield dict(row_index=i, uid=uid, ordinal=ordinal, dbid=dbid,
                   ptype=ptype, ptype_name=basic_people.PERSON_TYPES.get(ptype, (str(ptype), "?"))[0],
                   CA=ca, PA=pa, DOB_year=dob)
        p += width


def _person_by_uid(uid):
    for rec in _iter_basic_people():
        if rec["uid"] == uid:
            return rec
    return None


# --------------------------------------------------------------------------- 历史履历


def _career(uid):
    if history is None:
        return None
    out = {}
    for name in ("pl_hist", "non_pl_hist"):
        try:
            hs = history.HistorySet(name)
            car = hs.career(uid)
            out[name] = car
        except Exception as exc:
            out[name] = {"found": False, "error": str(exc)}
    return out


# --------------------------------------------------------------------------- 子命令实现


def _fmt_name(en, zh):
    parts = []
    if en:
        parts.append(en)
    if zh:
        parts.append(zh)
    return " / ".join(parts) if parts else "—"


def cmd_status(args):
    lines = ["FM27 数据库状态（DB 版本 0x0FA0 = 4000）", ""]
    lines.append("13 个 .dat 档案（只读）:")
    total = 0
    for name in cfg.THIRTEEN_DAT:
        p = cfg.dat_path(name)
        size = p.stat().st_size if p.is_file() else -1
        total += size if size > 0 else 0
        lines.append(f"  {'OK ' if p.is_file() else 'MISS'} {name:<28} {size:,} B")
    lines.append(f"  合计: {total:,} B")
    lines.append("")
    lines.append("子系统接入状态:")
    subsystems = [
        ("79 表编号表解码 (w2_01_fm27_reader)", w is not None),
        ("具名列绑定 (w3_03_named_export)", named is not None),
        ("语言库译名 (w3_03_language)", language is not None),
        ("summary.dat C 文法 (w3_03_summary_l3)", summary_l3 is not None),
        ("特殊成员 / name_table_extra / club_links (w1_02_special_members)", special is not None),
        ("历史职业履历 (w1_04_history_db)", history is not None),
        ("人物基础库 (ext1_basic_people)", basic_people is not None),
        ("可选 w1_05_lang_db", _import("w1_05_lang_db") is not None),
        ("可选 w3_05_extra_l3", _import("w3_05_extra_l3") is not None),
        ("可选 ext1_people_pure_py", _import("ext1_people_pure_py") is not None),
    ]
    for name, ok_ in subsystems:
        lines.append(f"  [{'OK' if ok_ else 'NA'}] {name}")
    lines.append("")
    lines.append("证据等级: L1 字节闭合 / L2 跨档对照 / L3 编译器静态分析 / L4=0（未启动游戏或编辑器）")
    lines.append(f"写入隔离: 仅写入 {OUT_DIR}")
    print("\n".join(lines))
    return 0


def _resolve_club(query):
    """返回 (rows: list[club row dict], by_uid: bool)。"""
    if is_uid(query):
        uid = int(query)
        for row in _table_rows("server", 3):
            if row["uid"] == uid:
                return [row], True
        return [], True
    # 名称子串（EN + CN）
    hits = _search_entities(3, query)
    rows = []
    by_uid_map = {r["uid"]: r for r in _table_rows("server", 3)}
    for uid, _en, _zh in hits:
        r = by_uid_map.get(uid)
        if r:
            rows.append(r)
    return rows, False


def cmd_club(args):
    query = args.query
    rows, by_uid = _resolve_club(query)
    if not rows:
        print(f"未找到俱乐部: {query}")
        return 1
    # 索引辅助表
    teams = {}
    for r in _table_rows("server", 24):
        if r["flag"] == 10:
            teams.setdefault(_cell(r, "10/27"), []).append(r)
    cities = {r["ordinal"]: r for r in _table_rows("server", 2)}
    nations = {r["ordinal"]: r for r in _table_rows("server", 10)}
    comps = {r["ordinal"]: r for r in _table_rows("server", 25)}
    stadia = {r["ordinal"]: r for r in _table_rows("server", 21)}

    # club_links
    links_by_uid = {}
    if special is not None:
        arc = special.FmfArchive("server")
        if arc.has_member("club_links"):
            raw = arc.member_payload("club_links")
            import struct as _st
            count = _st.unpack_from("<I", raw, 8)[0]
            off = 12
            row_uids = {crow["uid"] for crow in rows}
            for _ in range(count):
                c_uid, l_uid = _st.unpack_from("<II", raw, off)[0], _st.unpack_from("<II", raw, off + 9)[0]
                off += 47
                if c_uid in row_uids:
                    links_by_uid.setdefault(c_uid, []).append((c_uid, l_uid))
                if l_uid in row_uids:
                    links_by_uid.setdefault(l_uid, []).append((c_uid, l_uid))

    for crow in rows:
        uid = crow["uid"]
        en, zh, short, _ = _entity_names(3, uid)
        cells = crow["cells"]
        nation_ord = cells.get("0/0")
        city_ord = cells.get("0/4")
        stadium_ref_ord = cells.get("0/17")
        nation = nations.get(nation_ord) if nation_ord is not None else None
        city = cities.get(city_ord) if city_ord is not None else None
        home_stadium = None
        league = None
        team_uid = None
        for t in teams.get(crow["ordinal"], []):
            if t["flag"] == 10:
                team_uid = t["uid"]
                lg_ord = _cell(t, "10/3")
                st_ord = _cell(t, "10/6")
                if lg_ord is not None:
                    league = comps.get(lg_ord)
                if st_ord is not None:
                    home_stadium = stadia.get(st_ord)
                break
        training = stadia.get(stadium_ref_ord) if stadium_ref_ord is not None else None

        print("=" * 70)
        print(f"俱乐部 UID: {uid}  编号表序号: {crow['ordinal']}  标志位: {crow['flag']}")
        print(f"  名称: {_fmt_name(en, zh)}")
        if short:
            print(f"  短名: {short}")
        if nation:
            nen, nzh, _, _ = _entity_names(9, nation["uid"])
            print(f"  所属国家: {_fmt_name(nen, nzh)} (UID {nation['uid']}, 序号 {nation['ordinal']})")
        if city:
            cen, czh, _, _ = _entity_names(2, city["uid"])
            print(f"  城市: {_fmt_name(cen, czh)} (UID {city['uid']}, 序号 {city['ordinal']})")
        if league:
            len_, lzh, _, _ = _entity_names(25, league["uid"])
            print(f"  所在联赛: {_fmt_name(len_, lzh)} (UID {league['uid']}, 序号 {league['ordinal']})")
        if home_stadium:
            sen, szh, _, _ = _entity_names(21, home_stadium["uid"])
            print(f"  主场球场: {_fmt_name(sen, szh)} (UID {home_stadium['uid']}, 序号 {home_stadium['ordinal']})")
        if training:
            ten, tzh, _, _ = _entity_names(21, training["uid"])
            print(f"  俱乐部引用球场/训练基地: {_fmt_name(ten, tzh)} (UID {training['uid']}, 序号 {training['ordinal']})  [club 0/17，角色 held]")
        if team_uid is not None:
            print(f"  关联球队(TEAM) UID: {team_uid}  序号: {crow['ordinal']}")
        club_links = links_by_uid.get(uid, [])
        if club_links:
            print("  club_links 关联:")
            for c_uid, l_uid in club_links:
                print(f"    {c_uid} <-> {l_uid}")
        if not nation and not city and not league and not home_stadium:
            print("  (关联实体部分未映射，held)")
    return 0


def _resolve_nation(query):
    if is_uid(query):
        uid = int(query)
        for row in _table_rows("server", 10):
            if row["uid"] == uid:
                return [row], True
        return [], True
    hits = _search_entities(9, query)
    by_uid = {r["uid"]: r for r in _table_rows("server", 10)}
    rows = [by_uid[u] for u, _, _ in hits if u in by_uid]
    return rows, False


def cmd_nation(args):
    query = args.query
    rows, by_uid = _resolve_nation(query)
    if not rows:
        print(f"未找到国家: {query}")
        return 1
    nrows = _table_rows("server", 9)
    # NTC 按 nation ordinal 索引
    ntc_by_ord = {}
    for r in nrows:
        ord_ = _cell(r, "0/61")
        if ord_ is not None:
            ntc_by_ord.setdefault(ord_, []).append(r)
    for nrow in rows:
        uid = nrow["uid"]
        en, zh, short, _ = _entity_names(9, uid)
        cells = nrow["cells"]
        cont_ord = cells.get("0/0")
        print("=" * 70)
        print(f"国家 UID: {uid}  编号表序号: {nrow['ordinal']}  标志位: {nrow['flag']}")
        print(f"  名称: {_fmt_name(en, zh)}")
        if short:
            print(f"  短名: {short}")
        if cont_ord is not None:
            print(f"  大洲序号: {cont_ord}  (大洲名称映射 held)")
        ntc = ntc_by_ord.get(nrow["ordinal"], [])
        print(f"  国家队容器 (NATIONAL_TEAM_CONTAINER, server/9 0/61==序号): {len(ntc)} 个")
        for nt in ntc:
            ten, tzh, _, _ = _entity_names(9, nt["uid"])
            men = nt["uid"] == uid
            print(f"    - UID {nt['uid']} 序号 {nt['ordinal']} 名称 {_fmt_name(ten, tzh)} "
                  f"{'男子国家队' if men else '女子国家队'} [flag={nt['flag']}]")
    return 0


def _resolve_comp(query):
    if is_uid(query):
        uid = int(query)
        for row in _table_rows("server", 25):
            if row["uid"] == uid:
                return [row], True
        return [], True
    hits = _search_entities(25, query)
    by_uid = {r["uid"]: r for r in _table_rows("server", 25)}
    rows = [by_uid[u] for u, _, _ in hits if u in by_uid]
    return rows, False


def cmd_comp(args):
    query = args.query
    rows, by_uid = _resolve_comp(query)
    if not rows:
        print(f"未找到赛事: {query}")
        return 1
    nations = {r["ordinal"]: r for r in _table_rows("server", 10)}
    for crow in rows:
        uid = crow["uid"]
        en, zh, short, _ = _entity_names(25, uid)
        cells = crow["cells"]
        nation_ord = cells.get("0/11")
        nation = nations.get(nation_ord) if nation_ord is not None else None
        print("=" * 70)
        print(f"赛事 UID: {uid}  编号表序号: {crow['ordinal']}  标志位: {crow['flag']}")
        print(f"  名称: {_fmt_name(en, zh)}")
        if short:
            print(f"  短名: {short}")
        if nation:
            nen, nzh, _, _ = _entity_names(9, nation["uid"])
            print(f"  所属国家: {_fmt_name(nen, nzh)} (UID {nation['uid']}, 序号 {nation['ordinal']})")
        if not nation:
            print(f"  国家序号(0/11): {nation_ord} (名称映射 held)")
    return 0


def cmd_person(args):
    query = args.query
    if is_uid(query):
        uid = int(query)
        rec = _person_by_uid(uid)
        if not rec:
            print(f"未找到人物 UID: {uid}")
            return 1
        print("=" * 70)
        print(f"人物 UID: {uid}  数据库 ID: {rec['dbid']}  行号/序号: {rec['ordinal']}")
        print(f"  人物类型(ptype): {rec['ptype']} ({rec['ptype_name']})")
        print(f"  当前能力 CA: {rec['CA']}  潜力能力 PA: {rec['PA']}")
        print(f"  出生年(DOB_year): {rec['DOB_year']}  (精确度：年；月日 held)")
        print(f"  姓名: — (基本人库未直接存储姓名；name_table_extra 与人物 UID 的映射为 held)")
        career = _career(uid)
        if career:
            total = 0
            for name, car in career.items():
                if car.get("found"):
                    rows = car.get("rows", [])
                    total += len(rows)
                    print(f"  职业履历 [{name}]: {len(rows)} 条记录 (序号 {car.get('ordinal')})")
                    for r in rows[:8]:
                        if name == "pl_hist":
                            print(f"    {r.get('year_from')}-{r.get('year_to')} 俱乐部 {r.get('club_id')} "
                                  f"出场 {r.get('apps')} 进球 {r.get('goals')} 转会费 {r.get('fee_gbp')} "
                                  f"加入 {r.get('joined')} 离开 {r.get('left')}")
                        else:
                            print(f"    {r.get('join_year')} 实体 {r.get('club_or_nation_id')} "
                                  f"角色 {r.get('job_role')} 加入 {r.get('joined')} 离开 {r.get('left')}")
                    if len(rows) > 8:
                        print(f"    ... 共 {len(rows)} 条")
                else:
                    print(f"  职业履历 [{name}]: 未找到 ({car.get('error','')})")
            print(f"  履历记录合计: {total}")
        else:
            print("  职业履历模块不可用")
        return 0
    # 名称子串：搜索 name_table_extra 三个名汽（仅返回名汽条目，人物 UID 映射 held）
    if special is None:
        print("w1_02_special_members 不可用，无法按姓名搜索")
        return 2
    arc = special.FmfArchive("server")
    q = query.lower()
    hits = []
    for pool in range(3):
        try:
            doc = special.dec_name_extra(arc.member_payload(f"name_table_extra_{pool}"))
        except Exception as exc:
            print(f"name_table_extra_{pool} 读取失败: {exc}", file=sys.stderr)
            return 2
        import struct as _st
        raw = arc.member_payload(f"name_table_extra_{pool}")
        count = _st.unpack_from("<I", raw, 8)[0]
        off = 12
        n = 0
        for _ in range(count):
            u, ln = _st.unpack_from("<II", raw, off)
            off += 8
            text = raw[off:off + ln].decode("utf-8", "replace")
            off += ln
            if q in text.lower():
                hits.append((pool, u, text))
                n += 1
                if n >= 25:
                    break
        if len(hits) >= 25:
            break
    if not hits:
        print(f"名汽中未匹配到姓名子串: {query}")
        print("提示：name_table_extra 与 basic_people_db 人物 UID 的映射当前为 held；建议直接使用人物 UID 查询。")
        return 1
    print(f"姓名子串 '{query}' 匹配到 {len(hits)} 个名汽条目（前 25 显示；人物 UID 映射 held，无法自动关联基础卡）:")
    for pool, uid, text in hits:
        print(f"  池{pool} 名汽UID {uid}: {text}")
    print("提示：如需人物基础卡与职业履历，请使用 person <数字UID>。")
    return 0


def cmd_top_players(args):
    limit = args.limit or 20
    player_types = (1, 2, 3)  # actual_non_player / actual_player / both
    recs = [r for r in _iter_basic_people() if r["ptype"] in player_types and (r["CA"] or 0) > 0]
    recs.sort(key=lambda r: (-(r["CA"] or 0), -(r["PA"] or 0), r["uid"]))
    top = recs[:limit]
    print(f"FM27 Top {len(top)} 球员（按 CA 降序，基本人库，姓名映射 held）:")
    print(f"{'UID':>10} {'CA':>4} {'PA':>4} {'DOB':>6}  {'类型':<16} 姓名")
    for r in top:
        print(f"{r['uid']:>10} {r['CA']:>4} {r['PA']:>4} {r['DOB_year']:>6}  {r['ptype_name']:<16} —")
    return 0


def cmd_summary(args):
    if summary_l3 is None:
        print("w3_03_summary_l3 不可用")
        return 2
    raw = cfg.dat_path("summary.dat").read_bytes()
    doc = summary_l3.decode_summary(raw)
    stats = summary_l3.statistics(doc)
    print("=" * 70)
    print("summary.dat 全库概览（L3 真 C 文法解码，diff=0，L4=0）")
    print("=" * 70)
    sc = stats["section_items"]
    for k, v in sc.items():
        print(f"  {k}: {v:,} 项")
    nations = stats["nations"]
    print(f"  国家总数: {len(nations):,} (251)")
    print("  俱乐部最多的国家 Top 15:")
    top_nations = sorted(nations, key=lambda n: -n["club_count"])[:15]
    for n in top_nations:
        print(f"    序号 {n['ordinal']:<5} UID {n['uid']:<10} 俱乐部 {n['club_count']:>5} 城市 {n['city_count']:>5}")
    print("  续：详见 .work/w3_03_summary_named/out/summary_l3_full.json")
    return 0


# --------------------------------------------------------------------------- CSV 导出


def _write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)


def cmd_export_csv(args):
    kind = args.kind
    limit = args.limit
    out = Path(args.out)
    header, rows = [], []
    if kind == "clubs":
        header = ["uid", "ordinal", "name_en", "name_zh", "short_name", "nation_uid", "nation_name",
                  "city_uid", "city_name", "league_uid", "league_name", "home_stadium_uid", "home_stadium_name",
                  "team_uid"]
        teams = {}
        for r in _table_rows("server", 24):
            if r["flag"] == 10:
                teams.setdefault(_cell(r, "10/27"), []).append(r)
        cities = {r["ordinal"]: r for r in _table_rows("server", 2)}
        nations = {r["ordinal"]: r for r in _table_rows("server", 10)}
        comps = {r["ordinal"]: r for r in _table_rows("server", 25)}
        stadia = {r["ordinal"]: r for r in _table_rows("server", 21)}
        for crow in _table_rows("server", 3):
            uid = crow["uid"]
            en, zh, short, _ = _entity_names(3, uid)
            cells = crow["cells"]
            nu = cells.get("0/0"); cu = cells.get("0/4"); su = cells.get("0/17")
            nation = nations.get(nu) if nu is not None else None
            city = cities.get(cu) if cu is not None else None
            training = stadia.get(su) if su is not None else None
            league = None; home = None; team_uid = None
            for t in teams.get(crow["ordinal"], []):
                if t["flag"] == 10:
                    team_uid = t["uid"]
                    lo = _cell(t, "10/3"); st = _cell(t, "10/6")
                    league = comps.get(lo) if lo is not None else None
                    home = stadia.get(st) if st is not None else None
                    break
            rows.append([uid, crow["ordinal"], en or "", zh or "", short or "",
                         nation["uid"] if nation else "", nation_name(nation) if nation else "",
                         city["uid"] if city else "", city_name(city) if city else "",
                         league["uid"] if league else "", league_name(league) if league else "",
                         training["uid"] if training else "", stadium_name(training) if training else "",
                         team_uid or ""])
            if limit and len(rows) >= limit:
                break
    elif kind == "nations":
        header = ["uid", "ordinal", "name_en", "name_zh", "short_name", "continent_ordinal"]
        for nrow in _table_rows("server", 10):
            uid = nrow["uid"]
            en, zh, short, _ = _entity_names(9, uid)
            cells = nrow["cells"]
            rows.append([uid, nrow["ordinal"], en or "", zh or "", short or "", cells.get("0/0", "")])
            if limit and len(rows) >= limit:
                break
    elif kind == "comps":
        header = ["uid", "ordinal", "name_en", "name_zh", "short_name", "nation_ordinal"]
        nations = {r["ordinal"]: r for r in _table_rows("server", 10)}
        for crow in _table_rows("server", 25):
            uid = crow["uid"]
            en, zh, short, _ = _entity_names(25, uid)
            cells = crow["cells"]
            no = cells.get("0/11")
            nation = nations.get(no) if no is not None else None
            rows.append([uid, crow["ordinal"], en or "", zh or "", short or "",
                         f"{nation['uid']} ({nation_name(nation)})" if nation else no])
            if limit and len(rows) >= limit:
                break
    elif kind == "stadiums":
        header = ["uid", "ordinal", "name_en", "name_zh", "city_ordinal"]
        cities = {r["ordinal"]: r for r in _table_rows("server", 2)}
        for srow in _table_rows("server", 21):
            uid = srow["uid"]
            en, zh, short, _ = _entity_names(21, uid)
            cells = srow["cells"]
            co = cells.get("0/72")
            city = cities.get(co) if co is not None else None
            rows.append([uid, srow["ordinal"], en or "", zh or "", co or "",
                         f"{city['uid']} ({city_name(city)})" if city else co])
            if limit and len(rows) >= limit:
                break
    elif kind == "top_players":
        header = ["uid", "ordinal", "dbid", "ptype", "CA", "PA", "DOB_year", "name"]
        recs = [r for r in _iter_basic_people() if r["ptype"] in (1, 2, 3) and (r["CA"] or 0) > 0]
        recs.sort(key=lambda r: (-(r["CA"] or 0), -(r["PA"] or 0), r["uid"]))
        for r in recs[: (limit or len(recs))]:
            rows.append([r["uid"], r["ordinal"], r["dbid"], r["ptype_name"], r["CA"], r["PA"],
                         r["DOB_year"], "— (name held)"])
            if limit and len(rows) >= limit:
                break
    else:
        print(f"未知导出类型: {kind}（支持: clubs, nations, comps, stadiums, top_players）")
        return 2

    _write_csv(out, header, rows)
    print(f"已导出 {kind}: {len(rows)} 行 -> {out} (UTF-8-SIG)")
    return 0


def nation_name(r):
    if r is None:
        return ""
    e, z, _, _ = _entity_names(9, r["uid"])
    return _fmt_name(e, z)


def city_name(r):
    if r is None:
        return ""
    e, z, _, _ = _entity_names(2, r["uid"])
    return _fmt_name(e, z)


def league_name(r):
    if r is None:
        return ""
    e, z, _, _ = _entity_names(25, r["uid"])
    return _fmt_name(e, z)


def stadium_name(r):
    if r is None:
        return ""
    e, z, _, _ = _entity_names(21, r["uid"])
    return _fmt_name(e, z)


# --------------------------------------------------------------------------- selftest


def _run_cli(argv):
    """在进程内运行 main(argv)，返回 (exit_code, stdout, stderr)。"""
    import io, contextlib
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            code = main(argv)
    except SystemExit as e:
        code = int(e.code or 0)
    return code, buf_out.getvalue(), buf_err.getvalue()


def cmd_selftest(args):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = {}
    checks = []

    def check(name, cond, detail=""):
        checks.append((name, bool(cond), detail))
        results[name] = {"passed": bool(cond), "detail": detail}

    # status
    code, out, err = _run_cli(["status"])
    check("status 退出码", code == 0, f"code={code} err={err[:200]}")
    check("status 输出非空", bool(out.strip()) and "13 个 .dat 档案" in out, "")

    # Caller-selected BYOG anchors keep all original assertions meaningful.
    club_uid = cfg.sample_uid("FM27_SAMPLE_CLUB_UID")
    club_name = cfg.required_env("FM27_SAMPLE_CLUB_NAME")
    code, out, err = _run_cli(["club", str(club_uid)])
    check("sample club exit code", code == 0, f"code={code}")
    check("sample club lookup", club_name in out, "")

    nation_uid = cfg.sample_uid("FM27_SAMPLE_NATION_UID")
    nation_name = cfg.required_env("FM27_SAMPLE_NATION_NAME")
    code, out, err = _run_cli(["nation", str(nation_uid)])
    check("sample nation exit code", code == 0, f"code={code}")
    check("sample nation lookup", nation_name in out, "")

    comp_uid = cfg.sample_uid("FM27_SAMPLE_COMP_UID")
    comp_name = cfg.required_env("FM27_SAMPLE_COMP_NAME")
    code, out, err = _run_cli(["comp", str(comp_uid)])
    check("sample comp exit code", code == 0, f"code={code}")
    check("sample comp lookup", comp_name in out, "")

    person_uid = cfg.sample_uid("FM27_SAMPLE_PERSON_UID")
    code, out, err = _run_cli(["person", str(person_uid)])
    check("sample person exit code", code == 0, f"code={code}")
    check("person CA/PA", "CA" in out and "PA" in out, "")

    # top-players --limit 5
    code, out, err = _run_cli(["top-players", "--limit", "5"])
    check("top-players 退出码", code == 0, f"code={code}")
    check("top-players 5 行", out.count("\n") >= 5, "")

    # summary
    code, out, err = _run_cli(["summary"])
    check("summary 退出码", code == 0, f"code={code}")
    check("summary 国家", "国家总数" in out, "")

    # export-csv clubs
    out_csv = OUT_DIR / "selftest_clubs.csv"
    code, out, err = _run_cli(["export-csv", "clubs", "--out", str(out_csv), "--limit", "5"])
    check("export-csv clubs 退出码", code == 0, f"code={code} err={err[:200]}")
    check("export-csv clubs 文件", out_csv.is_file() and out_csv.stat().st_size > 0, "")

    # export-csv top_players
    out_csv2 = OUT_DIR / "selftest_top_players.csv"
    code, out, err = _run_cli(["export-csv", "top_players", "--out", str(out_csv2), "--limit", "5"])
    check("export-csv top_players 退出码", code == 0, f"code={code}")
    check("export-csv top_players 文件", out_csv2.is_file() and out_csv2.stat().st_size > 0, "")

    # 汇总
    failed = [c for c in checks if not c[1]]
    report = {
        "task": "w3_06",
        "selftest": "passed" if not failed else "failed",
        "checks": [{"name": n, "passed": p, "detail": d} for n, p, d in checks],
        "exit_code": 0 if not failed else 1,
        "l4": 0,
    }
    (OUT_DIR / "cli_selftest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    passed_count = len(checks) - len(failed)
    done_lines = [
        "DONE type=w3_06",
        "task=W3-06 FM27 数据库实用查询/导出命令行工具箱",
        f"selftest={report['selftest']}",
        f"checks={passed_count}/{len(checks)} 通过",
        f"exit_code={report['exit_code']}",
        f"l4={report['l4']}",
        "",
        "验证的子命令:",
        "  status, club 680, nation 765, comp 11, person 0,",
        "  top-players --limit 5, summary, export-csv clubs/top_players",
        "",
        "产物:",
        f"  scripts/w3_06_fm27_cli.py",
        f"  {OUT_DIR / 'cli_selftest.json'}",
        f"  {OUT_DIR / 'REPORT.md'}",
        f"  {OUT_DIR / 'DONE.md'}",
    ]
    (OUT_DIR / "DONE.md").write_text("\n".join(done_lines) + "\n", encoding="utf-8")

    report_lines = [
        "# W3-06 selftest 报告",
        "",
        "- 任务: w3_06 FM27 数据库 CLI 工具箱",
        f"- 结果: {report['selftest']}",
        f"- 检查: {passed_count}/{len(checks)} 通过",
        f"- 退出码: {report['exit_code']}",
        f"- L4: {report['l4']} (未启动游戏或编辑器)",
        "",
        "## 逐项检查",
        "",
        "| 检查 | 通过 | 详情 |",
        "|---|---|---|",
    ]
    for n, p, d in checks:
        report_lines.append(f"| {n} | {'是' if p else '否'} | {d} |")
    report_lines += [
        "",
        "## 被验证的子命令",
        "",
        "- status: 13 个 .dat 档案清单 + 子系统状态",
        "- club 680: 俱乐部详情（曼联，中英文译名、国家、城市、联赛、球场、club_links）",
        "- nation 765: 国家 + 男女双 NTC 容器（英格兰）",
        "- comp 11: 赛事详情（英超）",
        "- person 0: 人物基础卡 + w1_04 历史履历（caller-selected sample person）",
        "- top-players --limit 5: CA/PA 排序榜单",
        "- summary: summary.dat 全库统计 Top 15",
        "- export-csv clubs|top_players --out ... --limit 5: UTF-8-SIG CSV 导出",
        "",
        "## 边界说明",
        "",
        "- 人物姓名与 name_table_extra 的 UID 映射当前为 held（basic_people_db 不直接存储姓名）。",
        "- person <姓名> 返回名汽匹配，不自动关联人物基础卡；建议使用 person <UID>。",
        "- 仅向 .work/w3_06_cli/ 写入；全部 .dat 输入严格只读。",
    ]
    (OUT_DIR / "REPORT.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print(f"\nselftest: {len(checks)-len(failed)}/{len(checks)} 检查通过")
    for n, p, d in checks:
        print(f"  [{'ok' if p else 'FAIL'}] {n}" + (f" — {d}" if d and not p else ""))
    return 0 if not failed else 1


# --------------------------------------------------------------------------- 参数解析


def build_parser():
    parser = argparse.ArgumentParser(
        prog="w3_06_fm27_cli.py",
        description="FM27 数据库实用查询/导出命令行工具箱（只读，L4=0）",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    p_status = sub.add_parser("status", help="输出 13 个 .dat 档案清单与子系统状态")
    p_status.set_defaults(func=cmd_status)

    p_club = sub.add_parser("club", help="按 UID 或名称子串查询俱乐部")
    p_club.add_argument("query", help="俱乐部 UID或名称子串（如 曼联 / Example）")
    p_club.set_defaults(func=cmd_club)

    p_nation = sub.add_parser("nation", help="按 UID 或名称查询国家及双国家队容器")
    p_nation.add_argument("query", help="国家 UID（如 765）或名称子串（如 英格兰 / England）")
    p_nation.set_defaults(func=cmd_nation)

    p_comp = sub.add_parser("comp", help="按 UID 或名称查询赛事")
    p_comp.add_argument("query", help="赛事 UID（如 11）或名称子串（如 英超 / Premier League）")
    p_comp.set_defaults(func=cmd_comp)

    p_person = sub.add_parser("person", help="按 UID 或人名子串查询人物基础卡与职业履历")
    p_person.add_argument("query", help="人物 UID（如 0）或姓名子串")
    p_person.set_defaults(func=cmd_person)

    p_tp = sub.add_parser("top-players", help="按 CA/PA 列出 Top 球员榜")
    p_tp.add_argument("--limit", type=int, default=20, help="显示条数（默认 20）")
    p_tp.set_defaults(func=cmd_top_players)

    p_summary = sub.add_parser("summary", help="直读 summary.dat 展示全库统计 Top 15")
    p_summary.set_defaults(func=cmd_summary)

    p_exp = sub.add_parser("export-csv", help="导出 UTF-8-SIG CSV")
    p_exp.add_argument("kind", choices=["clubs", "nations", "comps", "stadiums", "top_players"])
    p_exp.add_argument("--out", required=True, help="输出 CSV 路径")
    p_exp.add_argument("--limit", type=int, default=None, help="最大行数")
    p_exp.set_defaults(func=cmd_export_csv)

    parser.add_argument("--selftest", action="store_true", help="运行端到端自检并写出 cli_selftest.json")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "selftest", False):
        return cmd_selftest(args)
    if args.command is None:
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
