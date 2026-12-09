#!/usr/bin/env python3
"""FM27 世界 XML 脏记录全量一键清理。

这份 XML 是"变更日志"格式:每改一个属性追加一条记录,带 odvl(改前旧值)。
反复修改会在文件里堆积无用历史。本脚本一次跑完四类清理:

  A 标量型重复     同一实体同一字段有多条(string/integer/boolean/date/real/null),
                   保留最后一条(最终生效值),并把它的 odvl 回填成整条链最初的旧值。
  B 完全重复记录   同一实体同一字段、且除 db_random_id / DBCI 外内容完全一样的多条,
                   保留最后一条。列表型字段(内容不同)不受影响。
  C 空值字段       字符串型 new_value 为空且没有 odvl 的记录(只是"清空"动作的残留)。
                   默认只报告,加 --drop-empty 才删。
  D 悬空引用       引用里的 db_unique_id 在文件内无任何记录、且基础库也查不到。
                   默认只报告(需要 --warehouse 指定库),加 --drop-dangling 才删。

列表型字段(一个属性下挂多条、内容各不相同,如 586 条赛事挂钩、8 条关系引用)
一律不动。

用法:
  # 只看报告
  py -V:3.12 -B w4_10_clean_all.py --in a.xml
  # 真正清理
  py -V:3.12 -B w4_10_clean_all.py --in a.xml --out b.xml --apply
  # 连空值和悬空引用一起删
  ... --apply --drop-empty --warehouse scratch/w2_03_warehouse/out/fm27_warehouse.sqlite --drop-dangling
"""
from __future__ import annotations

import argparse
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

SCALAR = {'string', 'integer', 'boolean', 'date', 'real', 'null'}
RE_TT = re.compile(r'<integer id="database_table_type" value="(\d+)"\s*/>')
RE_UID = re.compile(r'<large id="db_unique_id" value="(\d+)"\s*/>')
RE_PROP = re.compile(r'<unsigned id="property" value="(\d+)"\s*/>')
RE_NV = re.compile(r'<(\w+) id="new_value"')
RE_ODVL = re.compile(r'^\s*<(\w+) id="odvl"')
RE_REF = re.compile(r'<large id="db_unique_id" value="(\d+)"\s*/>')


def split_blocks(lines):
    blocks, stack = [], []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith('<record') and not s.endswith('/>'):
            stack.append(i)
        elif s == '</record>' and stack:
            blocks.append((stack.pop(), i))
    return sorted(blocks)


