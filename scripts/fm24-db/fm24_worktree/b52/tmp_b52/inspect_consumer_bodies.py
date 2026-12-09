import json
from pathlib import Path
d=json.loads(Path('tmp_b52/unconsumed_rule_field_consumers_ida.json').read_text(encoding='utf-8'))
for r in d['records']:
    if int(r['target_va'],16) not in (0x140d3e5e0,0x1409208f0,0x140ad8010):continue
    lines=(r.get('decompilation') or '').splitlines()
    print('\n###',r['target_va'],'lines',len(lines))
    print('\n'.join(lines[65:115]))
