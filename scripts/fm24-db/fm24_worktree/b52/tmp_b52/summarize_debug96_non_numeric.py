import json
from pathlib import Path
d=json.loads(Path('reports/editor_gen/b52_evidence/debug96_table_triage.json').read_text(encoding='utf-8'))
for r in d['ida']['destination_functions']:
    if r['hexrays_status']!='decompiled' or r['numeric_conversion_helper_reference']:
        continue
    text=r['decompilation'] or ''
    print('\n###',r['target_va'],'err',r['error_helper_owner'],'len',len(text))
    print('\n'.join(text.splitlines()[:24]))
