#!/usr/bin/env python3
"""Read-only lookup of FM27 game_plugin NTC/NATION RTTI and virtual method atlas entries."""
import argparse,json,sqlite3,sys
import fm27_config as cfg
TASK=cfg.SCRATCH_DIR/'w12_full_field_semantics'/'w2_ntc_nation'
RTTI=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'/'v2701_rtti_vtables.sqlite'
ATLAS=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
OUT=TASK/'out'/'game_plugin_ntc_nation_probe.json'
NAMES=('.?AVNATION@db@@','.?AVNATIONAL_TEAM_CONTAINER@db@@','.?AVGAME_NATIONAL_TEAM_CONTAINER@@')
CODES=('Ne11','Neu1','TCng','TCsn')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
 if a.selftest:
  assert all(len(s)==4 for s in CODES) and RTTI.is_file() and ATLAS.is_file();print('selftest: plugin atlases available');return 0
 try:
  c=sqlite3.connect(f'file:{RTTI.as_posix()}?mode=ro',uri=True);c.row_factory=sqlite3.Row
  classes=[]
  for name in NAMES:
   vs=[dict(x) for x in c.execute('select vftable_rva,type_name,object_offset,slot_count from vftables where type_name=?',(name,))]
   for v in vs:v['slots']=[dict(x) for x in c.execute('select slot,function_rva from virtual_slots where vftable_rva=?',(v['vftable_rva'],))]
   classes.extend(vs)
  metadata=dict(c.execute('select key,value from metadata where key in (\'binary\',\'sha256\',\'image_base\')').fetchall());c.close()
  pcon=sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True);pcon.row_factory=sqlite3.Row
  funcs=sorted({slot['function_rva'] for cl in classes for slot in cl.get('slots',[])})
  details=[]
  for fn in funcs:
   f=pcon.execute('select begin_rva,end_rva,size from functions where begin_rva=?',(fn,)).fetchone()
   calls=[dict(x) for x in pcon.execute('select insn_rva,target_rva,target_fn,kind from calls where fn_rva=?',(fn,))]
   details.append({'function_rva':fn,'function':dict(f) if f else None,'calls':calls})
  exact=[]
  for code in CODES:
   rows=pcon.execute('select rva,text from strings where text=?',(code,)).fetchall()
   exact.append({'code':code,'exact_plugin_string_hits':[dict(x) for x in rows]})
  pcon.close()
  out={'source':'FM27 game_plugin.dll read-only RTTI/vtable/function atlas','metadata':metadata,'classes':classes,'virtual_function_details':details,'fourcc_literal_search':exact,'conclusion':'No plugin function in these atlas results is yet tied to editor.exe NATIONAL_TEAM_CONTAINER offsets >=0x7b6; the game-plugin class/vtable layout is distinct. Do not treat these generic virtual slots as consumers of editor object offsets.'}
  OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(f'wrote {len(classes)} class-vtable rows and {len(details)} method records');return 0
 except Exception as e:print(f'fatal: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
