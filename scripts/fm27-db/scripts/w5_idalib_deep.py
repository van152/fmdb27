#!/usr/bin/env python3
"""Copy task-local IDB and extract Hex-Rays pseudocode for person paths; never touches source IDB."""
from __future__ import annotations
import argparse, hashlib, json, shutil, sys, time
from pathlib import Path
import fm27_config as cfg
IDA_PY=Path(r'<ida-root> Professional 9.4\idalib\python')
sys.path.insert(0,str(IDA_PY))
import idapro
import ida_auto, ida_funcs, ida_hexrays, ida_idaapi

ROOT=cfg.ROOT
OUT=ROOT/'scratch/w12_full_field_semantics/w5_people_hist_lang/out'
SOURCE=ROOT/'scratch/ext2_l3_semantics/fm27_editor_work.i64'
FUNCTIONS={
 'basic_person_reader':0x140C38DB0,'basic_getter':0x140C3A190,'basic_setter':0x140C3C9E0,
 'basic_table_reader':0x1406E88B0,'factory':0x1406FCAB0,'base_person_reader':0x140BF7840,
 'person_factory':0x140C09F10,'player_type1_reader':0x140CB0E50,'player_type2_reader':0x140D527E0,
 'player_type3_reader':0x1415064C0,'official_reader':0x14109EB30,'retired_reader':0x140CFA3C0,
 'player_getter':0x140D71390,'player_setter':0x140D14B50,'nonplayer_getter':0x140CB7890,
 'nonplayer_setter':0x140CB32C0,'nonplayer_attr_getter':0x140CC5A90,
 'npc_internal_attr_reader':0x140D50E25,'nonplayer_attr_setter_candidate':0x140CB32C0,
 'type1_main_reader':0x140CAEE00,'type2_main_reader':0x140D50C40,
 'common_reader_0':0x140D28550,'common_reader_1':0x140F20190,
 'type3_main_reader':0x141506290,'nonplayer_property_dispatch':0x140CB7890,
 'person_base_reader':0x140BF7840,
}
def main():
 p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true');a=p.parse_args()
 if a.selftest:
  if not SOURCE.is_file(): print('missing IDB',SOURCE);return 2
  print('source bytes',SOURCE.stat().st_size,'sha256',hashlib.sha256(SOURCE.read_bytes()).hexdigest());return 0
 OUT.mkdir(parents=True,exist_ok=True);copy=OUT/'fm27_editor_work.i64'
 if not copy.exists() or copy.stat().st_size!=SOURCE.stat().st_size: shutil.copy2(SOURCE,copy)
 meta={'source':str(SOURCE),'copy':str(copy),'copy_sha256':hashlib.sha256(copy.read_bytes()).hexdigest(),'binary_imagebase':'0x140000000','functions':{},'errors':[]}
 start=time.time()
 try:
  idapro.open_database(str(copy),True)
  ida_auto.auto_wait()
  if not ida_hexrays.init_hexrays_plugin(): raise RuntimeError('Hex-Rays unavailable')
  pseudodir=OUT/'hexrays';pseudodir.mkdir(exist_ok=True)
  for name,ea in FUNCTIONS.items():
   rec={'va':hex(ea),'rva':hex(ea-0x140000000)}
   try:
    f=ida_funcs.get_func(ea)
    if not f: raise ValueError('not a function boundary in IDB')
    cfunc=ida_hexrays.decompile(ea)
    if not cfunc: raise ValueError('decompiler returned null')
    text=str(cfunc); path=pseudodir/f'{name}_{ea:x}.c';path.write_text(text,encoding='utf-8')
    rec.update(start=hex(f.start_ea),end=hex(f.end_ea),size=f.end_ea-f.start_ea,pseudocode=str(path.relative_to(OUT)),chars=len(text),function_name=ida_funcs.get_func_name(ea))
   except Exception as ex: rec['error']=f'{type(ex).__name__}: {ex}';meta['errors'].append({'name':name,'error':rec['error']})
   meta['functions'][name]=rec
 finally:
  try:idapro.close_database()
  except Exception:pass
 meta['elapsed_seconds']=round(time.time()-start,2)
 (OUT/'idalib_decompilation_manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'idb_copy':str(copy),'functions_ok':sum('pseudocode'in x for x in meta['functions'].values()),'errors':meta['errors'],'elapsed':meta['elapsed_seconds']},indent=2))
 return 0
if __name__=='__main__':raise SystemExit(main())
