"""Export W6-03-scoped Hex-Rays pseudocode and static dispatch evidence."""
from __future__ import annotations

import argparse
import json
import shutil
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w6_03_ntc_nation'
IDA = WORK / 'ida'


def export(extra, only=False):
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_funcs
    import ida_hexrays as hx
    import ida_lines
    from w2_01_fm27_reader import FACTORY
    import idautils
    import idc

    IDA.mkdir(parents=True, exist_ok=True)
    db = WORK / 'fm27_editor_work.i64'
    if not db.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, db)
    if idapro.open_database(str(db), False):
        raise RuntimeError(f'could not open {db}')
    try:
        ida_auto.enable_auto(False)
        if not hx.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays not available')
        factory = json.loads(FACTORY.read_bytes())
        classes = {'FUTURE_REGEN', 'NATIONAL_TEAM_CONTAINER', 'NATION', 'TEAM_CONTAINER'}
        vtables = {}
        wanted = set(extra) | {0x140f30640, 0x140f31610, 0x140ad46f0, 0x140abd160,
                               0x140acd110, 0x1414b9b60, 0x1414b9e20, 0x1414bb0a0}
        for cls in factory['classes']:
            if cls['class_name'] not in classes:
                continue
            vtables[cls['class_name']] = cls['vtables']
            for v in cls['vtables']:
                va = v['vtable_va']
                v['xrefs'] = [{ 'va': hex(x.frm), 'function': idc.get_func_name(x.frm)}
                              for x in idautils.XrefsTo(va)]
                if cls['class_name'] == 'FUTURE_REGEN':
                    wanted.update(s for s in v['slots'] if s)
                else:
                    wanted.update(v['slots'][i] for i in (0, 2, 3, 17, 18) if v['slots'][i])
        if only:
            wanted = set(extra)
        ref_path = IDA / ('helper_references.json' if only else 'references.json')
        references = {hex(va): [{'va': hex(x.frm), 'function': idc.get_func_name(x.frm)}
                                 for x in idautils.XrefsTo(va)] for va in sorted(wanted)}
        if only:
            previous = json.loads(ref_path.read_bytes()) if ref_path.exists() else {}
            references = {**previous, **references}
        ref_path.write_text(json.dumps(references, indent=2)+'\n', encoding='utf8')
        for va in sorted(wanted):
            if ida_funcs.get_func(va) is None:
                continue
            va = ida_funcs.get_func(va).start_ea
            if all((IDA / f'{va:x}.{ext}').is_file() for ext in ('c', 'json')):
                continue
            cf = hx.decompile(va, flags=hx.DECOMP_NO_WAIT)
            if not cf:
                continue
            rows = [ida_lines.tag_remove(line.line) for line in cf.get_pseudocode()]
            coords = {}

            class Items(hx.ctree_visitor_t):
                def collect(self, item):
                    if item.ea < va or item.ea >= (1 << 63):
                        return
                    loc = cf.find_item_coords(item)
                    if loc and loc[1] is not None and 0 <= loc[1] < len(rows):
                        coords.setdefault(loc[1]+1, set()).add(hex(item.ea))

                def visit_insn(self, item):
                    self.collect(item)
                    return 0

                def visit_expr(self, item):
                    self.collect(item)
                    return 0

            Items(hx.CV_FAST).apply_to(cf.body, None)
            (IDA / f'{va:x}.c').write_text('\n'.join(rows)+'\n', encoding='utf8')
            (IDA / f'{va:x}.json').write_text(json.dumps({k:sorted(v) for k,v in sorted(coords.items())}, indent=2)+'\n', encoding='utf8')
        if not only:
            (IDA / 'vtables.json').write_text(json.dumps(vtables, indent=2)+'\n', encoding='utf8')
    finally:
        idapro.close_database(False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true')
    parser.add_argument('--only', action='store_true', help='export only the explicitly listed VAs')
    parser.add_argument('va', type=lambda v: int(v, 16), nargs='*')
    args = parser.parse_args()
    try:
        if args.selftest:
            return int(not (IDA / 'vtables.json').is_file())
        export(args.va, args.only)
    except Exception as exc:
        print(f'Fatal: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
