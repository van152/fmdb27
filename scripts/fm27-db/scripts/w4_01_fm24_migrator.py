#!/usr/bin/env python3
"""Audit FM24 patches and stage supported basic-rule XML for FM27, fail closed on held data.

DEPRECATED 2026-12-08: FM24→FM27 迁移已废弃，本脚本不再维护，仅保留作历史参考。
"""
from __future__ import annotations

import argparse
from contextlib import closing, nullcontext
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import zlib

import zstandard
from lxml import etree as ET
import fm27_config as cfg
import w4_01_fmf_codec as wire
import w4_01_league_builder as build
import w4_02_dbc_fmf_codec as cbd
import w4_03_user_fmf_xml as editor_data

UID_XML = dict(build.UID_KEYS, nation='nation', competition='comp', club='club', stadium='stadium',
               city='city', person='person', continent='continent', lower_division='comp', upper_division='comp')
ROOT_METADATA = {'orvs', 'svvs', 'author', 'description'}


def source_xml(data):
    k = wire.kind(data)
    if k == 'xml':
        return data, None
    if k == 'fmf':
        a = wire.Archive(data)
        if len(a.entries) == 1 and wire.kind(a.content[0]) == 'xml':
            return a.content[0], a.entries[0]['path']
    return None, None


def compare(db, old_db, entity, uid):
    current = build.identity(db, entity, uid)
    previous = build.identity(old_db, entity, uid, old=True) if old_db else None
    if current is None:
        status = 'MISSING_IN_FM27'
    elif current.get('ambiguous') or (previous or {}).get('ambiguous'):
        status = 'AMBIGUOUS_UID'
    elif previous is None:
        status = 'FM24_REFERENCE_UNVERIFIED'
    elif not current['name'] or not previous['name']:
        status = 'NAME_UNVERIFIED'
    else:
        status = 'OK' if current['name'] == previous['name'] else 'RENAMED_OR_REUSED'
    return dict(status=status, fm24=previous, fm27=current, gender_collision='held')


def field_index():
    return {row['code']: row['section'] for row in json.loads(build.DIFF.read_bytes())['rows']}


def audit_binary(report, data):
    doc, plain = editor_data.read_cbd(data)
    fields = field_index()
    issues = report['issues']
    report['binary'] = dict(version=doc['version'], compression=doc['compression'],
                            plaintext_sha256=wire.sha256(plain), catalog_codes=len(fields), rows=[])
    issues.append(dict(status='HELD_BINARY_MIGRATION', line=None,
                       advice='已解码 CBD。表类型、UID 域、规则与版本迁移未完全核证，不写出补丁。'))
    for ref in editor_data.change_refs(doc['ast']):
        section = fields.get(ref['code'])
        ref['catalog_section'] = section
        ref['uid_status'] = 'HELD_UID_DOMAIN'
        report['binary']['rows'].append(ref)
        if section in ('removed', 'type_changed'):
            issues.append(dict(status='REMOVED_4CC' if section == 'removed' else 'TYPE_CHANGED_4CC',
                               line=None, path=f'db_changes[{ref["row"]}]', code=ref['code']))


