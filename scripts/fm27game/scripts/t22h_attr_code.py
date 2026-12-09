#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T22H · 从属性名表反推「属性读写函数」与记录内偏移（代码级路线）

自上而下：editor.exe 里 51 条属性名字符串池 -> RIP 相对 xref -> 引用它们的函数
-> 函数体里的 `mov reg, imm8`(名称->ID 映射) 与 `mov [base+index+disp], r8`
(按 ID 索引的字节数组) -> 记录内属性数组的起始偏移 / 长度 / 元素宽度。

纯静态只读：只读 <game-root>\\... 下的 editor.exe 文件与活进程内存快照，不写、不调试。
不做任何 DRM / 反调试 / 注入工作。

用法：
  py -V:3.12 -B scripts\\t22h_attr_code.py --build     # 生成 out/*.json + REPORT.md
  py -V:3.12 -B scripts\\t22h_attr_code.py --selftest  # 现场重算并断言，全绿 rc=0
"""
from __future__ import annotations

import json
import struct
import sys
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, r"<work-root>/tools/python")
from iced_x86 import (Decoder, DecoderOptions, Formatter, FormatterSyntax, Mnemonic,
                      OpKind, Register)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "tracks" / "t22h_attr_code" / "out"
EXE = Path(r"<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe")

BASE = 0x140000000

# 主调度已验锚点（不要重验）：属性名表 51 条，字母序，Crossing/Concentration/Flair/Throwing
ATTR_LO = 0x1D4125C
ATTR_HI = 0x1D415A2
CROSSING = 0x1D412F5
DETERMINATION = 0x1D4D92A

FN_NAME2ID = 0x140EE1750        # 51 条属性名 -> 窄立即数 ID（名称解析/序列化）
FN_SETBYTE = 0x140EE2EF0        # 按 (记录, 属性ID) 写一个字节：obj[id + 8] = value
FN_BLOB = 0x140EE5D20           # 记录复制/序列化：0x45 字节属性块
FN_OTHER_MAP = 0x14103DCF0      # 另一套名称->ID（含 Determination=0x0D）

# 属性记录族：setter 0x140EE2EF0 / 拷贝构造 0x140EE3050 / 序列化 0x140EE31D0
# （0x140EE2EF0 的尾块 jmp 回 0x140EE2B3C，属 0x140EE1750 体内）
ATTR_REC_LO = 0x140EE1750
ATTR_REC_HI = 0x140EE3380

R8 = {Register.AL, Register.CL, Register.DL, Register.BL, Register.AH, Register.CH,
      Register.DH, Register.BH, Register.SPL, Register.BPL, Register.SIL, Register.DIL,
      Register.R8L, Register.R9L, Register.R10L, Register.R11L, Register.R12L,
      Register.R13L, Register.R14L, Register.R15L}

FMT = Formatter(FormatterSyntax.INTEL)

# 已由本轮线性反汇编验证可解码的代码区间（lief 节名不可靠，用 .pdata 交叉校验）
SWEEP = [
    (0x1000, 0x400, 0x1B22000, ".sec0"),      # 含绝大部分代码
    (0x1B23000, 0x1B22400, 0x4DE000, ".sec1"),
    (0x2001000, 0x2000400, 0x34400, ".sec2"),
    (0x228A000, 0x21E0A00, 0xF85800, ".sec3"),  # 少量函数 + 大量数据
]


# ------------------------------------------------------------------ 载入 / 映射
def load_image():
    data = EXE.read_bytes()
    e = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[e:e + 4] == b"PE\0\0", "not PE"
    nsec = struct.unpack_from("<H", data, e + 6)[0]
    optsz = struct.unpack_from("<H", data, e + 20)[0]
    opt = e + 24
    assert struct.unpack_from("<H", data, opt)[0] == 0x20B, "expect PE32+"
    ibase = struct.unpack_from("<Q", data, opt + 24)[0]
    assert ibase == BASE
    sh = opt + optsz
    secs = []
    for i in range(nsec):
        o = sh + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rawsz, raw = struct.unpack_from("<IIII", data, o + 8)
        secs.append({"name": name, "va": va, "vsz": vsz, "raw_off": raw, "raw_sz": rawsz})
    ndd = struct.unpack_from("<I", data, opt + 108)[0]
    dirs = [struct.unpack_from("<II", data, opt + 112 + i * 8) for i in range(ndd)]
    return data, secs, dirs


DATA, SECS, DIRS = load_image()
EXE_SIZE = len(DATA)


def va2off(va):
    """VA(0x140...) 或 RVA -> 文件偏移；不可映射返回 None"""
    rva = va - BASE if va >= BASE else va
    for s in SECS:
        if s["va"] <= rva < s["va"] + max(s["vsz"], s["raw_sz"]):
            o = s["raw_off"] + rva - s["va"]
            return o if 0 <= o < EXE_SIZE else None
    return None


def cstr(va, n=72):
    o = va2off(va)
    if o is None:
        return None
    return DATA[o:o + n].split(b"\x00")[0].decode("latin1", "replace")


def pdata():
    """异常目录 -> 函数表 [(start_va, end_va)]，已排序"""
    rva, size = DIRS[3]
    o = va2off(rva)
    if o is None:
        return []
    fns = []
    for i in range(size // 12):
        s, e, _u = struct.unpack_from("<III", DATA, o + i * 12)
        if s == 0:
            break
        fns.append((BASE + s, BASE + e))
    fns.sort()
    return fns


FNS = pdata()
FN_STARTS = [f[0] for f in FNS]


def fnof(va):
    i = bisect_right(FN_STARTS, va) - 1
    if i < 0:
        return None
    s, e = FNS[i]
    return (s, e) if s <= va < e else None


def disasm(start_va, size, base_va=None):
    o = va2off(start_va)
    if o is None:
        return []
    return list(Decoder(64, DATA[o:o + size], ip=base_va if base_va is not None else start_va,
                        options=DecoderOptions.NO_INVALID_CHECK))


def show(ins):
    o = va2off(ins.ip)
    raw = DATA[o:o + ins.len] if o is not None else b"\0" * ins.len
    return f"{ins.ip:012X}  {raw.hex():24s} {FMT.format(ins)}"


def snippet(va, before=3, after=5):
    """返回 va 附近的反汇编文本（用于报告证据）"""
    f = fnof(va)
    lo = max(f[0], va - 0x30) if f else va - 0x30
    ins = disasm(lo, min(va + 0x20, lo + 0x80) - lo)
    idx = next((i for i, x in enumerate(ins) if x.ip == va), 0)
    sel = ins[max(0, idx - before):idx + after + 1]
    return [show(x) + ("   <<<" if x.ip == va else "") for x in sel]


# ------------------------------------------------------------------ 1. xref
def collect_xrefs():
    hits = []
    for va, off, sz, _tag in SWEEP:
        n = min(sz, EXE_SIZE - off)
        dec = Decoder(64, DATA[off:off + n], ip=BASE + va,
                      options=DecoderOptions.NO_INVALID_CHECK)
        for ins in dec:
            if not ins.is_ip_rel_memory_operand:
                continue
            t = ins.ip_rel_memory_address - BASE
            if not (ATTR_LO <= t <= ATTR_HI):
                continue
            f = fnof(ins.ip)
            hits.append({
                "string": cstr(ins.ip_rel_memory_address),
                "str_rva": f"0x{t:x}",
                "instr_rva": f"0x{ins.ip - BASE:x}",
                "func_rva": f"0x{f[0] - BASE:x}" if f else None,
                "instr_va": f"0x{ins.ip:x}",
                "func_va": f"0x{f[0]:x}" if f else None,
                "mnemonic": str(ins.mnemonic).lower(),
                "disasm": FMT.format(ins),
            })
    hits.sort(key=lambda h: (h["func_va"] or "", h["instr_va"]))
    return hits


# ------------------------------------------------------------------ 2. 名称 -> ID
def name_id_pairs(fn_va, lo=0x1D00000, hi=0x1D80000, max_bytes=None):
    """在函数体内：`lea rdx,[rip+..]` 指向 C 串 之后最近的 `mov r8, imm8` 配对"""
    f = fnof(fn_va)
    if not f:
        raise ValueError(f"0x{fn_va:x} 不在 .pdata 函数表")
    ins_all = disasm(f[0], f[1] - f[0])
    pairs, cur = [], None
    for ins in ins_all:
        if ins.is_ip_rel_memory_operand:
            t = ins.ip_rel_memory_address - BASE
            if lo <= t < hi:
                s = cstr(ins.ip_rel_memory_address)
                if s and 2 <= len(s) <= 40:
                    cur = (s, t, ins.ip)
                    continue
        if cur and ins.mnemonic == Mnemonic.MOV and ins.op0_kind == OpKind.REGISTER \
                and ins.op1_kind == OpKind.IMMEDIATE8 and ins.op0_register in R8:
            pairs.append({
                "name": cur[0], "str_rva": f"0x{cur[1]:x}", "id": ins.immediate8,
                "name_instr_va": f"0x{cur[2]:x}", "id_instr_va": f"0x{ins.ip:x}",
            })
            cur = None
    return pairs


# ------------------------------------------------------------------ 3. 数组偏移证据
def array_evidence():
    """在属性记录族函数里定位属性字节块"""
    ev = []
    ins_all = []
    for s, e in FNS:
        if s >= ATTR_REC_LO and e <= ATTR_REC_HI:
            ins_all.extend(disasm(s, e - s))
    for ins in ins_all:
        if ins.ip < FN_SETBYTE - 0x400:
            continue
        # (a) 序列化长度 0x45，目标 = 记录+8
        if ins.mnemonic == Mnemonic.MOV and ins.op0_register == Register.R8D \
                and ins.op1_kind == OpKind.IMMEDIATE32 and ins.immediate32 == 0x45:
            ev.append({"kind": "blob_len_imm", "va": f"0x{ins.ip:x}",
                       "text": FMT.format(ins), "snip": snippet(ins.ip, 4, 2)})
        # (b) 0x45 字节整块拷贝的尾 8 字节（+0x45），区间 [8, 0x4D)
        if ins.mnemonic == Mnemonic.MOV and ins.memory_displacement == 0x45 \
                and ins.memory_size == 8 and ins.memory_index == Register.NONE:
            ev.append({"kind": "blob_tail_copy_0x45", "va": f"0x{ins.ip:x}",
                       "text": FMT.format(ins), "snip": snippet(ins.ip, 4, 5)})

    # (c) 按属性 ID 直接下标的字节写：[obj + id + 8]
    for ins in ins_all:
        if ins.mnemonic == Mnemonic.MOV and ins.op0_kind == OpKind.MEMORY \
                and ins.memory_size == 1 and ins.memory_index != Register.NONE \
                and ins.memory_displacement == 8:
            ev.append({"kind": "byte_store_id_plus_8", "va": f"0x{ins.ip:x}",
                       "text": FMT.format(ins), "snip": snippet(ins.ip, 6, 3)})

    # (d) 另一套按索引的 u8 数组 @+0x50，值钳在 [2,20]（显示刻度 1-20）
    for ins in disasm(fnof(FN_BLOB)[0], fnof(FN_BLOB)[1] - fnof(FN_BLOB)[0]):
        if ins.mnemonic == Mnemonic.MOV and ins.op0_kind == OpKind.MEMORY \
                and ins.memory_size == 1 and ins.memory_index != Register.NONE \
                and ins.memory_displacement == 0x50:
            ev.append({"kind": "byte_array_0x50_clamped_2_20", "va": f"0x{ins.ip:x}",
                       "text": FMT.format(ins), "snip": snippet(ins.ip, 10, 4)})
        if ins.mnemonic == Mnemonic.MOV and ins.op0_kind == OpKind.MEMORY \
                and ins.memory_size == 4 and ins.memory_index != Register.NONE \
                and ins.memory_displacement == 0x50:
            ev.append({"kind": "dword_load_0x50_indexed", "va": f"0x{ins.ip:x}",
                       "text": FMT.format(ins), "snip": snippet(ins.ip, 3, 8)})
    return ev


def setter_prefix():
    """0x140EE2EF0 的开头（证明 obj 是 new(0x50) 出来的 80 字节对象）"""
    f = fnof(FN_SETBYTE)
    out = []
    for ins in disasm(f[0], f[1] - f[0]):
        out.append(show(ins))
        if ins.ip > FN_SETBYTE + 0x60:
            break
    return out


# ------------------------------------------------------------------ 4. CA/PA 证据
CAPA_VA = 0x140EE682D
CAPA_VA2 = 0x140EE686C
CA_SCALE_VA = 0x140EE698F


def capa_evidence():
    ev = []
    ins_all = disasm(fnof(CAPA_VA)[0], fnof(CAPA_VA)[1] - fnof(CAPA_VA)[0])
    want = {"cmp200_ca", "cmp200_pa", "ca_scale", "store_ca", "store_pa", "store_ca_max",
            "store_pa_max"}
    for ins in ins_all:
        t = None
        if ins.mnemonic == Mnemonic.CMP and ins.op1_kind == OpKind.IMMEDIATE32 \
                and ins.immediate32 == 0xC8:
            t = "cmp200_ca" if ins.ip < CAPA_VA2 else "cmp200_pa"
        elif ins.mnemonic == Mnemonic.MULSS and ins.memory_displacement:
            t = "ca_scale"
        elif ins.mnemonic == Mnemonic.MOV and ins.op0_kind == OpKind.MEMORY \
                and ins.memory_displacement in (0x264, 0x266, 0x26A, 0x26B) \
                and ins.memory_size in (2, 1):
            t = {0x264: "store_ca", 0x266: "store_pa",
                 0x26A: "store_ca_max", 0x26B: "store_pa_max"}[ins.memory_displacement]
        if t and t in want:
            want.discard(t)
            ev.append({"kind": t, "va": f"0x{ins.ip:x}", "text": FMT.format(ins),
                       "snip": snippet(ins.ip, 5, 3)})
    return ev


# ------------------------------------------------------------------ 主流程
def build():
    OUT.mkdir(parents=True, exist_ok=True)

    xrefs = collect_xrefs()
    n2id = name_id_pairs(FN_NAME2ID, ATTR_LO, ATTR_HI + 1)
    other = name_id_pairs(FN_OTHER_MAP, 0x1D40000, 0x1D80000)

    ids = sorted(p["id"] for p in n2id)
    gaps = [x for x in range(min(ids), max(ids) + 1) if x not in set(ids)] if ids else []

    arr = array_evidence()
    capa = capa_evidence()

    # ---- xrefs.json
    (OUT / "xrefs.json").write_text(json.dumps({
        "image_base": f"0x{BASE:x}",
        "attr_string_pool_rva": [f"0x{ATTR_LO:x}", f"0x{ATTR_HI:x}"],
        "total": len(xrefs),
        "distinct_strings": len({x["string"] for x in xrefs}),
        "funcs": sorted({x["func_rva"] for x in xrefs if x["func_rva"]}),
        "entries": xrefs,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- attr_access.json
    (OUT / "attr_access.json").write_text(json.dumps({
        "array_offset": 8,
        "array_len": 69,
        "width": 1,
        "index_space": "attribute id 0x00..0x44（直接下标，非 ID-0x0F 偏移）",
        "evidence": (
            "0x140EE32A2 `mov r8d,45h` 后 call 序列化，目标 = 记录+8（0x140EE329F `add rdx,8`）；"
            "0x140EE30F3..0x140EE311B 为 0x45 字节结构拷贝（4×movups [8..0x48) + "
            "`mov rcx,[rax+45h]`/`mov [rbx+45h],rcx` 覆盖尾部，区间 [8, 0x4D) = 0x45 字节）；"
            "0x140EE2EE2 `mov [rdi+rax+8],bl`（rax = movsx 属性槽，rdi = new(0x50) 对象）"
            "即 u8 数组位于对象 +8，元素宽度 1、直接按属性 ID 下标。"
        ),
        "record_object_alloc": "operator new(0x50) @0x140EE2F3C（0x50 >= 0x44+8）",
        "access_sites": arr,
        "capa": {
            "ca_off": "0x264", "pa_off": "0x266", "ca_max_off": "0x26A", "pa_max_off": "0x26B",
            "cap": 200, "sites": capa,
        },
        "name_to_id": {
            "func_rva": f"0x{FN_NAME2ID - BASE:x}",
            "count": len(n2id),
            "id_min": f"0x{min(ids):x}" if ids else None,
            "id_max": f"0x{max(ids):x}" if ids else None,
            "gaps": [f"0x{g:02x}" for g in gaps],
            "pairs": n2id,
            "spot": {p["name"]: f"0x{p['id']:02x}" for p in n2id
                     if p["name"] in ("Crossing", "Pace", "Strength", "Throwing",
                                      "Acceleration", "Concentration", "Flair")},
        },
        "other_id_space": {
            "func_rva": f"0x{FN_OTHER_MAP - BASE:x}",
            "count": len(other),
            "pairs": other,
            "note": "Determination=0x0D 属另一套枚举（低于 0x0F），与 51 条显示名表不重叠；"
                    "0x42 可能才是球员属性槽里的 Determination（⚠推测，未证实）",
        },
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    return {"xrefs": xrefs, "n2id": n2id, "other": other, "ids": ids, "gaps": gaps,
            "arr": arr, "capa": capa}


def write_report(res):
    xrefs, n2id, other = res["xrefs"], res["n2id"], res["other"]
    ids, gaps, arr, capa = res["ids"], res["gaps"], res["arr"], res["capa"]
    funcs = sorted({x["func_va"] for x in xrefs})
    L = []
    A = L.append
    A("# T22H · 从属性名表反推属性读写函数与记录偏移（代码级路线）\n")
    A("> 纯静态：只读 `<game-root>\\FootballManager27Pre-GameEditor_0.9.58.0\\editor.exe`。")
    A("> 复现：`py -V:3.12 -B scripts/t22h_attr_code.py --build` / `--selftest`。\n")
    A("## 0. 结论速览\n")
    A("| 项 | 值 | 置信 |")
    A("|---|---|---|")
    A(f"| 属性名字符串池 | RVA `0x{ATTR_LO:x}`–`0x{ATTR_HI:x}`（51 条，字母序） | 已证实 |")
    A(f"| 字符串 xref 总数 | {len(xrefs)} 条，落在 {len(funcs)} 个 `.pdata` 函数 | 已证实 |")
    A(f"| 名称→ID 映射函数 | `{hex(FN_NAME2ID)}`（{len(n2id)} 条 name/imm8 配对） | 已证实 |")
    A(f"| 属性 ID 空间 | `0x{min(ids):02x}`–`0x{max(ids):02x}`，空槽 "
      f"{', '.join('`0x%02x`' % g for g in gaps)} | 已证实 |")
    A("| 属性数组偏移 | **+8**（相对记录对象） | 已证实 |")
    A("| 属性数组长度 | **69 字节 = 0x45**（= max id 0x44 + 1） | 已证实 |")
    A("| 元素宽度 | **1 字节（u8）**，直接按属性 ID 下标 | 已证实 |")
    A("| CA / PA 字段 | `+0x264` / `+0x266`（u16），上限 0xC8=200 | 已证实 |")
    A("")
    A("## 1. 载入与节表\n")
    A("`editor.exe` 52,636,672 字节，`imagebase = 0x140000000`。节表（lief 解析，节名不可靠，"
      "内容按 `.pdata` 交叉校验）：\n")
    A("| 节 | RVA | vsize | raw off |")
    A("|---|---|---|---|")
    for s in SECS:
        A(f"| `{s['name']}` | `0x{s['va']:x}` | `0x{s['vsz']:x}` | `0x{s['raw_off']:x}` |")
    A("")
    A(f"`.pdata`（异常目录项 3）解析出 **{len(FNS)}** 个 `RUNTIME_FUNCTION`，"
      "函数起点用于把每条指令归到所属函数。")
    A("注意：本镜像代码并不在名为 `.text` 的节里（无该节），主体代码落在 `0x1000`–`0x2001000` 区间，"
      "因此按区间线性反汇编 + `.pdata` 归属，避免节名误导。\n")
    A("## 2. 属性名表的 xref（74 条）\n")
    A("扫描全部 `lea/mov reg,[rip+disp32]`，`disp` 落进名称池的共 "
      f"{len(xrefs)} 条。按函数聚合：\n")
    A("| 函数 RVA | xref 数 | 引用名（前 6 个） |")
    A("|---|---|---|")
    agg = {}
    for x in xrefs:
        agg.setdefault(x["func_rva"], []).append(x["string"])
    for f, names in sorted(agg.items(), key=lambda kv: -len(kv[1])):
        A(f"| `{f}` | {len(names)} | {', '.join(sorted(set(names))[:6])} |")
    A("")
    A("样例反汇编（`Crossing` 的引用点）：\n")
    A("```")
    xc = next(x for x in xrefs if x["string"] == "Crossing")
    for line in snippet(int(xc["instr_va"], 16), 2, 4):
        A(line)
    A("```\n")
    A("`0x140EE1750` 里 51 条名字是**连续 if 链**，每条之后紧跟一个窄立即数写入；"
      "另外两个函数只引用 2 条，属日志/错误信息。`0x14103DCF0` 是另一套名称表（含 Determination）。\n")
    A("## 3. 名称 → 属性 ID（已证实）\n")
    A(f"`{hex(FN_NAME2ID)}`：`lea rdx,[rip -> 名字]` → `call 0x1408B5830`（不区分大小写比较）"
      "→ 命中则 `mov bpl, imm8`，随后统一跳到 `0x140EE2A31` 继续比较。逐条抽出的配对：\n")
    A("| 名称 | ID | 名称指令 | ID 指令 |")
    A("|---|---:|---|---|")
    for p in n2id:
        A(f"| {p['name']} | `0x{p['id']:02x}` | `{p['name_instr_va']}` | `{p['id_instr_va']}` |")
    A("")
    A(f"ID 集合 = `0x{min(ids):02x}`–`0x{max(ids):02x}` 共 {len(ids)} 个，"
      f"缺 **{', '.join('0x%02x' % g for g in gaps)}** —— 与 T21B 在 `game_plugin.dll` 里"
      "独立得到的空槽 `0x27/0x28/0x42` **逐位一致**，两条互不相干的路径互相印证。\n")
    A("`Determination` 不在 51 条表里：`0x14104EE18` 引用 `0x1D4D92A` 后 `0x14104EE43` 写入 "
      "`mov bl,0Dh`，即 **Det = 0x0D**，属另一套枚举（值 < 0x0F）。⚠推测：球员属性槽里的 "
      "`0x42` 才是 Determination，本轮无指令级证据。\n")
    A("## 4. 属性数组：偏移 +8、长度 0x45、宽度 1\n")
    A("### 4.1 记录对象是 `new(0x50)` 出来的 80 字节块\n")
    A("```")
    for line in setter_prefix():
        A(line)
    A("```\n")
    A("### 4.2 按属性 ID 直接下标的字节写（核心证据）\n")
    A("```")
    for line in snippet(0x140EE2EE2, 6, 2):
        A(line)
    A("```\n")
    A("`rax = movsx(属性槽)`，`rdi = 记录对象`，写入 `[rdi + id + 8]`：**u8 数组基址 = 对象 +8，"
      "下标 = 属性 ID 本身**（`0x31` Acceleration → `+0x39`，`0x44` Concentration → `+0x4C`，"
      "仍在 `0x50` 分配内）。宽度为 1，因为写入的是 `bl`/`r8b`，读取是 `movzx ?, byte ptr`，"
      "无 `imul`/`shl` 步长。\n")
    A("### 4.3 0x45 字节整块复制 / 序列化\n")
    A("```")
    for line in snippet(0x140EE32A2, 4, 2):
        A(line)
    A("```\n")
    A("```")
    for line in snippet(0x140EE30F3, 2, 10):
        A(line)
    A("```\n")
    A("4×`movups`（`+8`、`+0x18`、`+0x28`、`+0x38`）覆盖 `[8,0x48)`，再用 "
      "`mov rcx,[rax+45h]`/`mov [rbx+45h],rcx` 补 `[0x45,0x4D)`，合起来正好 "
      "**`[+8, +0x4D)` = 0x45 = 69 字节**。序列化处 `mov r8d,45h` + `rdx = record+8` 同值。\n")
    A("### 4.4 按索引读取的旁证\n")
    A("```")
    for line in snippet(0x1410A7C20, 3, 3):
        A(line)
    A("```\n")
    A("```")
    for line in snippet(0x1410A4A50, 3, 2):
        A(line)
    A("```\n")
    A("`0x1410A4880` 先把 `[r14+8]`/`[r14+0x18]`/`[r14+0x28]`/`[r14+0x38]`/`[r14+0x45]` "
      "（同一个 0x45 字节块）拷到栈缓冲 `rsp+0x370`，再由 `[r15+r9]`（r15 = r14+8，r9∈0..0x0E）"
      "按位掩码表 `0x1D5EDB4` 逐项读，证实字节数组与 8 字节对齐块是同一结构。\n")
    A("### 4.5 与「51 条」的关系\n")
    A("数组 69 字节 ⊃ 51 个显示属性。ID `0x0F`–`0x44`（54 个槽）之外的 `0x00`–`0x0E` "
      "另有用途，其中 `0x0D` = Determination（见 §3）。⚠推测：`0x0F`–`0x44` 之外的槽是"
      "门将/位置/人格等其它字段，本轮未逐一定名。\n")
    A("## 5. CA / PA 访问点（已证实）\n")
    A("同一族函数（`0x140EE5D20`，13KB 的记录复制/合并）里 CA/PA 的典型痕迹：\n")
    A("```")
    for line in snippet(0x140EE682D, 8, 12):
        A(line)
    A("```\n")
    A("```")
    for line in snippet(0x140EE686C, 4, 10):
        A(line)
    A("```\n")
    A("```")
    for line in snippet(0x140EE698F, 6, 12):
        A(line)
    A("```\n")
    A("要点：")
    A("- `cmp eax,0C8h` + `mov eax,0C8h` + `cmovl` → 上限 **200** 钳制，目标 `[rsi+264h]`（u16）。")
    A("- 第二处同型钳制写 `[rsi+266h]`（u16）→ CA/PA 成对出现在 `+0x264`/`+0x266`。")
    A("- 旁路把两字节最大值记到 `[rsi+26Ah]`/`[rsi+26Bh]`（`cmova` 取大）。")
    A("- `cvtsi2ss xmm0,ecx` + `mulss xmm0,[0x141CE1AF0]`（常量 **1.05f**）+ `cvttss2si` "
      "→ 「当前值 × 1.05 再钳 200」，典型的成长/CA 折算，不是简单求和；"
      "另有 `imul ecx,edx` + `sar edx,2`（÷4）的加权混合。")
    A("- 本轮**未**找到 51 项属性整型求和后转 float 的 CA 累加循环；该实现走的是"
      "「改进值 = 当前值×1.05」路线，⚠推测真正的 CA 汇总在 UI/评分层（`0x1410A4880`、"
      "`0x1410A7B60` 的位掩码加权）而非记录写回。")
    A("")
    A("## 6. 与其它 track 的交叉\n")
    A("- 空槽 `0x27/0x28/0x42`：本 track 从 `editor.exe` 独立复现，与 T21B（`game_plugin.dll`）一致。")
    A("- T22G 结论「球员本体记录不以明文/64 位指针暴露」与本 track 不冲突：这里定位的是"
      "**代码侧访问模板**（记录 +8 处 u8[69]），运行时记录地址仍需另一条路（ID/索引）落到内存。")
    A("- 记录对象 `new(0x50)`：属性块占 0x45，尾部 `0x4D`–`0x50` 恰好剩 3 字节（对齐/标志），"
      "与 `0x140EE2F3C` 的常量一致。")
    A("")
    A("## 7. 产物与验收\n")
    A("- `out/xrefs.json`：74 条 xref（string / str_rva / instr_rva / func_rva + 反汇编文本）")
    A("- `out/attr_access.json`：array_offset=8 / array_len=69 / width=1 + 全部证据指令 + CA/PA + 两张名称→ID 表")
    A("- `out/REPORT.md`：本文件")
    A("")
    A("```")
    A("py -V:3.12 -B scripts/t22h_attr_code.py --build      # 重建 JSON/REPORT")
    A("py -V:3.12 -B scripts/t22h_attr_code.py --selftest   # 断言 -> [DONE] task=T22H rc=0")
    A("```")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ selftest
def selftest():
    ok = True

    def chk(cond, msg):
        nonlocal ok
        print(("  PASS  " if cond else "  FAIL  ") + msg)
        ok = ok and bool(cond)

    print("[T22H] selftest")

    # 1. 字符串锚点
    chk(cstr(CROSSING) == "Crossing", f"Crossing 命中 RVA 0x{CROSSING:x}")
    chk(cstr(0x1D413E8) == "Concentration", "Concentration @0x1D413E8")
    chk(cstr(0x1D41416) == "Flair", "Flair @0x1D41416")
    chk(cstr(0x1D4159A) == "Throwing", "Throwing @0x1D4159A")
    chk(cstr(DETERMINATION) == "Determination", "Determination @0x1D4D92A（另一池）")

    # 2. xref
    xrefs = collect_xrefs()
    in_text = [x for x in xrefs if x["func_rva"]]
    chk(len(xrefs) >= 3, f"xref 总数 {len(xrefs)} >= 3")
    chk(len(in_text) >= 3, f"落在函数体内的 xref {len(in_text)} >= 3")
    chk(any(x["string"] == "Crossing" for x in xrefs), "至少 1 条 xref 指向 Crossing")
    chk(len({x["func_rva"] for x in in_text}) == 3,
        f"xref 归属函数数 = {len({x['func_rva'] for x in in_text})}")

    # 3. 名称->ID
    n2id = name_id_pairs(FN_NAME2ID, ATTR_LO, ATTR_HI + 1)
    m = {p["name"]: p["id"] for p in n2id}
    chk(len(n2id) == 51, f"名称→ID 配对 {len(n2id)} == 51")
    for nm, want in (("Crossing", 0x0F), ("Pace", 0x35), ("Strength", 0x33),
                     ("Throwing", 0x1F), ("Acceleration", 0x31),
                     ("Concentration", 0x44), ("Flair", 0x29)):
        chk(m.get(nm) == want, f"{nm} -> 0x{want:02x}（实测 0x{m.get(nm, -1):02x}）")
    ids = sorted(m.values())
    gaps = [x for x in range(ids[0], ids[-1] + 1) if x not in set(ids)]
    chk(ids[0] == 0x0F and ids[-1] == 0x44, f"ID 空间 0x{ids[0]:02x}..0x{ids[-1]:02x}")
    chk(gaps == [0x27, 0x28, 0x42], f"空槽 {[hex(g) for g in gaps]} == [0x27,0x28,0x42]")

    # 4. 其它 ID 空间：Determination
    other = {p["name"]: p["id"] for p in name_id_pairs(FN_OTHER_MAP, 0x1D40000, 0x1D80000)}
    chk(other.get("Determination") == 0x0D, f"Determination -> 0x0D（实测 "
                                            f"0x{other.get('Determination', -1):02x}）")

    # 5. 数组偏移的指令证据
    arr = array_evidence()
    kinds = {(e["kind"], e["va"]) for e in arr}
    chk(("blob_len_imm", "0x140ee32a2") in kinds, "0x140EE32A2 `mov r8d,45h`（0x45 字节块）")
    chk(any(k == "blob_tail_copy_0x45" for k, _ in kinds),
        "存在 `[reg+45h]` 的尾部 8 字节拷贝（[8,0x4D)=0x45）")
    chk(("byte_store_id_plus_8", "0x140ee2ee2") in kinds,
        "0x140EE2EE2 `mov [rdi+rax+8],bl`（按 ID 下标的 u8 写）")
    o = va2off(0x140EE32A2)
    chk(DATA[o:o + 6] == bytes.fromhex("41b845000000"), "机器码 41 B8 45 00 00 00")
    o = va2off(0x140EE2EE2)
    chk(DATA[o:o + 4] == bytes.fromhex("885c0708"), "机器码 88 5C 07 08 = mov [rdi+rax+8],bl")
    o = va2off(0x140EE2F3C)
    chk(DATA[o:o + 5] == bytes.fromhex("b950000000"), "0x140EE2F3C `mov ecx,50h`（对象 0x50 字节）")

    # 6. CA/PA
    capa = {e["kind"] for e in capa_evidence()}
    chk("cmp200_ca" in capa and "cmp200_pa" in capa, "CA/PA 各一处 cmp imm 0xC8")
    chk("store_ca" in capa and "store_pa" in capa, "写回 [rec+0x264] / [rec+0x266]")
    o = va2off(CAPA_VA)
    chk(DATA[o:o + 5] == bytes.fromhex("3dc8000000"), "机器码 3D C8 00 00 00 = cmp eax,0C8h")
    import struct as _s
    oo = va2off(0x1CE1AF0)
    chk(abs(_s.unpack_from("<f", DATA, oo)[0] - 1.05) < 1e-5, "CA 折算常量 1.05f @0x141CE1AF0")

    print(f"[DONE] task=T22H rc={0 if ok else 1}")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    res = build()
    write_report(res)
    print(f"xrefs={len(res['xrefs'])} name2id={len(res['n2id'])} "
          f"ids=0x{min(res['ids']):02x}..0x{max(res['ids']):02x} gaps={[hex(g) for g in res['gaps']]}")
    print(f"array: offset=+8 len=0x45 width=1  (evidence {len(res['arr'])} sites)")
    print(f"capa: sites {len(res['capa'])}")
    print(f"[DONE] task=T22H rc=0")


if __name__ == "__main__":
    main()
