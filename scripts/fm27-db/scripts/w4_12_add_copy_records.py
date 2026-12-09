#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w4_12: 给缺 COPY 标记的自建球员补 COPY 记录，让 FM 编辑器能创建/显示他们。

FM 变更日志里，新建球员必须有一条 COPY 记录：
  挂在模板人物(s1mple)身上，new_value.db_unique_id = 新球员uid。
没有这条，属性记录虽在但编辑器不会创建实体 -> 游戏里看不到。

用法:
  py -V:3.12 -B scripts/w4_12_add_copy_records.py --in v6.xml --out v7.xml
"""
import argparse
import random
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = 3754
IND = "\t\t"
TEMPLATE_UID = 744089131685298029   # s1mple（COPY 挂在它身上）
COPY_PROP = 1129271385
PFNA = int.from_bytes(b"Pfna", "big")

# 缺 COPY 的 9 人（名字 -> uid，由脚本从文件反查，这里只列名字）
MISSING = ["Yatoro", "Collapse", "caps", "Saksa", "Dukalis",
           "DANKING", "玩机器", "xiaohu", "259"]


def collect_names(path: Path) -> dict[str, int]:
    root = ET.parse(path).getroot()
    out = {}
    for rec in root.iter("record"):
        d = {ch.get("id"): ch for ch in rec}
        te = d.get("database_table_type")
        ue = d.get("db_unique_id")
        pe = d.get("property")
        nv = d.get("new_value")
        if te is None or ue is None or pe is None or nv is None:
            continue
        if te.get("value") != "1" or pe.get("value") != str(PFNA):
            continue
        v = nv.get("value")
        if v:
            out[v] = int(ue.get("value"))
    return out


def existing_copy_targets(path: Path) -> set[int]:
    root = ET.parse(path).getroot()
    out = set()
    for rec in root.iter("record"):
        d = {ch.get("id"): ch for ch in rec}
        te = d.get("database_table_type")
        pe = d.get("property")
        nv = d.get("new_value")
        if te is None or pe is None or nv is None:
            continue
        if te.get("value") != "1" or pe.get("value") != str(COPY_PROP):
            continue
        for x in nv:
            if x.get("id") == "db_unique_id":
                out.add(int(x.get("value")))
    return out


def rec_copy(uid: int, rng: random.Random) -> str:
    return (
        f"{IND}<record>\n"
        f"{IND}\t<integer id=\"database_table_type\" value=\"1\" />\n"
        f"{IND}\t<large id=\"db_unique_id\" value=\"{TEMPLATE_UID}\" />\n"
        f"{IND}\t<unsigned id=\"property\" value=\"{COPY_PROP}\" />\n"
        f"{IND}\t<record id=\"new_value\">\n"
        f"{IND}\t\t<unsigned id=\"id\" value=\"1853322860\" />\n"
        f"{IND}\t\t<integer id=\"database_table_type\" value=\"1\" />\n"
        f"{IND}\t\t<integer id=\"dcty\" value=\"2\" />\n"
        f"{IND}\t\t<large id=\"db_unique_id\" value=\"{uid}\" />\n"
        f"{IND}\t</record>\n"
        f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
        f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
        f"{IND}\t<boolean id=\"is_client_field\" value=\"true\" />\n"
        f"{IND}\t<integer id=\"DBCI\" value=\"{rng.randrange(100000, 999999)}\" />\n"
        f"{IND}</record>\n"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    a = ap.parse_args()

    names = collect_names(Path(a.inp))
    have = existing_copy_targets(Path(a.inp))
    rng = random.Random(20261129)

    txt = Path(a.inp).read_text(encoding="utf-8")
    close = txt.rfind("\t</list>\n</record>")
    if close < 0:
        raise SystemExit("找不到收尾标签")

    add = []
    skip = []
    for n in MISSING:
        uid = names.get(n)
        if uid is None:
            raise SystemExit(f"找不到球员 {n}")
        if uid in have:
            skip.append(n)
            continue
        add.append(rec_copy(uid, rng))

    new_txt = txt[:close] + "".join(add) + txt[close:]
    Path(a.out).write_text(new_txt, encoding="utf-8")

    print(f"输出: {a.out}")
    print(f"新增 COPY 记录: {len(add)}")
    for n in MISSING:
        print(f"  {n:10s} uid={names[n]} {'已存在,跳过' if n in skip else '已补'}")
    print("新增行数:", new_txt.count("\n") - txt.count("\n"))


if __name__ == "__main__":
    main()
