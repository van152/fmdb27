#!/usr/bin/env python3
"""Hex-Rays existing static reader functions using only the task-local IDB copy."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'scripts'))
import fm27_config as cfg
sys.path.insert(0,str(cfg.IDA_LIB_DIR))
IDB=Path(__file__).resolve().parent/'fm27_editor_work.i64'
OUT=Path(__file__).resolve().parent/'hexrays'
TARGETS={
 'summary_load_140c82870':0x140C82870,'summary_open_helper_1408bfbd0':0x1408BFBD0,
 'summary_nation_vectors_140c8ad50':0x140C8AD50,'summary_db_record_140c8dee0':0x140C8DEE0,
 'summary_stage_140c8e6d0':0x140C8E6D0,'summary_nation_gender_140c852f0':0x140C852F0,
 'summary_person_140c86390':0x140C86390,'summary_person_aux_140c8fa20':0x140C8FA20,
 'summary_metric_140bd5770':0x140BD5770,'summary_stage_name_140c8f640':0x140C8F640,
 'summary_vec_1401a3c90':0x1401A3C90,'summary_vec_140147940':0x140147940,
 'summary_blob_140001a00':0x140001A00,'summary_config_140c8fbf0':0x140C8FBF0,
 'summary_database_summary_vslot0_140c86880':0x140C86880,'load_database_1401dbc80':0x1401DBC80,
 'load_database_caller_1401db990':0x1401DB990,'load_db_callsite_140044540':0x140044540,
 'load_db_callsite_14014a1a0':0x14014A1A0,'summary_reader_caller_140083280':0x140083280,
 'summary_reader_caller_140711870':0x140711870,'summary_reader_caller_14071f820':0x14071F820,
 'special_simple_vars_1406e40f0':0x1406E40F0,'special_extra3_1408ccdc0':0x1408CCDC0,
 'special_extra9_140a6c150':0x140A6C150,'special_extra24_140a9aa10':0x140A9AA10,
 'special_extra9_poly_141018940':0x141018940,
}
def main():
 if not IDB.is_file(): raise SystemExit('task-local IDB copy missing')
 import idapro,ida_auto,ida_funcs,ida_hexrays
 result={'idb':str(IDB),'imagebase':'0x140000000','targets':{},'elapsed':None}; t=time.time()
 idapro.open_database(str(IDB),True)
 try:
  ida_auto.auto_wait()
  if not ida_hexrays.init_hexrays_plugin(): raise RuntimeError('Hex-Rays plugin unavailable')
  OUT.mkdir(parents=True,exist_ok=True)
  for name,ea in TARGETS.items():
   rec={'va':hex(ea),'rva':hex(ea-0x140000000)}
   try:
    fn=ida_funcs.get_func(ea)
    if not fn: raise ValueError('not an IDA function boundary')
    cf=ida_hexrays.decompile(ea)
    if cf is None: raise ValueError('decompile returned null')
    path=OUT/f'{name}.c'; path.write_text(str(cf)+'\n',encoding='utf-8')
    rec.update(status='decompiled',function_name=ida_funcs.get_func_name(ea),start=hex(fn.start_ea),end=hex(fn.end_ea),bytes=fn.end_ea-fn.start_ea,output=str(path.relative_to(OUT.parent)))
   except Exception as e: rec.update(status='held',error=f'{type(e).__name__}: {e}')
   result['targets'][name]=rec
 finally:
  try:idapro.close_database()
  except Exception:pass
 result['elapsed']=round(time.time()-t,2)
 p=OUT.parent/'idalib_manifest.json';p.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'decompiled':sum(x['status']=='decompiled' for x in result['targets'].values()),'held':sum(x['status']!='decompiled' for x in result['targets'].values()),'elapsed':result['elapsed'],'manifest':str(p)}))
 return 0 if any(x['status']=='decompiled' for x in result['targets'].values()) else 1
if __name__=='__main__': raise SystemExit(main())
