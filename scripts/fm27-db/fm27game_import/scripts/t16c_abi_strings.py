#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16c: 从 282 个导出函数直接抠出 ABI 布局签名字符串（无需 IDA）"""
import json
import mmap
import struct
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parents[1] / "tracks" / "t16_game_plugin_pe" / "out"

f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
e = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e + 6)[0]
optsz = struct.unpack_from("<H", mm, e + 20)[0]
opt = e + 24
ddoff = opt + 112
dirs = [struct.unpack_from("<II", mm, ddoff + i * 8) for i in range(16)]
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    nm = mm[o:o + 8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    secs.append(dict(name=nm, va=va, vsize=vsz, rawptr=rp, rawsize=rsz))


def rva2off(rva):
    best = None
    for s in secs:
        if s["va"] <= rva < s["va"] + s["rawsize"]:
            if best is None or s["va"] > best["va"]:
                best = s
    return None if best is None else best["rawptr"] + (rva - best["va"])


ex_off = rva2off(dirs[0][0])
_, _, _, _, nm_rva, base, nfun, nname, aof, aon, aoo = struct.unpack_from("<IIHHIIIIIII", mm, ex_off)
aof_off, aon_off, aoo_off = rva2off(aof), rva2off(aon), rva2off(aoo)
exp = []
for k in range(nname):
    nr = struct.unpack_from("<I", mm, aon_off + 4 * k)[0]
    o = rva2off(nr)
    nm = mm[o:mm.find(b"\0", o)].decode("latin1")
    oi = struct.unpack_from("<H", mm, aoo_off + 2 * k)[0]
    exp.append((nm, struct.unpack_from("<I", mm, aof_off + 4 * oi)[0]))
exp.sort()


def cstr(off, maxlen=400):
    if off is None:
        return None
    end = mm.find(b"\0", off, off + maxlen)
    if end < 0:
        return None
    raw = mm[off:end]
    if not raw or sum(32 <= c < 127 for c in raw) / len(raw) < 0.9:
        return None
    return raw.decode("latin1")


def extract(frva):
    """在函数前 24 字节里找 lea reg,[rip+disp32] -> 目标字符串"""
    o = rva2off(frva)
    if o is None:
        return None, None
    buf = mm[o:o + 24]
    for i in range(len(buf) - 7):
        if buf[i] == 0x48 and buf[i + 1] in (0x8D, 0x8B) and 0x05 <= buf[i + 2] <= 0x3D and (buf[i + 2] & 7) == 5:
            disp = struct.unpack_from("<i", buf, i + 3)[0]
            tgt = frva + i + 7 + disp
            s = cstr(rva2off(tgt)) if rva2off(tgt) is not None else None
            if s:
                return s, tgt
    return None, None


rows = []
for nm, frva in exp:
    s, tgt = extract(frva)
    rows.append(dict(name=nm, rva=frva, string=s, str_rva=tgt))

sig = [r for r in rows if r["name"].endswith("layout_signature") or r["name"].endswith("_signature")]
print("导出总数", len(rows), " 取到字符串", sum(1 for r in rows if r["string"]), " 其中 signature 类", len(sig),
      " 取到", sum(1 for r in sig if r["string"]))
for r in sig:
    print(f'  {r["name"][:78]:<78} -> {r["string"]}')

print("\n== 其他导出里带字符串的（前 40）==")
n = 0
for r in rows:
    if r["string"] and not r["name"].endswith("_signature"):
        print(f'  {r["name"][:60]:<60} -> {r["string"][:120]}')
        n += 1
        if n >= 40:
            break

(OUT / "exports_with_strings.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
mm.close()
f.close()
