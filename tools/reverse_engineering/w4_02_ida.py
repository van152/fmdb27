"""Static evidence extraction from the W4-02 private IDB only."""
import argparse
import re
import sys
import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w4_02_cbd_fmf'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('va', nargs='*', type=lambda s: int(s, 16))
    p.add_argument('--scan', action='store_true')
    p.add_argument('--xref', nargs='+', type=lambda s: int(s, 16), default=[])
    a = p.parse_args()
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    path = WORK / 'fm27_editor_work.i64'
    if not path.is_file() or path.resolve().parent != WORK.resolve():
        return 2
    if idapro.open_database(str(path), False):
        return 2
    try:
        import ida_funcs
        import ida_hexrays
        import idautils
        out = WORK / 'ida'
        out.mkdir(exist_ok=True)
        targets = set(a.va)
        for va in a.xref:
            for x in idautils.XrefsTo(va):
                fn = ida_funcs.get_func(x.frm)
                print(hex(va), hex(x.frm), hex(fn.start_ea) if fn else '-')
                if fn:
                    targets.add(fn.start_ea)
        if a.scan:
            with (out / 'anchors.txt').open('w', encoding='utf8') as f:
                for s in idautils.Strings():
                    text = str(s)
                    if not re.search(r'cbd\.|xml\.|^\.?dbc$|^\.?fmf$|db_changes|rule_group|editor data', text, re.I):
                        continue
                    for x in idautils.XrefsTo(s.ea):
                        fn = ida_funcs.get_func(x.frm)
                        print(hex(s.ea), repr(text[:240]), hex(x.frm), hex(fn.start_ea) if fn else '-', file=f)
                for ea, name in idautils.Names():
                    if re.search(r'^\?\?_7.*(?:sicrypt|EDITOR_XML_PARSER|XML_PARSER@sixml|CTR_Mode)', name):
                        print(hex(ea), name, file=f)
                        for x in idautils.XrefsTo(ea):
                            fn = ida_funcs.get_func(x.frm)
                            if fn:
                                print(hex(x.frm), hex(fn.start_ea), file=f)
        for va in sorted(targets):
            try:
                code = str(ida_hexrays.decompile(va))
            except Exception as exc:
                print(f'{va:X}: {exc}', file=sys.stderr)
                continue
            (out / f'{va:x}.c').write_text(code, encoding='utf8')
        return 0
    finally:
        idapro.close_database(False)


if __name__ == '__main__':
    sys.exit(main())
