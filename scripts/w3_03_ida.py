"""Dump ta<redacted>local static editor evidence, never open the source IDB."""
import re
import shutil
import sys
import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w3_03_summary_named'

def main():
    WORK.mkdir(exist_ok=True)
    dst = WORK / 'fm27_editor_work.i64'
    if not dst.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, dst)
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    if idapro.open_database(str(dst), False):
        return 2
    try:
        import ida_funcs, ida_hexrays, ida_name, idautils
        import ida_bytes
        out = WORK / 'ida'
        out.mkdir(exist_ok=True)
        todo = [0x140c8fc2e, 0x140c80d86]
        for arg in sys.argv[1:]:
            if ':' in arg:
                start, end = (int(s, 16) for s in arg.split(':'))
                todo.extend(idautils.Functions(start, end))
                continue
            ea = int(arg.lstrip('x'), 16)
            if arg.startswith('x'):
                refs = [x.frm for x in idautils.XrefsTo(ea)]
                if len(refs) > 100:
                    refs = [v for v in refs if 0x140c70000 <= v < 0x140ca0000]
                print(hex(ea), 'refs', list(map(hex, refs)), flush=True)
                todo.extend(refs)
            else:
                todo.append(ea)
        with (out / 'names.txt').open('w', encoding='utf8') as f:
            for ea, name in idautils.Names():
                if 'DATABASE_SUMMARY' in name or 'fm_db_summary' in name.lower():
                    print(hex(ea), name, [hex(x.frm) for x in idautils.XrefsTo(ea)], file=f)
                    if name.startswith('??_7'):
                        for i in range(32):
                            va = ida_bytes.get_qword(ea + 8*i)
                            if not ida_funcs.get_func(va):
                                break
                            print(i, hex(va), ida_name.get_name(va), file=f)
                            todo.append(va)
        for ea in todo:
            fn = ida_funcs.get_func(ea)
            if not fn:
                print('no function', hex(ea))
                continue
            va = fn.start_ea
            path = out / f'{va:x}.c'
            if path.exists():
                continue
            try:
                code = str(ida_hexrays.decompile(va))
            except Exception as ex:
                print(hex(va), ex)
                continue
            path.write_text(code, encoding='utf8')
            print(hex(ea), hex(va), len(code), flush=True)
    finally:
        idapro.close_database(False)
    return 0

if __name__ == '__main__':
    sys.exit(main())
