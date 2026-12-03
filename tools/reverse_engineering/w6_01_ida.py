"""Export local FM27 editor.exe Hex-Rays and machine instruction evidence (no execution)."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w6_01_club_stadium'
OUT = WORK / 'out'
FACTORY = cfg.SCRATCH_DIR / 'w1_01_unicorn' / 'out' / 'fm27_rtti_factory.json'
VTS = {'CLUB': (0,1,2,3,17,18,19), 'LEAGUE_BODY_CLUB': (0,1,2,3,17,18,19),
       'STADIUM': (0,1,2,3,17,18,19), 'TEAM_CONTAINER': (1,2,3,17,18,19),
       'CLUB_FINANCE_BASE': (0,1,2,3,4,5,6,7,8,9,53,54),
       'CLUB_FINANCE': (0,1,2,3,4,5,6,7,8,9), 'CLUB_FFP_SANCTION_INFO': (2,3,17,18),
       'EXTERN_STADIUM': (2,3)}
EXTRA = '1408c3710 1408ed560 140a66e40 140dca3d0 1408a0670 140ec4f80 140ec52c0 140ec5300 140ecb370 140ecc5e0 140ecdd80 140ece590 141b1c1e0 1415ecc80 1415ed270 1415ec110 1405fdc10 1405fd780 1400641e0 140fc54b0 1408c1700 1408c1960 140a61910 140a8ce60 140aa5fd0 140a8f6b0 1408fabc0 141419a60 14149f950 140778b20 1407783a0 140778e80 140fdd980 140fddc60 140eca650 140eca6b0 140ec4910 140ec6a50'


def export(additional=()):
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    import ida_auto
    import ida_bytes
    import ida_funcs
    import ida_hexrays as hx
    import ida_lines
    import ida_nalt
    import idautils
    import idc

    f = json.loads(FACTORY.read_bytes())
    sha = hashlib.sha256(cfg.EDITOR_EXE.read_bytes()).hexdigest()
    if sha != f['sha256']:
        raise RuntimeError('editor.exe differs from RTTI fingerprint')
    WORK.mkdir(parents=True, exist_ok=True)
    db = WORK / 'fm27_editor_work.i64'
    if not db.exists():
        temp = db.with_suffix('.copy')
        shutil.copyfile(cfg.SRC_EDITOR_I64, temp)
        temp.replace(db)
    if idapro.open_database(str(db), False):
        raise RuntimeError(f'could not open isolated IDB {db}')
    try:
        ida_auto.enable_auto(False)
        if ida_nalt.retrieve_input_file_sha256().hex() != sha:
            raise RuntimeError('IDB input differs from editor.exe')
        if not hx.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays unavailable')
        dst = OUT / 'static'
        dst.mkdir(parents=True, exist_ok=True)
        vtables, funcs = {}, {int(v,16) for v in EXTRA.split()} | set(additional)
        for cls in f['classes']:
            name = cls['class_name']
            if name not in VTS:
                continue
            for v in cls['vtables']:
                base = v['vtable_va']
                slots = {i: ida_bytes.get_qword(base+8*i) for i in VTS[name]}
                vtables[name] = dict(vtable_va=hex(base), slots={str(i):hex(v) for i,v in slots.items()})
                funcs.update(slots.values())
        manifest = dict(sha256=sha, vtables=vtables, functions={})
        for va in sorted(funcs):
            fn = ida_funcs.get_func(va)
            if not fn or fn.start_ea != va:
                continue
            dis = {}
            for ea in idautils.FuncItems(va):
                if ida_bytes.is_code(ida_bytes.get_full_flags(ea)):
                    dis[hex(ea)] = dict(bytes=ida_bytes.get_bytes(ea, ida_bytes.get_item_size(ea)).hex(),
                        asm=ida_lines.tag_remove(idc.generate_disasm_line(ea, 0) or ''),
                        dests=[hex(x) for x in idautils.CodeRefsFrom(ea, False)])
            (dst/f'{va:x}.asm.json').write_text(json.dumps(dis, indent=2)+'\n',encoding='utf8')
            record = manifest['functions'][hex(va)] = dict(xrefs=[hex(ea) for ea in idautils.CodeRefsTo(va,False)])
            try:
                cf = hx.decompile(va, flags=hx.DECOMP_NO_WAIT)
            except hx.DecompilationFailure:
                continue
            if cf is None:
                continue
            lines = [ida_lines.tag_remove(l.line) for l in cf.get_pseudocode()]
            (dst/f'{va:x}.c').write_text('\n'.join(lines)+'\n',encoding='utf8')
            line_vas = {}
            class Locations(hx.ctree_visitor_t):
                def __init__(self):
                    super().__init__(hx.CV_FAST)
                def keep(self, item):
                    coords = cf.find_item_coords(item)
                    if coords and coords[1] is not None and coords[1] >= 0 and hex(item.ea) in dis:
                        line_vas.setdefault(coords[1]+1, set()).add(item.ea)
                    return 0
                visit_expr = keep
                visit_insn = keep
            if len(lines) < 350:
                Locations().apply_to(cf.body, None)
            record['line_vas'] = {str(k):[hex(v) for v in sorted(vals)] for k,vals in sorted(line_vas.items())}
        (dst/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    finally:
        idapro.close_database(False)
    print(f'exported {len(manifest["functions"])} functions into {dst}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', action='store_true', required=True)
    parser.add_argument('va', nargs='*', type=lambda s:int(s,16))
    a = parser.parse_args()
    try:
        export(a.va)
    except Exception as exc:
        print(f'Fatal: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
