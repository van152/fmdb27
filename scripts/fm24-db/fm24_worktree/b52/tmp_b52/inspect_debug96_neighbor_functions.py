from __future__ import annotations
import hashlib,json
from pathlib import Path
import idapro
ROOT=Path(__file__).resolve().parents[1]
db=ROOT/'tmp_b52'/'editor_merge_v2.i64'
targets=[0x1404A5D70,0x1404A5DB0,0x1404A8060,0x1404A80B0,0x1404A80E0,0x1404A8180,0x1404A5E20,0x1404A5EC0,0x1404A5FE0,0x1404A5C40,0x1404A5C80]
before=hashlib.sha256(db.read_bytes()).hexdigest()
idapro.enable_console_messages(True)
rc=idapro.open_database(str(db),False)
if rc:raise SystemExit(f'open database failed: {rc}')
import ida_funcs,ida_hexrays,ida_idaapi,ida_name,idc,idautils
ida_hexrays.init_hexrays_plugin()
rows=[]
for target in targets:
    fn=ida_funcs.get_func(target)
    start=fn.start_ea if fn else ida_funcs.get_func_start(target)
    end=fn.end_ea if fn else None
    xrefs=[]
    for x in idautils.XrefsTo(target,0):
        owner=ida_funcs.get_func_start(x.frm)
        xrefs.append({'from_va':hex(x.frm),'type':x.type,'owner_va':hex(owner) if owner!=ida_idaapi.BADADDR else None,'disasm':idc.generate_disasm_line(x.frm,0)})
    status='no_function'
    decomp=None
    if start!=ida_idaapi.BADADDR:
        f=ida_funcs.get_func(start)
        if f: end=f.end_ea
        try:
            c=ida_hexrays.decompile(start,flags=ida_hexrays.DECOMP_NO_WAIT)
            if c:status='decompiled';decomp=str(c)
            else:status='decompiler_none'
        except Exception as e:status='decompile_exception';decomp=repr(e)
    rows.append({'target_va':hex(target),'name':ida_name.get_name(target) or None,'function_start_va':hex(start) if start!=ida_idaapi.BADADDR else None,'function_end_va':hex(end) if end else None,'xrefs_to':xrefs,'hexrays_status':status,'decompilation':decomp})
idapro.close_database(True)
after=hashlib.sha256(db.read_bytes()).hexdigest()
out={'database':{'sha256_before':before,'sha256_after':after,'unchanged':before==after,'closed_with_save':True},'records':rows}
path=ROOT/'tmp_b52'/'debug96_neighbor_functions_ida.json';path.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
print(path,'functions=',sum(x['hexrays_status']=='decompiled' for x in rows),'xrefs=',sum(len(x['xrefs_to']) for x in rows),'unchanged=',before==after)
