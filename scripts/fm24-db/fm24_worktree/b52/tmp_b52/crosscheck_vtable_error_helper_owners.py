from __future__ import annotations
import hashlib,json,struct,sys
from collections import Counter
from pathlib import Path
import idapro
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'));db=ROOT/'tmp_b52'/'editor_merge_v2.i64';pepath=ROOT/'input'/'editor.exe';raw=pepath.read_bytes();db_before=hashlib.sha256(db.read_bytes()).hexdigest()
idapro.enable_console_messages(False);rc=idapro.open_database(str(db),False)
if rc:raise SystemExit(f'open failed: {rc}')
import ida_funcs,ida_idaapi,idautils,ida_name,focus_disasm,pefile
from b52_vtable_predicates import scan
focus_disasm.set_pe(pepath)
inv=scan(pepath);pe=pefile.PE(data=raw,fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
sections=[(s.VirtualAddress,s.PointerToRawData,s.SizeOfRawData,max(s.Misc_VirtualSize,s.SizeOfRawData)) for s in pe.sections]
def offva(va):
 r=va-base
 for start,fo,rawsize,vsize in sections:
  if start<=r<start+vsize and r-start<rawsize:return fo+r-start
 raise ValueError(f'unmapped vtable cell {va:#x}')
helper=0x140809040;helper_owners=set()
for x in idautils.XrefsTo(helper,0):
 owner=ida_funcs.get_func_start(x.frm)
 if owner!=ida_idaapi.BADADDR:helper_owners.add(owner)
targets=set();entry_rows=0;vtable_rows=[];entry_owner_counter=Counter();owner_rows=Counter();helper_target_entries=[];helper_targets=set()
for table in inv['vtable_records']:
 start=table['vtable_va'];count=table['method_count_static']; row={'vtable_va':hex(start),'type_name':table['type_name'],'method_count':count,'helper_method_entries':0,'helper_targets':[]}
 for slot in range(count):
  target=struct.unpack_from('<Q',raw,offva(start+slot*8))[0];entry_rows+=1;targets.add(target)
  owner=ida_funcs.get_func_start(target)
  if owner!=ida_idaapi.BADADDR:
   owner_rows[owner]+=1
   if owner in helper_owners:
    helper_target_entries.append({'vtable_va':hex(start),'type_name':table['type_name'],'slot':slot,'target_va':hex(target),'ida_function_start_va':hex(owner),'ida_name':ida_name.get_name(owner) or None})
    row['helper_method_entries']+=1;row['helper_targets'].append(hex(target));helper_targets.add(owner);entry_owner_counter['helper_owner']+=1
  else:entry_owner_counter['no_ida_owner']+=1
 if row['helper_method_entries']:vtable_rows.append(row)
idapro.close_database(True);db_after=hashlib.sha256(db.read_bytes()).hexdigest()
out={'database':{'sha256_before':db_before,'sha256_after':db_after,'unchanged':db_before==db_after,'closed_with_save':True},'source':{'vtable_count':len(inv['vtable_records']),'total_method_entries':entry_rows,'unique_method_targets':len(targets)},'error_helper':{'va':hex(helper),'unique_ida_owner_count':len(helper_owners)},'intersection':{'unique_helper_owner_functions_referenced_by_vftable_entries':len(helper_targets),'vtable_entry_occurrence_count_for_helper_owners':len(helper_target_entries),'entries':helper_target_entries,'tables':vtable_rows},'negative_scope':'This exact-IDB-owner intersection is a triage count only; matching an error-helper owner does not imply all vtable methods are predicates or the requested 640-item set.'}
p=ROOT/'tmp_b52'/'vtable_error_helper_intersection.json';p.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8');print('helper_owners',len(helper_owners),'vtable_entries',entry_rows,'unique_targets',len(targets),'matching_unique_owner_fns',len(helper_targets),'matching_vtable_entries',len(helper_target_entries),'tables_with_matches',len(vtable_rows),'db unchanged',db_before==db_after)
