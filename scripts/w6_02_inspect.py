"""Inspect ta<redacted>local IDA evidence, including 4CC immediates in machine code."""
from __future__ import annotations

import argparse
import json
import re

import fm27_config as cfg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file')
    p.add_argument('pattern')
    p.add_argument('--context', type=int, default=4)
    a = p.parse_args()
    ida = cfg.SCRATCH_DIR / 'w6_02_comp_team' / 'ida'
    d = json.loads((ida / (a.file + '.json')).read_bytes())
    x = json.loads(cfg.FM27_SCHEMA_INDEX.read_bytes())['fields']
    if a.pattern.isdecimal() and 'lines' in d:
        n = int(a.pattern)
        text = (ida / (a.file + '.c')).read_text(encoding='utf8').splitlines()
        for i in range(max(1,n-a.context), min(n+a.context,len(text))+1):
            print(i, text[i-1], {k:d['asm'][k] for k in d['lines'].get(str(i),())})
    else:
        entries = list(d['asm'].items())
        selected = set()
        for i, (va, asm) in enumerate(entries):
            if re.search(a.pattern, va+' '+asm, flags=re.I):
                selected.update(range(max(i-a.context, 0), min(i+a.context+1, len(entries))))
        for i in sorted(selected):
            if i-1 not in selected:
                print('---')
            va, asm = entries[i]
            end = re.search(r', (0?[0-9a-f]{8})h$', asm, re.I)
            if end:
                code = int(end[1], 16).to_bytes(4, 'big').decode('latin1')
                if all(32 <= ord(c) < 127 for c in code):
                    asm += f'  {code!r} {x.get(code, {}).get("name")}'
            print(va, asm)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
