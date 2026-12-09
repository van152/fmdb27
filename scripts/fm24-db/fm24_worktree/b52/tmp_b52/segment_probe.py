from pathlib import Path
import idapro
import ida_segment
import ida_idaapi
import ida_bytes
import ida_funcs
import idautils
ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'tmp_b52'/'editor_merge_v2.i64'
rc=idapro.open_database(str(DB),False)
if rc: raise SystemExit(f'open failed: {rc}')
for va in [0x1417d6dd0,0x141943e40,0x141759000,0x1404a5bd0,0x142bc5fb0]:
 s=ida_segment.getseg(va)
 print('VA',hex(va),'seg',None if not s else (hex(s.start_ea),hex(s.end_ea),ida_segment.get_segm_name(s)), 'byte',hex(ida_bytes.get_wide_byte(va)),'func',hex(ida_funcs.get_func_start(va)),'xrefs',[(hex(x.frm),x.type) for x in idautils.XrefsTo(va,0)][:5])
print('segments:')
ea=ida_segment.get_first_segment_ea()
while ea != ida_idaapi.BADADDR:
 s=ida_segment.getseg(ea);print(hex(s.start_ea),hex(s.end_ea),ida_segment.get_segm_name(s));ea=ida_segment.get_next_segment_ea(ea)
idapro.close_database(True)