def indent_of(ln):
    return len(ln) - len(ln.lstrip('\t'))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='src', type=Path, required=True)
    ap.add_argument('--out', dest='dst', type=Path)
    ap.add_argument('--apply', action='store_true', help='写出清理结果(否则只报告)')
    ap.add_argument('--drop-dup-records', action='store_true',
                    help='同时删除"内容完全一样"的列表型记录(有风险:列表里相同的行可能是真数据)')
    ap.add_argument('--drop-empty', action='store_true', help='同时删除空字符串字段')
    ap.add_argument('--drop-dangling', action='store_true', help='同时删除悬空引用记录')
    ap.add_argument('--warehouse', type=Path, help='基础库 sqlite,用于判定悬空引用')
    args = ap.parse_args()

    lines = args.src.read_text(encoding='utf-8').splitlines(keepends=True)
    blocks = split_blocks(lines)

    info = {}          # bi -> dict(key, tag, sig, ollines)
    groups = defaultdict(list)
    for bi, (a, b) in enumerate(blocks):
        ind = indent_of(lines[a])
        direct = [ln for ln in lines[a + 1:b + 1] if indent_of(ln) == ind + 1]
        txt = ''.join(direct)
        m_tt, m_uid, m_prop = RE_TT.search(txt), RE_UID.search(txt), RE_PROP.search(txt)
        if not (m_tt and m_uid and m_prop):
            continue
        m_nv = RE_NV.search(txt)
        if not m_nv:
            continue
        key = (int(m_tt.group(1)), int(m_uid.group(1)), int(m_prop.group(1)))
        nv_val = re.search(r'<(\w+) id="new_value"([^>]*)>', txt)
        val = None
        if nv_val:
            mv = re.search(r'value="([^"]*)"', nv_val.group(2))
            val = mv.group(1) if mv else None
        sig = ''.join(ln.strip() for ln in lines[a:b + 1]
                      if 'db_random_id' not in ln and 'DBCI' not in ln)
        info[bi] = {'key': key, 'tag': m_nv.group(1), 'sig': sig,
                    'has_odvl': any(RE_ODVL.match(ln) for ln in direct),
                    'val': val, 'a': a, 'b': b}
        groups[key].append(bi)

    drop: dict[int, str] = {}      # bi -> 原因
    patch: dict[int, list[str]] = {}
    stat = {'A': 0, 'B': 0, 'C': 0, 'D': 0}

    # A 标量重复 / B 完全重复
    for key, bis in groups.items():
        if len(bis) < 2:
            continue
        if {info[bi]['tag'] for bi in bis} <= SCALAR:
            first, last = bis[0], bis[-1]
            for bi in bis[:-1]:
                drop[bi] = 'A'
            stat['A'] += len(bis) - 1
            # odvl 回填成整条链最初的旧值
            fa, fb = blocks[first]
            find = indent_of(lines[fa])
            first_odvl = next((ln for ln in lines[fa + 1:fb + 1]
                               if indent_of(ln) == find + 1 and RE_ODVL.match(ln)), None)
            if first_odvl:
                la, lb = blocks[last]
                blk = list(lines[la:lb + 1])
                for k, ln in enumerate(blk):
                    if RE_ODVL.match(ln):
                        blk[k] = first_odvl
                        break
                patch[last] = blk
        else:
            by_sig = defaultdict(list)
            for bi in bis:
                by_sig[info[bi]['sig']].append(bi)
            for sig, same in by_sig.items():
                if len(same) > 1:
                    stat['B'] += len(same) - 1
                    if args.drop_dup_records:
                        for bi in same[:-1]:
                            drop[bi] = 'B'

    # C 空值字段
    empty = [bi for bi, d in info.items() if d['tag'] == 'string'
             and d['val'] == '' and not d['has_odvl'] and bi not in drop]
    stat['C'] = len(empty)
    if args.drop_empty:
        for bi in empty:
            drop[bi] = 'C'

    # D 悬空引用
    defined = {info[bi]['key'][1] for bi in info} | {info[bi]['key'][0] for bi in info}
    refs = []      # (bi, ref_uid)
    for bi, d in info.items():
        if bi in drop:
            continue
        a, b = blocks[bi]
        ind = indent_of(lines[a])
        for ln in lines[a + 1:b + 1]:
            if indent_of(ln) > ind + 1:
                m = RE_REF.search(ln)
                if m:
                    u = int(m.group(1))
                    if u not in defined:
                        refs.append((bi, u))
    dangling = []
    if refs:
        known = set(defined)
        if args.warehouse and args.warehouse.is_file():
            con = sqlite3.connect(f'file:{args.warehouse}?mode=ro', uri=True)
            for tbl, col in (('summary_people', 'uid'), ('summary_clubs', 'extended_uid')):
                try:
                    con.execute(f'select 1 from {tbl} limit 1')
                except sqlite3.Error:
                    continue
                seen = set()
                for (u,) in con.execute(f'select distinct {col} from {tbl}'):
                    seen.add(int(u))
                known |= seen
            con.close()
        dangling = [(bi, u) for bi, u in refs if u not in known]
        stat['D'] = len(dangling)
        if args.drop_dangling:
            for bi, _ in dangling:
                drop[bi] = 'D'

    print(f'变更记录 {len(info)} 条 / 记录块 {len(blocks)} 个')
    print(f'A 标量重复          {stat["A"]}  (安全,默认清理)')
    print(f'B 完全重复记录      {stat["B"]}{" (已删除)" if args.drop_dup_records else " (仅报告,加 --drop-dup-records 才删)"}')
    print(f'C 空值字段          {stat["C"]}{" (已删除)" if args.drop_empty else " (仅报告)"}')
    print(f'D 悬空引用          {stat["D"]}{" (已删除)" if args.drop_dangling else " (仅报告)"}')
    print(f'合计删除            {len(drop)} 条')
    if dangling:
        for bi, u in dangling[:10]:
            print(f'   悬空 -> {info[bi]["key"]} 引用 {u}')

    if not args.apply or args.dst is None:
        print('\n(未加 --apply 或没给 --out,没有写文件)')
        return 0

    events = [(blocks[bi][0], blocks[bi][1], bi) for bi in drop] + \
             [(blocks[bi][0], blocks[bi][1], bi) for bi in patch if bi not in drop]
    events.sort()
    out, pos = [], 0
    for a, b, bi in events:
        if a < pos:
            continue
        out.extend(lines[pos:a])
        pos = b + 1
        if bi in patch and bi not in drop:
            out.extend(patch[bi])
    out.extend(lines[pos:])

    args.dst.parent.mkdir(parents=True, exist_ok=True)
    args.dst.write_text(''.join(out), encoding='utf-8')
    print(f'\n写入 {args.dst} ({args.dst.stat().st_size:,} B)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
