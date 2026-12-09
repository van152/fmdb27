#!/usr/bin/env python3
"""Enumerate direct callers of NTC/NATION/table_extra_9 routines in task's isolated IDA DB."""
from __future__ import annotations
import argparse,json,sys
import fm27_config as cfg
TASK=cfg.SCRATCH_DIR/'w12_full_field_semantics'/'w2_ntc_nation'; DB=TASK/'fm27_editor_work.i64'; OUT=TASK/'out'/'ida'/'callers'
TARGETS=(0x140ad46f0,0x140adcea0,0x140ac2960,0x140abd160,0x140a6c150,0x141018940)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');p.add_argument('--limit',type=int,default=120);a=p.parse_args()
 if a.selftest: assert DB.is_file() and a.limit>0;print('selftest: isolated IDB ready');return 0
 try:
  sys.path.insert(0,str(cfg.IDA_LIB_DIR));import idapro
  r=idapro.open_database(str(DB),run_auto_analysis=False)
  if r not in (0,None):raise RuntimeError(f'open={r}')
  import ida_hexrays,idautils,ida_funcs
  if not ida_hexrays.init_hexrays_plugin():raise RuntimeError('Hex-Rays unavailable')
  OUT.mkdir(parents=True,exist_ok=True); rec=[]; callers=set()
  try:
   for va in TARGETS:
    refs=list(idautils.CodeRefsTo(va,False)); funcs=[]
    for ea in refs:
     f=ida_funcs.get_func(ea)
     if f:
      start=int(f.start_ea);funcs.append({'callsite':hex(ea),'caller':hex(start)});callers.add(start)
    rec.append({'target':hex(va),'xrefs':funcs})
   chosen=sorted(callers)[:a.limit]; decomp=[]
   for ea in chosen:
    c=ida_hexrays.decompile(ea)
    if c is None:continue
    dest=OUT/f'{ea:08x}.c';dest.write_text(str(c)+'\n',encoding='utf-8');decomp.append({'caller':hex(ea),'chars':len(str(c)),'file':str(dest.relative_to(TASK))})
  finally:idapro.close_database()
  (TASK/'out'/'xref_expansion.json').write_text(json.dumps({'targets':rec,'unique_callers':len(callers),'decompiled_callers':decomp,'limit':a.limit},indent=2)+'\n',encoding='utf-8')
  print(json.dumps({'unique_callers':len(callers),'decompiled':len(decomp)}));return 0
 except Exception as e:print(f'fatal: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
