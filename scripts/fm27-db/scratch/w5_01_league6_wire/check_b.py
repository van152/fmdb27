import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import fm27_config as cfg
import w5_01_league6_wire_join as j
from collections import Counter
l=j.old.load
base=l(j.OUT/'league6_wire_schema.json')
if sys.argv[1:]==['freeze']:
 j.save(j.WORK/'w5_01_named_baseline.json',{k:{p:[c['fourcc'],c['owner_class'],c['mem_off']] for p,c in t['columns'].items() if c['status']=='named'} for k,t in base['tables'].items()})
else:
 f=l(j.wire.FACTORY)
 s=j.semantic(l(j.WORK/'replay.json'),l(j.WORK/'reader_lines.json'),l(j.BASE),l(cfg.FM27_SCHEMA_INDEX),l(j.EXT2/'fourcc_mem_map.json'),l(cfg.SCRATCH_DIR/'ext3_deep_closure/out/wire_closure_v2.json'),l(j.EXT2/'static_read_plan.json'),f,j.rtti_bases(j.u.Image(),f))
 for k,t in s['tables'].items():
  old=base['tables'][k]['columns']
  print(k,Counter(c['status'] for c in t['columns'].values()))
  print(' gained:',[(p,c['fourcc'],c['name_zh']) for p,c in t['columns'].items() if c['status']=='named' and old[p]['status']!='named'])
  print(' changed:',[(p,c.get('fourcc'),old[p]['fourcc']) for p,c in t['columns'].items() if old[p]['status']=='named' and c.get('fourcc')!=old[p]['fourcc']])
