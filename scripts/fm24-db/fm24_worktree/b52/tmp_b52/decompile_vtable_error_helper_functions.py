from __future__ import annotations
import hashlib,json,re,sys
from pathlib import Path
import idapro
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'));db=ROOT/'tmp_b52'/'editor_merge_v2.i64';src=json.loads((ROOT/'tmp_b52'/'vtable_error_helper_intersection.json').read_text(encoding='utf8'));before=hashlib.sha256(db.read_bytes()).hexdigest()
idapro.enable_console_messages(False);rc=idapro.open_database(str(db),False)
if rc:raise SystemExit(f'open failed: {rc}')
import ida_funcs,ida_hexrays,ida_idaapi,ida_name
ida_hexrays.init_hexrays_plugin();owners=sorted({int(r['ida_function_start_va'],16) for r in src['intersection']['entries']});refs={v:[] for v in owners}
for e in src['intersection']['entries']:refs[int(e['ida_function_start_va'],16)].append(e)
rows=[]
for ix,va in enumerate(owners):
 fn=ida_funcs.get_func(va);text=None;status='no_function'
 if fn:
  try:
   cf=ida_hexrays.decompile(va,flags=ida_hexrays.DECOMP_NO_WAIT)
   if cf:text=str(cf);status='decompiled'
   else:status='decompiler_returned_none'
  except Exception as ex:status='exception';text=repr(ex)
 strings=list(dict.fromkeys(re.findall(r'sub_140809040\([^,]+,\s*(0x[0-9a-fA-F]+)',text or '')))
 rows.append({'ordinal':ix,'function_va':hex(va),'function_end_va':hex(fn.end_ea) if fn else None,'ida_name':ida_name.get_name(va) or None,'vtable_occurrence_count':len(refs[va]),'vtable_occurrences':refs[va],'hexrays_status':status,'error_string_va_candidates':strings,'decompilation':text})
 if ix%25==24:print('decompiled',ix+1,'/',len(owners))
idapro.close_database(True);after=hashlib.sha256(db.read_bytes()).hexdigest();out={'database':{'sha256_before':before,'sha256_after':after,'unchanged':before==after,'closed_with_save':True},'source_intersection':{'unique_function_count':len(owners),'vtable_entry_occurrence_count':len(src['intersection']['entries']),'error_helper_owner_count':src['error_helper']['unique_ida_owner_count']},'records':rows};path=ROOT/'tmp_b52'/'vtable_error_helper_functions_decomp.json';path.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8');print(path,'functions=',len(rows),'decompiled=',sum(r['hexrays_status']=='decompiled' for r in rows),'distinct_error_strings=',len({s for r in rows for s in r['error_string_va_candidates']}),'saved=',after)