def audit(data, db, old_db, *, upgrade=False):
    report = dict(input_sha256=wire.sha256(data), input_kind=wire.kind(data), l4=0,
                  output_kind='basic XML + resource FMF preview only', issues=[], uids=[], changes=[])
    issues = report['issues']
    try:
        if data.startswith((cbd.DBC5, cbd.DBC6)):
            report['input_kind'] = 'standalone_cbd'
            report['output_kind'] = None
            audit_binary(report, data)
            return report, None
        payload, member = source_xml(data)
    except (ValueError, struct.error, zlib.error, zstandard.ZstdError) as exc:
        payload, member = None, None
        report['container_detail'] = str(exc)
    report['member'] = member
    paths = build.catalog()['basic_observed']
    refs = {}

    def issue(status, element=None, **info):
        issues.append(dict(status=status, line=element.sourceline if element is not None else None, **info))

    if payload is None:
        issue('HELD_CONTAINER', advice='保留源字节；请用相应版本编辑器导出单一明文 XML。')
        return report, None
    root = wire.xml(payload)
    fields = {code: section for code, section in field_index().items() if section in ('removed', 'type_changed')}
    core_groups = root.xpath('./record[@id="rule_group" or @id="rule_group_female"]')
    if root.tag != 'record' or root.get('id') or not core_groups:
        issue('HELD_RULE_ROOT', root, advice='只支持官方 basic comps 的 record/rule_group 方言。')

    def walk(e, parent, in_db=False):
        if not isinstance(e.tag, str):
            return
        key = e.get('id', '[]')
        node_path = parent+'/'+key
        value = e.get('value', '')
        metadata = parent == '/basic/[]' and key in ROOT_METADATA and e.tag == 'string'
        if e.tag not in paths.get(parent, {}).get(key, []) and not metadata:
            issue('HELD_RULE_NODE', e, key=key, path=node_path, advice='该位置不在 FM27 官方基础模板的已观察字段中。')
        if key == 'db_changes' or e.tag == 'db_changes':
            in_db = True
            issue('HELD_DB_CHANGES', e, advice='保留指令，不能仅换 4CC 或数据库号后写回。')
        candidates = {key, *(e.get(k) for k in ('field', 'code', 'db_field', 'property'))}
        if key in ('field', 'code', 'property'):
            candidates.add(value)
        for code in sorted(set(fields).intersection(candidates)):
            issue('REMOVED_4CC' if fields[code] == 'removed' else 'TYPE_CHANGED_4CC',
                  e, code=code, path=node_path, advice='请按 FM27 目标实体类型和字段语义手工重建。')
        if in_db and any(v in ('nation', 'NATN', 'NATION') for v in (e.get('entity'), e.get('table'), value)):
            issue('HELD_NATION_NTC_SPLIT', e, advice='核对该字段实际归属 Nation 还是 National Team Container。')
        entity = UID_XML.get(key)
        if entity and (key.endswith('_uid') or e.tag in ('integer', 'unsigned', 'unsigned_large')):
            if re.fullmatch(r'\d+', value) and int(value) <= 0xffffffff:
                uid = int(value)
                if (entity, uid) not in refs:
                    refs[entity, uid] = compare(db, old_db, entity, uid)
                entry = dict(type=entity, uid=uid, line=e.sourceline, path=node_path, **refs[entity, uid])
                report['uids'].append(entry)
                if entry['status'] not in ('OK', 'NAME_UNVERIFIED'):
                    issue(entry['status'], e, entity=entity, uid=uid,
                          advice='核对跨代身份、性别与目标 UID；不会自动重映射。')
            elif value != '-1' or key.endswith('_uid'):
                issue('INVALID_UID', e, key=key, value=value)
        if metadata and key == 'svvs' and value == '2400':
            report['changes'].append(dict(line=e.sourceline, key='svvs', before='2400', after='2700',
                                          applied=False))
        elif metadata and key == 'svvs' and value != '2700':
            issue('HELD_SAVED_VERSION', e, value=value, advice='仅识别字符串 svvs=2400；不会猜测其他版本。')
        for child in e:
            walk(child, node_path, in_db)

    walk(root, '/basic')
    if len(root.xpath('./string[@id="svvs"]')) > 1:
        issue('DUPLICATE_SAVED_VERSION', root)
    if issues or not upgrade:
        return report, None
    if report['changes']:
        root.find('string[@id="svvs"]').set('value', '2700')
        report['changes'][0]['applied'] = True
    return report, build.serialize(root)


def reports(folder, report):
    wire.dump(folder/'migration_report.json', report)
    lines = ['# FM24 → FM27 离线体检', '', f'- 输入：`{report["input_kind"]}`',
             f'- SHA-256：`{report["input_sha256"]}`', f'- 阻塞项：{len(report["issues"])}',
             f'- 已识别 UID 引用：{len(report["uids"])}（逐项状态见 JSON）',
             '- 未证实的性别冲突、规则字段与版本保持原样；L4=0。', '']
    for issue in report['issues']:
        line = issue['line'] if issue['line'] is not None else '—'
        context = issue.get('path') or issue.get('entity') or ''
        detail = issue.get('code', issue.get('uid', ''))
        lines.append(f'- 第 {line} 行 `{issue["status"]}` {context} {detail}：{issue.get("advice", "请复核源输入。")}')
    for change in report['changes']:
        status = '已应用到候选' if change['applied'] else '仅建议，未应用'
        lines.append(f'- 第 {change["line"]} 行 `svvs`：2400 → 2700（{status}）。')
    lines.extend(['', 'FMF 仅是资源容器预览，不是经过编辑器验证的补丁。', ''])
    wire.write(folder/'migration_report.md', '\n'.join(lines).encode('utf-8'))


