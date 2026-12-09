#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21 stage3: mine __FUNCTION__-style log tags, map anchors -> functions,
and emit annotated per-function disassembly listings.
"""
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
OUT.mkdir(parents=True, exist_ok=True)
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
        ch = u32(head, o + 36)
        secs.append(dict(name=name, vsize=vsz, va=va, rawsize=rsz, rawptr=rp, chars=ch))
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


TAG = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_[a-z][a-z0-9_]*$")


def main():
    _, secs = pe()
    sidx = pickle.load(open(WORK / "sidx.pkl", "rb"))
    xr = pickle.load(open(OUT / "xref.pkl", "rb"))
    srefs = xr["srefs"]

    # build rva->string for referenced strings only
    fstr = defaultdict(list)
    for f_, site, s in srefs:
        fstr[f_].append(s)

    named = {}
    for s, offs in sidx.items():
        t = s.decode("latin1", "replace")
        if not TAG.match(t) or len(t) < 8:
            continue
        for o in offs:
            r = off2rva(secs, o)
            if r is None:
                continue
            named.setdefault(t, []).append(r)
    print("function-tag style strings:", len(named))

    # which functions reference them
    owners = defaultdict(set)
    for f_, site, s in srefs:
        t = s.decode("latin1", "replace")
        if t in named:
            owners[t].add(f_)
    print("tags with an owning function:", len(owners))
    tr = [t for t in owners if "TRAINING" in t or "training" in t.lower()]
    print("training-tag functions:", len(tr))
    for t in sorted(tr):
        for f_ in sorted(owners[t]):
            print(f"   0x{f_:08X}  {t}")

    (OUT / "named_functions.json").write_text(json.dumps(
        {t: dict(str_rvas=named[t], funcs=sorted(owners[t])) for t in sorted(owners)},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT / "named_functions.json")

    # dump anchor tables
    for f_ in sorted({f for t in tr for f in owners[t]}):
        print(f"   fn 0x{f_:08X} strings:", [s.decode('latin1','replace')[:50] for s in fstr[f_][:8]])


def dump(fn_rvas, maxinsn=1200):
    _, secs = pe()
    sidx = pickle.load(open(WORK / "sidx.pkl", "rb"))
    str_by_rva = {}
    for s, offs in sidx.items():
        for o in offs:
            r = off2rva(secs, o)
            if r is not None:
                str_by_rva[r] = s
    dirs, _ = pe()
    exrva, exsz = dirs[3]
    with open(DLL, "rb") as f:
        f.seek(rva2off(secs, exrva))
        arr = np.frombuffer(f.read(exsz), dtype="<u4").reshape(-1, 3)
        f.seek(0)
        data = f.read()
    funcs = sorted((int(r[0]), int(r[1])) for r in arr if int(r[0]) < int(r[1]))
    begins = np.array([b for b, _ in funcs], dtype=np.int64)
    fmt = Formatter(FormatterSyntax.INTEL)
    fmt.digit_separator = ""
    index = {}
    for fn in fn_rvas:
        i = int(np.searchsorted(begins, fn))
        b, e = funcs[i] if i < len(funcs) and funcs[i][0] == fn else (fn, fn + 0x1000)
        fo = rva2off(secs, b)
        buf = data[fo:fo + min(e - b, maxinsn * 15)]
        dec = Decoder(64, buf, ip=IMAGE_BASE + b, options=int(DecoderOptions.NO_INVALID_CHECK))
        lines = []
        for n, instr in enumerate(dec):
            if n > maxinsn:
                break
            txt = fmt.format(instr)
            ann = ""
            for k in range(instr.op_count):
                if instr.op_kind(k) == OpKind.MEMORY and instr.memory_base == Register.RIP:
                    t = instr.ip_rel_memory_address - IMAGE_BASE
                    s = str_by_rva.get(t)
                    if s:
                        ann = f"   ; \"{s.decode('latin1','replace')[:90]}\""
                    elif t in index:
                        ann = f"   ; str#{t:X}"
                    else:
                        ann = f"   ; data@0x{t:X}"
                    index.setdefault(t, len(index))
            if instr.is_call_near:
                ann += f"   ; CALL 0x{instr.near_branch_target - IMAGE_BASE:08X}"
            lines.append(f"{instr.ip - IMAGE_BASE:08X}  {instr.len:2d}  {txt}{ann}")
        p = OUT / f"fn_{b:08X}.asm"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {p}  ({len(lines)} insn, func 0x{b:X}-0x{e:X})")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dump":
        dump([int(x, 16) for x in sys.argv[2:]])
    else:
        main()