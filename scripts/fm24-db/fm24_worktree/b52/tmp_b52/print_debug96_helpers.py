import json
from pathlib import Path
d=json.loads(Path('tmp_b52/debug96_conversion_helper_ida.json').read_text(encoding='utf-8'))
for r in d['records']:
    if int(r['target_va'],16) in (0x1404bc020,0x142c455b0,0x1417589f0):
        print('\n',r['target_va'],r['hexrays_status'],'\n',r.get('decompilation'))
