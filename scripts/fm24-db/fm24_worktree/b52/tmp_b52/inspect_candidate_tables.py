import idapro, ida_segment, ida_funcs, ida_bytes, ida_xref, ida_name, ida_hexrays, idautils
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'
rc=idapro.open_database(str(p),False)
print('open',rc,flush=True)
for start,n in [(0x1421a8960,385),(0x142955140,348)]:
    print('\nTABLE',hex(start),'n',n,'end',hex(start+n*8),flush=True)
    for ea in (start-16,start,start+80*8,start+n*8):
        print('at',hex(ea),'qword',hex(ida_bytes.get_qword(ea)),'name',ida_name.get_name(ea),'refs',[(hex(x.frm),x.type) for x in idautils.XrefsTo(ea)][:20],flush=True)
    for i in [0,1,2,10,79,80,81,n-1]:
        ea=start+i*8; v=ida_bytes.get_qword(ea)
        print('slot',i,hex(ea),hex(v),ida_name.get_name(v),'fn',ida_funcs.get_func(v).start_ea if ida_funcs.get_func(v) else None,'refs',[(hex(x.frm),x.type) for x in idautils.XrefsTo(ea)][:8],flush=True)
    v=ida_bytes.get_qword(start+80*8)
    try:
        h=ida_hexrays.init_hexrays_plugin(); c=ida_hexrays.decompile(v) if h else None
        print('DECOMP slot80',str(c)[:5000] if c else 'NONE',flush=True)
    except Exception as e: print('decomp error',e,flush=True)
print('HEX',ida_hexrays.init_hexrays_plugin(),flush=True)
for va in [0x140981550,0x140970e00,0x143de3d20,0x143041db0]:
    try:
        cf=ida_hexrays.decompile(va)
        print('decomp',hex(va),bool(cf),str(cf)[:800] if cf else None,flush=True)
    except Exception as e: print('error',hex(va),repr(e),flush=True)
idapro.close_database(False)
