import json,re,sys
import fm27_config as cfg

def load(p):return json.loads(p.read_bytes())
W=cfg.SCRATCH_DIR/'w5_01_league6_wire'
E=cfg.SCRATCH_DIR/'ext2_l3_semantics/out'
s=load(W/'out/league6_wire_schema.json')
x=load(cfg.FM27_SCHEMA_INDEX)['fields']
fm=load(E/'fourcc_mem_map.json')

def code(n):return int(n,0).to_bytes(4,'big').decode('ascii',errors='replace')

if sys.argv[1]=='held':
 for k in ('server/3','client/3','server/21','client/21'):
  t=s['tables'][k];print(k,t['coverage'],t['variants']);
  for p,b in t['columns'].items():
   if b['status']!='held':continue
   e=b['evidence']; a=e[0]['parts'][0] if e else {}; l=a.get('allocation') or {}; rr=a.get('reader',{});
   print(p,b.get('wire_kind'),b.get('width'),a.get('caller'),rr.get('line'),a.get('mem_off'),l.get('inner'),l.get('routes',[])[:4],str(load(W/'replay.json')[k]['evidence'][p][0]['value'])[:64] if False else '',[(d['fourcc'],d.get('wire_slice_off'),d.get('width')) for d in b.get('verified_slices',[])])
elif sys.argv[1]=='case':
 for fn in sys.argv[2:]:
  text=(E/'ida/funcs'/f'{fn}.c').read_text().splitlines();print('FUNC',fn)
  for n,line in enumerate(text,1):
   match=re.search(r'(?:==|!=|case) (1\d{9}|0x[0-9A-Fa-f]{8})\b',line)
   if match:
    c=code(match[1]); print(n,c,x.get(c,{}).get('name'), ' | '.join(s.strip() for s in text[n:n+3])[:290])
elif sys.argv[1]=='xml':
 for cc,v in x.items():
  if any(re.search(p,str(v.get('sources'))+' '+str(v),re.I) for p in sys.argv[2:]):print(cc,v.get('name'),str(v)[:300])
else:
 for t in fm['tables']:
  if t['class'] not in sys.argv[1:]:continue
  print(t['class']);
  for cc,n in t['fourccs'].items():
   z=[]
   while n:
    if n.get('slot')=='slot02_get_set_prop':z.append((n['func_va'],n.get('line_no'),n.get('primary_off_int'),n.get('access_kind')))
    n=n.get('alt')
   if z:print(cc,x.get(cc,{}).get('name'),z)
