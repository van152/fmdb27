import idapro,ida_hexrays,ida_funcs,ida_name,ida_xref,idautils
from pathlib import Path
root=Path(__file__).resolve().parents[1];print('open',idapro.open_database(str(root/'tmp_b52'/'editor_merge_v2.i64'),False),flush=True);print('hex',ida_hexrays.init_hexrays_plugin(),flush=True)
for va in [0x1447e7980,0x1447e78b8,0x140981550,0x140970e00,0x1404684f0,0x140558510,0x140e09ab0,0x140e3dc30,0x140e9c330,0x14132ad70,0x14149af10,0x1415a3400,0x1415cdc20,0x1415d62c0,0x14168b140]:
 f=ida_funcs.get_func(va);print('\nFUNC',hex(va),ida_name.get_name(va),'owner',hex(f.start_ea) if f else None,'xrefs',[(hex(x.frm),x.type) for x in idautils.XrefsTo(va)][:20],flush=True)
 if f:
  try:
   c=ida_hexrays.decompile(f.start_ea);print(str(c)[:3000] if c else 'NONE',flush=True)
  except Exception as e:print('ERROR',repr(e),flush=True)
idapro.close_database(False)
