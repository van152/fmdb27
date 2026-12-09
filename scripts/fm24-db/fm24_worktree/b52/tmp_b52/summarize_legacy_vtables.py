import json
from pathlib import Path
for f in ('reports/editor_fmf/ida_vtable_methods.json','reports/editor_fmf/raw_vtables.json'):
    d=json.loads(Path(f).read_text(encoding='utf-8'))
    print(f,type(d).__name__,len(d))
    if isinstance(d,list):
        print('firstkeys',list(d[0]) if d else [],'method_counts',[len(x.get('methods',[])) for x in d[:5]])
    else:
        print('keys',list(d)[:20])
