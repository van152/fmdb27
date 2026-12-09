from __future__ import annotations
import hashlib,json
from pathlib import Path
import idapro
ROOT=Path(__file__).resolve().parents[1]
db=ROOT/'tmp_b52'/'editor_merge_v2.i64'
targets=[0x1421ABB28,0x142958480]
before=hashlib.sha256(db.read_bytes()).hexdigest();idapro.enable_console_messages(True);rc=idapro.open_database(str(db),False)
if rc:raise SystemExit(f'open database failed: {rc}')
import ida_funcs,ida_hexrays,ida_idaapi,ida_name,idc,idautils
ida_hexrays.init_hexrays_plugin();rows=[]
for target in targets:
 refs=[]
 for x in idautils.XrefsTo(target,0):
  fn=ida_funcs.get_func_start(x.frm)
  rec={'from_va':hex(x.frm),'xref_type':x.type,'owner_va':hex(fn) if fn!=ida_idaapi.BADADDR else None,'disasm':idc.generate_disasm_line(x.frm,0)}
  if fn!=ida_idaapi.BADADDR:
   try:
    c=ida_hexrays.decompile(fn,flags=ida_hexrays.DECOMP_NO_WAIT);rec['function_name']=ida_name.get_name(fn) or None;rec['function_end_va']=hex(ida_funcs.get_func(fn).end_ea);rec['decompilation']=str(c) if c else None
   except Exception as e:rec['decompilation_error']=repr(e)
  refs.append(rec)
 rows.append({'target_va':hex(target),'xrefs':refs})
idapro.close_database(True);after=hashlib.sha256(db.read_bytes()).hexdigest();out={'database':{'sha256_before':before,'sha256_after':after,'unchanged':before==after,'closed_with_save':True},'records':rows};p=ROOT/'tmp_b52'/'reloc_end_callers_ida.json';p.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8');print(p,'xrefs=',sum(len(r['xrefs']) for r in rows),'unchanged=',before==after)
