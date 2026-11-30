#!/usr/bin/env python3
"""Export read-only Hex-Rays text, exact instruction VAs, and static xrefs for W6-02."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import shutil
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w6_02_comp_team'
IDA = WORK / 'ida'
DEFAULT = (0x1407ee200, 0x14080b800, 0x140a999b0, 0x140aaf3f0, 0x140be82d0,
           0x140be8b90, 0x140f9d460, 0x140811a00, 0x1410d61d0, 0x1410d3680,
           0x1410d6410, 0x1410ae200, 0x1410aea90, 0x1410e0730, 0x1410e1340,
           0x1410e2be0, 0x1410e1fd0, 0x1410e1d70, 0x140813040, 0x141197170,
           0x1408165f0, 0x1407f3bf0, 0x1405fdc10, 0x140a99e80)


def export(requests, asm_only=False):
    IDA.mkdir(parents=True, exist_ok=True)
    work = WORK / 'fm27_editor_work.i64'
    # Copy to a temporary ta<redacted>local file so a failed copy cannot leave a partial IDB.
    if not work.exists():
        temp = work.with_suffix('.copying')
        shutil.copyfile(cfg.SRC_EDITOR_I64, temp)
        temp.replace(work)
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_funcs
    import ida_hexrays as hx
    import ida_lines
    import idautils
    import idc

    if idapro.open_database(str(work), False):
        raise RuntimeError(f'could not open {work}')
    try:
        ida_auto.enable_auto(False)
        if not hx.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays unavailable')
        seen = set()
        for ea in requests:
            f = ida_funcs.get_func(ea)
            if f is None:
                print(f'{ea:#x}: not in an IDA function'); continue
            va = f.start_ea
            if va in seen:
                continue
            seen.add(va)
            filename = IDA / f'{va:x}'
            asm = {}
            for a in idautils.FuncItems(va):
                asm[hex(a)] = ida_lines.tag_remove(idc.generate_disasm_line(a, 0) or '')
            xrefs = [[hex(a), hex(owner.start_ea)] for a in idautils.CodeRefsTo(va, False)
                     if (owner := ida_funcs.get_func(a)) is not None]
            coords = defaultdict(set)
            if asm_only:
                filename.with_suffix('.asm.json').write_text(json.dumps(dict(asm=asm, xrefs=xrefs), indent=2)+'\n', encoding='utf-8')
                print(f'{va:#x}: {len(asm)} instructions, {len(xrefs)} code xrefs', flush=True)
                continue
            try:
                cf = hx.decompile(va, flags=hx.DECOMP_NO_WAIT)
                text = [ida_lines.tag_remove(line.line) for line in cf.get_pseudocode()]

                class Items(hx.ctree_visitor_t):
                    def __init__(self):
                        super().__init__(hx.CV_FAST)

                    def record(self, it):
                        xy = cf.find_item_coords(it)
                        if xy and xy[1] is not None and xy[1] >= 0 and hex(it.ea) in asm:
                            coords[xy[1]+1].add(hex(it.ea))
                        return 0

                    def visit_expr(self, it):
                        return self.record(it)

                    def visit_insn(self, it):
                        return self.record(it)

                Items().apply_to(cf.body, None)
                filename.with_suffix('.c').write_text('\n'.join(text)+'\n', encoding='utf-8')
            except hx.DecompilationFailure as exc:
                print(f'{va:#x}: {exc}')
            filename.with_suffix('.json').write_text(json.dumps(
                dict(asm=asm, xrefs=xrefs, lines={k: sorted(v) for k,v in sorted(coords.items())}),
                indent=2)+'\n', encoding='utf-8')
            print(f'{va:#x}: {len(asm)} instructions, {len(xrefs)} code xrefs', flush=True)
    finally:
        idapro.close_database(False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--export', nargs='*', metavar='VA', type=lambda s: int(s, 0))
    g.add_argument('--selftest', action='store_true')
    p.add_argument('--asm-only', action='store_true', help='Skip decompilation of large functions')
    a = p.parse_args()
    if a.selftest:
        return int(not cfg.SRC_EDITOR_I64.is_file() or not cfg.IDA_LIB_DIR.is_dir())
    try:
        export(a.export or DEFAULT, a.asm_only)
    except Exception as exc:
        print(f'IDA export failed: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
