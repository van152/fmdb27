#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21 query CLI: strings<->functions<->xrefs over game_plugin.dll index."""
import json
import pickle
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, r"<work-root>/tools/python")
import numpy as np
from iced_x86 import Decoder, DecoderOptions, Formatter, FormatterSyntax, OpKind, Register

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
WORK = Path(__file__).resolve().parent
OUT = WORK / "t21"
IMAGE_BASE = 0x180000000


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def pe():
    with open(DLL, "rb") as f:
        head = f.read(0x2000)
    e = u32(head, 0x3C)
    nsec = u16(head, e + 6)
    optsz = u16(head, e + 20)
    opt = e + 24
    ndd = u32(head, opt + 108)
    dirs = [(u32(head, opt + 112 + i * 8), u32(head, opt + 116 + i * 8)) for i in range(ndd)]
    sh = opt + optsz
    secs = []
    for i in range(nsec):
        o = sh + i * 40
        name = head[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", head, o + 8)
        secs.append(dict(name=name, vsize=vsz, va=va, rawsize=rsz, rawptr=rp, chars=u32(head, o + 36)))
    return dirs, secs


def rva2off(secs, rva):
    for s in secs:
        d = rva - s["va"]
        if 0 <= d < s["rawsize"]:
            return s["rawptr"] + d
    return None


def off2rva(secs, off):
    for s in secs:
        d = off - s["rawptr"]
        if 0 <= d < s["rawsize"]:
            return s["va"] + d
    return None


class DB:
    def __init__(self):
        self.dirs, self.secs = pe()
        self.sidx = pickle.load(open(WORK / "sidx.pkl", "rb"))
        self.str_by_rva = {}
        for s, offs in self.sidx.items():
            for o in offs:
                r = off2rva(self.secs, o)
                if r is not None:
                    self.str_by_rva[r] = s
        self.xr = pickle.load(open(OUT / "xref.pkl", "rb"))
        self.funcs = sorted((int(a), int(b)) for a, b in self.xr["funcs"])
        self.begins = np.array([b for b, _ in self.funcs], dtype=np.int64)
        self.f2s = defaultdict(list)
        self.s2f = defaultdict(list)
        for f_, site, s in self.xr["srefs"]:
            self.f2s[f_].append((site, s))
            self.s2f[s].append((f_, site))
        self.calls = self.xr["calls"]
        self.c2 = defaultdict(list)
        for f_, t in self.calls:
            self.c2[f_].append(t)

    def func_at(self, rva):
        i = int(np.searchsorted(self.begins, rva, side="right")) - 1
        if i < 0:
            return None
        return int(self.begins[i])

    def bounds(self, fn):
        i = int(np.searchsorted(self.begins, fn))
        if i < len(self.funcs) and self.funcs[i][0] == fn:
            return self.funcs[i]
        return (fn, fn)

    def grep(self, pat, limit=400):
        r = re.compile(pat, re.I)
        out = []
        for s in self.sidx:
            t = s.decode("latin1", "replace")
            if r.search(t):
                funcs = sorted({f for f, _ in self.s2f.get(s, [])})
                out.append((t, funcs, len(self.sidx[s])))
        out.sort(key=lambda x: x[0])
        for t, funcs, n in out[:limit]:
            print(f"{t[:120]:<120} occ={n:<3} funcs=" + ",".join(f"0x{f:08X}" for f in funcs))
        print(f"-- {len(out)} matches")

    def dump(self, fn, maxinsn=8000, name=None):
        b, e = self.bounds(fn)
        fo = rva2off(self.secs, b)
        with open(DLL, "rb") as f:
            f.seek(fo)
            buf = f.read(min(e - b, maxinsn * 15))
        fmt = Formatter(FormatterSyntax.INTEL)
        fmt.digit_separator = ""
        dec = Decoder(64, buf, ip=IMAGE_BASE + b, options=int(DecoderOptions.NO_INVALID_CHECK))
        lines = [f"; func 0x{b:08X}-0x{e:08X}  ({(e-b)} bytes)"]
        for n, instr in enumerate(dec):
            if n > maxinsn:
                lines.append("; ... truncated")
                break
            ann = ""
            for k in range(instr.op_count):
                if instr.op_kind(k) == OpKind.MEMORY and instr.memory_base == Register.RIP:
                    t = instr.ip_rel_memory_address - IMAGE_BASE
                    s = self.str_by_rva.get(t)
                    ann = f'   ; "{s.decode("latin1","replace")[:100]}"' if s else f"   ; @0x{t:X}"
            if instr.is_call_near:
                tg = instr.near_branch_target - IMAGE_BASE
                ann += f"   ; -> 0x{tg:08X}"
            lines.append(f"{instr.ip - IMAGE_BASE:08X}  {instr.len:2d}  {fmt.format(instr)}{ann}")
        txt = "\n".join(lines) + "\n"
        p = OUT / f"fn_{b:08X}.asm"
        p.write_text(txt, encoding="utf-8")
        print(txt if name != "quiet" else f"wrote {p} ({len(lines)} lines)")
        return str(p)


if __name__ == "__main__":
    db = DB()
    a = sys.argv[1:]
    if not a:
        print("usage: q.py grep PAT | strings FN | funcs STR | dump FN [quiet] | callers FN | callees FN | who ADDR")
        sys.exit(0)
    op = a[0]
    if op == "grep":
        db.grep(a[1])
    elif op == "strings":
        fn = int(a[1], 16)
        for site, s in sorted(db.f2s.get(fn, []), key=lambda x: x[0]):
            print(f"0x{site:08X}  {s.decode('latin1','replace')[:130]}")
    elif op == "funcs":
        s = a[1].encode()
        print([(f"0x{f:08X}", hex(site)) for f, site in db.s2f.get(s, [])])
    elif op == "dump":
        db.dump(int(a[1], 16), name=(a[2] if len(a) > 2 else None))
    elif op == "callers":
        fn = int(a[1], 16)
        print([f"0x{f:08X}" for f, t in db.calls if t == fn])
    elif op == "callees":
        fn = int(a[1], 16)
        print([f"0x{t:08X}" for t in db.c2.get(fn, [])])
    else:
        print("unknown op")