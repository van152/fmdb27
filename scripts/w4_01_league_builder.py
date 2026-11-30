#!/usr/bin/env python3
"""Optional JSON preset compiler for a checked subset of basic nation-rule XML overrides."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import re
import sqlite3
import sys

from lxml import etree as ET
import fm27_config as cfg
import w4_01_fmf_codec as wire

DB = cfg.SCRATCH_DIR/'w2_03_warehouse/out/fm27_warehouse.sqlite'
CATALOG = wire.OUT/'fm27_rules_schema_catalog.json'
DB24 = cfg.FM24_DB_DIR/'.work/t152/out/fm24_warehouse_v2.sqlite'
VERSION = '2700'
TABLES = {'nation': ('nations', 9), 'comp': ('comps', 25), 'club': ('clubs', 3),
          'stadium': ('stadiums', 21), 'city': ('cities', 2), 'person': ('basic_people', None),
          'continent': ('continents', None)}
UID_KEYS = {f'{k}_uid': k for k in TABLES}
DIFF = cfg.REPORTS_DIR/'ext2_fm27_new_fields.json'


class Invalid(ValueError):
    pass


def check(ok, message):
    if not ok:
        raise Invalid(message)


def strict_keys(obj, keys, where):
    check(isinstance(obj, dict), f'{where}: expected object')
    check(obj.keys() <= set(keys), f'{where}: unsupported fields {sorted(obj.keys()-set(keys))}')


def unique_object(items):
    obj = {}
    for k, v in items:
        check(k not in obj, f'duplicate JSON key: {k}')
        obj[k] = v
    return obj


def connect(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1', uri=True)


def identity(db, kind, uid, old=False):
    check(type(uid) is int and 0 <= uid <= 0xffffffff, f'invalid {kind} UID {uid!r}')
    table, lang = TABLES[kind]
    if old and kind == 'comp':
        table = 'competitions'
    if old and kind == 'continent':
        return None
    sql = f'SELECT uid, dbid{", name_full" if old and kind == "club" else ""} FROM {table} WHERE uid=? LIMIT 2'
    rows = db.execute(sql, (uid,)).fetchall()
    if not rows:
        return None
    if len(rows) != 1:
        return dict(uid=uid, ambiguous=True)
    name = rows[0][2] if len(rows[0]) > 2 else None
    if not old and lang is not None:
        names = db.execute('SELECT DISTINCT text FROM lang_en WHERE table_type=? AND row_key=? AND slot=\'s0\' LIMIT 2', (lang, uid)).fetchall()
        name = names[0][0] if len(names) == 1 else None
    elif not old and kind == 'person':
        names = db.execute('SELECT DISTINCT first_name,second_name,inline_full_name FROM summary_people WHERE uid=? LIMIT 2', (uid,)).fetchall()
        if len(names) == 1:
            first, last, full = names[0]
            name = full or ' '.join(x for x in (first, last) if x) or None
    return dict(uid=uid, dbid=rows[0][1], name=name)


def catalog():
    return json.loads(CATALOG.read_bytes())


def basic_errors(root, observed):
    """Check each node in its observed basic-comps parent path, not a global key union."""
    def walk(e, parent):
        if not isinstance(e.tag, str):
            return
        key = e.get('id', '[]')
        if e.tag not in observed.get(parent, {}).get(key, []):
            yield dict(key=key, tag=e.tag, line=e.sourceline, path=parent+'/'+key)
            return
        for child in e:
            yield from walk(child, parent+'/'+key)
    yield from walk(root, '/basic')


def serialize(root):
    return ET.tostring(root, encoding='UTF-8', xml_declaration=True, pretty_print=True)


def output_pair(folder, name, data):
    package = wire.resource_fmf('editor data preview', {name+'.xml': data})
    a = wire.Archive(package)
    check(a.content == {0: data} and a.build() == package, 'independent FMF readback failed')
    check(ET.tostring(wire.xml(a.content[0])) == ET.tostring(wire.xml(data)), 'XML readback failed')
    targets = (folder/(name+'.xml'), folder/(name+'.resource.fmf'))
    check(not any(p.exists() for p in targets), 'refusing to overwrite existing outputs')
    wire.write(targets[0], data)
    wire.write(targets[1], package)


def scalar(parent, key, tag, attrs):
    matching = parent.xpath('./*[@id=$key]', key=key)
    check(len(matching) <= 1 and all(e.tag == tag for e in matching), f'{key}: unexpected template type')
    e = matching[0] if matching else ET.SubElement(parent, tag, id=key)
    for k, v in attrs.items():
        e.set(k, str(v))


def int_value(value, low, high, key):
    check(type(value) is int and low <= value <= high, f'{key}: expected integer {low}..{high}')
    return value


def iso(s):
    check(isinstance(s, str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', s)), 'date must be YYYY-MM-DD')
    try:
        return date.fromisoformat(s)
    except ValueError as exc:
        raise Invalid(str(exc)) from exc


def date_set(parent, key, s):
    d = iso(s)
    scalar(parent, key, 'date', dict(day=d.day, month=d.month, year=d.year, time=0))
    return d


def date_get(parent, key):
    e = parent.find(f'date[@id="{key}"]')
    if e is None:
        return None
    try:
        return date(*(int(e.get(k)) for k in ('year', 'month', 'day')))
    except (TypeError, ValueError):
        return None


LEAGUE_INTS = {'number_rounds': (1, 20), 'promotion_places': (0, 255), 'relegation_places': (0, 255)}
CUP_INTS = {'number_legs': (1, 2), 'number_replays': (0, 10),
            'winner_prize_money': (0, 2**31-1), 'loser_prize_money': (0, 2**31-1),
            'appearance_money': (0, 2**31-1)}


def compile_spec(spec, db):
    strict_keys(spec, {'name', 'author', 'description', 'db_version', 'rule_type', 'template', 'nation_uid',
                       'leagues', 'cups', 'db_changes', 'start_date', 'end_date', 'references',
                       'transfer_windows'}, 'root')
    check(spec.get('rule_type') == 'nation_rules', 'held: only basic nation_rules templates are writable')
    check(spec.get('db_version', VERSION) in (VERSION, int(VERSION)), 'db_version must be 2700')
    check(spec.get('db_changes', []) == [], 'held: no verified db_changes encoder')
    name, template = spec.get('name'), spec.get('template')
    check(isinstance(name, str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', name), 'name must be a simple output stem')
    check(isinstance(template, str) and re.fullmatch(r'[a-z]{3}\.xml', template), 'template must be an official basename such as can.xml')
    check(all(isinstance(spec.get(k, ''), str) for k in ('author', 'description')), 'author/description must be strings')
    archive = wire.Archive((cfg.EDITOR_DIR/'data/basic comps.fmf').read_bytes())
    hit = [archive.content[i] for i, e in enumerate(archive.entries) if e['path'] == 'basic comps/'+template]
    check(len(hit) == 1, 'template not present in official basic comps.fmf')
    root = wire.xml(hit[0])
    rg = root.find('record[@id="rule_group"]')
    check(rg is not None, 'template has no basic rule_group')
    matches = {}

    def ref(kind, uid):
        check(type(uid) is int, f'{kind}: UID must be an integer')
        item = identity(db, kind, uid)
        check(item is not None and not item.get('ambiguous'), f'{kind} UID {uid}: missing or ambiguous')
        matches[kind, uid] = item

    nation = spec.get('nation_uid')
    ref('nation', nation)
    check(rg.find('integer[@id="nation"]').get('value') == str(nation), 'nation_uid does not match template')
    refs = spec.get('references', [])
    check(isinstance(refs, list), 'references must be an array')
    for obj in refs:
        strict_keys(obj, UID_KEYS, 'reference')
        check(len(obj) == 1, 'one UID key per reference')
        k, uid = next(iter(obj.items()))
        ref(UID_KEYS[k], uid)
    for key in ('start_date', 'end_date'):
        if key in spec:
            date_set(rg, key, spec[key])
    observed = catalog()['basic_observed']
    windows = spec.get('transfer_windows', [])
    check(isinstance(windows, list), 'transfer_windows must be an array')
    current_windows = rg.findall('list[@id="transfer_windows"]/record')
    window_indices = set()
    weekdays = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
    months = ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec')
    for window in windows:
        strict_keys(window, {'index', 'start_date', 'end_date'}, 'transfer window')
        check({'index', 'start_date', 'end_date'} <= window.keys(), 'a transfer window needs both dates')
        idx = int_value(window['index'], 0, len(current_windows)-1, 'transfer window index')
        check(idx not in window_indices, 'duplicate transfer window index')
        window_indices.add(idx)
        start, end = (iso(window[k]) for k in ('start_date', 'end_date'))
        check(start <= end, 'inverted transfer window dates')
        for key, d in (('start_date', start), ('end_date', end)):
            existing = current_windows[idx].find(f'record[@id="{key}"]')
            check(existing is not None and all(existing.find(f'{tag}[@id="{field}"]') is not None
                  for tag, field in (('integer', 'day_of_month'), ('integer', 'year'),
                                     ('string', 'month'), ('string', 'day_of_week'))),
                  'held: transfer window is not an observed explicit calendar-date record')
            scalar(existing, 'day_of_month', 'integer', {'value': d.day})
            scalar(existing, 'year', 'integer', {'value': d.year})
            scalar(existing, 'month', 'string', {'value': months[d.month-1]})
            scalar(existing, 'day_of_week', 'string', {'value': weekdays[d.weekday()]})
    active = bool(windows)
    used = set()
    for group, list_id in [('leagues', 'league_comps'), ('cups', 'cup_comps')]:
        changes = spec.get(group, [])
        check(isinstance(changes, list), f'{group} must be an array')
        for obj in changes:
            strict_keys(obj, {'comp_uid', 'start_date', 'end_date', 'bottom_playoff', *LEAGUE_INTS} if group == 'leagues'
                        else {'comp_uid', 'rounds'}, group)
            uid = obj.get('comp_uid')
            ref('comp', uid)
            check(uid not in used, f'duplicate competition {uid}')
            used.add(uid)
            records = rg.xpath('./list[@id=$list]/record[integer[@id="competition" and @value=$uid]]',
                               list=list_id, uid=str(uid))
            check(len(records) == 1, f'{uid}: no unique official {list_id} template row')
            row = records[0]
            if group == 'leagues':
                for key, (low, high) in LEAGUE_INTS.items():
                    if key in obj:
                        n = int_value(obj[key], low, high, key)
                        maximum = row.find('integer[@id="maximum_number_teams"]')
                        if key != 'number_rounds' and maximum is not None:
                            check(n < int(maximum.get('value')), f'{key}: must be smaller than team count')
                        scalar(row, key, 'integer', {'value': n})
                if 'bottom_playoff' in obj:
                    playoff = obj['bottom_playoff']
                    strict_keys(playoff, {'number_lower_division_places', 'relegation_places', 'number_places'}, 'bottom_playoff')
                    target = row.find('record[@id="bottom_playoff"]')
                    check(target is not None and playoff, 'held: need an existing bottom_playoff record')
                    for key, val in playoff.items():
                        check(target.find(f'integer[@id="{key}"]') is not None, f'held playoff field: {key}')
                        scalar(target, key, 'integer', {'value': int_value(val, 0, 255, key)})
                for key in ('start_date', 'end_date'):
                    if key in obj:
                        date_set(row, key, obj[key])
                a, b = date_get(row, 'start_date'), date_get(row, 'end_date')
                check(a is None or b is None or a <= b, f'{uid}: inverted league dates')
                active |= len(obj) > 1
            else:
                rounds = obj.get('rounds', [])
                check(isinstance(rounds, list) and rounds, 'cups.rounds must be a nonempty array')
                seen = set()
                rows = row.findall('list[@id="rounds"]/record')
                for rd in rounds:
                    strict_keys(rd, {'index', *CUP_INTS}, 'round')
                    i = int_value(rd.get('index'), 0, len(rows)-1, 'round.index')
                    check(i not in seen and len(rd) > 1, 'empty or duplicate round override')
                    seen.add(i)
                    for key, (low, high) in CUP_INTS.items():
                        if key in rd:
                            n = int_value(rd[key], low, high, key)
                            tags = observed['/basic/[]/rule_group/cup_comps/[]/rounds/[]'][key]
                            current = rows[i].xpath('./*[@id=$key]', key=key)
                            tag = current[0].tag if current else tags[0] if len(tags) == 1 else None
                            check(tag in tags and tag in ('integer', 'unsigned', 'unsigned_large'), f'{key}: unknown template type')
                            scalar(rows[i], key, tag, {'value': n})
                    active = True
    a, b = date_get(rg, 'start_date'), date_get(rg, 'end_date')
    check(a is None or b is None or a <= b, 'inverted nation dates')
    check(active or 'start_date' in spec or 'end_date' in spec, 'at least one override is required')
    errors = list(basic_errors(root, observed))
    check(not errors, f'not in observed basic schema: {errors[:3]}')
    report = dict(name=name, author=spec.get('author'), description=spec.get('description'), db_version=VERSION,
                  template=template, template_sha256=wire.sha256(hit[0]), l4=0,
                  matches=[dict(type=k, **m) for (k, _), m in matches.items()],
                  status='static_basic_rules_only', editor_fmf='held',
                  warning='Official use_game_rules flags are preserved; a static override may be bypassed in game.')
    return serialize(root), report


def selftest():
    path = cfg.DOCS_DIR/'examples/demo_custom_league.json'
    spec = json.loads(path.read_bytes(), object_pairs_hook=unique_object)
    with closing(connect(DB)) as db:
        data, report = compile_spec(spec, db)
        check(any(row['name'] == 'Canadian Premier League' for row in report['matches']), 'competition name missing')
        dated, _ = compile_spec({**spec, 'transfer_windows': [dict(index=0, start_date='2026-01-31', end_date='2026-04-16')]}, db)
        check(wire.xml(dated).xpath('string(.//list[@id="transfer_windows"]/record[1]/record[@id="start_date"]/string[@id="day_of_week"]/@value)') == 'sat', 'transfer window encoding')
        root = wire.xml(data)
        check(root.xpath('string(.//list[@id="league_comps"]/record/integer[@id="number_rounds"]/@value)') == '3', 'wrong rounds')
        package = wire.resource_fmf('test', {'demo.xml': data})
        check(wire.Archive(package).content == {0: data}, 'FMF readback')
        for bad in ({**spec, 'nation_uid': 4294967294}, {**spec, 'db_changes': [{'field': 'Cprs'}]},
                    {**spec, 'leagues': [dict(spec['leagues'][0], club_uids=[676])]},
                    {**spec, 'leagues': [dict(spec['leagues'][0], number_rounds=True)]}):
            try:
                compile_spec(bad, db)
            except Invalid:
                continue
            raise Invalid('accepted unsupported selftest input')
    print('builder selftest: real SQLite/template, exact resource-preview payload, four fail-closed cases; user FMF held; L4=0')


def cli():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--selftest', action='store_true')
    sub = ap.add_subparsers(dest='command')
    for cmd in ('validate', 'build'):
        p = sub.add_parser(cmd)
        p.add_argument('spec', type=Path)
        p.add_argument('--warehouse', type=Path, default=DB)
        if cmd == 'build':
            p.add_argument('--out', type=Path, required=True)
            p.add_argument('--require-user-fmf', action='store_true',
                           help='fail rather than emit an unverified resource preview')
    a = ap.parse_args()
    if a.selftest:
        if a.command:
            ap.error('--selftest is exclusive')
        selftest()
        return 0
    if not a.command:
        ap.error('choose validate/build/--selftest')
    if a.command == 'build' and a.require_user_fmf:
        raise Invalid('user FMF is held; no output written')
    spec = json.loads(a.spec.read_bytes(), object_pairs_hook=unique_object)
    with closing(connect(a.warehouse)) as db:
        data, report = compile_spec(spec, db)
    if a.command == 'build':
        output_pair(a.out, report['name'], data)
        wire.dump(a.out/'build_report.json', report)
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(cli())
    except Invalid as exc:
        print(f'validation: {exc}', file=sys.stderr)
        raise SystemExit(1)
    except (ValueError, OSError, sqlite3.Error, ET.LxmlError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        raise SystemExit(2)
