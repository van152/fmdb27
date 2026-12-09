#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T21 recon: PE map + RUNTIME_FUNCTION table + string anchors + vectorized RIP xrefs.

Pure offline static read. No execution, no debug, no unpacking.
"""
import json
import pickle
import struct
import sys
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
WORK = Path(__file__).resolve().parent
OUT = WORK / "t21"
OUT.mkdir(parents=True, exist_ok=True)


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def pe_map():
    with open(DLL, "rb") as f:
        head = f.read(0x2000)
        e = u32(head, 0x3C)
        assert head[e:e + 4] == b"PE\0\0"
        machine, nsec, ts = struct.unpack_from("<HHI", head, e + 4)
        optsz = u16(head, e + 20)
        opt = e + 24
        magic = u16(head, opt)
        pe32plus = magic == 0x20B
        ddoff = opt + (112 if pe32plus else 96)
        ndd = u32(head, ddoff - 4)
        dirs = []
        for i in range(min(ndd, 16)):
            rva, sz = struct.unpack_from("<II", head, ddoff + i * 8)
            dirs.append((i, rva, sz))
        entry = u32(head, opt + 16)
        image_base = struct.unpack_from("<Q", head, opt + 24)[0]
        size_of_image = u32(head, opt + 56)
        sh = opt + optsz
        secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = head[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", head, o + 8)
            ch = u32(head, o + 36)
            secs.append(dict(name=name, vsize=vsz, va=va, rawsize=rsz, rawptr=rp, chars=ch))
    return dict(machine=machine, nsec=nsec, timestamp=ts, entry=entry,
                image_base=image_base, size_of_image=size_of_image,
                dirs=dirs, secs=secs, size=DLL.stat().st_size)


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


def read_runtime_functions(m, secs):
    """Exception directory -> RUNTIME_FUNCTION triples (begin,end,unwind)."""
    ex = [d for d in m["dirs"] if d[0] == 3]
    if not ex or not ex[0][2]:
        return [], None
    _, rva, size = ex[0]
    off = rva2off(secs, rva)
    if off is None:
        return [], None
    n = size // 12
    with open(DLL, "rb") as f:
        f.seek(off)
        buf = f.read(n * 12)
    arr = np.frombuffer(buf, dtype="<u4").reshape(-1, 3)
    ok = 0
    for r in arr:
        b, e = int(r[0]), int(r[1])
        if 0 < b < m["size_of_image"] and b < e <= m["size_of_image"]:
            ok += 1
    return arr.tolist(), dict(dir_rva=rva, dir_size=size, entries=n, valid=ok)





def rip_xrefs(m, secs, anchors):
    """Return list of (site_rva, anchor_rva) for RIP-relative d32 refs in exec sections."""
    anchors = np.array(sorted(set(anchors)), dtype=np.int64)
    if len(anchors) == 0:
        return []
    lo, hi = int(anchors[0]), int(anchors[-1])
    hits = []
    with open(DLL, "rb") as f:
        for s in secs:
            if not (s["chars"] & 0x20000000) or s["rawsize"] < 16:
                continue
            f.seek(s["rawptr"])
            data = f.read(s["rawsize"])
            step = 32 << 20
            for base in range(0, len(data), step):
                chunk = data[base:base + step + 8]
                a = np.frombuffer(chunk, dtype=np.uint8)
                for al in range(4):
                    if len(a) - al < 8:
                        continue
                    d32 = np.frombuffer(chunk[al:al + (len(chunk) - al) // 4 * 4],
                                        dtype="<i4").astype(np.int64)
                    rva0 = s["va"] + base + al
                    tgt = rva0 + 4 + d32
                    np.clip(tgt, lo - 1, hi + 1, out=tgt)
                    idx = np.searchsorted(anchors, tgt)
                    idx[idx >= len(anchors)] = 0
                    good = anchors[idx] == tgt
                    if not good.any():
                        continue
                    pos = np.nonzero(good)[0]
                    for p in pos:
                        hits.append((int(rva0 + 4 * int(p)), int(tgt[p])))
    return hits


def func_of(rf_begins, rva):
    i = int(np.searchsorted(rf_begins, rva, side="right")) - 1
    if i < 0:
        return None
    return int(rf_begins[i])


def main():
    m = pe_map()
    secs = m["secs"]
    rf, rf_meta = read_runtime_functions(m, secs)
    print("== PE ==")
    print(f"size={m['size']} image=0x{m['size_of_image']:X} entry=0x{m['entry']:X} secs={m['nsec']} ts={m['timestamp']}")
    for s in secs:
        print(f"  {s['name']:>9} va=0x{s['va']:08X} vsz={s['vsize']:>10} raw={s['rawsize']:>10} ch=0x{s['chars']:08X}")
    print("== RUNTIME_FUNCTION ==", rf_meta)
    if rf:
        begins = sorted({r[0] for r in rf})
        print("unique begins", len(begins))
    else:
        begins = []

    sidx = pickle.load(open(WORK / "sidx.pkl", "rb"))
    print("== strings ==", len(sidx))

    KW = [
        b"training", b"coach", b"attribute", b"personality", b"professionalism",
        b"determination", b"consistency", b"important matches", b"injury proneness",
        b"versatility", b"temperament", b"sportsmanship", b"ambition", b"adaptability",
        b"loyalty", b"controversy", b"dirtiness", b"pressure", b"hidden",
        b"potential ability", b"current ability", b"development",
        b"jaded", b"sharpness", b"condition", b"morale", b"match fitness",
        b"weak foot", b"preferred move", b"ppm", b"scout", b"regen",
    ]
    anchor_set = {}
    for k, offs in sidx.items():
        kl = k.lower()
        if not any(w in kl for w in KW):
            continue
        for o in offs:
            r = off2rva(secs, o)
            if r is not None:
                anchor_set[r] = k
    print("keyword anchors", len(anchor_set))

    hits = rip_xrefs(m, secs, list(anchor_set.keys()))
    print("rip xrefs", len(hits))

    rf_begins = np.array(begins, dtype=np.int64) if begins else np.array([], dtype=np.int64)
    byfunc = {}
    for site, tgt in hits:
        fn = func_of(rf_begins, site) if len(rf_begins) else None
        byfunc.setdefault(fn, []).append((site, tgt))

    rows = []
    for fn, lst in byfunc.items():
        names = sorted({anchor_set[t].decode("latin1", "replace")[:110] for _, t in lst})
        rows.append(dict(func=fn, n=len(lst), anchors=names))
    rows.sort(key=lambda r: -r["n"])

    (OUT / "scan.json").write_text(json.dumps(dict(
        pe=dict(size=m["size"], image=m["size_of_image"], entry=m["entry"],
                base=m["image_base"], ts=m["timestamp"], secs=secs,
                dirs=[dict(i=i, rva=r, size=s) for i, r, s in m["dirs"]]),
        rf_meta=rf_meta, n_func=len(begins),
        n_strings=len(sidx), n_anchor=len(anchor_set), n_xref=len(hits),
        funcs=[dict(func=(f"0x{ff:X}" if ff else None), n=r["n"], anchors=r["anchors"]) for ff,r in [(x["func"],x) for x in rows[:400]]],
        anchors={hex(k): v.decode("latin1", "replace") for k, v in anchor_set.items()},
    ), ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n== top functions by keyword-anchor xref density ==")
    for r in rows[:45]:
        a = r["func"]
        print(f"fn 0x{a:08X} hits={r['n']:>3} :: " + " | ".join(r["anchors"][:4])[:200])
    print("\nwrote", OUT / "scan.json")


if __name__ == "__main__":
    main()