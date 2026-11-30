"""Development-only extraction of editor.exe C for numbered-table wire reads."""
import argparse
import json
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w2_01_reader'
TRACE = cfg.SCRATCH_DIR / 'w1_01_unicorn' / 'out' / 'wire_traces_79of79.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true')
    parser.add_argument('extra', nargs='*', type=lambda x:int(x,16))
    args = parser.parse_args()
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_funcs
    import ida_hexrays
    if idapro.open_database(str(WORK / 'fm27_editor_work.i64'), False):
        return 2
    try:
        ida_auto.enable_auto(False)
        if not ida_hexrays.init_hexrays_plugin():
            return 2
        tables = json.loads(TRACE.read_bytes())['tables']
        dest = WORK / 'c'
        if not args.selftest:
            dest.mkdir(exist_ok=True)
        addrs = set(args.extra)
        for t in ([] if args.extra else tables):
            if len(t['unique_row_lens']) < 2:
                continue
            for r in t['wire_traces']:
                addrs.add(r['reader_va'])
                addrs.update(int(x['caller'],16) for x in r['reads'])
        starts = {f.start_ea for ea in addrs if (f := ida_funcs.get_func(ea))}
        failures = []
        for ea in sorted(starts):
            try:
                text = str(ida_hexrays.decompile(ea))
                if not args.selftest:
                    (dest / f'{ea:x}.c').write_text(text, encoding='utf-8')
            except Exception:
                failures.append(hex(ea))
        print(len(starts), failures)
        return int(bool(failures))
    finally:
        idapro.close_database(False)


if __name__ == '__main__':
    sys.exit(main())
