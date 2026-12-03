"""Extract reproducible static evidence from the private W6-04 editor IDB."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w6_04_rules_aom'
OUT = WORK / 'out' / 'ida'
IDB = WORK / 'fm27_editor_work.i64'
BASE = 0x140000000
REGISTRY = 0x140795A90
REGISTER = 0x140818470


def safe(path):
    root = cfg.SCRIPTS_DIR.parent / 'scratch' / WORK.name
    local = cfg.SCRIPTS_DIR == cfg.ROOT / 'scripts' and cfg.ROOT == Path(__file__).resolve().parent.parent
    if not local or root != root.resolve() or path != path.resolve() or not path.is_relative_to(root):
        raise ValueError(f'unsafe W6-04 path: {path}')
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError(f'unsafe W6-04 file: {path}')
    return path


def put(path, text):
    safe(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('addresses', nargs='*', type=lambda s: int(s, 16))
    p.add_argument('--scan', action='store_true', help='extract strings, registration callsites and enum immediates')
    p.add_argument('--xref', nargs='*', type=lambda s: int(s, 16), default=[])
    p.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    safe(IDB)
    WORK.mkdir(parents=True, exist_ok=True)
    if not IDB.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, IDB)
    if IDB.samefile(cfg.SRC_EDITOR_I64):
        raise ValueError('source IDB is not a private copy')
    # Set process-local temp paths before importing IDA.
    os.environ.update(TMP=str(WORK), TEMP=str(WORK), TMPDIR=str(WORK))
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    if idapro.open_database(str(IDB), False):
        raise RuntimeError('failed to open private IDB')
    try:
        import ida_bytes
        import ida_funcs
        import ida_hexrays
        import ida_nalt
        import ida_ua
        import idautils
        import idc
        if ida_nalt.get_imagebase() != BASE or ida_nalt.retrieve_input_file_sha256().hex() != digest(cfg.EDITOR_EXE):
            raise RuntimeError('private IDB and editor.exe do not match')
        if not ida_hexrays.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays not available')

        def fn(ea):
            f = ida_funcs.get_func(ea)
            return f.start_ea if f else None

        def refs(ea):
            return [[hex(x.frm), hex(fn(x.frm)) if fn(x.frm) else None, x.type]
                    for x in idautils.XrefsTo(ea)]

        def extract(ea):
            va = fn(ea)
            if va is None:
                return
            dump = str(ida_hexrays.decompile(va))
            put(OUT / f'{va:x}.c', dump + '\n')
            put(OUT / f'{va:x}.asm', '\n'.join(f'{x:#x}  {idc.GetDisasm(x)}' for x in idautils.FuncItems(va)) + '\n')

        targets = set(a.addresses)
        for va in a.xref:
            hits = refs(va)
            print(hex(va), hits)
            targets.update(int(x[1], 16) for x in hits if x[1])
        if a.scan or a.selftest:
            extract(REGISTRY)
            extract(REGISTER)
            strings = idautils.Strings()
            strings.setup(strtypes=[ida_nalt.STRTYPE_C, ida_nalt.STRTYPE_C_16])
            anchors = []
            for s in strings:
                text = str(s)
                if re.search(r'details\.aom|^details$|fixtures_|^fixture[s]?$|^aom\.|^comps\.dbc$|^enum(?:eration)?s?$|LEAGUE_DATA_UPDATE_TYPE_HANDLER|ARCHIVE_OBJECT_MANAGER|^VAN', text, re.I):
                    anchors.append(dict(va=hex(s.ea), text=text, refs=refs(s.ea)))
            names = [[hex(ea), name, refs(ea)] for ea, name in idautils.Names()
                     if name.startswith('??_7') and re.search(r'(?:FIXTURE|ADDITIONAL.*OBJECT|RULE_GROUP)', name, re.I)]
            registry = [hex(x.frm) for x in idautils.XrefsTo(REGISTER) if fn(x.frm) == REGISTRY]
            if len(registry) < 800 or not any('fixture' in x['text'].lower() for x in anchors):
                raise RuntimeError('incomplete static scan')
            # Exact 4CC byte matches restricted to instruction operands in the executable's .text.
            import pefile
            pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
            regions = [(BASE + s.VirtualAddress, s.get_data(ignore_padding=True)) for s in pe.sections
                       if s.Characteristics & 0x20000000]
            codes = ['EdST', 'srdl', 'subs', 'mnsn', 'dyom', 'stgn', 'strl', 'nmmt', 'crk',
                     'id_1', 'id_2', 'valu', 'CCin', 'cont', 'vers', 'moa.', 'aom.', 'details']
            hits = {}
            for code in codes:
                rows = {}
                for pattern in sorted({code.encode(), code.encode()[::-1], code.encode().ljust(4, b' '), code.encode().ljust(4, b' ')[::-1]}):
                    for hit in (base + m.start() for base, blob in regions for m in re.finditer(re.escape(pattern), blob)):
                        ea = ida_bytes.get_item_head(hit)
                        f = fn(ea)
                        if f is None or not ida_bytes.is_code(ida_bytes.get_full_flags(ea)) or hit + len(pattern) > ea + ida_bytes.get_item_size(ea):
                            continue
                        ins = ida_ua.insn_t()
                        ida_ua.decode_insn(ins, ea)
                        mask = (1 << (8 * len(pattern))) - 1
                        if not any(op.type == ida_ua.o_imm and op.value & mask == int.from_bytes(pattern, 'little') for op in ins.ops):
                            continue
                        rows[hex(ea)] = [hex(f), idc.GetDisasm(ea)]
                hits[code] = rows
            if a.scan:
                put(OUT / 'anchors.json', json.dumps(dict(binary_sha256=digest(cfg.EDITOR_EXE), strings=anchors,
                    rtti=names, registry_calls=sorted(registry), immediate_hits=hits), indent=2))
            print(f'Binary verified; {len(registry)} registry calls; {len(anchors)} string anchors')
        for va in sorted(targets):
            extract(va)
        return 0
    finally:
        idapro.close_database(False)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
