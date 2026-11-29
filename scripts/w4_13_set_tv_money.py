#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w4_13: 统一设置赛事规则里的电视转播费(initial_tv_money)。精确文本处理。"""
import argparse
import re
from pathlib import Path
from collections import Counter

T1, T2, T3, T4 = 5000, 3000, 2000, 1000

# 规则块首个 competition uid -> 金额
BLOCK_AMOUNT = {
    "563181881786422": T1, "562344363163507": T2, "562348658130804": T2,
    "4307302443076984": T1, "4307306738044281": T1, "8602819504478525136": T1,
    "8602819508773492434": T1, "583862149321477": T3, "4303389727869417": T3,
    "8590218173510751722": T3, "5628191": T3, "821952632447485007": T3,
    "100330096755503537": T1,
}
DEFAULT_AMOUNT = T3


def amount_for(block_text: str) -> int:
    uids = re.findall(r'<large id="competition" value="(\d+)"', block_text)
    uids += re.findall(r'<integer id="competition" value="(\d+)"', block_text)
    for u in uids:
        if u in BLOCK_AMOUNT:
            return BLOCK_AMOUNT[u]
    return DEFAULT_AMOUNT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    a = ap.parse_args()

    lines = Path(a.inp).read_text(encoding="utf-8").splitlines(keepends=True)

    # 找 files list 与 rule_group 的位置
    fs = next(i for i, l in enumerate(lines) if '<list id="files">' in l)
    rg = next(i for i, l in enumerate(lines) if 'id="rule_group"' in l)

    # 切 files 下缩进2的 record 块
    blocks = []
    stack = []
    for i in range(fs + 1, rg):
        ln = lines[i]
        stripped = ln.lstrip('\t')
        ind = len(ln) - len(stripped)
        if stripped.startswith('<record') and not stripped.rstrip().endswith('/>'):
            if ind == 2:
                stack.append(i)
        elif stripped.startswith('</record>') and ind == 2:
            if stack:
                st = stack.pop()
                if not stack:
                    blocks.append((st, i))
    print(f"files 顶层规则块 {len(blocks)} 个")

    changes = []
    for (bs, be) in reversed(blocks):
        blk = "".join(lines[bs:be + 1])
        if not re.search(r'<string id="file_type" value="(comp|parent_comp)"', blk):
            continue
        amt = amount_for(blk)

        m_tv = re.search(r'([ \t]*<list id="initial_tv_money">)(.*?)([ \t]*</list>)', blk, re.S)
        if m_tv and re.search(r'<integer id="cash" value="\d+"', m_tv.group(2)):
            inner = m_tv.group(2)
            new_inner = re.sub(r'(<integer id="cash" value=")\d+("\s*/>)',
                               lambda m: m.group(1) + str(amt) + m.group(2), inner)
            new_blk = blk[:m_tv.start(2)] + new_inner + blk[m_tv.end(2):]
            lines[bs:be + 1] = new_blk.splitlines(keepends=True)
            changes.append((f"改cash-{amt}", 1))
            continue

        # 没有 list：优先在 gate_receipts 前插入；否则在块末 </record> 前插入
        m_gate = re.search(r'\n([ \t]*<list id="gate_receipts">)', blk)
        if m_gate:
            insert_pos = m_gate.start(1)
            indent = re.match(r'[ \t]*', m_gate.group(1)).group(0)
        else:
            m_end = re.search(r'\n([ \t]*)</record>\s*$', blk)
            if not m_end:
                changes.append(("无插入点跳过", 1))
                continue
            insert_pos = m_end.start(1)
            indent = m_end.group(1) + '\t'
        amt_line = ""
        ins = (
            f'{indent}<integer id="percentage_initial_tv_money" value="50" />\n'
            f'{indent}<list id="initial_tv_money">\n'
            f'{indent}\t<record>\n'
            f'{indent}\t\t<string id="type" value="all_teams" />\n'
            f'{indent}\t\t<integer id="cash" value="{amt}" />\n'
            f'{indent}\t</record>\n'
            f'{indent}</list>\n'
        )
        line_off = blk[:insert_pos].count('\n')
        insert_at = bs + line_off
        lines.insert(insert_at, ins)
        changes.append((f"补list-{amt}", 1))

    txt = "".join(lines)
    # rule_group 的 integer initial_tv_money
    new_txt, n = re.subn(r'(<integer id="initial_tv_money" value=")\d+("\s*/>)',
                         lambda m: m.group(1) + str(T1) + m.group(2), txt)
    print(f"rule_group integer 改动 {n} 处")
    Path(a.out).write_text(new_txt, encoding="utf-8")

    print(f"输出: {a.out}")
    print("改动统计:", dict(Counter(k for k, v in changes)))


if __name__ == "__main__":
    main()
