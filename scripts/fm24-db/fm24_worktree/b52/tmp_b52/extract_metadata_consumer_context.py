import json
import re
from pathlib import Path

d=json.loads(Path('tmp_b52/unconsumed_rule_field_consumers_ida.json').read_text(encoding='utf-8'))
codes={'msn2':int.from_bytes(b'msn2','big'),'sbs2':int.from_bytes(b'sbs2','big'),'ntm2':int.from_bytes(b'ntm2','big')}
print({k:hex(v) for k,v in codes.items()})
for r in d['records']:
    if int(r['target_va'],16) not in (0x140d3e5e0,0x1409208f0,0x140ad8010):
        continue
    text=r.get('decompilation') or ''
    print('\n###',r['target_va'],'name',r.get('ida_name'),'len',len(text))
    for name,value in codes.items():
        inds=[m.start() for m in re.finditer(str(value),text)]
        if not inds:
            continue
        print(name,hex(value),'count',len(inds))
        for i in inds[:10]:
            print(text[max(0,i-400):min(len(text),i+500)].replace('\n',' '))
