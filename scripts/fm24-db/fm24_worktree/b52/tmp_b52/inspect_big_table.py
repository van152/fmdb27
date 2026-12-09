import idapro,ida_hexrays,ida_funcs,ida_bytes,pefile,struct
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64';print('open',idapro.open_database(str(p),False),flush=True);print('hex',ida_hexrays.init_hexrays_plugin(),flush=True)
exe=Path(__file__).resolve().parents[1]/'input'/'editor.exe'; raw=exe.read_bytes(); pe=pefile.PE(str(exe),fast_load=True); s=next(s for s in pe.sections if s.Name.rstrip(b'\0')==b'.debug'); off=s.PointerToRawData+0x141943e40-(pe.OPTIONAL_HEADER.ImageBase+s.VirtualAddress)
for i in range(0,30):
 va=struct.unpack_from('<Q',raw,off+8*i)[0];f=ida_funcs.get_func(va)
 print('\nSLOT',i,hex(va),'owner',hex(f.start_ea) if f else None,flush=True)
 if f:
  try:
   cf=ida_hexrays.decompile(f.start_ea)
   print(str(cf)[:1200] if cf else 'NONE',flush=True)
  except Exception as e: print('ERR',repr(e),flush=True)
idapro.close_database(False)
