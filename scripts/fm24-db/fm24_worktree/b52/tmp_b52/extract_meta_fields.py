from __future__ import annotations
import json
import re
from pathlib import Path
import pefile

ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'reports/editor_gen/b52_evidence/rule_group_field_string_xrefs.json').read_text(encoding='utf-8'))
r=next(x for x in d['records'] if x['target_va']=='0x140f97ee2')
text=r['decompilation']
p=pefile.PE(str(ROOT/'input/editor.exe'),fast_load=True)
raw=(ROOT/'input/editor.exe').read_bytes();base=p.OPTIONAL_HEADER.ImageBase
pat=re.compile(r'sub_14080D1A0\(([^,]+),\s*(0x[0-9a-fA-F]+)LL,\s*(\d+),\s*0\);')
rows=[]
for m in pat.finditer(text):
 va=int(m.group(2),16);off=p.get_offset_from_rva(va-base);end=raw.find(b'\0',off);name=raw[off:end].decode('ascii','replace');code=int(m.group(3));rows.append({'ordinal':len(rows),'match_start':m.start(),'local':m.group(1).strip(),'field_va':hex(va),'field_name':name,'code_value':code,'code_hex':hex(code),'code_be':code.to_bytes(4,'big').decode('latin1')})
print('registered fields',len(rows))
for row in rows:
 if row['field_name'] in {'level','top_level','bottom_level','number_teams','main_stage_name','main_stage_name_2','sub_stage_name','sub_stage_name_2','type','competition','competition_2','competition_3','competition_4','requirements'} or row['field_name'].startswith('count_teams_from_stage_'):
  print(row)
