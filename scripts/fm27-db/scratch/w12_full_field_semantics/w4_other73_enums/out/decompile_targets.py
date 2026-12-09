from __future__ import annotations
import json, sys, time
from pathlib import Path
root=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(root/'scripts'))
import fm27_config as cfg
sys.path.insert(0,str(cfg.IDA_LIB_DIR))
import idapro, ida_auto, ida_funcs, ida_hexrays
out=Path(__file__).resolve().parent
work=out/'fm27_editor_work.i64'
vas={0x140795a90,0x140818470,0x1408183f0,0x1405f6e00,0x1405f5f60,0x1405f6160,0x1405db130,0x1405dad20,0x1410c6430,0x140892f60,0x1401c5b00,0x1405efee0,0x1405dbe40,0x1405dbfc0}
print('targets',len(vas),flush=True)
rc=idapro.open_database(str(work),False)
print('open rc',rc,flush=True)
if rc: raise SystemExit(2)
try:
    ida_auto.enable_auto(False)
    if not ida_hexrays.init_hexrays_plugin(): raise RuntimeError('Hex-Rays unavailable')
    targetdir=out/'decompiled'
    targetdir.mkdir(exist_ok=True)
    rows=[]
    for va in sorted(vas):
        f=ida_funcs.get_func(va)
        if not f:
            rows.append({'va':hex(va),'status':'no_function'}); continue
        try:
            c=str(ida_hexrays.decompile(f.start_ea))
            p=targetdir/f'{f.start_ea:x}.c'
            p.write_text(c,encoding='utf-8')
            rows.append({'va':hex(va),'start':hex(f.start_ea),'end':hex(f.end_ea),'path':str(p.relative_to(out)),'status':'decompiled'})
        except Exception as e: rows.append({'va':hex(va),'start':hex(f.start_ea),'status':'error','error':str(e)})
    (out/'decompile_manifest.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
    print('decompiled',sum(x['status']=='decompiled' for x in rows),'of',len(rows),flush=True)
finally:
    idapro.close_database(False)
