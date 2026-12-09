#!/usr/bin/env python3
"""Build 世界v1.2(原版): revert the China-in-Europe experiment to an all-Asia setup.

Only deletes db_changes records; every other byte of the source XML is preserved.
"""
from __future__ import annotations

import collections
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SRC = Path(r"Y:\oak_\Documents\Sports Interactive\Football Manager 27\editor data\世界v1.1.xml")
DST = Path(r"Y:\oak_\Documents\Sports Interactive\Football Manager 27\editor data\世界v1.2(原版).xml")
DB = Path(r"<fm27-db>/scratch/w2_03_warehouse/out/fm27_warehouse.sqlite")


def s4(v: int) -> str:
    v &= 0xFFFFFFFF
    return bytes([(v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255]).decode("latin1")


def main() -> int:
    conn = sqlite3.connect(DB)
    comp_names = {k: t for k, t in conn.execute(
        "select row_key,text from lang_zh_cn where table_type=25 and slot='s0'")}

    raw = SRC.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8-sig")
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in text.split("\n")]

    start = next(i for i, ln in enumerate(lines) if ln == '\t<list id="db_changes">')
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == "\t</list>")

    blocks = []
    i = start + 1
    while i < end:
        if lines[i] == "\t\t<record>":
            j = i + 1
            while lines[j] != "\t\t</record>":
                j += 1
            blocks.append((i, j + 1))
            i = j + 1
        else:
            i += 1

    def field(block, tag, ident):
        for ln in lines[block[0]:block[1]]:
            s = ln.strip()
            if s.startswith(f'<{tag} id="{ident}"'):
                for part in s.split():
                    if part.startswith("value="):
                        return part.split('"')[1]
        return None

    drop = []
    reasons = collections.Counter()
    kept = 0
    for b in blocks:
        prop = field(b, "unsigned", "property")
        prop = s4(int(prop)) if prop else ""
        uid = int(field(b, "large", "db_unique_id") or 0)
        hi = uid >> 32

        reason = None
        if prop == "ccti":
            nv = None
            for ln in lines[b[0]:b[1]]:
                if '<integer id="DBID"' in ln:
                    nv = ln.split('"')[3]
            if nv == "3":
                reason = f"ccti→欧洲 ({comp_names.get(hi, hi)})"
        elif prop == "Ncti":
            reason = f"Ncti 国家 {hi} 大洲"
        elif prop == "Nrgi" and hi == 110:
            reason = "Nrgi 中国地区 东亚→东北欧"
        elif prop == "crgt":
            reason = f"crgt 国家队/洲际名单重写 ({comp_names.get(hi, hi)})"
        elif prop == "DELE":
            # 撤销唯一一条赛事删除：删除会让赛事序号整体错位，而奖项是按序号挂赛事的
            reason = f"DELE 撤销赛事删除 ({comp_names.get(hi, hi)})"

        if reason:
            drop.append((b, reason))
            reasons[reason.split(" (")[0]] += 1
        else:
            kept += 1

    drop_lines = set()
    for b, _ in drop:
        drop_lines.update(range(b[0], b[1]))

    out = [ln for idx, ln in enumerate(lines) if idx not in drop_lines]
    text = ("\r\n" if crlf else "\n").join(out)
    text = text.replace(
        'value="世界 FM27 Step2: Step1 assets + 14 advanced rules (PLgn=male) + China-in-Europe"',
        'value="世界 v1.2 原版: 全部亚洲（俱乐部+国家队），撤销 China-in-Europe 实验"')
    DST.write_bytes(text.encode("utf-8-sig" if bom else "utf-8"))

    print(f"源记录 {len(blocks)} 条，删除 {len(drop)} 条，保留 {kept} 条")
    for k, v in reasons.most_common():
        print(f"  - {k}: {v}")
    print(f"写出 {DST} ({DST.stat().st_size} bytes)")

    root = ET.parse(DST).getroot()
    ch = root.find("list[@id='db_changes']")
    files = root.find("list[@id='files']")
    print(f"回读校验: db_changes={len(ch)}  files={len(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
