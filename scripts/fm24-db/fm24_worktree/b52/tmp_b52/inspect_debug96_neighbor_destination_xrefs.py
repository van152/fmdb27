from pathlib import Path
import idapro
ROOT=Path(__file__).resolve().parents[1];db=ROOT/'tmp_b52'/'editor_merge_v2.i64'
targets=[0x142BC9920,0x142BC9C90,0x142BE9A70,0x142BE9B70,0x142BEA6A0,0x142BEAC70]
idapro.enable_console_messages(False);rc=idapro.open_database(str(db),False)
if rc:raise SystemExit(rc)
import ida_funcs,ida_idaapi,idc,idautils
for target in targets:
 print('\nTARGET',hex(target),'ida_func',hex(ida_funcs.get_func_start(target)))
 for x in idautils.XrefsTo(target,0):
  fn=ida_funcs.get_func_start(x.frm)
  print(' xref',hex(x.frm),'type',x.type,'owner',hex(fn) if fn!=ida_idaapi.BADADDR else None,'insn',idc.generate_disasm_line(x.frm,0))
idapro.close_database(True)
