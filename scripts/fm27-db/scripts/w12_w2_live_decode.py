#!/usr/bin/env python3
"""Summarize authorized live NTC object bytes at requested internal and named offsets."""
import argparse,json,sys
import fm27_config as cfg
TASK=cfg.SCRATCH_DIR/'w12_full_field_semantics'/'w2_ntc_nation'; SRC=TASK/'out'/'live_memory_scan.json'; HANDLER=TASK/'out'/'ntc_direct_handler_cases.json'; OUT=TASK/'out'/'live_object_offset_profiles.json'
OFFSETS=sorted(set([0x7b6,*range(0x820,0x839),0x87b,0x880,0x881,0x887,0x888,0x87e,0x884,0x88f,0x890,0x891,0x892,0x893,0x894,0x895,0x896,0x897]))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
 if a.selftest: assert all(0<=x<0x900 for x in OFFSETS);print('selftest: offsets within captured NTC object span');return 0
 try:
  d=json.loads(SRC.read_text(encoding='utf-8')); objs=d['scan']['ntc']; rows=[]
  handler=json.loads(HANDLER.read_text(encoding='utf-8'))
  offsets=sorted(set(OFFSETS+[off for case in handler['cases'] for off in case.get('direct_object_offsets',[])]))
  for o in objs:
   b=bytes.fromhex(o['hex']); prof={}
   for off in offsets:
    prof[f'0x{off:x}']=b[off:off+1].hex() if off<len(b) else None
   rows.append({'object':o['object'],'ordinal':int.from_bytes(b[8:12],'little'),'word_0c':int.from_bytes(b[12:16],'little'),'bytes_by_offset':prof})
  stats={}
  for off in offsets:
   vals=[r['bytes_by_offset'][f'0x{off:x}'] for r in rows]
   stats[f'0x{off:x}']={'distinct_byte_values':len(set(vals)),'values':sorted(set(vals))}
  bindings=[]
  for case in handler['cases']:
   for off in case.get('direct_object_offsets',[]):
    key=f'0x{off:x}'
    bindings.append({'fourcc':case['fourcc'],'english_name':case.get('official_english_name'),'chinese_name':case.get('chinese_name'),'object_offset':key,'static_type':case.get('xml_type'),'runtime_byte_profile':stats.get(key)})
  out={'evidence':'L4 read-only snapshot; vtable-matched runtime objects; offset labels are linked only where separately confirmed by the L3 handler case','pid':d['pid'],'binary_path':d['verified_image'],'object_count':len(rows),'offsets':offsets,'objects':rows,'profiles':stats,'handler_bindings':bindings}
  OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(f'wrote profiles for {len(rows)} objects and {len(offsets)} offsets');return 0
 except Exception as e:print(f'fatal: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
