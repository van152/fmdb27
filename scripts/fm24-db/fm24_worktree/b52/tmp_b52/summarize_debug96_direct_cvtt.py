import json
from pathlib import Path
d=json.loads(Path('reports/editor_gen/b52_evidence/debug96_table_triage.json').read_text(encoding='utf-8'))
counts={}
for e in d['entries']:counts[e['target_va']]=counts.get(e['target_va'],0)+1
for w in d['wrappers']:
    if w['first_instruction_shape']=='cvttss2si':print('count',counts[w['target_va']],w)
