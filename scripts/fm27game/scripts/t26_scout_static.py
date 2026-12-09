#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-02 静态分析: 球探/星级/声望 RTTI+vtable+字符串+RVA 定位（只读 mmap）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit  # noqa: E402

WORK = Path(r"<fm27game>/tracks/t26_scouting_stars_reputation/out/work")
RTTI = Path(r"<fm27game>/runtime/live_t25/rtti_all.txt")

CLASSES = [
    "SCOUT_MANAGER", "SHORTLIST_MANAGER", "SCOUT_ASSIGNMENT_ENTRY",
    "SCOUT_REPORT_ROUNDUP_ITEM", "GAME_SCOUTED_PERSON", "GAME_SCOUTED_PERSON_TAG",
    "EXTERN_SCOUTED_PERSON@db", "EXTERN_SCOUTED_PERSON_TAG@db", "SCOUTED_TEAM_INFO@db",
    "ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS", "PLAYER_GOOD_FORM_REPUTATION_NEWS",
    "CLUB_REPUTATION_FILTER_RULE", "PERSON_REPUTATION_FILTER_RULE",
    "LEAGUE_REPUTATION_POSITION_NEWS", "SET_MANAGER_REPUTATIONS_RULE",
]

# 关键词字符串（大小写不敏感），用于在 .rdata 中找内嵌调试/枚举字符串
KEYWORDS = [
    "scout_knowledge", "scouting_knowledge", "knowledge", "judging_player_ability",
    "judging_potential_ability", "current_ability", "potential_ability",
    "star_rating", "star", "recommendation", "reputation", "home_reputation",
    "current_reputation", "world_reputation", "world_rep", "home_rep",
    "attribute_masking", "masked", "scout_report", "scouted", "shortlist",
    "recruitment_focus", "player_rating", "ability_star", "pot_star",
]


def full_names():
    return RTTI.read_text(encoding="utf-8").splitlines()


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    tk = PluginToolkit()
    names = full_names()
    out = {"classes": {}, "strings": {}, "class_index": {}}

    # 1. 解析核心类 vtable
    for cname in CLASSES:
        # 精确匹配名（含 @db 等），构造 mangled
        cands = [n for n in names if n.strip(".?AU") .startswith(cname) or cname in n]
        # 优先 .?AV<title>@@ 形式且不带 $ 模板
        exact = []
        for n in names:
            core = n[4:] if n.startswith(".?AV") else n[3:]
            if core.startswith(cname) and "$" not in core[:len(cname)+4]:
                exact.append(n)
        if not exact:
            exact = [n for n in names if cname in n and "$" not in n][:4]
        record = {"candidates": exact[:6], "vtables": []}
        best = None
        for mangled in exact:
            if mangled.startswith(".?AU"):  # 跳过 union
                continue
            td, vts = tk.resolve_vtable(mangled, max_vfuncs=48)
            if vts:
                best = (mangled, td, vts)
                break
        if best:
            mangled, td, vts = best
            record["mangled"] = mangled
            record["td_rva"] = td
            record["vtables"] = vts
            for v in vts:
                out["class_index"][v["vt_rva"]] = cname
        out["classes"][cname] = record
        print(f"[vt] {cname:40s} td={record.get('td_rva')} vtables={len(record['vtables'])}")

    # 2. 关键词字符串定位（限定数据段，收集 printable run）
    for kw in KEYWORDS:
        pat = re.compile(re.escape(kw).encode("latin1"), re.IGNORECASE)
        hits = []
        for s in tk.secs:
            if s["rsz"] == 0:
                continue
            buf = tk.mm[s["rp"]:s["rp"] + s["rsz"]]
            for m in pat.finditer(buf):
                pos = m.start()
                # 提取周围 printable 字符串 run
                a = pos
                while a > 0 and 32 <= buf[a-1] < 127:
                    a -= 1
                b = pos
                while b < len(buf) and 32 <= buf[b] < 127:
                    b += 1
                text = buf[a:b].decode("ascii", errors="replace")
                rva = tk.off2rva(s["rp"] + a)
                if rva is not None and len(text) <= 160:
                    hits.append({"rva": hex(rva), "text": text})
                if len(hits) >= 60:
                    break
            if len(hits) >= 60:
                break
        # 去重
        seen = set()
        uniq = []
        for h in hits:
            if h["text"] not in seen:
                seen.add(h["text"])
                uniq.append(h)
        out["strings"][kw] = uniq[:40]
        print(f"[str] {kw:32s} -> {len(uniq)}")

    (WORK / "scout_static.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    tk.close()
    print("WROTE", WORK / "scout_static.json")


if __name__ == "__main__":
    main()
