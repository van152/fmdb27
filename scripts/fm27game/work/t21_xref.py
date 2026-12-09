#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21 stage2: per-function linear disassembly (RUNTIME_FUNCTION bounded) of
game_plugin.dll -> complete RIP-relative xref index + call graph edges.
Pure offline static read.
"""
import pickle
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, r'<work-root>/tools/python')
import numpy as np
from iced_x86 import Decoder, DecoderOptions, OpKind, Register

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
WORK = Path(__file__).resolve().parent
IMAGE_BASE = 0x180000000  # placeholder; use rva space directly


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


def off2rva(secs, off):
    for s in secs:
        d = off - s["rawptr"]
        if 0 <= d < s["rawsize"]:
            return s["va"] + d
    return None


def rva2off(secs, rva):
    for s in secs:
        d = rva - s["va"]
        if 0 <= d < s["rawsize"]:
            return s["rawptr"] + d
    return None


def main():
    t0 = time.time()
    dirs, secs = pe()
    exrva, exsz = dirs[3]
    with open(DLL, "rb") as f:
        f.seek(rva2off(secs, exrva))
        arr = np.frombuffer(f.read(exsz), dtype="<u4").reshape(-1, 3)
        f.seek(0)
        data = f.read()

    sidx = pickle.load(open(WORK / "sidx.pkl", "rb"))
    str_rva = {}
    for s, offs in sidx.items():
        for o in offs:
            r = off2rva(secs, o)
            if r is not None:
                str_rva[r] = s
    print(f"strings with rva: {len(str_rva)}  ({time.time()-t0:.1f}s)")
    str_rvas = np.array(sorted(str_rva), dtype=np.int64)

    funcs = []
    for r in arr:
        b, e = int(r[0]), int(r[1])
        if b < e:
            funcs.append((b, e))
    print("functions:", len(funcs))
    tot = sum(e - b for b, e in funcs)
    srt = sum(1 for i in range(1, len(funcs)) if funcs[i][0] >= funcs[i-1][1])
    print(f"  covered bytes {tot} ({tot/1048576:.1f} MB); non-overlap ordered pairs {srt}/{len(funcs)-1}")
    import statistics
    print("  size: mean", round(tot/len(funcs)), "median", statistics.median([e-b for b,e in funcs]))

    refs = []   # (func_rva, site_rva, target_rva)
    calls = []  # (func_rva, call_target_rva)
    instr_count = 0
    t1 = time.time()
    for n, (b, e) in enumerate(funcs):
        fo = rva2off(secs, b)
        ln = e - b
        if fo is None or ln <= 0 or ln > 0x40000:
            continue
        buf = data[fo:fo + ln]
        dec = Decoder(64, buf, ip=IMAGE_BASE + b, options=int(DecoderOptions.NO_INVALID_CHECK))
        prev = None
        ip = IMAGE_BASE + b
        for instr in dec:
            if instr.is_invalid:
                break
            instr_count += 1
            for i in range(instr.op_count):
                if instr.op_kind(i) == OpKind.MEMORY and instr.memory_base == Register.RIP:
                    refs.append((b, instr.ip - IMAGE_BASE, instr.ip_rel_memory_address - IMAGE_BASE))
            if instr.is_call_near:
                t = instr.near_branch_target - IMAGE_BASE
                if 0 <= t < 0x1849A000:
                    calls.append((b, t))
            if dec.can_decode == False:
                break
        if n % 20000 == 0:
            print(f"  {n}/{len(funcs)} funcs  {instr_count/1e6:.1f}M insn  refs={len(refs)}  {time.time()-t1:.0f}s", flush=True)

    print(f"total insn {instr_count/1e6:.1f}M  refs {len(refs)}  calls {len(calls)}  {time.time()-t1:.0f}s")

    # map refs to strings
    refs_arr = np.array([r[2] for r in refs], dtype=np.int64) if refs else np.array([], dtype=np.int64)
    idx = np.searchsorted(str_rvas, refs_arr)
    idx[idx >= len(str_rvas)] = 0
    hit = str_rvas[idx] == refs_arr
    print("refs->string hits:", int(hit.sum()))

    srefs = []
    for k in np.nonzero(hit)[0]:
        f_, st_, t_ = refs[k]
        srefs.append((f_, st_, str_rva[int(refs_arr[k])]))

    pickle.dump(dict(funcs=funcs, srefs=srefs, calls=calls), open(WORK / "t21" / "xref.pkl", "wb"), protocol=4)

    # quick summary: functions ranked by number of distinct strings
    from collections import defaultdict
    d = defaultdict(set)
    for f_, t_, s in srefs:
        d[f_].add(s)
    print("\nfunctions touching >=1 string:", len(d))
    kw = (b"training", b"coach", b"attribute", b"personality", b"professionalism", b"determination",
          b"consistency", b"versatility", b"temperament", b"sportsmanship", b"ambition",
          b"adaptability", b"loyalty", b"controversy", b"dirtiness", b"pressure", b"hidden",
          b"ability", b"development", b"jaded", b"sharpness", b"condition", b"morale",
          b"weak foot", b"preferred move", b"ppm", b"regen", b"squad planner")
    rows = []
    for f_, ss in d.items():
        k = [s for s in ss if any(w in s.lower() for w in kw)]
        if len(k) >= 2:
            rows.append((len(k), f_, sorted(k)))
    rows.sort(reverse=True)
    print("candidate funcs:", len(rows))
    for n_, f_, k in rows[:60]:
        print(f"  0x{f_:08X} n={n_:>2} :: " + " | ".join(x.decode('latin1','replace')[:60] for x in k[:6]))


if __name__ == "__main__":
    main()