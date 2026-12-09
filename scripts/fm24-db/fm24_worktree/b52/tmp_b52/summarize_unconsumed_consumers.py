import json
from pathlib import Path
d=json.loads(Path('tmp_b52/unconsumed_rule_field_consumers_ida.json').read_text(encoding='utf-8'))
for r in d['records']:
    if int(r['target_va'],16) in (0x140d3e5e0,0x1409208f0,0x140ad8010):
        print(r['target_va'],'name',r['ida_name'],'error_helper_calls',r['error_helper_calls'],'error_string_va_candidates',r.get('error_string_va_candidates'))
