"""Static disassembly evidence in an isolated IDB copy."""
import argparse
import re
import shutil
import sys
import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w3_05_extra_l3'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('targets', nargs='*', help='hex VA, xHEX for cross references')
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--vtable', help='RTTI vtable regex (dump slot 18)')
    args = p.parse_args()
    WORK.mkdir(exist_ok=True)
    dst = WORK / 'fm27_editor_work.i64'
    if not dst.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, dst)
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    if idapro.open_database(str(dst), False):
        return 2
    try:
        import ida_funcs, ida_hexrays, idautils, ida_bytes
        out = WORK / 'ida'
        out.mkdir(exist_ok=True)
        if args.selftest:
            return int(not ida_funcs.get_func(0x140c82870))
        todo = set()
        if args.vtable:
            for ea, name in idautils.Names():
                if name.startswith('??_7') and re.search(args.vtable, name):
                    va = ida_bytes.get_qword(ea + 18 * 8)
                    print(name, hex(ea), hex(va), flush=True)
                    todo.add(va)
        if not args.targets and not args.vtable:
            for s in idautils.Strings():
                if re.search('table_extra|simple_vars', str(s), re.I):
                    refs = [x.frm for x in idautils.XrefsTo(s.ea)]
                    print(hex(s.ea), str(s), list(map(hex, refs)))
                    todo.update(refs)
            for ea, name in idautils.Names():
                if re.fullmatch(r'\?\?_7(CLUB|TEAM|NATIONAL_TEAM_CONTAINER)@db@@6B@', name):
                    vals = [ida_bytes.get_qword(ea+i*8) for i in range(32)]
                    print(name, hex(ea), list(map(hex, vals)))
                    todo.update(vals)
        for arg in args.targets:
            ea = int(arg.lstrip('x'), 16)
            refs = [x.frm for x in idautils.XrefsTo(ea)] if arg.startswith('x') else [ea]
            print(arg, list(map(hex, refs)))
            todo.update(refs)
        for ea in sorted(todo):
            fn = ida_funcs.get_func(ea)
            if not fn:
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
