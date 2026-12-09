import sys,json
from pathlib import Path
sys.path.insert(0,r'<ida-root> Professional 9.4\idalib\python')
import idapro
p=Path(__file__).resolve().parent;idapro.open_database(str(p/'fm27_editor_work.i64'),run_auto_analysis=False)
import ida_hexrays,ida_funcs
res=[]
for va in [0x1401DCA30,0x1401DB990,0x1401DBC80]:
 f=ida_funcs.get_func(va)
 try:
  c=ida_hexrays.decompile(f);text=str(c);name=f'hexrays_{va:x}.c';(p/name).write_text(text,encoding='utf8');res.append({'va':hex(va),'start':hex(f.start_ea),'end':hex(f.end_ea),'lines':len(text.splitlines()),'file':name})
 except Exception as e:res.append({'va':hex(va),'error':str(e)})
(p/'ida_startup.json').write_text(json.dumps(res,indent=2),encoding='utf8');print(json.dumps(res,indent=2));idapro.close_database()
