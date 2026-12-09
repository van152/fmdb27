#!/usr/bin/env python3
"""Inventory FM24 staff job codes and current assignments (read-only)."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = ROOT / "scratch" / "task_ticket_probe"
XML = Path(r"<home>/Documents/Sports Interactive\Football Manager 2024\editor data\世界0.3.7.xml")

enums = ET.parse(SCRATCH / "extracted" / "enums.xml").getroot()
named_node = enums.find("./record[@id='ftjn']/list[@id='enum_values']")
NAMES: dict[str, str] = {}
for x in named_node:
    tr = x.find("./translation[@id='name']")
    if tr is not None:
        NAMES[x.get("enum")] = re.sub(r"\[.*", "", tr.get("value")).strip()

master = json.loads((ROOT / "evidence/fm24/reports/editor_schema/master.json").read_text(encoding="utf-8"))
MDBJ = [v["enum"] for v in master["enums"]["mdbj"]["values"]]
MDJZ = [v["enum"] for v in master["enums"]["mdjz"]["values"]]

root = ET.parse(XML).getroot()
dc = root.find('./list[@id="db_changes"]')


def new_values(prop_hash: str) -> set[str]:
    return {
        e.get("value")
        for rec in dc
        if (q := rec.find('./unsigned[@id="property"]')) is not None and q.get("value") == prop_hash
        if (e := rec.find('./integer[@id="new_value"]')) is not None
    }


PCJO = new_values("1346587215")
PSJO = new_values("1347635791")
USED = PCJO | PSJO

out: list[str] = []
a = out.append
a("# FM24 职员职位候选清单\n")
a("## 口径\n")
a("- **游戏内职责岗位**：编辑器 `enums.xml` 的 `ftjn`，共 32 个有名称的岗位，注释写明「responsibility jobs uses MDB_JOBs only」。")
a("- **编辑器完整职位码表**：`master.json` 的 `mdbj`，共 177 个码；`mdjz`（Secondary Job）是同一套码再加 `0`（无）。")
a("- **当前文件实际使用**：`db_changes` 里 `PCJO`（主职）17 种、`PSJO`（副职）15 种，合计 32 种。")
a("")
a(f"- 当前主职码：{', '.join(sorted(PCJO, key=int))}")
a(f"- 当前副职码：{', '.join(sorted(PSJO, key=int))}")
a("")
a("## 1. 游戏内 32 个有名称的岗位\n")
a("| 码 | 岗位 | 当前状态 |")
a("|---:|---|---|")
for code in sorted(NAMES, key=int):
    if code in PCJO and code in PSJO:
        state = "主+副"
    elif code in PCJO:
        state = "主职"
    elif code in PSJO:
        state = "副职"
    else:
        state = "**未使用**"
    a(f"| {code} | {NAMES[code]} | {state} |")
a("")
named_used = [c for c in USED if c in NAMES]
unnamed_used = [c for c in USED if c not in NAMES]
a(f"当前 32 个已用码中，只有 {len(named_used)} 个落在游戏内 32 岗位内；其余 {len(unnamed_used)} 个是另一套码。\n")
a("## 2. 当前已用、但游戏内 32 岗位里没有名字的码\n")
a("| 码 | 出现在 |")
a("|---:|---|")
for code in sorted(unnamed_used, key=int):
    where = "主职" if code in PCJO else "副职"
    a(f"| {code} | {where} |")
a("")
a("## 3. 编辑器完整码表覆盖情况\n")
a(f"- `mdbj` 共 {len(MDBJ)} 码；其中有名字的 32 个；当前使用 32 个。")
a(f"- 尚未在任何主/副职中出现的码：{len(set(MDBJ) - USED)} 个。")
a("- 这些码在 `master.json` 里 `name` 为 null，名字来自运行时属性 `PROP_MDB_JOBS`，暂未从随游戏资源中解出。")
a("")
a("码表全文（逗号分隔）：")
a(", ".join(MDBJ))
a("")

path = SCRATCH / "job_candidates.md"
path.write_text("\n".join(out), encoding="utf-8")
print(f"wrote {path}")
print(f"named={len(NAMES)} mdbj={len(MDBJ)} used={len(USED)} named_used={len(named_used)} unnamed_used={len(unnamed_used)}")
