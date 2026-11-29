#!/usr/bin/env python3
"""清理 FM27 世界 XML 里的脏记录(同一实体同一字段残留多条历史值)。

背景:这份 XML 是变更日志格式,每次改属性都追加一条(带 odvl 旧值)。
同一个人被反复改动后就会留下 90→80→70→60 这样的链条,最终状态虽然对,
但文件里堆着无用历史。

清理规则:
  * 只处理**标量型**字段(string / integer / boolean / date / real / null),
    这类字段一个实体只应有一条 —— 保留最后一条(最终生效值)。
  * 保留的那条把 odvl 回填成**整条链最初那条**的 odvl,
    即"从资料库初值直接改到最终值",语义更干净。
  * record 型(嵌套对象)一律不动:那是列表字段,多条是正常的
    (例如 586 条赛事挂钩、8 条关系引用)。

用法:
  py -V:3.12 -B w4_09_dedupe_changes.py --in a.xml --out b.xml [--apply]
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

SCALAR_TAGS = {'string', 'integer', 'boolean', 'date', 'real', 'null'}
RE_TT = re.compile(r'<integer id="database_table_type" value="(\d+)"\s*/>')
RE_UID = re.compile(r'<large id="db_unique_id" value="(\d+)"\s*/>')
RE_PROP = re.compile(r'<unsigned id="property" value="(\d+)"\s*/>')
RE_NV = re.compile(r'<(\w+) id="new_value"(.*?)/>')
RE_ODVL = re.compile(r'^(\s*)<(\w+) id="odvl"(.*?)/>\s*$')


def split_blocks(lines: list[str]) -> list[tuple[int, int]]:
    blocks, stack = [], []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith('<record') and not s.endswith('/>'):
            stack.append(i)
        elif s == '</record>' and stack:
            blocks.append((stack.pop(), i))
    return sorted(blocks)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='src', type=Path, required=True)
    ap.add_argument('--out', dest='dst', type=Path, required=True)
    ap.add_argument('--apply', action='store_true', help='真正写出(默认只报告)')
    args = ap.parse_args()

    lines = args.src.read_text(encoding='utf-8').splitlines(keepends=True)
    blocks = split_blocks(lines)

    groups: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    meta: dict[int, tuple[int, int, int, str]] = {}
    for bi, (a, b) in enumerate(blocks):
        indent = len(lines[a]) - len(lines[a].lstrip('\t'))
        # 只看**直接子行**(比 record 开标签深一层),避免把子孙节点的字段算进来
        direct = [ln for ln in lines[a + 1:b + 1]
                  if len(ln) - len(ln.lstrip('\t')) == indent + 1]
        txt = ''.join(direct)
        m_tt, m_uid, m_prop = RE_TT.search(txt), RE_UID.search(txt), RE_PROP.search(txt)
        if not (m_tt and m_uid and m_prop):
            continue
        m_nv = RE_NV.search(txt)
        if not m_nv:
            continue
        key = (int(m_tt.group(1)), int(m_uid.group(1)), int(m_prop.group(1)))
        groups[key].append(bi)
        meta[bi] = (*key, m_nv.group(1))

    drop: set[int] = set()
    patch: dict[int, list[str]] = {}
    report = []

    for key, bis in groups.items():
        if len(bis) < 2:
            continue
        if {meta[bi][3] for bi in bis} - SCALAR_TAGS:
            continue
        first, last = bis[0], bis[-1]
        for bi in bis[:-1]:
            drop.add(bi)

        # odvl 回填:把最后一条的旧值换成整条链最初的旧值
        fa, fb = blocks[first]
        la, lb = blocks[last]
        findent = len(lines[fa]) - len(lines[fa].lstrip('\t'))
        first_odvl = None
        for ln in lines[fa + 1:fb + 1]:
            if len(ln) - len(ln.lstrip('\t')) == findent + 1 and RE_ODVL.match(ln):
                first_odvl = ln
                break
        new_blk = list(lines[la:lb + 1])
        if first_odvl:
            for k, ln in enumerate(new_blk):
                if RE_ODVL.match(ln):
                    new_blk[k] = first_odvl
                    break
        patch[last] = new_blk

        def val(bi):
            a2, b2 = blocks[bi]
            ind = len(lines[a2]) - len(lines[a2].lstrip('\t'))
            for ln in lines[a2 + 1:b2 + 1]:
                if len(ln) - len(ln.lstrip('\t')) != ind + 1:
                    continue
                m = RE_NV.search(ln)
                if m:
                    v = re.search(r'value="([^"]*)"', m.group(2))
                    return v.group(1) if v else '<日期>'
            return '?'
        report.append((key, [val(bi) for bi in bis]))

    print(f'记录块 {len(blocks)} 个 / 变更记录 {sum(len(v) for v in groups.values())} 条')
    print(f'标量型重复组 {len(report)} 个,删除 {len(drop)} 条:')
    for (tt, uid, prop), vals in report:
        print(f'  tt={tt} uid={uid} prop={prop}  {len(vals)}条 {vals} -> 保留 {vals[-1]}')

    if not args.apply:
        print('\n(未加 --apply,没有写文件)')
        return 0

    events = []
    for bi, (a, b) in enumerate(blocks):
        if bi in drop:
            events.append((a, b, 'drop', None))
        elif bi in patch:
            events.append((a, b, 'patch', patch[bi]))
    events.sort()

    out: list[str] = []
    pos = 0
    for a, b, kind, payload in events:
        if a < pos:            # 理论上不会发生(要删的块互不嵌套)
            continue
        out.extend(lines[pos:a])
        pos = b + 1
        if kind == 'patch':
            out.extend(payload)
    out.extend(lines[pos:])

    args.dst.parent.mkdir(parents=True, exist_ok=True)
    args.dst.write_text(''.join(out), encoding='utf-8')
    print(f'\n写入 {args.dst} ({args.dst.stat().st_size:,} B)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
