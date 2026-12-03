"""Export exact Hex-Rays callsite coordinates from an isolated W5-01 IDB copy."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import shutil
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w5_01_league6_wire'


EXTRA = (0x140EC52C0, 0x140ECB370, 0x140ECDD80, 0x1415ED270, 0x140ECE590,
         0x1415EC110, 0x140ECC5E0, 0x1415ECC80, 0x1410E3AA0, 0x1410E3CF0, 0x14115AC20,
         0x140AD8BA0, 0x1408C3710, 0x140a66e40, 0x1414BD7D0, 0x1414BD8D0,
         0x1414BD9B0, 0x140AEDD80, 0x1410AEA90, 0x140F30640, 0x1408ED560)


def export(request, target):
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_funcs
    import ida_hexrays as hx
    import ida_idaapi
    import ida_lines
    import ida_ua
    import idc

    work = WORK / 'fm27_editor_work.i64'
    if not work.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, work)
    if idapro.open_database(str(work), False):
        raise RuntimeError(f'could not open {work}')
    try:
        ida_auto.enable_auto(False)
        if not hx.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays not available')
        requests = json.loads(request.read_bytes())
        by_fn = defaultdict(dict)
        result = {}
        for key in requests:
            return_ea = int(key, 16)
            ea = idc.prev_head(return_ea)
            insn = ida_ua.insn_t()
            f = ida_funcs.get_func(ea)
            if f is None or not ida_ua.decode_insn(insn, ea) or ea+insn.size != return_ea or insn.get_canon_mnem() != 'call':
                result[key] = {'reason': 'unresolved machine call predecessor'}
                continue
            result[key] = {'va': hex(f.start_ea), 'insn_va': hex(ea), 'asm': ida_lines.tag_remove(idc.generate_disasm_line(ea, 0) or '')}
            by_fn[f.start_ea][ea] = key

        class Calls(hx.ctree_visitor_t):
            def __init__(self, cf, wanted):
                super().__init__(hx.CV_FAST)
                self.cf, self.wanted = cf, wanted

            def visit_expr(self, exp):
                if exp.ea in self.wanted and exp.op == hx.cot_call:
                    coords = self.cf.find_item_coords(exp)
                    if coords and coords[1] >= 0:
                        result[self.wanted[exp.ea]]['line'] = coords[1]+1
                return 0

        funcs = WORK / 'ida' / 'funcs'
        funcs.mkdir(parents=True, exist_ok=True)
        for extra_va in EXTRA:
            by_fn.setdefault(extra_va,{})
        for va, wanted in sorted(by_fn.items()):
            try:
                cf = hx.decompile(va, flags=hx.DECOMP_NO_WAIT)
                if cf is None:
                    continue
                rows = [ida_lines.tag_remove(line.line) for line in cf.get_pseudocode()]
                (funcs / f'{va:x}.c').write_text('\n'.join(rows)+'\n', encoding='utf-8')
                Calls(cf, wanted).apply_to(cf.body, None)
                for key in wanted.values():
                    if 'line' in result[key]:
                        result[key]['text'] = rows[result[key]['line']-1].strip()
                        result[key]['source'] = f'w5_01_league6_wire/ida/funcs/{va:x}.c'
            except hx.DecompilationFailure:
                continue
        target.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    finally:
        idapro.close_database(False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--export', action='store_true')
    mode.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    if a.selftest:
        return int(not cfg.SRC_EDITOR_I64.is_file() or not cfg.IDA_LIB_DIR.is_dir())
    try:
        export(WORK/'calls.json', WORK/'reader_lines.json')
    except Exception as e:
        print(f'IDA export failed: {e}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
