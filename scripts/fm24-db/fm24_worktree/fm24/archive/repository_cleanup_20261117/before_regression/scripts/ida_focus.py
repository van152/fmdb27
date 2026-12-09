"""Build a focused IDA database, never launch the game or apply patches."""
import argparse
import idapro
import json
import sys
import traceback
from pathlib import Path

import ida_auto
import ida_funcs
import ida_hexrays
import ida_lines
import ida_name
import ida_ua
import idautils

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'/'reverse_engineering'
OUT.mkdir(parents=True,exist_ok=True)
DECOMPILED=OUT/'decompiled'
DECOMPILED.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser(description='Focus-decompile VAs; default db ida/fm.i64 (fallback input/fm.exe).')
ap.add_argument('addresses',nargs='*',help='hex VAs, e.g. 0x1449A06C0')
ap.add_argument('--db',default=None,help='IDA database or raw binary to open (e.g. ida/editor_merge_v2.i64 or input/editor.exe)')
ap.add_argument('--pe',default=None,help='PE whose unwind table defines function bounds (default input/fm.exe; use input/editor.exe for editor VAs)')
args=ap.parse_args()
db=ROOT/'ida/fm.i64'
if args.db:
    cand=Path(args.db)
    if not cand.is_absolute(): cand=ROOT/cand
    if not cand.exists(): sys.exit(f'--db not found: {cand}')
    source=cand
else:
    source=db if db.exists() else ROOT/'input/fm.exe'
if args.pe:
    import focus_disasm
    focus_disasm.set_pe(args.pe)
from focus_disasm import owner, IMAGE_BASE
print('Opening',source,flush=True)
idapro.enable_console_messages(True)
if source.suffix=='.i64':
    open_opts=None
elif args.db:
    open_opts=f'-o{ROOT/"ida"/(source.stem+"_focus.i64")} -a-'
else:
    open_opts=f'-o{db} -a-'
rc=idapro.open_database(str(source),False,open_opts)
print('Open result',rc,'function count',ida_funcs.get_func_qty(),flush=True)
if rc: sys.exit(rc)
ida_auto.enable_auto(False)
symbol_file=ROOT/'analysis_symbols.json'
if symbol_file.exists():
    for address,name in json.loads(symbol_file.read_text(encoding='utf8')).items():
        ida_name.set_name(int(address,16),name,ida_name.SN_NOWARN)
addresses=[int(a,16) for a in args.addresses] or [0x14366f180,0x143675070,0x1436810b0]
hexrays=ida_hexrays.init_hexrays_plugin()
print('Hex-Rays available',hexrays,flush=True)
results=[]
for va in addresses:
    rec=owner(va)
    if not rec: continue
    start,end=rec[0]+IMAGE_BASE,rec[1]+IMAGE_BASE
    print('Analysing',hex(start),hex(end),flush=True)
    ea=start
    while ea<end:
        size=ida_ua.create_insn(ea)
        ea+=size or 1
    if ida_funcs.get_func(start) is None: ida_funcs.add_func(start,end)
    ida_auto.enable_auto(True)
    ida_auto.plan_and_wait(start,end)
    ida_auto.enable_auto(False)
    result={'va':hex(start),'end':hex(end)}
    if hexrays:
        try:
            cfunc=ida_hexrays.decompile(start,flags=ida_hexrays.DECOMP_NO_WAIT)
            text=str(cfunc) if cfunc else 'Decompilation returned None'
        except Exception:
            text=traceback.format_exc()
        (DECOMPILED/f'function_{start:x}.c').write_text(text,encoding='utf8')
        result['decompilation']=text[:150]
        print(text[:600],flush=True)
    result['xrefs']=[{'from':hex(x.frm),'type':x.type} for x in idautils.XrefsTo(start)]
    results.append(result)
idapro.close_database(True)
(OUT/'ida_focus_results.json').write_text(json.dumps(results,indent=2),encoding='utf8')
print('Saved',db,flush=True)
