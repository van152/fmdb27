#!/usr/bin/env python3
"""Decompile NTC/NATION/table_extra_9 target functions from this task's isolated IDA copy."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import fm27_config as cfg
TASK = cfg.SCRATCH_DIR / 'w12_full_field_semantics' / 'w2_ntc_nation'
DB = TASK / 'fm27_editor_work.i64'
OUT = TASK / 'out' / 'ida'
VAS = (0x140ad46f0,0x140adcea0,0x140ac2960,0x140abd160,0x140a6c150,0x141018940)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
    if a.selftest:
        assert DB.is_file() and all(v>=0x140000000 for v in VAS);print('selftest: isolated DB and six VAs valid');return 0
    try:
        sys.path.insert(0,str(cfg.IDA_LIB_DIR));import idapro
        opened=idapro.open_database(str(DB),run_auto_analysis=False)
        if opened not in (0,None): raise RuntimeError(f'open_database returned {opened}')
        import ida_hexrays
        if not ida_hexrays.init_hexrays_plugin(): raise RuntimeError('Hex-Rays plugin unavailable')
        OUT.mkdir(parents=True,exist_ok=True); records=[]
        try:
            for va in VAS:
                c=ida_hexrays.decompile(va)
                if c is None: records.append({'va':hex(va),'status':'no_decompilation'});continue
                text=str(c);dest=OUT/f'{va:08x}.c';dest.write_text(text+'\n',encoding='utf-8')
                records.append({'va':hex(va),'status':'decompiled','chars':len(text),'file':str(dest.relative_to(TASK))})
        finally:idapro.close_database()
        (TASK/'out'/'idalib_decompilation.json').write_text(json.dumps({'database_copy':str(DB.relative_to(TASK)),'binary':'editor.exe','imagebase':'0x140000000','records':records},indent=2)+'\n',encoding='utf-8')
        print(json.dumps(records));return 0 if all(r['status']=='decompiled' for r in records) else 1
    except Exception as e:print(f'fatal: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
