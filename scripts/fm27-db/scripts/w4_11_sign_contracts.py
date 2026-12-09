#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w4_11: 给自建球员挂合同 + 改球场城市（变更日志式 XML，追加记录，不改原行）。

字段码 = 4CC 的大端 ASCII 值（已由 w4 前期验证：PMsq=1347253105 等）。

合同字段（table_type=1 person）:
  Pcti  1348695145  当前俱乐部引用  <record><large id="Ttea" value=俱乐部uid/><integer id="DBID"/></record>
  Pcwg  1348695911  周薪 (integer)
  Ploy  1349283705  忠诚奖金 (integer, 单位=千欧/年? s1mple=20)
  Pcex  1348691320  合同到期 <date day month year time/>
  Pcsd  1348694884  签约日期 <date day month year time/>

球场城市（table_type=21 stadium）:
  Scti  1399026793  <record><large id="city" value=城市uid/><integer id="DBID"/></record>
"""
import argparse
import random
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = 3569
IND = "\t\t"


def c2i(s: str) -> int:
    return int.from_bytes(s.encode("ascii"), "big")


P_FNA = c2i("Pfna")      # 1348890209 名字
P_CTI = c2i("Pcti")      # 1348695145 俱乐部
P_CWG = c2i("Pcwg")      # 1348695911 周薪
P_PLOY = c2i("Ploy")     # 1349283705 忠诚奖金
P_CEX = c2i("Pcex")      # 1348691320 到期
P_CSD = c2i("Pcsd")      # 1348694884 签约日
S_SCTI = c2i("Scti")     # 1399026793 球场城市

CLUB_UID = 8595303414790399722   # 西北体育（原 MongolZ）
CLUB_DBID = 2000339433           # s1mple Pcti 里现成的 DBID
CITY_URUMQI = 5620168            # 乌鲁木齐
STADIUM_UID = 99564054978345211  # 西北体育主场


def collect_names(path: Path) -> dict[str, int]:
    """从变更日志里取每个人最后的 Pfna 名字 -> uid。"""
    root = ET.parse(path).getroot()
    out: dict[str, int] = {}
    for rec in root.iter("record"):
        d = {ch.get("id"): ch for ch in rec}
        tt = d.get("database_table_type")
        ue = d.get("db_unique_id")
        pe = d.get("property")
        nv = d.get("new_value")
        if tt is None or ue is None or pe is None or nv is None:
            continue
        if tt.get("value") != "1":
            continue
        if pe.get("value") != str(P_FNA):
            continue
        v = nv.get("value")
        if v:
            out[v] = int(ue.get("value"))
    return out


def rec_int(uid: int, prop: int, value: int, rng: random.Random) -> str:
    return (
        f"{IND}<record>\n"
        f"{IND}\t<integer id=\"database_table_type\" value=\"1\" />\n"
        f"{IND}\t<large id=\"db_unique_id\" value=\"{uid}\" />\n"
        f"{IND}\t<unsigned id=\"property\" value=\"{prop}\" />\n"
        f"{IND}\t<integer id=\"new_value\" value=\"{value}\" />\n"
        f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
        f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
        f"{IND}</record>\n"
    )


def rec_date(uid: int, prop: int, day: int, month: int, year: int, rng: random.Random) -> str:
    return (
        f"{IND}<record>\n"
        f"{IND}\t<integer id=\"database_table_type\" value=\"1\" />\n"
        f"{IND}\t<large id=\"db_unique_id\" value=\"{uid}\" />\n"
        f"{IND}\t<unsigned id=\"property\" value=\"{prop}\" />\n"
        f"{IND}\t<date id=\"new_value\" day=\"{day}\" month=\"{month}\" year=\"{year}\" time=\"0\" />\n"
        f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
        f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
        f"{IND}</record>\n"
    )


def rec_club(uid: int, rng: random.Random) -> str:
    return (
        f"{IND}<record>\n"
        f"{IND}\t<integer id=\"database_table_type\" value=\"1\" />\n"
        f"{IND}\t<large id=\"db_unique_id\" value=\"{uid}\" />\n"
        f"{IND}\t<unsigned id=\"property\" value=\"{P_CTI}\" />\n"
        f"{IND}\t<record id=\"new_value\">\n"
        f"{IND}\t\t<unsigned id=\"id\" value=\"1853322860\" />\n"
        f"{IND}\t\t<large id=\"Ttea\" value=\"{CLUB_UID}\" />\n"
        f"{IND}\t\t<integer id=\"DBID\" value=\"{CLUB_DBID}\" />\n"
        f"{IND}\t</record>\n"
        f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
        f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
        f"{IND}</record>\n"
    )


def rec_stadium_city(rng: random.Random) -> str:
    return (
        f"{IND}<record>\n"
        f"{IND}\t<integer id=\"database_table_type\" value=\"21\" />\n"
        f"{IND}\t<large id=\"db_unique_id\" value=\"{STADIUM_UID}\" />\n"
        f"{IND}\t<unsigned id=\"property\" value=\"{S_SCTI}\" />\n"
        f"{IND}\t<record id=\"new_value\">\n"
        f"{IND}\t\t<unsigned id=\"id\" value=\"1853322860\" />\n"
        f"{IND}\t\t<large id=\"city\" value=\"{CITY_URUMQI}\" />\n"
        f"{IND}\t\t<integer id=\"DBID\" value=\"1023947\" />\n"
        f"{IND}\t</record>\n"
        f"{IND}\t<integer id=\"version\" value=\"{VERSION}\" />\n"
        f"{IND}\t<integer id=\"db_random_id\" value=\"{rng.randrange(1, 2**31)}\" />\n"
        f"{IND}</record>\n"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    a = ap.parse_args()

    names = collect_names(Path(a.inp))
    people = [
        "Yatoro", "Collapse", "caps", "Saksa", "Dukalis",
        "s1mple", "dev1ce", "zywoo", "ropz", "maj3r", "showmaker",
        "DANKING", "玩机器", "xiaohu", "259", "niko", "jame", "gla1ve",
    ]
    missing = [n for n in people if n not in names]
    if missing:
        raise SystemExit(f"找不到这些球员: {missing}")

    rng = random.Random(20261129)
    txt = Path(a.inp).read_text(encoding="utf-8")

    # 在最后一个 </list></record> 之前插入
    close = txt.rfind("\t</list>\n</record>")
    if close < 0:
        raise SystemExit("找不到收尾的 </list></record>")

    add: list[str] = []
    for n in people:
        uid = names[n]
        add.append(rec_club(uid, rng))          # 俱乐部
        add.append(rec_int(uid, P_CWG, 100, rng))     # 周薪 100
        add.append(rec_int(uid, P_PLOY, 20, rng))     # 忠诚 2万/年 * 5 = 10万
        add.append(rec_date(uid, P_CSD, 1, 7, 2026, rng))   # 签约 2026-07-01
        add.append(rec_date(uid, P_CEX, 30, 6, 2031, rng))  # 到期 2031-06-30 (5年)
    add.append(rec_stadium_city(rng))           # 球场城市 -> 乌鲁木齐

    new_txt = txt[:close] + "".join(add) + txt[close:]
    Path(a.out).write_text(new_txt, encoding="utf-8")

    print(f"输出: {a.out}")
    print(f"球员: {len(people)} 人 x 5 条 = {len(people)*5} 条合同记录")
    print("球场城市: 乌鲁木齐")
    print("新增行数:", new_txt.count("\n") - txt.count("\n"))


if __name__ == "__main__":
    main()
