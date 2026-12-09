#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16: game_plugin.dll 纯离线 PE 结构体检（只读，零执行）"""
import json
import math
import mmap
import struct
import sys
import time
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parents[1] / "tracks" / "t16_game_plugin_pe" / "out"
OUT.mkdir(parents=True, exist_ok=True)


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def ent(data):
    if not data:
        return 0.0
    cnt = [0] * 256
    for x in data:
        cnt[x] += 1
    n = len(data)
    s = 0.0
    for c in cnt:
        if c:
            p = c / n
            s -= p * math.log2(p)
    return s


def survey():
    f = open(DLL, "rb")
    size = DLL.stat().st_size
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    e = u32(mm, 0x3C)
    assert mm[e:e + 4] == b"PE\0\0"
    machine, nsec, ts, _, _, optsz, ch = struct.unpack_from("<HHIIIHH", mm, e + 4)
    opt = e + 24
    magic = u16(mm, opt)
    pe32plus = magic == 0x20B
    # data directories
    ddoff = opt + (112 if pe32plus else 96)
    ndd = u32(mm, ddoff - 4)
    dirs = []
    for i in range(min(ndd, 16)):
        rva, sz = struct.unpack_from("<II", mm, ddoff + i * 8)
        dirs.append((i, rva, sz))
    image_base = struct.unpack_from("<Q", mm, opt + 24)[0] if pe32plus else u32(mm, opt + 28)
    entry = u32(mm, opt + 16)
    size_of_image = u32(mm, opt + 56)

    # sections
    sh = opt + optsz
    secs = []
    for i in range(nsec):
        o = sh + i * 40
        name = mm[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
        chars = u32(mm, o + 36)
        raw = mm[rp:rp + rsz] if rsz else b""
        secs.append(dict(name=name, vsize=vsz, va=va, rawsize=rsz, rawptr=rp,
                         chars=hex(chars), entropy=round(ent(raw), 4)))

    def rva2off(rva):
        for s in secs:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
                d = rva - s["va"]
                if d < s["rawsize"]:
                    return s["rawptr"] + d
        return None

    # exports
    exports = []
    for i, rva, sz in dirs:
        if i == 0 and rva:
            off = rva2off(rva)
            if off:
                nfun, nname = u32(mm, off + 20), u32(mm, off + 24)
                addr_tab, name_tab, ord_tab = u32(mm, off + 28), u32(mm, off + 32), u32(mm, off + 36)
                no = rva2off(name_tab)
                dllname = ""
                if no:
                    end = mm.find(b"\0", no)
                    dllname = mm[no:end].decode("latin1", "replace")
                for k in range(min(nname, 2000)):
                    nrva = u32(mm, name_tab + k * 4)
                    no2 = rva2off(nrva)
                    if no2:
                        end = mm.find(b"\0", no2)
                        nm = mm[no2:end].decode("latin1", "replace")
                        oi = u16(mm, ord_tab + k * 2)
                        frva = u32(mm, addr_tab + oi * 4)
                        kind = "forwarder" if rva <= frva < rva + sz else "code"
                        exports.append(dict(name=nm, ord=oi, rva=frva, kind=kind))
                exp_meta = dict(nfunc=nfun, nname=nname, dllname=dllname)

    # imports
    imports = []
    for i, rva, sz in dirs:
        if i == 1 and rva:
            off = rva2off(rva)
            cur = off
            while cur and cur < size:
                ilt, tsx, fc, name_rva, iat = struct.unpack_from("<IIIII", mm, cur)
                if not name_rva:
                    break
                no = rva2off(name_rva)
                if not no:
                    break
                end = mm.find(b"\0", no)
                dlln = mm[no:end].decode("latin1", "replace")
                funcs = 0
                t = rva2off(ilt or iat)
                if t:
                    step = 8 if pe32plus else 4
                    while True:
                        v = struct.unpack_from("<Q" if pe32plus else "<I", mm, t)[0]
                        if v == 0:
                            break
                        funcs += 1
                        t += step
                        if funcs > 20000:
                            break
                imports.append(dict(dll=dlln, funcs=funcs))
                cur += 20

    # keyword scan over whole image
    kws = [b"DENUVO", b"Denuvo", b"denuvo", b"il2cpp", b"gam_plugin", b"game_plugin",
           b"Marshalling", b"FM.GamePlugin", b"FM.Plugin", b"boost::", b"RTTI",
           b".?AV", b".?AU", b"MSVC", b"UnityPlayer", b"SI_", b"Sports Interactive",
           b"GetProcAddress", b"VirtualProtect"]
    counts = {}
    first_off = {}
    for k in kws:
        c = 0
        p = mm.find(k)
        while p != -1 and c < 100000:
            c += 1
            if k not in first_off:
                first_off[k] = p
            p = mm.find(k, p + 1)
        counts[k.decode("latin1")] = c

    # data dir summary
    ddnames = ["export", "import", "resource", "exception", "certificate", "reloc",
               "debug", "arch", "globalptr", "tls", "loadcfg", "boundimport", "iat",
               "delayimport", "clr", "reserved"]
    dd = [dict(name=ddnames[i], rva=rva, size=sz) for i, rva, sz in dirs if rva or sz]

    res = dict(
        path=str(DLL), size=size, size_mb=round(size / 1048576, 2),
        machine=hex(machine), sections=nsec, timestamp=ts,
        timestamp_iso=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts)) + " UTC",
        characteristics=hex(ch), entry_rva=entry, image_base=hex(image_base),
        size_of_image=size_of_image,
        exports=exports, export_meta=exp_meta if exports or dirs[0][1] else {},
        imports=imports, data_dirs=dd, keywords=counts, first_off={k.decode("latin1"): v for k, v in first_off.items()},
        sections_info=secs,
    )
    (OUT / "pe_survey.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    mm.close()
    f.close()
    return res


if __name__ == "__main__":
    r = survey()
    print("size", r["size_mb"], "MB", "image", hex(r["size_of_image"]))
    print("timestamp", r["timestamp_iso"])
    print("\n== sections ==")
    for s in r["sections_info"]:
        print(f'{s["name"]:>8} vsz={s["vsize"]:>10} raw={s["rawsize"]:>10} ent={s["entropy"]:>6} chars={s["chars"]}')
    print("\n== data dirs ==")
    for d in r["data_dirs"]:
        print(f'{d["name"]:>12} rva={d["rva"]:>10} size={d["size"]:>10}')
    print("\n== exports:", len(r["exports"]), r.get("export_meta"))
    for x in r["exports"][:80]:
        print("  ", x)
    print("\n== imports ==")
    for x in r["imports"]:
        print("  ", x)
    print("\n== keywords ==")
    for k, v in sorted(r["keywords"].items(), key=lambda t: -t[1]):
        print(f"{k:>24} {v:>8}  first@{r['first_off'].get(k)}")
