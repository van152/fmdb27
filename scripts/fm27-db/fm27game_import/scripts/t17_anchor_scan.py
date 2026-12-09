#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T17: 锚点扫描器 —— 用 __FILE__ 字符串反查 300 MB 引擎正文里的函数地址

原理：MSVC 的 assert/日志把 __FILE__ 常量放进 .rodata/.data，代码里用
      lea r64, [rip+disp32] 取址。扫描全映像的 lea-rip 指令，命中已知
      源文件名 RV A 的位置，就是"这个模块的代码在哪儿"。
产物：out/module_map.json（模块 -> 函数 RVA 列表）
"""
import json
import mmap
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parents[1] / "tracks" / "t17_blackbox" / "out"
OUT.mkdir(parents=True, exist_ok=True)

f = open(DLL, "rb")
size = DLL.stat().st_size
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

e = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e + 6)[0]
optsz = struct.unpack_from("<H", mm, e + 20)[0]
opt = e + 24
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    nm = mm[o:o + 8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    secs.append(dict(name=nm, va=va, vsize=vsz, rawptr=rp, rawsize=rsz))


def off2rva(off):
    for s in secs:
        if s["rawptr"] <= off < s["rawptr"] + s["rawsize"]:
            return s["va"] + (off - s["rawptr"])
    return None


def rva2off(rva):
    best = None
    for s in secs:
        if s["va"] <= rva < s["va"] + s["rawsize"]:
            if best is None or s["va"] > best["va"]:
                best = s
    return None if best is None else best["rawptr"] + (rva - best["va"])


# ---------- 1. 找所有 *.cpp 字符串（保留完整相对路径） ----------
print("[1/3] 定位源文件名字符串 ...")
ALLOWED = set(b"0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_\\/:.-+~")
names = {}
pos = 0
while True:
    p = mm.find(b".cpp", pos)
    if p == -1:
        break
    s = p
    while s > 0 and mm[s - 1] in ALLOWED:
        s -= 1
    if p - s >= 3 and mm[p + 4 : p + 5] == b"\x00":
        nm = mm[s:p + 4].decode("latin1")
        r = off2rva(s)
        if r is not None:
            names.setdefault(nm, r)
    pos = p + 4
print("      唯一源文件路径", len(names))
for k in list(names)[:6]:
    print("        ", k)

# ---------- 2. 扫描 lea r64,[rip+disp32] ----------
print("[2/3] 扫描 lea-rip 引用（300 MB）...")
mods = [0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D]
pats = [bytes([rex, 0x8D, m]) for rex in (0x48, 0x4C) for m in mods]
hits = []
rva_set = set(names.values())
for pi, pat in enumerate(pats):
    p = 0
    while True:
        p = mm.find(pat, p)
        if p == -1:
            break
        disp = struct.unpack_from("<i", mm, p + 3)[0]
        rva = off2rva(p)
        if rva is not None and (rva + 7 + disp) in rva_set:
            hits.append((p, rva + 7 + disp))
        p += 3
    sys.stdout.write(f"\r      pattern {pi+1}/{len(pats)} 命中累计 {len(hits)}   ")
    sys.stdout.flush()
print()
name_by_rva = {v: k for k, v in names.items()}
matched = [(off, tgt, name_by_rva[tgt]) for off, tgt in hits if tgt in name_by_rva]
print("      命中源文件名引用", len(matched))

# ---------- 3. 回溯函数起点 ----------
print("[3/3] 回溯函数起点 ...")


def func_start(off):
    lo = max(0, off - 0x2000)
    p = mm.rfind(b"\xcc\xcc\xcc", lo, off)
    if p != -1:
        q = p
        while q < off and mm[q] == 0xCC:
            q += 1
        return q
    return None


mod = defaultdict(set)
raw = []
for off, tgt, nm in matched:
    st = func_start(off)
    if st is None:
        continue
    rva = off2rva(st)
    if rva is None:
        continue
    mod[nm].add(rva)
    raw.append(dict(file=nm, func_rva=rva, ref_rva=off2rva(off)))

total = sum(len(v) for v in mod.values())
print(f"      {len(matched)} 条引用 -> {total} 个函数, 覆盖 {len(mod)} 个模块")
print("\n模块函数数 Top 25:")
for nm, s in sorted(mod.items(), key=lambda t: -len(t[1]))[:25]:
    print(f"  {len(s):>4}  {nm}")

(OUT / "module_map.json").write_text(json.dumps(
    dict(files=len(names), refs=len(matched), functions=total,
         modules={k: sorted(v) for k, v in sorted(mod.items())},
         detail=raw), ensure_ascii=False, indent=2), encoding="utf-8")
mm.close()
f.close()
