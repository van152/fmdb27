"""Print W5-01B wire paths and the FM27 schema labels used by W6-03."""
import argparse
import json

import fm27_config as cfg

BASE = cfg.SCRATCH_DIR / 'w5_01_league6_wire' / 'out' / 'league6_wire_schema.json'
TABLES = ('server/9', 'client/9', 'server/10', 'client/10')


def load(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('table', choices=TABLES, nargs='?')
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--schema', action='store_true')
    a = p.parse_args()
    tables = load(BASE)['tables']
    if a.selftest:
        return int(not all(tables.get(t, {}).get('columns') for t in TABLES))
    if a.schema:
        for code, f in load(cfg.FM27_SCHEMA_INDEX)['fields'].items():
            if any(s.rsplit('/', 1)[-1] in ('nation.xml', 'national team container.xml') for s in f['files']):
                print(code, f['name'])
        return 0
    for key in (a.table,) if a.table else TABLES:
        print(key, tables[key]['coverage'])
        for path, c in tables[key]['columns'].items():
            loc = [(part['caller'], part['n'], part['mem_off'])
                   for ev in c['evidence'] for part in ev['parts']]
            print(path, c['status'], c.get('fourcc'), c.get('wire_kind'), sorted(set(loc),key=str)[:3],
                  c['evidence'][0]['value'] if c['evidence'] else '-')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
