import idapro,ida_bytes,ida_name,ida_funcs,idautils,ida_segment,ida_hexrays
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'; print('open',idapro.open_database(str(p),False),flush=True)
for a in [0x141868cc8]:
 print('VTABLE?',hex(a),'segment',ida_segment.get_segm_name(ida_segment.getseg(a)),'refs',[(hex(x.frm),x.type) for x in idautils.XrefsTo(a)][:100],flush=True)
 for i in list(range(0,10))+list(range(78,84))+[100,120]:
  v=ida_bytes.get_qword(a+8*i);f=ida_funcs.get_func(v)
  print(i,hex(a+8*i),hex(v),ida_name.get_name(v),'fn',hex(f.start_ea) if f else None,flush=True)
idapro.close_database(False)
