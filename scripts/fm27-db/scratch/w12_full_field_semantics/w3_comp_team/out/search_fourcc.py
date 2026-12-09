import sys
from pathlib import Path
sys.path.insert(0,r'<ida-root> Professional 9.4\idalib\python')
import idapro
from pathlib import Path
p=Path(__file__).resolve().parent
idapro.open_database(str(p/'fm27_editor_work.i64'),run_auto_analysis=False)
import ida_bytes,ida_ida,ida_funcs,ida_name,ida_hexrays,idaapi
import json
codes=['Ccre','ccrt','Clmf','Cuf1','TCln','Tlps','Tolp','Tlpn','Tlpo','cann','idms','stan','CHst','YDpH','ifmh','vrvr']
lo,hi=ida_ida.inf_get_min_ea(),ida_ida.inf_get_max_ea(); results=[]; seen=set()
for code in codes:
 for patname,pat in [('ascii',code.encode()),('reverse',code[::-1].encode())]:
  cur=lo
  while cur<hi:
   try: hit=ida_bytes.find_bytes(pat,cur,range_end=hi)
   except Exception as e: results.append({'code':code,'err':str(e)});break
   if hit==idaapi.BADADDR: break
   fn=ida_funcs.get_func(hit); start=fn.start_ea if fn else hit
   key=(code,hit)
   if key not in seen:
    seen.add(key); rec={'code':code,'pattern':patname,'hit':hex(hit),'function':hex(start),'function_end':hex(fn.end_ea) if fn else None,'function_name':ida_name.get_name(start)};results.append(rec)
   cur=hit+1
(p/'fourcc_search.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
print('hits',len(results));print(json.dumps(results[:100],indent=2))
idapro.close_database()
