import sys,json
from pathlib import Path
sys.path.insert(0,r'<ida-root> Professional 9.4\idalib\python')
import idapro
p=Path(__file__).resolve().parent
idb=str(p/'fm27_editor_work.i64')
opened=idapro.open_database(idb,run_auto_analysis=False)
print('opened',opened)
import ida_hexrays, ida_funcs, idaapi
if not ida_hexrays.init_hexrays_plugin(): raise RuntimeError('Hex-Rays unavailable')
vas=[0x140F9D460,0x1407EE200,0x14080B800,0x140811A00,0x140A999B0,0x140BE82D0,0x1407F7430,0x1407F8380,0x1408ED8B0,0x1408FC8C0,0x1408FACE0,0x140A83DF0,0x140AB5100,0x140AC2960,0x140BEB2D0,0x140AAADC0,0x140AAF3F0,0x140FFBEA0,0x140C0B550,0x140C4F300,0x140C57DF0,0x140D3BF70,0x1413412E0,0x141342C60]
records=[]
for va in vas:
 f=ida_funcs.get_func(va)
 if not f:
  records.append({'va':hex(va),'error':'no function'});continue
 try:
  c=ida_hexrays.decompile(f)
  text=str(c)
  (p/f'hexrays_{va:x}.c').write_text(text,encoding='utf-8')
  records.append({'va':hex(va),'start':hex(f.start_ea),'end':hex(f.end_ea),'bytes':f.end_ea-f.start_ea,'decompiled':True,'lines':len(text.splitlines()),'file':f'hexrays_{va:x}.c'})
 except Exception as e: records.append({'va':hex(va),'error':repr(e)})
(p/'ida_run.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print(json.dumps(records,indent=2))
idapro.close_database()
