"""Build focused IDA database for editor.exe and analyse enum-table lookup code.

Never launches the game or applies patches. All output stays in the workspace.
"""
import idapro
import json
import sys
import traceback
from pathlib import Path

import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_name
import ida_ua
import idautils

ROOT = Path(__file__).resolve().parents[1]
db = ROOT / 'ida/editor.i64'
source = db if db.exists() else ROOT / 'input/editor.exe'
print('Opening', source, flush=True)
idapro.enable_console_messages(True)
rc = idapro.open_database(str(source), False, None if source == db else f'-o{db} -a-')
print('Open result', rc, 'function count', ida_funcs.get_func_qty(), flush=True)
if rc:
    sys.exit(rc)
ida_auto.enable_auto(False)

TASKS = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}

hexrays_ok = ida_hexrays.init_hexrays_plugin()
print('Hex-Rays available', hexrays_ok, flush=True)

results = {}
for label, spec in TASKS.items():
    kind = spec.get('kind', 'decompile')
    vas = [int(v, 16) if isinstance(v, str) else v for v in spec['vas']]
    for va in vas:
        try:
            if kind == 'decompile':
                # create instructions in a window and make a function
                start = va
                size = spec.get('size', 0x800)
                end = start + size
                ea = start
                while ea < end:
                    n = ida_ua.create_insn(ea)
                    ea += n or 1
                if ida_funcs.get_func(start) is None:
                    ida_funcs.add_func(start, None)
                ida_auto.enable_auto(True)
                ida_auto.plan_and_wait(start, end)
                ida_auto.enable_auto(False)
                func = ida_funcs.get_func(start)
                entry = func.start_ea if func else start
                if func and entry != start:
                    # walk back to true function start
                    start = entry
                cfunc = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
                text = str(cfunc) if cfunc else 'DECOMP_FAILED'
                out = ROOT / 'reports' / f'editor_enum_{label}_{start:x}.c'
                out.write_text(text, encoding='utf-8')
                results[f'{label}:{start:x}'] = str(out)
                print('Wrote', out, flush=True)
                print(text[:900], flush=True)
            elif kind == 'xrefs':
                xr = [{'from': hex(x.frm), 'type': x.type} for x in idautils.XrefsTo(va)]
                results[f'xrefs:{va:x}'] = xr
                print('xrefs to', hex(va), xr[:20], flush=True)
        except Exception:
            print('ERROR', label, hex(va), traceback.format_exc(), flush=True)
            results[f'{label}:{va:x}'] = traceback.format_exc()

ida_pro_close = getattr(idapro, 'close_database', None)
if ida_pro_close:
    ida_pro_close(True)
out = ROOT / 'reports/editor_enum_results.json'
out.write_text(json.dumps(results, indent=1), encoding='utf8')
print('Saved', out, flush=True)