def selftest():
    from tempfile import TemporaryDirectory

    def fixture(dirty=False):
        arc = wire.Archive((cfg.EDITOR_DIR/'data/basic comps.fmf').read_bytes())
        payload = next(arc.content[i] for i, f in enumerate(arc.entries) if f['path'] == 'basic comps/can.xml')
        root = wire.xml(payload)
        ET.SubElement(root, 'string', id='orvs', value='2400')
        ET.SubElement(root, 'string', id='svvs', value='2400')
        if dirty:
            changes = ET.SubElement(root, 'list', id='db_changes')
            row = ET.SubElement(changes, 'record')
            ET.SubElement(row, 'integer', id='club_uid', value='676')
            ET.SubElement(row, 'integer', id='club_uid', value='4294967294')
            ET.SubElement(row, 'string', id='field', value='2icp')
            ET.SubElement(row, 'string', id='field', value='Nfrp')
        return build.serialize(root)

    with closing(build.connect(build.DB)) as db, closing(build.connect(build.DB24)) as old:
        report, out = audit(fixture(True), db, old, upgrade=True)
        statuses = {x['status'] for x in report['issues']}
        build.check(out is None and {'REMOVED_4CC', 'TYPE_CHANGED_4CC', 'MISSING_IN_FM27'} <= statuses
                    and len(report['changes']) == 1 and not report['changes'][0]['applied'], 'dirty fixture not blocked')
        build.check(any(x['uid'] == 676 and x['status'] == 'OK' for x in report['uids']), 'real UID not matched')
        package = wire.resource_fmf('legacy test', {'fm24.xml': fixture()})
        report, out = audit(package, db, old, upgrade=True)
        build.check(out is not None, f'clean fixture rejected: {report["issues"]}')
        root = wire.xml(out)
        build.check(root.xpath('string(./string[@id="svvs"]/@value)') == '2700'
                    and root.xpath('string(./string[@id="orvs"]/@value)') == '2400', 'version transform mismatch')
        wire.WORK.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=wire.WORK) as tmp:
            folder = Path(tmp)
            build.output_pair(folder, 'migrated_fm27', out)
            build.check(wire.Archive((folder/'migrated_fm27.resource.fmf').read_bytes()).content == {0: out}, 'disk readback')
            reports(folder, report)
        report, out = audit(b'\x02\x01xml.held', db, old, upgrade=True)
        build.check(out is None and report['issues'][0]['status'] == 'HELD_CONTAINER', 'unknown binary not blocked')
        ast = dict(header=[['64636863', [2, '02000000']]], metadata=[], db_changes=[
            [['70727479', [2, code.encode()[::-1].hex()]]] for code in ('Nfrp', '2icp')])
        for version in (5, 6):
            report, out = audit(cbd.pack_dbc(ast, version), db, old, upgrade=True)
            statuses = {x['status'] for x in report['issues']}
            build.check(out is None and {'HELD_BINARY_MIGRATION', 'REMOVED_4CC', 'TYPE_CHANGED_4CC'} <= statuses
                        and report['binary']['catalog_codes'] == 412,
                        'CBD property audit did not block unsafe migration')
    print('migrator selftest: XML preview re-read; dirty XML and CBD v5/v6 blocked; binary XML held; L4=0')


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--selftest', action='store_true')
    sub = ap.add_subparsers(dest='command')
    for cmd in ('audit', 'migrate'):
        p = sub.add_parser(cmd)
        p.add_argument('source', type=Path)
        p.add_argument('--out', type=Path, required=True)
        p.add_argument('--warehouse', type=Path, default=build.DB)
        p.add_argument('--fm24-warehouse', type=Path, default=build.DB24)
    a = ap.parse_args()
    if a.selftest:
        if a.command:
            ap.error('--selftest is exclusive')
        selftest()
        return 0
    if not a.command:
        ap.error('choose audit/migrate/--selftest')
    if a.command == 'migrate':
        build.check(not any((a.out/f'migrated_fm27.{ext}').exists() for ext in ('xml', 'resource.fmf')),
                    'use a fresh migration output folder')
    with closing(build.connect(a.warehouse)) as db, (
        closing(build.connect(a.fm24_warehouse)) if a.fm24_warehouse.is_file() else nullcontext(None)
    ) as old:
        report, payload = audit(a.source.read_bytes(), db, old, upgrade=a.command == 'migrate')
    reports(a.out, report)
    if payload is not None:
        build.output_pair(a.out, 'migrated_fm27', payload)
    print(f'{len(report["issues"])} blocking issues; report: {a.out / "migration_report.json"}')
    return int(bool(report['issues']))


if __name__ == '__main__':
    try:
        raise SystemExit(cli())
    except build.Invalid as exc:
        print(f'validation: {exc}', file=sys.stderr)
        raise SystemExit(1)
    except (OSError, ValueError, KeyError, sqlite3.Error, ET.LxmlError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        raise SystemExit(2)
