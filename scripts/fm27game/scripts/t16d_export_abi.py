#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16d: 生成 game_plugin.dll 导出 ABI 清单（名称 / 序数 / 入口 rva / 真实函数体 rva / 分类）"""
import json
import mmap
import struct
from collections import Counter
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parents[1] / "tracks" / "t16_game_plugin_pe" / "out"

f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
e = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e + 6)[0]
optsz = struct.unpack_from("<H", mm, e + 20)[0]
opt = e + 24
dirs = [struct.unpack_from("<II", mm, opt + 112 + i * 8) for i in range(16)]
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    nm = mm[o:o + 8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    secs.append((nm, va, vsz, rp, rsz))


def r2o(rva):
    b = None
    for nm, va, vsz, rp, rsz in secs:
        if va <= rva < va + rsz and (b is None or va > b[1]):
            b = (nm, va, rp)
    return None if b is None else (b[2] + (rva - b[1]), b[0])


base = r2o(dirs[0][0])[0]
_, _, _, _, nmr, obase, nfun, nname, aof, aon, aoo = struct.unpack_from("<IIHHIIIIIII", mm, base)
aof_off, aon_off, aoo_off = r2o(aof)[0], r2o(aon)[0], r2o(aoo)[0]
GATE = 321689824  # WaitForActivation

rows = []
for k in range(nname):
    nr = struct.unpack_from("<I", mm, aon_off + 4 * k)[0]
    o = r2o(nr)[0]
    nm = mm[o:mm.find(b"\0", o)].decode("latin1")
    oi = struct.unpack_from("<H", mm, aoo_off + 2 * k)[0]
    frva = struct.unpack_from("<I", mm, aof_off + 4 * oi)[0]
    body, sec = None, None
    oo = r2o(frva)
    if oo:
        sec = oo[1]
        b = mm[oo[0]:oo[0] + 12]
        if b[:1] == b"\xe8" and b[5:6] == b"\xe9":
            tgt = frva + 5 + struct.unpack_from("<i", b, 1)[0]
            if tgt == GATE:
                body = frva + 10 + struct.unpack_from("<i", b, 6)[0]
            else:
                body = tgt
    if nm.endswith("_layout_signature") or nm.endswith("_pod_signature") or nm.endswith("_signature"):
        cat = "abi_layout_signature"
    elif nm.endswith("_set_func_ptr"):
        cat = "callback_setter"
    elif nm.endswith("_get_instance"):
        cat = "interface_singleton"
    elif nm in ("DllMain", "UnityPluginLoad", "UnityPluginUnload", "SiPluginPrepareForUnload",
                "WaitForActivation", "ExportProductMetadata", "game_plugin_plugin_build_timestamp"):
        cat = "module_lifecycle"
    elif nm.startswith("marshalling") or nm.startswith("free_csharp") or nm.startswith("report_native"):
        cat = "marshalling_glue"
    elif "__" in nm:
        cat = "interface_method"
    else:
        cat = "other"
    rows.append(dict(name=nm, ordinal=oi, entry_rva=frva, section=sec, real_body_rva=body, category=cat))

rows.sort(key=lambda r: r["name"])
cnt = Counter(r["category"] for r in rows)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "game_plugin_exports.json").write_text(json.dumps(
    dict(file=str(DLL), exports=rows, category_counts=dict(cnt)), ensure_ascii=False, indent=2), encoding="utf-8")
print("导出", len(rows), dict(cnt))
print("可解出真实函数体:", sum(1 for r in rows if r["real_body_rva"]))
for c in cnt:
    print(f"\n-- {c} --")
    for r in rows:
        if r["category"] == c:
            print(f'  {r["ordinal"]:>4} entry={r["entry_rva"]:<10} body={str(r["real_body_rva"]):<10} {r["name"]}')
mm.close()
f.close()
