import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import fm27_config as cfg
import w5_01_league6_wire_join as j
from collections import defaultdict
import re
load=j.old.load
xml=load(cfg.FM27_SCHEMA_INDEX)
sc=j.bind.index(load(j.EXT2/'fourcc_mem_map.json'))
s=load(j.OUT/'league6_wire_schema.json')['tables']
def cc(n): return int(n).to_bytes(4,'big').decode('ascii',errors='replace')
if sys.argv[1]=='codes':
 for k in sys.argv[2:]:
  c=cc(k) if k.isdecimal() else k
  print(c,xml['fields'].get(c,{}).get('name'))
elif sys.argv[1]=='xml':
 for c,f in xml['fields'].items():
  if any(sys.argv[2].lower() in file.lower() for file in f['files']): print(c,f['name'],f['files'])
elif sys.argv[1]=='nodes':
 for (cl,c), ns in sc.items():
  if cl!=sys.argv[2] or c not in xml['fields']: continue
  print(c,xml['fields'][c]['name'],[(n['func_va'][5:],n['line_no'],n.get('primary_off_int'),n.get('width'),n['access_kind']) for n in ns][:4])
elif sys.argv[1]=='held':
 t=s['server/'+sys.argv[2]]
 for path,c in t['columns'].items():
  if c['status']!='held': continue
  refs=set((p['caller'],p['n'],p.get('mem_off'),p['reader'].get('line'),p.get('allocation_class')) for e in c['evidence'] for p in e['parts'])
  if refs: print(path,*sorted(refs,key=str))
else:
 for c in sys.argv[2:]:
  for (cl,code),ns in sc.items():
   if code==c: print(cl,c,[(n['file'],n['line_no'],n.get('primary_off_int')) for n in ns])
