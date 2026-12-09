#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w4_14: 把末尾那批 COPY 记录移到前面（各自属性记录之前）。

FM 按记录顺序处理：COPY(以s1mple为模板新建) 必须在该球员属性记录之前，
否则属性会被模板值覆盖（表现为新球员名字变成 s1mple）。
"""
import argparse
import re
from pathlib import Path

COPY_PROP = "1129271385"
NORMAL_TARGETS = {
    2010750338181939054, 2114846262239215471, 1373841713643437936,
    2153282865168957297, 677897573915475826, 2448035170634481523,
    2789470360403492724, 453691862928375669,
}
ANCHOR = 453691862928375669  # 第8条正常COPY，作为插入锚点


def find_copy_blocks(lines):
    """找所有外层 COPY 变更记录块 -> (start,end,target_uid)。块是 2-tab 的 <record>。"""
    out = []
    i = 0
    while i < len(lines):
        if lines[i].startswith('\t\t<record>') and not lines[i].startswith('\t\t<record id='):
            # 往外找这个块的结束：第一个 \t\t</record>
            j = i + 1
            while j < len(lines) and not lines[j].startswith('\t\t</record>'):
                j += 1
            if j < len(lines):
                blk = "".join(lines[i:j + 1])
                if f'value="{COPY_PROP}"' in blk:
                    m = re.search(r'\t{4}<large id="db_unique_id" value="(\d+)"\s*/>', blk)
                    if m:
                        out.append((i, j, int(m.group(1))))
                i = j + 1
                continue
        i += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    a = ap.parse_args()

    lines = Path(a.inp).read_text(encoding="utf-8").splitlines(keepends=True)
    copies = find_copy_blocks(lines)
    print(f"COPY 块 {len(copies)} 个")

    cmap = {u: (s, e) for s, e, u in copies}
    move = {u: (s, e) for s, e, u in copies if u not in NORMAL_TARGETS}
    print(f"需移动 {len(move)} 个")

    anchor_end = cmap[ANCHOR][1]

    # 保存要移动的文本
    moved = {u: lines[s:e + 1] for u, (s, e) in move.items()}

    # 从后往前删
    for u, (s, e) in sorted(move.items(), key=lambda kv: kv[1][0], reverse=True):
        del lines[s:e + 1]
        if s < anchor_end:
            anchor_end -= (e - s + 1)

    # 在锚点后插入（按低32位升序）
    ins = []
    for u in sorted(moved, key=lambda x: x & 0xFFFFFFFF):
        ins.extend(moved[u])
    lines[anchor_end + 1:anchor_end + 1] = ins

    Path(a.out).write_text("".join(lines), encoding="utf-8")
    print(f"输出: {a.out}, 插入在 line {anchor_end + 2}")


if __name__ == "__main__":
    main()
