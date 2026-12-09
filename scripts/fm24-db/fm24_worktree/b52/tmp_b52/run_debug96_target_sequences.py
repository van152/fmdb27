import json
from itertools import groupby
from pathlib import Path
d=json.loads(Path('reports/editor_gen/b52_evidence/debug96_table_triage.json').read_text(encoding='utf-8'))
entries=d['entries']
for key,group in groupby(entries,key=lambda r:r['target_va']):
    rows=list(group)
    if len(rows)>1:
        print(f"{rows[0]['index']:02d}-{rows[-1]['index']:02d} x{len(rows)} {key}")
