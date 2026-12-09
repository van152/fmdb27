#!/usr/bin/env python3
"""W3-11 — FM27 球探卡与妖人筛选器

基于 ext1_basic_people / ext1_people_pure_py / ext1_people_attributes_l3 /
w1_04_history_db / w1_05_lang_db 等已验收模块，打造 FM27 球探卡与
妖人 / 球星筛选 CLI。

子命令:
  scout <uid|name> [--json]      按 UID 或姓名查看完整球探卡
  wonderkids [--max-age 21] [--min-pa 150] [--limit 20] [--export-csv <path>]
                                  妖人筛选（基准日 2026-07-01）
  top-managers [--limit 20] [--export-csv <path>]
                                  顶级教练筛选
  search <keyword> [--type all|player|non_player] [--limit 20]
                                  姓名模糊检索
  --selftest                     全子命令实测，写出 REPORT / DONE / JSON

所有 .dat 输入严格只读；输出仅写 scratch/w3_11_player_scout/out/。
L4=0：不启动 editor.exe / fm.exe。
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import struct
import sys
import time
import zstandard
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import ext1_people_pure_py as pure
import ext1_people_attributes_l3 as attr_mod

# --------------------------------------------------------------------------- 路径
RECORDS_PATH = cfg.SCRATCH_DIR / "ext1_people" / "basic" / "out" / "basic_people_records.jsonl"
PEOPLE_DB_PATH = cfg.dat_path("people_db.dat")
OUT_DIR = cfg.SCRATCH_DIR / "w3_11_player_scout" / "out"
ORD_INDEX_PATH = OUT_DIR / "ordinal_to_offset.json"
NAME_INDEX_PATH = OUT_DIR / "uid_to_name.json"
POOLS_CACHE_PATH = OUT_DIR / "name_pools.json"
PAYLOAD_CACHE_PATH = OUT_DIR / "people_payload.bin"

FM27_BASE_DATE = date(2026, 7, 1)

PERSON_TYPE_LABELS = {
    1: "非球员/工作人员",
    2: "球员",
    3: "球员兼任",
    4: "官员",
    5: "退役名录",
}

POSITION_CODES = [
    "GK", "SW", "DL", "DC", "DR", "DM", "ML",
    "MC", "MR", "AML", "AMC", "AMR", "ST", "WBL", "WBR",
]

# --------------------------------------------------------------------------- 玩家属性名映射（来自 attributes_map.json，wire_offset 44..97）


def _load_player_attr_map() -> dict[int, dict]:
    try:
        am = json.loads((cfg.SCRATCH_DIR / "ext1_people" / "out" / "attributes_map.json").read_text(encoding="utf-8"))
        m: dict[int, dict] = {}
        for e in am.get("player_54", []):
            m[e["wire_offset"]] = {"name": e["name"], "category": e["category"], "fourcc": e["fourcc"]}
        return m
    except Exception:
        return {}


PLAYER_ATTR_MAP = _load_player_attr_map()

# PA sentinel values: 0xFFFF = unknown/unassigned, 0xFFFE = varies
PA_SENTINELS = {0xFFFF, 0xFFFE, 0xFFFD}


def pa_valid(pa: int | None) -> bool:
    return pa is not None and 0 < pa <= 200


# --------------------------------------------------------------------------- 基础索引：basic_people_records.jsonl -> uid -> 基本信息


def load_basic_index() -> dict[int, dict]:
    index: dict[int, dict] = {}
    n = 0
    with open(RECORDS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            flds = rec.get("fields", {})
            index[rec["uid"]] = {
                "person_type": rec["person_type"],
                "person_type_name": rec["person_type_name"],
                "ca": rec["CA"],
                "pa": rec["PA"],
                "dob_year": rec["DOB_year"],
                "ordinal": rec["ordinal"],
                "dbid": rec["dbid"],
                "row_index": rec["row_index"],
                "nation_ref": flds.get("nation_ref"),
                "club_ref": flds.get("club_ref"),
                "world_reputation": flds.get("world_reputation"),
                "current_reputation": flds.get("current_reputation"),
                "home_reputation": flds.get("home_reputation"),
                "primary_job": flds.get("primary_job"),
                "secondary_job": flds.get("secondary_job"),
                "international_apps": flds.get("international_apps"),
            }
            n += 1
    print(f"[w3_11] 已加载 basic_people 索引 {n:,} 人", file=sys.stderr)
    return index


# --------------------------------------------------------------------------- people_db.dat 载荷（缓存复用）


def load_people_payload() -> bytes:
    if PAYLOAD_CACHE_PATH.exists():
        return PAYLOAD_CACHE_PATH.read_bytes()
    raw = PEOPLE_DB_PATH.read_bytes()
    if raw[:6] != cfg.DAT_MAGIC or raw[12:16] != cfg.ZSTD_MAGIC:
        raise ValueError(f"unexpected people_db.dat envelope: {raw[:16].hex()}")
    dctx = zstandard.ZstdDecompressor()
    with dctx.stream_reader(io.BytesIO(raw[12:])) as rdr:
        payload = rdr.read()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PAYLOAD_CACHE_PATH.write_bytes(payload)
    return payload


# --------------------------------------------------------------------------- ordinal -> people_db 偏移 索引（一次构建，缓存复用）


def build_ordinal_index(raw: bytes) -> dict[tuple[int, int], int]:
    index: dict[tuple[int, int], int] = {}
    stats = pure.WalkStats()
    pure.walk(raw, None, stats)
    for i, body_off in enumerate(stats.body_off):
        ordinal = struct.unpack_from("<I", raw, body_off - 5)[0]
        ptype = stats.ptype_of[i]
        index[(ordinal, ptype)] = body_off - 5
    return index


def load_or_build_ordinal_index(raw: bytes) -> dict[tuple[int, int], int]:
    if ORD_INDEX_PATH.exists():
        try:
            data = json.loads(ORD_INDEX_PATH.read_text(encoding="utf-8"))
            return {(int(k.split(",")[0]), int(k.split(",")[1])): v for k, v in data.items()}
        except Exception:
            pass
    print("[w3_11] 正在扫描 people_db.dat 构建 ordinal->offset 索引（首次，约需十秒）...", file=sys.stderr)
    t0 = time.time()
    index = build_ordinal_index(raw)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    serial = {f"{o},{p}": off for (o, p), off in index.items()}
    ORD_INDEX_PATH.write_text(json.dumps(serial), encoding="utf-8")
    print(f"[w3_11] ordinal 索引已缓存，{len(index):,} 条，耗时 {time.time()-t0:.1f}s", file=sys.stderr)
    return index


# --------------------------------------------------------------------------- 名称池（来自 server_db.dat）


def load_name_pools() -> tuple[dict, dict, dict]:
    if POOLS_CACHE_PATH.exists():
        try:
            data = json.loads(POOLS_CACHE_PATH.read_text(encoding="utf-8"))
            return ({int(k): v for k, v in data["first"].items()},
                    {int(k): v for k, v in data["second"].items()},
                    {int(k): v for k, v in data["common"].items()})
        except Exception:
            pass
    pools = attr_mod.load_name_pools()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    POOLS_CACHE_PATH.write_text(json.dumps({
        "first": {str(k): v for k, v in pools[0].items()},
        "second": {str(k): v for k, v in pools[1].items()},
        "common": {str(k): v for k, v in pools[2].items()},
    }, ensure_ascii=False), encoding="utf-8")
    return pools


# --------------------------------------------------------------------------- 姓名索引：uid -> 显示名（懒构建，缓存复用）


def build_name_index(raw: bytes, pools: tuple[dict, dict, dict]) -> dict[int, str]:
    """Walk people_db.dat, read uid from body tail u32, decode name."""
    index: dict[int, str] = {}
    stats = pure.WalkStats()
    _decoded, payload_end, _count, _row_end, _footer = pure.walk(raw, None, stats)
    body_offs = stats.body_off
    n = len(body_offs)
    cnt = 0
    skipped = 0
    for i in range(n):
        hit = body_offs[i] - 5  # row start (incl 5-byte prefix)
        ordinal = struct.unpack_from("<I", raw, hit)[0]
        ptype = raw[hit + 4]
        # Only attempt name-decodeable types (1/2/3); skip 4/5/6 to avoid decode failures
        if ptype not in (1, 2, 3):
            skipped += 1
            continue
        # body end: next row prefix start - 5, or payload_end (last row)
        if i + 1 < n:
            body_end = body_offs[i + 1] - 5
        else:
            body_end = payload_end
        # uid stored in body last 4 bytes (identity[2])
        uid = struct.unpack_from("<I", raw, body_end - 4)[0]
        target = {"ordinal": ordinal, "ptype": ptype, "uid": uid}
        try:
            card = attr_mod.decode_person(raw, hit, target, pools)
        except Exception:
            skipped += 1
            continue
        if card and card.get("uid"):
            name = card.get("name") or ""
            if name:
                index[card["uid"]] = name
                cnt += 1
    print(f"[w3_11] 姓名索引已构建 {cnt:,} 人（跳过 {skipped:,} 非可解码行）", file=sys.stderr)
    return index


def load_or_build_name_index(raw: bytes, pools: tuple[dict, dict, dict]) -> dict[int, str]:
    if NAME_INDEX_PATH.exists():
        try:
            data = json.loads(NAME_INDEX_PATH.read_text(encoding="utf-8"))
            return {int(k): v for k, v in data.items()}
        except Exception:
            pass
    print("[w3_11] 正在构建全员姓名索引（首次，可能需要 1~3 分钟）...", file=sys.stderr)
    t0 = time.time()
    index = build_name_index(raw, pools)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    NAME_INDEX_PATH.write_text(json.dumps({str(k): v for k, v in index.items()}, ensure_ascii=False), encoding="utf-8")
    print(f"[w3_11] 姓名索引已缓存 {len(index):,} 条，耗时 {time.time()-t0:.1f}s", file=sys.stderr)
    return index


# --------------------------------------------------------------------------- 历史履历（w1_04_history_db）


def _load_history_sets():
    import w1_04_history_db as hdb
    return {"pl_hist": hdb.HistorySet("pl_hist"),
            "non_pl_hist": hdb.HistorySet("non_pl_hist")}


def career_summary(uid: int) -> dict[str, Any]:
    """Return uid career summary (total seasons, apps, goals, recent 5 seasons)."""
    try:
        sets = _load_history_sets()
    except Exception as exc:
        return {"error": f"history load failed: {exc}"}
    result: dict[str, Any] = {"playing": [], "non_playing": []}
    for name, hs in sets.items():
        car = hs.career(uid)
        if not car.get("found"):
            continue
        rows = car.get("rows", [])
        if name == "pl_hist":
            total_apps = sum(r.get("apps") or 0 for r in rows)
            total_goals = sum(r.get("goals") or 0 for r in rows)
            seasons = len(rows)
            recent = sorted(rows, key=lambda r: (r.get("year_to") or 0, r.get("year_from") or 0))[-5:]
            result["playing"] = {
                "seasons": seasons, "total_apps": total_apps, "total_goals": total_goals,
                "recent": [{"year_from": r.get("year_from"), "year_to": r.get("year_to"),
                            "club_id": r.get("club_id"), "apps": r.get("apps"),
                            "goals": r.get("goals")} for r in recent],
            }
        else:
            result["non_playing"] = {
                "entries": len(rows),
                "recent": [{"club_or_nation_id": r.get("club_or_nation_id"),
                            "job_role": r.get("job_role"),
                            "joined": r.get("joined"), "left": r.get("left")} for r in rows[-5:]],
            }
    return result


# --------------------------------------------------------------------------- 球探卡解码


def decode_person_card(raw: bytes, hit: int, ordinal: int, ptype: int, uid: int,
                       pools: tuple[dict, dict, dict]) -> dict[str, Any] | None:
    target = {"ordinal": ordinal, "ptype": ptype, "uid": uid}
    card = attr_mod.decode_person(raw, hit, target, pools)
    if card is None:
        return None
    if ptype in (1, 2, 3):
        boff = hit + 5
        captured_69: list[tuple[int, bytes]] = []
        captured_52: list[tuple[int, bytes]] = []

        class _CapWire(pure.Wire):
            def take(self, nbytes: int) -> None:
                pos = self.p
                super().take(nbytes)
                if nbytes == 69:
                    captured_69.append((pos - boff, raw[pos:pos + 69]))
                elif nbytes in (51, 52):
                    captured_52.append((pos - boff, raw[pos:pos + nbytes]))

        try:
            w = _CapWire(raw, boff)
            pure.decode_row(w, ptype, [])
            if ptype in (2, 3) and captured_69:
                rel_off, block = captured_69[0]
                card["positions"] = list(block[:15])
                card["attrs"] = list(block[15:])
                card["block"] = block.hex()
                card["wire_evidence"] = {
                    "block_offset": rel_off,
                    "length": 69,
                    "attribute_bytes": [rel_off + 15, rel_off + 68],
                    "dynamic_capture": True,
                }
            elif ptype == 1 and captured_52:
                rel_off, block = captured_52[0]
                card["attrs"] = list(block)
                card["block"] = block.hex()
                card["wire_evidence"] = {
                    "block_offset": rel_off,
                    "length": len(block),
                    "helper_relative": [8, 8 + len(block) - 1],
                    "dynamic_capture": True,
                }
        except Exception:
            pass
    return card


def format_card(card_basic: dict[str, Any], pools: tuple[dict, dict, dict] | None = None) -> str:
    card = card_basic["card"]
    basic = card_basic["basic"]
    uid = card["uid"]
    ptype = card["person_type"]
    name = card.get("name") or f"UID {uid}"

    lines: list[str] = []
    lines.append("=" * 62)
    lines.append(f"FM27 球探卡 — UID {uid}")
    lines.append("=" * 62)
    lines.append(f"全名: {name}")
    lines.append(f"人物类型: {ptype} ({PERSON_TYPE_LABELS.get(ptype, '未知')})")
    lines.append(f"出生年份: {basic.get('dob_year', 'N/A')}")
    age = None
    if basic.get("dob_year"):
        age = FM27_BASE_DATE.year - basic["dob_year"]
    lines.append(f"年龄 (基准 {FM27_BASE_DATE.isoformat()}): {age if age else '未知'}岁")
    lines.append(f"当前能力 CA: {basic.get('ca', 'N/A')}")
    pa = basic.get("pa")
    lines.append(f"潜在能力 PA: {pa if pa_valid(pa) else ('*' if pa is not None and pa > 200 else '?')}")
    lines.append(f"世界声望: {basic.get('world_reputation', 'N/A')}  现役声望: {basic.get('current_reputation', 'N/A')}  本土声望: {basic.get('home_reputation', 'N/A')}")
    lines.append(f"主职位: {basic.get('primary_job', 'N/A')}  副职位: {basic.get('secondary_job', 'N/A')}")
    lines.append(f"国际比赛出场: {basic.get('international_apps', 'N/A')}")
    lines.append(f"Ordinal: {card['ordinal']}  DBID: {basic.get('dbid', 'N/A')}")
    lines.append(f"people_db 偏移: {card.get('people_db_offset', 'N/A')}  body_len: {card.get('body_len', 'N/A')}")
    lines.append("")

    if ptype in (2, 3):
        ca = card.get("ca", basic.get("ca"))
        pa = card.get("pa", basic.get("pa"))
        positions = card.get("positions", [])
        attrs = card.get("attrs", [])

        lines.append("-" * 40)
        lines.append("位置熟练度 (1-20，0=未熟悉):")
        pos_entries = [f"  {POSITION_CODES[i]}: {positions[i]}"
                       for i in range(min(15, len(positions))) if positions[i] > 0]
        if pos_entries:
            lines.extend(pos_entries)
        else:
            lines.append("  (无已知位置熟练度)")
        lines.append("")

        lines.append("-" * 40)
        lines.append("核心属性 (54 项，1-20):")
        cats: dict[str, list[tuple[str, int]]] = {}
        for i in range(min(54, len(attrs))):
            wire_off = 44 + i
            info = PLAYER_ATTR_MAP.get(wire_off, {"name": f"Attr_{wire_off}", "category": "?"})
            cats.setdefault(info["category"], []).append((info["name"], attrs[i]))
        for cat in ["Technical", "Mental", "Physical", "Goalkeeping", "Hidden", "Foot"]:
            if cat in cats:
                lines.append(f"  [{cat}]")
                for name_, val in cats[cat]:
                    lines.append(f"    {name_:<24} {val}")
                lines.append("")
        pa_str = f"{pa}" if pa_valid(pa) else ("*" if pa is not None and pa > 200 else "?")
        lines.append(f"  -> CA={ca}  PA={pa_str}")

    elif ptype == 1:
        attrs = card.get("attrs", [])
        lines.append("-" * 40)
        lines.append("非球员 / 教练核心属性 (L3 具名映射，原始字节 1-20):")
        nd_items = sorted(
            ((off - 8, code, attr_mod.ND_LABELS.get(code, code))
             for code, off in getattr(attr_mod, "ND_OFFSETS", {}).items()),
            key=lambda x: x[0],
        )
        shown = 0
        for idx, code, label in nd_items:
            if 0 <= idx < len(attrs):
                lines.append(f"  {label:<26} ({code}) : {attrs[idx]}")
                shown += 1
        if shown == 0:
            for i, val in enumerate(attrs):
                lines.append(f"  attr[{i:2d}]: {val}")
        lines.append("")

    # 职业生涯
    lines.append("-" * 40)
    lines.append("职业生涯履历:")
    career = career_summary(uid)
    if "error" in career:
        lines.append(f"  {career['error']}")
    else:
        pl = career.get("playing", {})
        if pl:
            lines.append(f"  球员生涯: {pl['seasons']} 赛季, 总出场 {pl['total_apps']}, 总进球 {pl['total_goals']}")
            for r in pl.get("recent", [])[:5]:
                lines.append(f"    {r.get('year_from')}-{r.get('year_to')}  club_id={r.get('club_id')}  apps={r.get('apps')}  goals={r.get('goals')}")
        npl = career.get("non_playing", {})
        if npl:
            lines.append(f"  非球员履历: {npl['entries']} 条")
            for r in npl.get("recent", [])[:5]:
                lines.append(f"    {r.get('joined')}~{r.get('left')}  entity={r.get('club_or_nation_id')}  role={r.get('job_role')}")
        if not pl and not npl:
            lines.append("  (无履历数据)")

    lines.append("")
    lines.append("=" * 62)
    return "\n".join(lines)


def card_to_dict(card_basic: dict[str, Any]) -> dict[str, Any]:
    card = card_basic["card"]
    basic = card_basic["basic"]
    uid = card["uid"]
    ptype = card["person_type"]
    pa = basic.get("pa")
    out: dict[str, Any] = {
        "uid": uid,
        "name": card.get("name"),
        "person_type": ptype,
        "person_type_label": PERSON_TYPE_LABELS.get(ptype, "unknown"),
        "ordinal": card["ordinal"],
        "dbid": basic.get("dbid"),
        "dob_year": basic.get("dob_year"),
        "age": (FM27_BASE_DATE.year - basic["dob_year"]) if basic.get("dob_year") else None,
        "ca": basic.get("ca"),
        "pa": pa,
        "pa_valid": pa_valid(pa),
        "world_reputation": basic.get("world_reputation"),
        "current_reputation": basic.get("current_reputation"),
        "home_reputation": basic.get("home_reputation"),
        "primary_job": basic.get("primary_job"),
        "secondary_job": basic.get("secondary_job"),
        "international_apps": basic.get("international_apps"),
        "people_db_offset": card.get("people_db_offset"),
        "body_len": card.get("body_len"),
        "decoder": card.get("decoder"),
    }
    if ptype in (2, 3):
        out["positions"] = {POSITION_CODES[i]: card["positions"][i]
                            for i in range(min(15, len(card.get("positions", []))))}
        out["attributes"] = {}
        for i in range(min(54, len(card.get("attrs", [])))):
            wire_off = 44 + i
            info = PLAYER_ATTR_MAP.get(wire_off, {"name": f"Attr_{wire_off}", "category": "?"})
            out["attributes"][info["name"]] = card["attrs"][i]
        out["CA"] = card.get("ca", basic.get("ca"))
        out["PA"] = card.get("pa", basic.get("pa"))
    elif ptype == 1:
        out["nonplayer_attrs"] = card.get("attrs", [])
    out["career"] = career_summary(uid)
    return out


# --------------------------------------------------------------------------- 通用：按 UID 查找


def get_person_by_uid(raw: bytes, ord_index: dict[tuple[int, int], int],
                      uid: int, basic_index: dict[int, dict],
                      pools: tuple[dict, dict, dict]) -> dict[str, Any] | None:
    if uid not in basic_index:
        return None
    basic = basic_index[uid]
    key = (basic["ordinal"], basic["person_type"])
    hit = ord_index.get(key)
    if hit is None:
        return None
    card = decode_person_card(raw, hit, basic["ordinal"], basic["person_type"], uid, pools)
    if card is None:
        card = {
            "uid": uid, "ordinal": basic["ordinal"], "person_type": basic["person_type"],
            "name": f"UID {uid}", "people_db_offset": hit, "body_len": 0,
            "decoder": "basic_only",
        }
    return {"card": card, "basic": basic}


# --------------------------------------------------------------------------- 子命令：scout


def cmd_scout(args: argparse.Namespace, basic_index: dict[int, dict],
              raw: bytes, ord_index: dict[tuple[int, int], int],
              pools: tuple[dict, dict, dict]) -> int:
    uid_or_name = args.uid_or_name
    uid: int | None = None
    try:
        uid = int(uid_or_name)
    except ValueError:
        uid = None

    if uid is not None:
        result = get_person_by_uid(raw, ord_index, uid, basic_index, pools)
        if result:
            print(format_card(result, pools))
            if args.json:
                print(json.dumps(card_to_dict(result), ensure_ascii=False, indent=2))
            return 0
        print(f"UID {uid} 存在于 basic_people 但 people_db 行解码失败", file=sys.stderr)
        return 1

    # 按姓名子串查找：需要姓名索引
    name_index = load_or_build_name_index(raw, pools)
    keyword = uid_or_name.lower()
    matches = [(u, nm) for u, nm in name_index.items() if keyword in nm.lower()]
    matches.sort(key=lambda x: -basic_index.get(x[0], {}).get("ca", 0))
    if not matches:
        print(f"未找到匹配姓名: {uid_or_name}", file=sys.stderr)
        return 1
    # 取第一个（CA 最高）
    uid = matches[0][0]
    result = get_person_by_uid(raw, ord_index, uid, basic_index, pools)
    if not result:
        print(f"找到姓名匹配但无法解码: {uid_or_name}", file=sys.stderr)
        return 1
    print(f"[按姓名匹配: {result['card'].get('name')}]\n", file=sys.stderr)
    print(format_card(result, pools))
    if args.json:
        print(json.dumps(card_to_dict(result), ensure_ascii=False, indent=2))
    return 0


# --------------------------------------------------------------------------- 子命令：wonderkids


def cmd_wonderkids(args: argparse.Namespace, basic_index: dict[int, dict],
                   raw: bytes, ord_index: dict[tuple[int, int], int],
                   pools: tuple[dict, dict, dict]) -> int:
    max_age = args.max_age
    min_pa = args.min_pa
    limit = args.limit
    export_csv = args.export_csv

    base_year = FM27_BASE_DATE.year
    min_dob_year = base_year - max_age

    candidates: list[dict[str, Any]] = []
    for uid, basic in basic_index.items():
        if basic["person_type"] not in (2, 3):
            continue
        pa = basic["pa"]
        if not pa_valid(pa) or pa < min_pa:
            continue
        dob = basic["dob_year"]
        if dob is None or dob < min_dob_year:
            continue
        candidates.append({
            "uid": uid, "name": "",
            "ca": basic["ca"], "pa": pa,
            "dob_year": dob, "age": base_year - dob,
            "person_type": basic["person_type"],
        })

    candidates.sort(key=lambda x: (-x["pa"], -x["ca"], x["uid"]))
    top = candidates[:limit]

    # 补充姓名（可选，已有索引则快速查）
    try:
        name_index = load_or_build_name_index(raw, pools)
        for c in top:
            c["name"] = name_index.get(c["uid"], f"UID {c['uid']}")
    except Exception:
        for c in top:
            c["name"] = f"UID {c['uid']}"

    print(f"FM27 妖人筛选 (基准日 {FM27_BASE_DATE.isoformat()}, 最大年龄 {max_age}, 最小 PA {min_pa})")
    print(f"候选 {len(candidates):,} 人，显示 Top {len(top)}:")
    print(f"{'UID':<10} {'姓名':<28} {'年龄':<5} {'CA':<5} {'PA':<5} {'类型':<6}")
    print("-" * 64)
    for c in top:
        pa_str = f"{c['pa']}" if pa_valid(c["pa"]) else ("*" if c["pa"] is not None and c["pa"] > 200 else "?")
        print(f"{c['uid']:<10} {c['name']:<28} {c['age']:<5} {c['ca']:<5} {pa_str:<5} {c['person_type']:<6}")

    if export_csv:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        csv_path = Path(export_csv)
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["uid", "name", "age", "ca", "pa", "person_type", "dob_year"])
            for c in top:
                w.writerow([c["uid"], c["name"], c["age"], c["ca"],
                            c["pa"] if pa_valid(c["pa"]) else ("*" if c["pa"] is not None and c["pa"] > 200 else "?"),
                            c["person_type"], c["dob_year"]])
        print(f"\n已导出 CSV: {csv_path} (UTF-8-SIG, {len(top)} 行)")
    return 0


# --------------------------------------------------------------------------- 子命令：top-managers


def cmd_top_managers(args: argparse.Namespace, basic_index: dict[int, dict],
                     raw: bytes, ord_index: dict[tuple[int, int], int],
                     pools: tuple[dict, dict, dict]) -> int:
    limit = args.limit
    export_csv = args.export_csv

    candidates: list[dict[str, Any]] = []
    for uid, basic in basic_index.items():
        if basic["person_type"] not in (1, 3):
            continue
        ca = basic["ca"]
        pa = basic["pa"]
        if ca is None and pa is None:
            continue
        candidates.append({
            "uid": uid, "name": "",
            "ca": ca or 0, "pa": pa if pa_valid(pa) else 0,
            "dob_year": basic["dob_year"],
            "person_type": basic["person_type"],
        })

    candidates.sort(key=lambda x: (-(x["pa"] or 0), -(x["ca"] or 0), x["uid"]))
    top = candidates[:limit]

    try:
        name_index = load_or_build_name_index(raw, pools)
        for c in top:
            c["name"] = name_index.get(c["uid"], f"UID {c['uid']}")
    except Exception:
        for c in top:
            c["name"] = f"UID {c['uid']}"

    print(f"FM27 顶级教练 / 非球员 Top {len(top)} (按 CA/PA 降序):")
    print(f"{'UID':<10} {'姓名':<28} {'CA':<5} {'PA':<5} {'类型':<6} {'出生':<6}")
    print("-" * 66)
    for c in top:
        pa_str = f"{c['pa']}" if c["pa"] > 0 else "?"
        print(f"{c['uid']:<10} {c['name']:<28} {c['ca']:<5} {pa_str:<5} {c['person_type']:<6} {c['dob_year'] or '?':<6}")

    if export_csv:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        csv_path = Path(export_csv)
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["uid", "name", "ca", "pa", "person_type", "dob_year"])
            for c in top:
                w.writerow([c["uid"], c["name"], c["ca"], c["pa"],
                            c["person_type"], c["dob_year"] or ""])
        print(f"\n已导出 CSV: {csv_path} (UTF-8-SIG, {len(top)} 行)")
    return 0


# --------------------------------------------------------------------------- 子命令：search


def cmd_search(args: argparse.Namespace, basic_index: dict[int, dict],
               raw: bytes, ord_index: dict[tuple[int, int], int],
               pools: tuple[dict, dict, dict]) -> int:
    keyword = args.keyword.lower()
    limit = args.limit
    type_filter = args.type

    name_index = load_or_build_name_index(raw, pools)

    matches: list[tuple[int, str]] = []
    for uid, name in name_index.items():
        if keyword in name.lower():
            pt = basic_index.get(uid, {}).get("person_type", 0)
            if type_filter == "player" and pt not in (2, 3):
                continue
            if type_filter == "non_player" and pt not in (1, 3):
                continue
            matches.append((uid, name))

    matches.sort(key=lambda x: -basic_index.get(x[0], {}).get("ca", 0))
    top = matches[:limit]

    print(f"姓名检索: '{args.keyword}' (类型={type_filter}, 限制={limit})")
    print(f"匹配 {len(matches):,} 人，显示 {len(top)}:")
    print(f"{'UID':<10} {'姓名':<28} {'CA':<5} {'PA':<5} {'类型':<6}")
    print("-" * 60)
    for uid, name in top:
        basic = basic_index.get(uid, {})
        pa = basic.get("pa")
        pa_str = f"{pa}" if pa_valid(pa) else ("*" if pa is not None and pa > 200 else "?")
        print(f"{uid:<10} {name:<28} {basic.get('ca','?'):<5} {pa_str:<5} {basic.get('person_type','?'):<6}")
    return 0


# --------------------------------------------------------------------------- --selftest


def selftest(basic_index: dict[int, dict], raw: bytes, ord_index: dict[tuple[int, int], int],
             pools: tuple[dict, dict, dict]) -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    all_ok = True

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal all_ok
        results.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            all_ok = False
        print(f"  [{'ok' if ok else 'FAIL'}] {name} {detail}")

    print("\n=== W3-11 --selftest ===\n")

    # 1. 顶级现役男足球星：哈兰德 UID 28049320
    print("1. scout 顶级男足球星 (Haaland, UID 28049320):")
    result = get_person_by_uid(raw, ord_index, 28049320, basic_index, pools)
    check("Haaland found", result is not None,
          f"uid={result['card']['uid'] if result else 'N/A'} name={result['card'].get('name') if result else 'N/A'}")
    if result:
        print(format_card(result, pools))
        card_dict = card_to_dict(result)
        check("Haaland CA>150", card_dict["ca"] and card_dict["ca"] > 150,
              f"CA={card_dict['ca']}")
        check("Haaland has 54 attrs", len(card_dict.get("attributes", {})) == 54,
              f"attrs={len(card_dict.get('attributes', {}))}")
        check("Haaland has positions", len(card_dict.get("positions", {})) > 0,
              f"positions={list(card_dict.get('positions', {}).keys())[:5]}")

    # 2. 女足球星：从 FEMALE_UIDS 中选一个
    print("\n2. scout 女足球星:")
    female_uids = [2000168051, 14034344, 14054450, 14139494, 14151672, 14057652, 14086139,
                   14154044, 14158124, 14212722, 14194164, 14091984, 14106914,
                   14175012, 14065928]
    female_found = False
    for uid in female_uids:
        if uid in basic_index:
            result = get_person_by_uid(raw, ord_index, uid, basic_index, pools)
            if result:
                print(format_card(result, pools))
                check(f"Female player UID {uid}", True,
                      f"name={result['card'].get('name')} CA={result['basic'].get('ca')} PA={result['basic'].get('pa')}")
                female_found = True
                break
    check("At least one female player found", female_found)

    # 3. 世界级主教练：瓜迪奥拉 UID 1120
    print("\n3. scout 世界级主教练 (Guardiola, UID 1120):")
    result = get_person_by_uid(raw, ord_index, 1120, basic_index, pools)
    check("Guardiola found", result is not None,
          f"uid={result['card']['uid'] if result else 'N/A'} name={result['card'].get('name') if result else 'N/A'}")
    if result:
        print(format_card(result, pools))

    # 4. wonderkids --limit 10
    print("\n4. wonderkids --limit 10:")
    import argparse as _ap
    wk_args = _ap.Namespace(max_age=21, min_pa=150, limit=10, export_csv=None)
    old_stdout = sys.stdout
    captured = io.StringIO()
    sys.stdout = captured
    rc = cmd_wonderkids(wk_args, basic_index, raw, ord_index, pools)
    sys.stdout = old_stdout
    wk_output = captured.getvalue()
    check("wonderkids rc==0", rc == 0, f"rc={rc}")
    check("wonderkids output non-empty", len(wk_output) > 0, f"len={len(wk_output)}")
    check("wonderkids has 10 rows", wk_output.count("\n") >= 10)
    print(wk_output[:2000])

    # 5. top-managers --limit 10
    print("\n5. top-managers --limit 10:")
    tm_args = _ap.Namespace(limit=10, export_csv=None)
    captured = io.StringIO()
    sys.stdout = captured
    rc = cmd_top_managers(tm_args, basic_index, raw, ord_index, pools)
    sys.stdout = old_stdout
    tm_output = captured.getvalue()
    check("top-managers rc==0", rc == 0, f"rc={rc}")
    check("top-managers output non-empty", len(tm_output) > 0, f"len={len(tm_output)}")
    print(tm_output[:2000])

    # 6. search
    print("\n6. search 'Messi':")
    search_args = _ap.Namespace(keyword="Messi", type="all", limit=5)
    captured = io.StringIO()
    sys.stdout = captured
    rc = cmd_search(search_args, basic_index, raw, ord_index, pools)
    sys.stdout = old_stdout
    search_output = captured.getvalue()
    check("search rc==0", rc == 0, f"rc={rc}")
    check("search finds Messi", "Messi" in search_output or "MESSI" in search_output.upper())
    print(search_output[:1000])

    # 7. CSV 导出校验
    print("\n7. CSV 导出校验 (UTF-8-SIG):")
    csv_path = OUT_DIR / "wonderkids_selftest.csv"
    wk_args2 = _ap.Namespace(max_age=21, min_pa=150, limit=10, export_csv=str(csv_path))
    rc = cmd_wonderkids(wk_args2, basic_index, raw, ord_index, pools)
    check("wonderkids export rc==0", rc == 0)
    check("CSV file exists", csv_path.exists())
    if csv_path.exists():
        content = csv_path.read_bytes()
        check("CSV starts with UTF-8-SIG BOM", content[:3] == b"\xef\xbb\xbf")
        text = content.decode("utf-8-sig")
        check("CSV has header", "uid,name" in text.lower() or "UID" in text)
        lines = text.strip().split("\n")
        check("CSV has 10 data rows + header", len(lines) >= 11, f"lines={len(lines)}")
        print(f"CSV: {csv_path} ({len(content)} bytes, {len(lines)} 行)")

    # 8. scout --json 输出校验
    print("\n8. scout --json 输出校验:")
    result = get_person_by_uid(raw, ord_index, 28049320, basic_index, pools)
    if result:
        j = json.dumps(card_to_dict(result), ensure_ascii=False, indent=2)
        check("JSON is valid", json.loads(j) is not None)
        d = json.loads(j)
        check("JSON has uid", d.get("uid") == 28049320)
        check("JSON has 54 attributes", len(d.get("attributes", {})) == 54)

    # 汇总
    n_pass = sum(1 for r in results if r["ok"])
    n_total = len(results)
    print(f"\n=== selftest 结果: {n_pass}/{n_total} 通过 ===")

    selftest_doc = {
        "task": "w3_11_player_scout",
        "selftest": True,
        "passed": all_ok,
        "checks_passed": n_pass,
        "checks_total": n_total,
        "checks": results,
        "base_date": FM27_BASE_DATE.isoformat(),
        "outputs": {
            "records_path": str(RECORDS_PATH),
            "ord_index_path": str(ORD_INDEX_PATH),
            "name_index_path": str(NAME_INDEX_PATH),
            "payload_cache_path": str(PAYLOAD_CACHE_PATH),
        },
    }
    (OUT_DIR / "selftest_result.json").write_text(json.dumps(selftest_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    report_lines = [
        "# W3-11 球探卡与妖人筛选器 — 自测报告",
        "",
        f"基准日期: {FM27_BASE_DATE.isoformat()}",
        f"检查项: {n_pass}/{n_total} 通过",
        f"结果: {'PASS' if all_ok else 'FAIL'}",
        "",
        "## 明细",
        "",
    ]
    for r in results:
        report_lines.append(f"- [{'ok' if r['ok'] else 'FAIL'}] {r['check']}: {r['detail']}")
    report_lines.extend([
        "",
        "## 产物",
        f"- `scripts/w3_11_player_scout.py`",
        f"- `{OUT_DIR / 'selftest_result.json'}`",
        f"- `{OUT_DIR / 'REPORT.md'}`",
        f"- `{OUT_DIR / 'DONE.md'}`",
        "",
    ])
    (OUT_DIR / "REPORT.md").write_text("\n".join(report_lines), encoding="utf-8")

    done_lines = [
        "W3-11 DONE",
        "task=w3_11_player_scout",
        f"selftest={'PASS' if all_ok else 'FAIL'}",
        f"checks={n_pass}/{n_total}",
        f"base_date={FM27_BASE_DATE.isoformat()}",
        f"outputs=scripts/w3_11_player_scout.py,{OUT_DIR / 'selftest_result.json'},{OUT_DIR / 'REPORT.md'},{OUT_DIR / 'DONE.md'}",
    ]
    (OUT_DIR / "DONE.md").write_text("\n".join(done_lines) + "\n", encoding="utf-8")

    return 0 if all_ok else 1


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="FM27 球探卡与妖人筛选器（基于 ext1 / w1_04 / w3_03 已验收模块）")
    parser.add_argument("--selftest", action="store_true", help="运行全部子命令实测并写出 selftest 产物")
    sub = parser.add_subparsers(dest="command")

    p_scout = sub.add_parser("scout", help="按 UID 或姓名查看完整球探卡")
    p_scout.add_argument("uid_or_name", help="球员 UID（如 28049320 哈兰德）或英文姓名子串")
    p_scout.add_argument("--json", action="store_true", help="同时输出 JSON 明细")

    p_wk = sub.add_parser("wonderkids", help="妖人筛选（年龄 + PA）")
    p_wk.add_argument("--max-age", type=int, default=21, help="最大年龄（默认 21，基准 2026-07-01）")
    p_wk.add_argument("--min-pa", type=int, default=150, help="最小 PA（默认 150）")
    p_wk.add_argument("--limit", type=int, default=20, help="返回条数（默认 20）")
    p_wk.add_argument("--export-csv", metavar="PATH", help="导出 UTF-8-SIG CSV")

    p_tm = sub.add_parser("top-managers", help="顶级教练筛选")
    p_tm.add_argument("--limit", type=int, default=20, help="返回条数（默认 20）")
    p_tm.add_argument("--export-csv", metavar="PATH", help="导出 UTF-8-SIG CSV")

    p_search = sub.add_parser("search", help="姓名模糊检索")
    p_search.add_argument("keyword", help="姓名子串（不区分大小写）")
    p_search.add_argument("--type", choices=["all", "player", "non_player"], default="all", help="人物类型过滤")
    p_search.add_argument("--limit", type=int, default=20, help="返回条数（默认 20）")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.selftest:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        basic_index = load_basic_index()
        raw = load_people_payload()
        ord_index = load_or_build_ordinal_index(raw)
        pools = load_name_pools()
        return selftest(basic_index, raw, ord_index, pools)

    if args.command is None:
        parser.print_help()
        return 0

    # 非 selftest 模式：按需加载
    basic_index = load_basic_index()
    raw = load_people_payload()
    ord_index = load_or_build_ordinal_index(raw)
    pools = load_name_pools()

    if args.command == "scout":
        return cmd_scout(args, basic_index, raw, ord_index, pools)
    if args.command == "wonderkids":
        return cmd_wonderkids(args, basic_index, raw, ord_index, pools)
    if args.command == "top-managers":
        return cmd_top_managers(args, basic_index, raw, ord_index, pools)
    if args.command == "search":
        return cmd_search(args, basic_index, raw, ord_index, pools)

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())