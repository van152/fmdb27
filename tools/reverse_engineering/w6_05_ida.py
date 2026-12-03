#!/usr/bin/env python3
"""Read editor.exe static evidence from the private W6-05 IDB; never run the editor."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from collections import defaultdict

import fm27_config as cfg

WORK = cfg.SCRATCH_DIR / 'w6_05_comps_full_codes'
OUT = WORK / 'out'
IDA = OUT / 'ida'
IDB = WORK / 'fm27_editor_work.i64'
BASE = 0x140000000


def safe(path):
    if (cfg.ROOT != Path(__file__).resolve().parent.parent or not path.is_relative_to(WORK)
            or path != path.resolve() or path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError(f'unsafe W6-05 path: {path}')
    return path


def put(path, text):
    safe(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    safe(path).write_text(text, encoding='utf-8', newline='\n')


def js(path):
    return json.loads(path.read_text(encoding='utf-8'))


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def raw_offsets(blob, pattern):
    """Find exact bytes, including overlaps; no heuristic disassembly stepping."""
    offset = blob.find(pattern)
    while offset != -1:
        yield offset
        offset = blob.find(pattern, offset+1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('addresses', nargs='*', type=lambda s: int(s, 16))
    p.add_argument('--xref', nargs='*', type=lambda s: int(s, 16), default=[])
    p.add_argument('--table', nargs='*', default=[])
    p.add_argument('--near', nargs='*', default=[], type=lambda s: int(s, 16), help='record xrefs only (no caller decompilation)')
    p.add_argument('--scan', action='store_true', help='scan exact raw 4CC and record IDB coverage')
    p.add_argument('--selftest', action='store_true', help='verify IDB provenance and static test anchors')
    a = p.parse_args(argv)
    safe(IDB)
    WORK.mkdir(parents=True, exist_ok=True)
    if not IDB.exists():
        shutil.copyfile(cfg.SRC_EDITOR_I64, IDB)
    if IDB.samefile(cfg.SRC_EDITOR_I64) or digest(IDB) != digest(cfg.SRC_EDITOR_I64):
        raise ValueError('private IDB is not an unmodified copy of source')
    os.environ.update(TMP=str(WORK), TEMP=str(WORK), TMPDIR=str(WORK))
    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro
    if idapro.open_database(str(IDB), False):
        raise RuntimeError('failed to open private IDB')
    try:
        import ida_bytes
        import ida_funcs
        import ida_hexrays
        import ida_name
        import ida_nalt
        import ida_ua
        import idautils
        import idc
        import pefile

        fingerprint = digest(cfg.EDITOR_EXE)
        if ida_nalt.get_imagebase() != BASE or ida_nalt.retrieve_input_file_sha256().hex() != fingerprint:
            raise RuntimeError('private IDB and editor.exe do not match')
        if not ida_hexrays.init_hexrays_plugin():
            raise RuntimeError('Hex-Rays unavailable')
        pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)

        def fn(ea):
            f = ida_funcs.get_func(ea)
            return f.start_ea if f else None

        def refs(ea):
            return [[hex(x.frm), hex(fn(x.frm)) if fn(x.frm) else None, x.type, idc.GetDisasm(x.frm)]
                    for x in idautils.XrefsTo(ea)]

        def extract(va):
            start = fn(va)
            if start is None:
                return
            if (IDA / f'{start:x}.c').is_file() and (IDA / f'{start:x}.asm').is_file():
                return
            try:
                text = str(ida_hexrays.decompile(start))
            except ida_hexrays.DecompilationFailure:
                text = 'None'
            put(IDA / f'{start:x}.c', text + '\n')
            put(IDA / f'{start:x}.asm', '\n'.join(f'{ea:#x}  {idc.GetDisasm(ea)}' for ea in idautils.FuncItems(start)) + '\n')

        addresses = set(a.addresses)
        if a.xref or a.near:
            target = IDA / 'xrefs.json'
            refmap = js(target) if target.exists() else {}
            for va in sorted(set(a.xref + a.near)):
                hits = refs(va)
                refmap[hex(va)] = hits
                print(hex(va), len(hits))
                if va in a.xref:
                    addresses.update(int(x[1], 16) for x in hits if x[1])
            put(target, dump(refmap))
        if a.table:
            target = IDA / 'tables.json'
            tablemap = js(target) if target.exists() else {}
            for name in a.table:
                va = int(name, 16) if name.startswith('0x') else ida_name.get_name_ea(idc.BADADDR, name)
                if va == idc.BADADDR:
                    raise RuntimeError(f'unknown vtable: {name}')
                rows = []
                for offset in range(0, 512, 8):
                    pos = va + offset
                    addr = ida_bytes.get_qword(pos)
                    if (offset > 240 and ida_name.get_name(pos)) or not ida_bytes.is_mapped(addr):
                        break
                    rows.append(dict(offset=offset, slot_va=hex(pos), target_va=hex(addr), name=ida_name.get_name(addr),
                                     is_function=fn(addr) == addr))
                    wanted = ({192, 200, 208} if 'FIXTURE' in name else {240} if 'DISTRIBUTION' in name or name.startswith('0x') else {64, 72})
                    if offset in wanted and fn(addr) == addr:
                        addresses.add(addr)
                tablemap[name] = dict(va=hex(va), refs=refs(va), slots=rows)
                print(name, hex(va), len(rows))
            put(target, dump(tablemap))
        if a.scan:
            request = js(WORK / 'raw_keys.json')
            regions = [(BASE + s.VirtualAddress, s.Name.rstrip(b'\0').decode(), s.get_data(ignore_padding=True))
                       for s in pe.sections if s.Characteristics & 0x20000000]
            # Treat the on-wire key and its byte reverse separately, without padding or case folding.
            patterns = defaultdict(set)
            for raw in request:
                bs = bytes.fromhex(raw)
                if len(bs) != 4:
                    raise ValueError('not a four-byte key')
                patterns[bs].add(raw)
                patterns[bs[::-1]].add(raw)
            result = {k: {} for k in request}
            raw_hits = {k: 0 for k in request}
            for base, _, blob in regions:
                for offset, bs in sorted((i, p) for p in patterns for i in raw_offsets(blob, p)):
                    hit = base + offset
                    keys = patterns[bs]
                    for k in keys:
                        raw_hits[k] += 1
                    ea = ida_bytes.get_item_head(hit)
                    f = fn(ea)
                    if f is None or not ida_bytes.is_code(ida_bytes.get_full_flags(ea)) or hit + 4 > ea + ida_bytes.get_item_size(ea):
                        continue
                    ins = ida_ua.insn_t()
                    if not ida_ua.decode_insn(ins, ea):
                        continue
                    expected = int.from_bytes(bs, 'little')
                    if not any(op.type == ida_ua.o_imm and op.value in (expected, expected - 2**32, (expected - 2**32) % 2**64)
                               and (expected >= 2**31 or op.value == expected) for op in ins.ops):
                        continue
                    for k in keys:
                        result[k][hex(ea)] = dict(function_va=hex(f), instruction=idc.GetDisasm(ea),
                                                  immediate_u32=expected, byte_va=hex(hit), bytes=bs.hex())
            put(IDA / 'scan.json', dump(dict(binary_sha256=fingerprint,
                sections=[dict(name=name, va=hex(base), size=len(blob)) for base, name, blob in regions],
                raw_hits=raw_hits, hits=result)))
            hit_functions = {row['function_va'] for hits in result.values() for row in hits.values()}
            print(f'{len(request)} raw keys; {sum(map(len, result.values()))} immediate hits across {len(hit_functions)} IDA functions')
        if a.selftest:
            if fn(0x140355E82) != 0x140355DB0 or not ida_bytes.is_code(ida_bytes.get_full_flags(0x1423471B3)):
                raise RuntimeError('AOM static anchor mismatch')
        for va in sorted(addresses):
            extract(va)
        return 0
    finally:
        idapro.close_database(False)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
