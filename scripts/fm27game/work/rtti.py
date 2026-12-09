#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21: MSVC RTTI -> vtable -> virtual method enumeration for game_plugin.dll.

Layout used (x64, MSVC):
  ".?AVNAME@@" string  <- TypeDescriptor.name (+0x10)
  TypeDescriptor { vftable, spare, name[] }  at str_rva-0x10
  ClassHierarchyDescriptor { sig, attributes, numBase, pBase[] }
  CompleteObjectLocator { sig, offset, cdOffset, pTypeDesc, pClassDesc, pSelf }
  vtable[-1] = preferred VA of COL; vtable[0..] = preferred VAs of methods
  Method runs are candidates only; RTTI alone does not encode their length.
"""
import importlib.util
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"<work-root>/tools/python")

spec = importlib.util.spec_from_file_location('q', str(Path(__file__).with_name('q.py')))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


def main(pat):
    db = q.DB()
    secs = db.secs
    data = open(q.DLL, 'rb').read()
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    img = struct.unpack_from('<Q', data, pe + 48)[0]
    print('image_base', hex(img))
    exec_ranges = [(s['va'], s['va'] + min(s['vsize'], s['rawsize'])) for s in secs
                   if s['chars'] & 0x20000000]

    def refs(needle, align):
        pos = data.find(needle)
        while pos >= 0:
            if pos % align == 0:
                yield pos
            pos = data.find(needle, pos + 1)

    def executable(rva):
        return any(lo <= rva < hi for lo, hi in exec_ranges)

    rx = re.compile(pat, re.I)
    cands = {}
    for s, offs in db.sidx.items():
        t = s.decode('latin1', 'replace')
        if t.startswith('.?AV') and rx.search(t) and t.endswith('@@'):
            for o in offs:
                r = q.off2rva(secs, o)
                if r:
                    cands[t] = r
    print(f"== type descriptors matching {pat!r}: {len(cands)}")
    for name, r in sorted(cands.items())[:40]:
        print(f"   {name[:80]:<80} str@0x{r:X}")
    if not cands:
        return

    results = {}
    for name, srva in cands.items():
        td = srva - 0x10
        off = q.rva2off(secs, td)
        if off is None:
            continue
        nm = data[off + 16:off + 16 + len(name)]
        if nm != name.encode('latin1', 'replace'):
            td = None
            # try srva itself
            continue
        cols = []
        for ref in refs(struct.pack('<I', td), 4):
            co = ref - 12  # pTypeDescriptor is the fourth DWORD, not the COL start.
            if co < 0 or co + 24 > len(data):
                continue
            r = q.off2rva(secs, co)
            if r is None:
                continue
            sig, ofs, cd, ptd, pcd, pself = struct.unpack_from('<IIIIII', data, co)
            if sig == 1 and ptd == td and pself == r and q.rva2off(secs, pcd) is not None:
                cols.append((r, ofs, pcd))
        vt = []
        for crva, ofs, pcd in cols:
            for vo in refs(struct.pack('<Q', crva + img), 8):
                r = q.off2rva(secs, vo + 8)
                if r is not None and vo + 16 <= len(data):
                    if executable(struct.unpack_from('<Q', data, vo + 8)[0] - img):
                        vt.append((r, ofs))
        methods = []
        for vtrva, ofs in vt:
            vo = q.rva2off(secs, vtrva)
            ents = []
            for k in range(400):
                pos = vo + 8 * k
                if pos + 8 > len(data) or q.off2rva(secs, pos) != vtrva + 8 * k:
                    break
                v = struct.unpack_from('<Q', data, pos)[0] - img
                if not executable(v):
                    break
                ents.append(v)
            methods.append((vtrva, ofs, ents))
        results[name] = dict(td=td, cols=cols, vt=methods)
        print(f"\n-- {name[:90]}\n   td=0x{td:X} COLs={[(hex(c[0]),c[1]) for c in cols]}")
        for vtrva, ofs, ents in methods:
            print(f"   vtable@0x{vtrva:X} offset={ofs} candidate_code_pointers={len(ents)}")
            for i, m in enumerate(ents):
                ss = [x[1].decode('latin1', 'replace')[:44] for x in db.f2s.get(m, [])][:2]
                print(f"      [{i:>2}] 0x{m:08X} " + ("; ".join(ss) if ss else ""))
    return results


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'TRAINING_MANAGER')