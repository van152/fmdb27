import json,re
from pathlib import Path
p=json.loads(Path('tmp_b52/unconsumed_rule_field_consumers_ida.json').read_text(encoding='utf-8'))
for r in p['records']:
    if int(r['target_va'],16) not in (0x140d3e5e0,0x1409208f0,0x140ad8010):continue
    t=r.get('decompilation') or ''
    print('\n###',r['target_va'],'len',len(t),'errors',r.get('error_string_va_candidates'))
    print('\n'.join(t.splitlines()[:65]))
    for needle in ['0x141906BEE','sub_140809040']:
        inds=[m.start() for m in re.finditer(re.escape(needle),t,re.I)]
        if inds:
            print('\n-- contexts',needle,'--')
            for i in inds[:5]:print(t[max(0,i-500):min(len(t),i+700)])
