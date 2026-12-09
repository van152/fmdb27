#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16b: 出口表校验 + RTTI 类型名抽取 + .ecode 分块熵/代码密度"""
import json
import math
import mmap
import re
import struct
from collections import Counter
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parents[1] / "tracks" / "t16_game_plugin_pe" / "out"
OUT.mkdir(parents=True, exist_ok=True)

f = open(DLL, "rb")
size = DLL.stat().st_size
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
    if best is None:
        return None
    return best["rawptr"] + (rva - best["va"])


print("== sections (va/raw) ==")
for s in secs:
    print(f'{s["name"]:>8} va={s["va"]:>10}({hex(s["va"])}) raw=({s["rawptr"]},{s["rawsize"]}) vsz={s["vsize"]}')

ex_rva, ex_sz = dirs[0]
ex_off = rva2off(ex_rva)
print("\nexport dir rva", ex_rva, "-> off", ex_off)
print("head 64B:", mm[ex_off:ex_off + 64].hex(" "))
chars, tds, maj, mnr, nm_rva, base, nfun, nname, aof, aon, aoo = struct.unpack_from("<IIHHIIIIIII", mm, ex_off)
print("chars", hex(chars), "name_rva", nm_rva, "base", base, "nfun", nfun, "nname", nname)
print("aof", aof, "aon", aon, "aoo", aoo)
no = rva2off(nm_rva)
print("dll name:", mm[no:mm.find(b'\0', no)] if no else None)

names = []
aon_off, aoo_off, aof_off = rva2off(aon), rva2off(aoo), rva2off(aof)
for k in range(nname):
    nr = struct.unpack_from("<I", mm, aon_off + 4 * k)[0]
    o = rva2off(nr)
    if o is None:
        continue
    nm = mm[o:mm.find(b"\0", o)].decode("latin1", "replace")
    oi = struct.unpack_from("<H", mm, aoo_off + 2 * k)[0]
    frva = struct.unpack_from("<I", mm, aof_off + 4 * oi)[0]
    names.append((nm, oi, frva))
print("\n== exports", len(names), "==")
for nm, oi, frva in names[:300]:
    print(f"  {oi:>6} {frva:>10} {nm}")

# ---- RTTI ----
print("\n== RTTI ==")
pat = re.compile(rb"\.\?A[VU]\?[^\x00]{2,180}")
rtti = []
p = 0
while True:
    p = mm.find(b".?A", p)
    if p == -1:
        break
    m = pat.match(mm, p)
    if m:
        nm = m.group(0)[4:].decode("latin1", "replace")
        rtti.append(nm)
        p = m.end()
    else:
        p += 3
uniq = sorted(set(rtti))
print("total descriptors", len(rtti), "unique", len(uniq))
ns = Counter()
for n in uniq:
    parts = n.split("@@")[0].split("@")[::-1]
    ns["::".join([x for x in parts if x])] += 1
tops = Counter(k.split("::")[0] for k in ns.elements())
print("top-level namespaces:")
for k, v in tops.most_common(30):
    print(f"  {k:>40} {v}")
(OUT / "rtti_types.txt").write_text("\n".join(uniq), encoding="utf-8")
(OUT / "exports.txt").write_text("\n".join(f"{a}\t{b}\t{c}" for a, b, c in names), encoding="utf-8")

# ---- .ecode window entropy ----
print("\n== .ecode 8MB window entropy / code density ==")
ec = [s for s in secs if s["name"] == ".ecode"][0]
step = 8 << 20
rows = []
for off in range(ec["rawptr"], ec["rawptr"] + ec["rawsize"], step):
    blk = mm[off:off + step]
    if not blk:
        break
    cnt = Counter(blk)
    n = len(blk)
    ent = -sum((c / n) * math.log2(c / n) for c in cnt.values())
    pro = blk.count(b"\x48\x89\x5c\x24") + blk.count(b"\x48\x83\xec") + blk.count(b"\x40\x53")
    cc = cnt.get(0xCC, 0) / n
    rows.append((off - ec["rawptr"], round(ent, 3), round(pro / n * 1000, 2), round(cc * 1000, 2)))
for r in rows[:8] + [("...", "", "", "")] + rows[-4:]:
    print("  +%10s ent=%s prolog_permil=%s cc_permil=%s" % r if isinstance(r, tuple) and len(r) == 4 and isinstance(r[0], int) else ("   ...",))

mm.close()
f.close()
