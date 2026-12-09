#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FM27 game_plugin.dll 原生静态结构解剖（T21）

纯离线只读静态分析：不加载、不执行、不调试、不做任何脱壳/绕过。
从 RUNTIME_FUNCTION 表切函数、iced-x86 逐函数反汇编、RIP 相对寻址建立
字符串<->函数交叉引用，再从"名称 -> 枚举值"型解析函数中恢复官方 ID 表。

用法：
  py -V:3.12 -B scripts\\t21_plugin_internals.py --build      # 重建 out/ 全部产物
  py -V:3.12 -B scripts\\t21_plugin_internals.py --selftest   # 只读复核，全绿退出 0
"""
from __future__ import annotations

import json
import math
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, r"<work-root>/tools/python")           # iced-x86 / lief / pefile
import numpy as np
from iced_x86 import (Decoder, DecoderOptions, Formatter, FormatterSyntax, Mnemonic,
                     OpKind, Register)

try:                     # Windows 控制台默认 GBK，强制 UTF-8 便于阅读自检输出
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 27")
DLL = Path(__file__).resolve().parents[1] / "work" / "_path.txt"
OUT = REPO / "tracks" / "t21_plugin_blackbox" / "out"

CANDIDATES = [
    Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"),
    GAME / "fm_Data/Plugins/x86_64/game_plugin.dll",
]

# 已实证的锚点函数（本轮静态确认：见 REPORT.md 第 4 节）
FN_ATTR_ID = 0x035E12C0      # 属性/位置 名称 -> 数值 ID
FN_SESSION_ID = 0x016F25A0   # 训练课程 名称 -> 数值 ID
FN_PATCH = 0x0174A5A0        # TRAINING_MANAGER_* 存档补丁派发表
FN_ATTR_ID2 = 0x01768CA0     # 属性 名称 -> 数值 ID（第二套上下文）


R8 = {Register.AL, Register.CL, Register.DL, Register.BL, Register.AH, Register.CH,
      Register.DH, Register.BH, Register.SPL, Register.BPL, Register.SIL, Register.DIL,
      Register.R8L, Register.R9L, Register.R10L, Register.R11L, Register.R12L,
      Register.R13L, Register.R14L, Register.R15L}
R16 = {Register.AX, Register.CX, Register.DX, Register.BX, Register.SP, Register.BP,
       Register.SI, Register.DI, Register.R8W, Register.R9W, Register.R10W, Register.R11W,
       Register.R12W, Register.R13W, Register.R14W, Register.R15W}

IMAGE_BASE = 0x180000000
STR_MIN = 4


# ---------------------------------------------------------------- PE / 内存视图
def load_image():
    path = next(p for p in CANDIDATES if p.exists())
    data = path.read_bytes()
    e = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[e:e + 4] == b"PE\0\0"
    machine, nsec = struct.unpack_from("<HH", data, e + 4)
    optsz = struct.unpack_from("<H", data, e + 20)[0]
    opt = e + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, "expect PE32+"
    entry = struct.unpack_from("<I", data, opt + 16)[0]
    ibase = struct.unpack_from("<Q", data, opt + 24)[0]
    soimage = struct.unpack_from("<I", data, opt + 56)[0]
    ndd = struct.unpack_from("<I", data, opt + 108)[0]
    dirs = [tuple(struct.unpack_from("<II", data, opt + 112 + i * 8)) for i in range(ndd)]
    sh = opt + optsz
    secs = []
    for i in range(nsec):
        o = sh + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", data, o + 8)
        ch = struct.unpack_from("<I", data, o + 36)[0]
        secs.append(dict(name=name, va=va, vsize=vsz, rawsize=rsz, rawptr=rp, chars=ch,
                         entropy=round(shannon(data[rp:rp + rsz]), 4) if rsz else 0.0))
    return dict(path=path, data=data, e_lfanew=e, machine=machine, nsec=nsec,
                entry=entry, image_base=ibase, size_of_image=soimage, dirs=dirs, secs=secs,
                timestamp=struct.unpack_from("<I", data, e + 8)[0], size=len(data))


def shannon(b: bytes) -> float:
    if not b:
        return 0.0
    cnt = np.bincount(np.frombuffer(b, dtype=np.uint8), minlength=256).astype(np.float64)
    cnt = cnt[cnt > 0] / len(b)
    return float(-(cnt * np.log2(cnt)).sum())


def off2rva(img, off):
    for s in img["secs"]:
        d = off - s["rawptr"]
        if 0 <= d < s["rawsize"]:
            return s["va"] + d
    return None


def rva2off(img, rva):
    for s in img["secs"]:
        d = rva - s["va"]
        if 0 <= d < s["rawsize"]:
            return s["rawptr"] + d
    return None


def runtime_functions(img):
    """异常目录 = RUNTIME_FUNCTION 三元组数组 -> 精确函数边界。"""
    exrva, exsz = img["dirs"][3]
    off = rva2off(img, exrva)
    arr = np.frombuffer(img["data"][off:off + exsz], dtype="<u4").reshape(-1, 3)
    out = [(int(a), int(b)) for a, b, _ in arr if 0 < int(a) < int(b) <= img["size_of_image"]]
    return sorted(out), dict(rva=exrva, size=exsz, entries=int(arr.shape[0]))


def scan_strings(img, minlen=STR_MIN):
    pat = re.compile((r"[\x20-\x7e]{%d,}" % minlen).encode())
    out = {}
    for m in pat.finditer(img["data"]):
        s = m.group()
        r = off2rva(img, m.start())
        if r is not None:
            out.setdefault(s, []).append(r)
    return out


def disasm(img, funcs, begin, max_insn=20000):
    fo = rva2off(img, begin)
    import bisect
    starts = [f[0] for f in funcs]
    i = bisect.bisect_left(starts, begin)
    end = funcs[i][1] if i < len(funcs) and funcs[i][0] == begin else begin + 0x4000
    buf = img["data"][fo:fo + (end - begin)]
    dec = Decoder(64, buf, ip=IMAGE_BASE + begin, options=int(DecoderOptions.NO_INVALID_CHECK))
    fmt = Formatter(FormatterSyntax.INTEL)
    rows = []
    for n, ins in enumerate(dec):
        if n >= max_insn:
            break
        tgt = None
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base == Register.RIP:
                tgt = ins.ip_rel_memory_address - IMAGE_BASE
        rows.append((ins.ip - IMAGE_BASE, ins, fmt.format(ins), tgt))
    return rows, (begin, end)


def name_value_pairs(rows, strings_by_rva, max_gap=24):
    """在 '名称 -> 数值' 型解析链里配对：字符串指针之后最近的立即数（跳过 -1 哨兵）。"""
    pairs, cur = [], None
    for i, (rva, ins, txt, tgt) in enumerate(rows):
        if tgt is not None and tgt in strings_by_rva:
            cur = (strings_by_rva[tgt], i)
        if cur is None:
            continue
        if i - cur[1] > max_gap:
            cur = None
            continue
        if ins.mnemonic != Mnemonic.MOV or ins.op_count != 2:
            continue
        if ins.op1_kind not in (OpKind.IMMEDIATE8, OpKind.IMMEDIATE16, OpKind.IMMEDIATE32):
            continue
        if ins.op0_kind != OpKind.REGISTER:
            continue
        # 只认 8/16 位窄寄存器赋值：编译器用它们承载最终返回的 ID
        if ins.op1_kind == OpKind.IMMEDIATE8 and ins.op0_register in R8:
            val = ins.immediate8
        elif ins.op1_kind == OpKind.IMMEDIATE16 and ins.op0_register in R16:
            val = ins.immediate16
        else:
            continue
        if val == 0xFFFFFFFF:
            continue
        pairs.append((cur[0].decode("latin1"), val))
        cur = None
    seen, out = set(), []
    for n, v in pairs:
        if n in seen:
            continue
        seen.add(n)
        out.append((n, v))
    return out



def split_id_space(pairs):
    """把统一 ID 空间拆成 位置(0x00-0x0E) / 属性(0x0F-0x44) / 特殊(>=0x45)，并保留同值别名。"""
    pos, att, spc, alias = {}, {}, {}, {}
    for n, v in pairs:
        bucket = pos if v < 0x0F else (att if v <= 0x44 else spc)
        if v in bucket:
            alias.setdefault(str(v), set()).add(n)
            continue
        bucket[v] = n
    return dict(positions={f"0x{k:02X}": v for k, v in sorted(pos.items())},
                attributes={f"0x{k:02X}": v for k, v in sorted(att.items())},
                special={f"0x{k:02X}": v for k, v in sorted(spc.items())},
                missing_attribute_ids=[f"0x{k:02X}" for k in range(0x0F, 0x45) if k not in att],
                aliases={k: sorted(v) for k, v in alias.items()})


# --------------------------------------------------------------------- build
def build():
    OUT.mkdir(parents=True, exist_ok=True)
    img = load_image()
    funcs, exmeta = runtime_functions(img)
    strings = scan_strings(img)

    pe = dict(dll=str(img["path"]), size=img["size"], image_base=hex(img["image_base"]),
              size_of_image=hex(img["size_of_image"]), entry_rva=hex(img["entry"]),
              timestamp=img["timestamp"], sections=img["secs"],
              data_dirs=[dict(index=i, rva=hex(r), size=s) for i, (r, s) in enumerate(img["dirs"])],
              runtime_function_table=dict(rva=hex(exmeta["rva"]), size=exmeta["size"],
                                          entries=exmeta["entries"], functions=len(funcs)),
              max_section_entropy=max(s["entropy"] for s in img["secs"]))
    (OUT / "pe_profile.json").write_text(json.dumps(pe, ensure_ascii=False, indent=1), encoding="utf-8")

    # 字符串 -> RVA 反查（用于注释）
    sbr = {}
    for s, rvas in strings.items():
        for r in rvas:
            sbr.setdefault(r, s)

    # 1) 属性 ID 表
    rows, bounds = disasm(img, funcs, FN_ATTR_ID)
    attr = name_value_pairs(rows, sbr)
    attr_doc = split_id_space(attr)
    attr_doc.update(source_fn=f"0x{FN_ATTR_ID:08X}", bounds=[hex(bounds[0]), hex(bounds[1])],
                    count=len(attr))
    (OUT / "attr_name_to_id.json").write_text(
        json.dumps(attr_doc, ensure_ascii=False, indent=1), encoding="utf-8")

    # 2) 训练课程 ID 表
    rows2, bounds2 = disasm(img, funcs, FN_SESSION_ID)
    sess = name_value_pairs(rows2, sbr)
    sess_doc = dict(source_fn=f"0x{FN_SESSION_ID:08X}", bounds=[hex(bounds2[0]), hex(bounds2[1])],
                    count=len(sess), table=dict(sorted(((v, n) for n, v in sess))))
    (OUT / "training_session_ids.json").write_text(
        json.dumps(sess_doc, ensure_ascii=False, indent=1), encoding="utf-8")

    # 3) 构建路径（绝对 __FILE__）
    paths = sorted({s.decode("latin1") for s in strings if b"TeamCity" in s})
    (OUT / "build_paths.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")

    # 4) 交叉引用 + 函数级字符串表（全量一次扫，供后续所有轨道复用）
    xr = build_xref(img, funcs, strings)
    (OUT / "string_xref.json").write_text(json.dumps(xr["summary"], ensure_ascii=False, indent=1),
                                          encoding="utf-8")

    # 5) 训练窗口模块图
    lo, hi = 0x016D0000, 0x017A0000
    win = {}
    for f_, ss in xr["by_func"].items():
        if lo <= f_ < hi:
            win[f"0x{f_:08X}"] = sorted(ss)
    (OUT / "training_module_map.json").write_text(
        json.dumps(win, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"[build] {img['path'].name}: {img['size']} B, {img['nsec']} sections, "
          f"{len(funcs)} functions, {len(strings)} strings")
    print(f"[build] attr ids: {len(attr)}  session ids: {len(sess)}  paths: {len(paths)}")
    return 0


def build_xref(img, funcs, strings):
    sbr = {}
    for s, rvas in strings.items():
        for r in rvas:
            sbr.setdefault(r, s)
    keys = np.array(sorted(sbr), dtype=np.int64)
    by_func = defaultdict(set)
    nref = nmiss = 0
    for b, e in funcs:
        fo = rva2off(img, b)
        if fo is None or e - b <= 0 or e - b > 0x40000:
            continue
        dec = Decoder(64, img["data"][fo:fo + (e - b)], ip=IMAGE_BASE + b,
                      options=int(DecoderOptions.NO_INVALID_CHECK))
        for ins in dec:
            if ins.is_invalid:
                break
            for k in range(ins.op_count):
                if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base == Register.RIP:
                    t = ins.ip_rel_memory_address - IMAGE_BASE
                    i = int(np.searchsorted(keys, t))
                    nref += 1
                    if i < len(keys) and keys[i] == t:
                        by_func[b].add(sbr[int(keys[i])].decode("latin1"))
                    else:
                        nmiss += 1
    summary = dict(functions_with_strings=len(by_func),
                   refs_total=nref, refs_to_strings=nref - nmiss,
                   refs_to_data=nmiss,
                   by_func={f"0x{f_:08X}": sorted(v) for f_, v in sorted(by_func.items())})
    return dict(by_func=by_func, summary=summary)


# ------------------------------------------------------------------ selftest
def selftest():
    img = load_image()
    funcs, exmeta = runtime_functions(img)
    strings = scan_strings(img)
    sbr = {}
    for s, rvas in strings.items():
        for r in rvas:
            sbr.setdefault(r, s)
    fails, checks = [], []

    def chk(name, cond, detail=""):
        checks.append(dict(check=name, ok=bool(cond), detail=detail))
        if not cond:
            fails.append(f"{name} :: {detail}")

    chk("PE32+ x86-64", img["machine"] == 0x8664, hex(img["machine"]))
    chk("13 sections", img["nsec"] == 13, img["nsec"])
    mx = max(s["entropy"] for s in img["secs"])
    chk("当前样本节区最大熵约 7.2334（仅描述统计）", abs(mx - 7.2334) < 0.001, mx)
    pro = 0
    for sec in img["secs"]:
        if sec["chars"] & 0x20000000:          # IMAGE_SCN_MEM_EXECUTE
            body = img["data"][sec["rawptr"]:sec["rawptr"] + sec["rawsize"]]
            pro += body.count(bytes([0x48, 0x83, 0xEC])) + body.count(bytes([0x48, 0x89, 0x5C, 0x24]))
    chk("可执行节中两种 x64 指令前缀字节模式共命中 >1 万次", pro > 10000, pro)
    chk("RUNTIME_FUNCTION 条目 = 144876", exmeta["entries"] == 144876, exmeta["entries"])
    chk("异常目录全部区间满足 RVA 范围约束", len(funcs) == exmeta["entries"], len(funcs))
    chk("字符串 >= 600000", len(strings) >= 600000, len(strings))

    attr_doc = json.loads((OUT / "attr_name_to_id.json").read_text(encoding="utf-8"))
    rows, _ = disasm(img, funcs, FN_ATTR_ID)
    attr = dict(name_value_pairs(rows, sbr))
    chk("名称->ID 条数一致", len(attr) == attr_doc["count"], f'{len(attr)} vs {attr_doc["count"]}')
    for name, val in (("Acceleration", 0x31), ("Technique", 0x26), ("Dirtiness", 0x38),
                      ("Consistency", 0x3B), ("Important Matches", 0x3E),
                      ("Injury Proneness", 0x3F), ("Versatility", 0x40), ("Pace", 0x35),
                      ("Natural Fitness", 0x41), ("Movement", 0x15)):
        chk(f"属性 {name} = 0x{val:02X}", attr.get(name) == val, attr.get(name))
    ids = sorted(attr_doc["attributes"])
    chk("可见+隐藏属性 ID 段 = 0x0F..0x44",
        min(int(x, 16) for x in ids) == 0x0F and max(int(x, 16) for x in ids) == 0x44,
        (ids[0], ids[-1]))
    chk("位置 ID 段含 D RL/DM C/AM RL", {"D RL", "DM C", "AM RL"} <= set(attr_doc["positions"].values()),
        list(attr_doc["positions"].values())[:6])

    sess_doc = json.loads((OUT / "training_session_ids.json").read_text(encoding="utf-8"))
    rows2, _ = disasm(img, funcs, FN_SESSION_ID)
    sess = dict(name_value_pairs(rows2, sbr))
    chk("训练课程 ID 条数一致", len(sess) == sess_doc["count"], f'{len(sess)} vs {sess_doc["count"]}')
    for name, val in (("Tactical Understanding", 10), ("Recovery", 301),
                      ("Heavy Conditioning", 304), ("Match", 500), ("GK - Shot Stopping", 239),
                      ("Attacking - Balanced", 220), ("Penalties", 108)):
        chk(f"训练课程 {name} = {val}", sess.get(name) == val, sess.get(name))
    chk("训练课程 600 = Not Available / N/A",
        sess.get("Not Available") == 600 or sess.get("N/A") == 600,
        (sess.get("Not Available"), sess.get("N/A")))

    paths = (OUT / "build_paths.txt").read_text(encoding="utf-8").split("\n")
    paths = [p for p in paths if p]
    chk("绝对构建路径 >= 150", len(paths) >= 150, len(paths))
    ok_p = sum(1 for p in paths if "fm27-native" in p)
    chk("构建路径绝大多数含 fm27-native", ok_p >= len(paths) * 0.9,
        f"{ok_p}/{len(paths)}")

    # 训练补丁派发表仍引用 8 条 TRAINING_MANAGER_* 名称
    rows3, _ = disasm(img, funcs, FN_PATCH)
    tags = [sbr[t] for _, _, _, t in rows3 if t in sbr]
    nmg = [t.decode() for t in tags if b"TRAINING_MANAGER_" in t]
    chk("TRAINING_MANAGER_* 补丁名 >= 8", len(set(nmg)) >= 8, len(set(nmg)))

    ok = not fails
    (OUT / "selftest.json").write_text(json.dumps(dict(ok=ok, checks=checks), ensure_ascii=False,
                                                  indent=1), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (
            f'  [{c["detail"]}]' if not c["ok"] else ""))
    print(f"\n{len(checks)} checks, {'ALL PASS' if ok else str(len(fails)) + ' FAILED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--selftest"
    if cmd == "--build":
        sys.exit(build())
    sys.exit(selftest())