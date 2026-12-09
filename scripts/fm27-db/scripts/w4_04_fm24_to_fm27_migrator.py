#!/usr/bin/env python3
"""Audit an FM24 editor patch and optionally emit a clearly marked review-only XML candidate.

DEPRECATED 2026-12-08: FM24→FM27 迁移已废弃，本脚本不再维护，仅保留作历史参考。
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys

from lxml import etree as ET

import fm27_config as cfg
import w4_04_user_fmf_codec as codec

OUT = codec.WORK / 'out'
MASK = (1 << 32) - 1
V27 = {'svvs': '2700', 'version': '3754', 'rule_group_version': '1684'}
TABLE = {0: 'awards', 1: 'basic_people', 2: 'cities', 3: 'clubs', 9: 'national_team_containers',
         10: 'nations', 21: 'stadiums', 25: 'comps', 27: 't_server_27'}
OPERATIONS = {'ADDR', 'COPY', 'DELE'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def field(parent, name, optional=False):
    children = [e for e in parent if e.get('id') == name]
    require(len(children) == 1 or optional and not children, f'missing or duplicate {name}')
    return children[0] if children else None


def number(e):
    v = e.get('value', '')
    require(re.fullmatch(r'-?[0-9]+', v) is not None, f'invalid numeric value: {e.get("id")}')
    return int(v)


def id_parts(n):
    require(0 <= n < 1 << 64, 'unexpected db_unique_id range')
    return n >> 32, n & MASK


def rows_of(root):
    changes = field(root, 'db_changes')
    require(changes.tag == 'list', 'db_changes must be a list')
    result = []
    for i, row in enumerate(changes):
        if not isinstance(row.tag, str):
            continue
        require(row.tag == 'record', 'expected a change record')
        code = number(field(row, 'property')).to_bytes(4, 'big').decode('ascii')
        tt = number(field(row, 'database_table_type'))
        pairs = id_parts(number(field(row, 'db_unique_id')))
        result.append((i, row, tt, pairs, code))
    return changes, result


def open_db(p):
    return sqlite3.connect(p.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)


def previous_db():
    return cfg.FM24_DB_DIR / 'scratch' / 't152' / 'out' / 'fm24_warehouse_v2.sqlite'


def current_db():
    return cfg.SCRATCH_DIR / 'w2_03_warehouse' / 'out' / 'fm27_warehouse.sqlite'


def catalog():
    locations = defaultdict(set)
    for asset in (cfg.EDITOR_FMF, cfg.EDITOR_FORMAT_FMF):
        archive = codec.wire.Archive(asset.read_bytes())
        for i, entry in enumerate(archive.entries):
            path = entry['path']
            if not path.endswith('.xml'):
                continue
            r = codec.wire.xml(archive.content[i])
            for e in r.iter():
                if not isinstance(e.tag, str):
                    continue
                values = [e.get('db_field'), e.get('code')]
                if e.get('id') == 'field' and e.tag == 'flags':
                    values.append(e.get('value'))
                for v in values:
                    if v and len(v) == 4:
                        locations[v].add(path)
    return locations


def read_enum():
    # Explicit (name, number) registrations, not an ordinal inferred from order.
    path = codec.WORK / 'ida' / '1401bbec0.c'
    text = path.read_text(encoding='utf8')
    return {int(n): k for k, n in re.findall(r'sub_1405F0670\(v4, "([a-z_]+)", -1\);\s*sub_1401C56D0\(a1, (\d+), v4\);', text)}


def value_index(root):
    values = defaultdict(list)
    for e in root.iter():
        if e.tag in ('integer', 'unsigned', 'large') and re.fullmatch(r'[0-9]+', e.get('value', '')):
            v = number(e)
            if v <= MASK:
                values[v].append(e)
            elif v < 1 << 64:
                hi, lo = id_parts(v)
                for n in {hi, lo}:
                    values[n].append(e)
    return values


def location(e, tree):
    return dict(path=tree.getpath(e), line=e.sourceline, tag=e.tag, id=e.get('id'), value=e.get('value'))


def audit(data, db, old, fields, *, candidate=False):
    root = codec.wire.xml(data)
    require(root.tag == 'record' and field(root, 'svvs').get('value', '').startswith('24'), 'expected FM24 Editor XML')
    tree = root.getroottree()
    changes, rows = rows_of(root)
    own_targets = {field(r, 'db_unique_id') for _, r, _, _, _ in rows}
    occurrences = value_index(root)
    created = defaultdict(list)
    for i, row, tt, pair, code in rows:
        if code in ('ADDR', 'COPY'):
            new = field(row, 'new_value')
            t = number(field(new, 'database_table_type'))
            p = id_parts(number(field(new, 'db_unique_id')))
            created[t, p].append((i, row))
    tables = {t: set(db.execute(f'SELECT uid,dbid FROM {name}')) for t, name in TABLE.items()}
    by_id = {t: {v for p in pairs for v in p} for t, pairs in tables.items()}
    types = defaultdict(Counter)
    missing = defaultdict(list)
    known = Counter()
    dates = Counter()
    for i, row, tt, pair, code in rows:
        types[tt][code] += 1
        for e in row.iter('date'):
            dates[code, e.get('year', '')] += 1
        if code == 'ADDR' and tt == 55:
            known['addr_sentinel'] += 1
        elif (tt, pair) in created:
            known['created_exact_pair'] += 1
        elif tt not in TABLE:
            known['unmapped_table'] += 1
        elif pair in tables[tt]:
            known['same_pair'] += 1
        elif any(v in by_id[tt] for v in pair):
            missing[tt, pair].append((i, row, code, 'partial_identity'))
        else:
            missing[tt, pair].append((i, row, code, 'missing_both_halves'))
    collisions = []
    for (t, pair), creators in sorted(created.items()):
        across = [tt for tt, s in by_id.items() if tt != t and any(v in s for v in pair)]
        if across:
            refs = sorted({e for v in pair for e in occurrences[v]},
                          key=lambda e: (e.sourceline or 0, tree.getpath(e)))
            collisions.append(dict(table=t, pair=pair, colliding_tables=across,
                                   creation_rows=[i for i, _ in creators],
                                   numeric_occurrences=[location(e, tree) for e in refs]))
    absent = []
    remove = []
    for (tt, pair), edits in sorted(missing.items()):
        ids = set(pair)
        refs = {e for n in ids for e in occurrences[n] if e not in own_targets}
        external_refs = [location(e, tree) for e in sorted(refs, key=lambda e: (e.sourceline or 0, tree.getpath(e)))]
        # For club clears require that no other numeric occurrence (reference or ambiguous)
        # exists, and that all edits are null clears on an entirely absent club.
        clear = (tt == 3 and not refs and all(k in ('Cdvi', 'Cndi') and
                 why == 'missing_both_halves' and field(r, 'new_value').tag == 'null' for _, r, k, why in edits))
        ref = None
        prior = {1: ('basic_people', 'uid,dbid,person_type,person_class,birth_year'),
                 3: ('clubs', 'uid,dbid,name_full,name_short'),
                 25: ('competitions', 'uid,dbid,CTty,levl')}.get(tt)
        if prior:
            t, cols = prior
            ref = old.execute(f'SELECT {cols} FROM {t} WHERE uid IN (?,?) OR dbid IN (?,?)', pair + pair).fetchall()
        absent.append(dict(table=tt, pair=pair, old_lookup=ref, numeric_occurrences=external_refs,
                           status='no_op_clear' if clear else 'held',
                           edits=[dict(index=i, code=k, reason=why,
                                       xml=ET.tostring(r, encoding='unicode', with_tail=False)) for i, r, k, why in edits]))
        if clear:
            remove.extend((i, r) for i, r, _, _ in edits)
    properties = []
    for tt, codes in sorted(types.items()):
        for code, count in sorted(codes.items()):
            locations = sorted(fields.get(code, ()))
            status = ('operation' if code in OPERATIONS else 'schema_presence_not_dispatch' if locations else 'not_found_in_catalog')
            if tt == 10 and any(x.endswith('/national team container.xml') for x in locations) and not any(
                    x.endswith('/nation.xml') for x in locations):
                status = 'held_nation_to_ntc'
            properties.append(dict(table=tt, code=code, rows=count, status=status, fm27_schema=locations))
    rules = []
    file_list = field(root, 'files', optional=True)
    if file_list is not None:
        for i, f in enumerate(file_list):
            if not isinstance(f.tag, str):
                continue
            rule_years = Counter((e.tag, e.get('id'), e.get('year') if e.tag == 'date' else e.get('value'))
                                 for e in f.iter() if e.tag == 'date' or e.get('id') in ('year', 'base_year', 'season_update_day'))
            attributes = {e.get('id'): e.get('value') for e in f if e.get('id') in ('file_type', 'type', 'nation', 'level')}
            rules.append(dict(index=i, identity=attributes, date_fields=[dict(tag=k[0], id=k[1], value=k[2], count=v)
                        for k, v in rule_years.items()], status='parser_and_calendar_held'))
    report = dict(L4=0, status='held', input_sha256=sha256(data).hexdigest(), source_rows=len(rows),
                  distinct_4cc=len({p['code'] for p in properties}), property_pairs=properties,
                  entity_status_counts=dict(known), missing_targets=absent, collisions=collisions, rules=rules,
                  dates=[dict(code=k, year=y, rows=n) for (k, y), n in sorted(dates.items())],
                  applied=[], held=['standard_XML_binary_mapping', 'all_4CC_dispatch', 'all_reference_domains',
                  'club_reconstruction', 'competition_UID_aliases', 'missing_person_pruning',
                  'nation_to_NTC_target_identity', 'advanced_rule_semantics', 'date_and_contract_policy'])
    if not candidate:
        return report, None
    rule_before = {k: ET.tostring(e, encoding='UTF-8', with_tail=False)
                   for k in ('files', 'rule_group') if (e := field(root, k, optional=True)) is not None}
    for i, r in remove:
        changes.remove(r)
        report['applied'].append(dict(kind='absent_club_null_clear', row=i))
    # Candidate only: do not re-stamp rule blocks or historical per-change schema versions.
    for k, v in V27.items():
        e = field(root, k)
        report['applied'].append(dict(kind='candidate_header', field=k, old=e.get('value'), new=v))
        e.set('value', v)
    root.insert(0, ET.Comment(' REVIEW ONLY: unresolved record identities, property routing, and rules. Do not import. '))
    output = ET.tostring(root, encoding='UTF-8', xml_declaration=True)
    new = codec.wire.xml(output)
    report['candidate_rows'] = len(rows_of(new)[1])
    require(report['candidate_rows'] == len(rows) - len(remove), 'unexpected candidate row count')
    require(ET.tostring(new, method='c14n') == ET.tostring(root, method='c14n'), 'XML candidate roundtrip failed')
    require(all(ET.tostring(field(new, k), encoding='UTF-8', with_tail=False) == v
                for k, v in rule_before.items()), 'review-only candidate changed a rule block')
    report['candidate_sha256'] = sha256(output).hexdigest()
    return report, output


def run(path, candidate):
    data = path.read_bytes()
    if data.startswith(codec.AFE):
        _, _, ast = codec.decode(data)
        raise ValueError(f'{len(ast["db_changes"])} changes decoded; standard XML mapping held, migration blocked')
    with closing(open_db(current_db())) as db, closing(open_db(previous_db())) as old:
        report, output = audit(data, db, old, catalog(), candidate=candidate)
    enums = read_enum()
    codec.put(OUT / 'fm27_database_table_types.json', codec.cbd.jbytes(dict(
        editor_exe_va='0x1401BBEC0', coverage='partial registrations; 55 observed on ADDR source wrappers',
        entries=[dict(id=i, name=enums.get(i), status='registered' if i in enums else
                      'ADDR_source_observed_enum_name_held' if i == 55 else 'held') for i in range(66)])))
    base = OUT / path.stem
    codec.put(base.with_name(base.name + '_migration_report.json'), codec.cbd.jbytes(report))
    if output is not None:
        codec.put(base.with_name(base.name + '_fm27_review_only.xml'), output)
    missing = Counter(e['table'] for e in report['missing_targets'])
    md = f'''# {path.stem}：FM27 迁移审计（未完成）

- 源 XML：{report['source_rows']} 条变更、{report['distinct_4cc']} 个不同属性码、{len(report['rules'])} 个规则块。
- 目标仓库中未匹配完整 UID/DBID 对：按表编号 {dict(sorted(missing.items()))}。逐条原始编辑、数字引用位置和 FM24 仓库查询见 JSON。数字相同不代表引用语义相同。
- 新建记录与已检查的其他表共用数字标识：{len(report['collisions'])} 组。此为数字碰撞，不是已证明的加载冲突。
- 五个 Nation 字段在 FM27 的 national team container 模式中；尚未证明目标 UID 与性别/容器选择。未自动搬迁。
- 未平移日期（包括出生、合同和赛历）；未删除失联人员、未补建「西北人」、未重映射歧义赛事引用。
- `review_only.xml`（若指定生成）仅供审阅，改动见 JSON。没有生成可导入 XML 或 FM27 FMF。**L4 = 0**。
'''
    codec.put(base.with_name(base.name + '_migration_report.md'), md.encode('utf8'))
    print(f'audit: {report["source_rows"]} rows, {report["distinct_4cc"]} 4CCs, {len(report["rules"])} rules; '
          f'{len(report["missing_targets"])} unmatched targets, {len(report["collisions"])} cross-table numeric collisions')
    if output is not None:
        print(f'review-only candidate: {report["candidate_rows"]} rows, strict XML roundtrip PASS')
    return report, output


def selftest():
    path = codec.sample_paths()[0].with_suffix('.xml')
    data = path.read_bytes()
    with closing(open_db(current_db())) as db, closing(open_db(previous_db())) as old:
        report, output = audit(data, db, old, catalog(), candidate=True)
    require(report['source_rows'] == 12493 and report['distinct_4cc'] == 137 and len(report['rules']) == 14,
            'unexpected sample shape')
    require({x['code'] for x in report['property_pairs'] if x['status'] == 'held_nation_to_ntc'} ==
            {'Ne10', 'Neu6', 'Neu7', 'Nfap', 'Nntp'}, 'Nation routing inventory changed')
    removed = [x for x in report['applied'] if x['kind'] == 'absent_club_null_clear']
    require(len(removed) == 4, 'expected four absent-club null clears')
    require(output is not None and report['candidate_rows'] == 12489 and path.read_bytes() == data,
            'candidate closure or source integrity failed')
    require({x['pair'][0] for x in report['collisions'] if x['table'] == 25 and 1 in x['colliding_tables']} ==
            {2000341001, 2000341002, 2000341010, 2000341012, 2000341014, 2000341016, 2000341018, 2000341019},
            'competition collision inventory changed')
    print('Supported scope PASS: 12493 rows, 137 4CCs, 14 rules, four review-only clear removals, eight competition/person overlaps')
    print('Full migration/zero dangling references/standard XML-to-FMF assertions are HELD; L4=0')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, nargs='?')
    parser.add_argument('--selftest', action='store_true')
    parser.add_argument('--review-candidate', action='store_true', help='also emit an explicitly non-import-ready candidate')
    args = parser.parse_args()
    if args.selftest == bool(args.input) or args.selftest and args.review_candidate:
        parser.error('choose input or --selftest')
    try:
        if args.selftest:
            selftest()
            return 0
        run(args.input, args.review_candidate)
        print('migration held; no import-ready artifact emitted', file=sys.stderr)
        return 1
    except (ValueError, OSError, OverflowError, sqlite3.Error, ET.LxmlError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1 if args.selftest else 2


if __name__ == '__main__':
    sys.exit(main())
