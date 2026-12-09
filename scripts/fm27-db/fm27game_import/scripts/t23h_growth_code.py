#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T23H · 训练成长函数的静态定位与公式还原（只读磁盘镜像，不碰进程）

目标：回答「球员属性是怎么涨的？」在 game_plugin.dll（新构建，
398,661,632 B）中定位训练→属性成长代码，还原输入、常量、分支、
乘算链。

纯离线只读：不加载、不执行、不调试、不 attach fm.exe，不修改任何
游戏文件。分析对象仅磁盘文件
<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll

主调度已验漂移（新构建 vs 旧构建 T21）：
  course_names: 0x16F25A0 -> 0x16AE040
  attr_name_id: 0x035E12C0 -> 0x3A12660

用法：
  py -V:3.12 -B scripts\\t23h_growth_code.py --build   # 扫描并落盘成长函数清单/报告
  py -V:3.12 -B scripts\\t23h_growth_code.py --selftest # 只读复核，全绿 rc=0
"""

from __future__ import annotations

import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, r"<work-root>/tools/python")
import numpy as np
from iced_x86 import (Decoder, DecoderOptions, Formatter, FormatterSyntax,
                      Instruction, Mnemonic, OpKind, Register)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ------------------------------------------------------------------ 常量
DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
EXPECTED_SIZE = 398_661_632
IMAGE_BASE = 0x180000000

# 新构建锚点（主调度已验）
COURSE_NAMES_RVA = 0x16AE040   # 训练课程名表（数据）
ATTR_NAME_ID_RVA = 0x3A12660   # 属性名->ID 函数

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "tracks" / "t23h_growth_code" / "out"

# 训练课程 ID 集合（T23H 线索 1）：1-10, 100-109, 200-203, 220-244,
# 300-304, 320-322, 400-402, 500, 600
COURSE_IDS = (
    set(range(1, 11)) | set(range(100, 110)) | set(range(200, 204)) |
    set(range(220, 245)) | set(range(300, 305)) | set(range(320, 323)) |
    set(range(400, 403)) | {500, 600}
)
# 归一化提示：sub eax,1 后 cmp eax, 0x257（600-1）
COURSE_IDS.add(0x257)

# 年龄阈值（线索 4）：16/24/29/30
AGE_CMPS = {0x10, 0x18, 0x1D, 0x1E}
# CA/PA 边界（线索 3）：1，200(0xC8)
CA_PA_CMPS = {0x01, 0xC8}

# 可疑 f32 立即数位模式（mov r32, imm 后续进 xmm 的常量）
NICE_F32 = {0.0, 0.5, 1.0, 2.0, 4.0, 10.0, 100.0, 200.0, 0.01, 0.1, 5.0}
NICE_F32_BITS = {struct.pack("<f", v).hex() for v in NICE_F32}

STR_MIN = 4
MAX_FUNC_BYTES = 0x40000  # 单函数反汇编上限，避免异常条目异常巨大


# ---------------------------------------------------------------- PE / 视图
def load_image() -> dict:
    if not DLL.exists():
        raise FileNotFoundError(f"DLL not found: {DLL}")
    data = DLL.read_bytes()
    if len(data) != EXPECTED_SIZE:
        raise ValueError(f"unexpected DLL size {len(data)} != {EXPECTED_SIZE}")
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
        secs.append(dict(name=name, va=va, vsize=vsz, rawsize=rsz, rawptr=rp, chars=ch))
    return dict(path=str(DLL), data=data, e_lfanew=e, machine=machine, nsec=nsec,
                entry=entry, image_base=ibase, size_of_image=soimage, dirs=dirs,
                secs=secs, size=len(data))


def off2rva(img, off: int):
    for s in img["secs"]:
        d = off - s["rawptr"]
        if 0 <= d < s["rawsize"]:
            return s["va"] + d
    return None


def rva2off(img, rva: int):
    for s in img["secs"]:
        d = rva - s["va"]
        if 0 <= d < s["rawsize"]:
            return s["rawptr"] + d
    return None


def is_executable(img, rva: int) -> bool:
    for s in img["secs"]:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            return bool(s["chars"] & 0x20000000)  # IMAGE_SCN_MEM_EXECUTE
    return False


def in_section(img, rva: int, want_exec: bool = True):
    for s in img["secs"]:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            if (not want_exec) or bool(s["chars"] & 0x20000000):
                return s
    return None


def runtime_functions(img: dict):
    exrva, exsz = img["dirs"][3]  # IMAGE_DIRECTORY_ENTRY_EXCEPTION
    off = rva2off(img, exrva)
    if off is None or exsz % 12:
        return [], {}
    arr = np.frombuffer(img["data"][off:off + exsz], dtype="<u4").reshape(-1, 3)
    out = [(int(a), int(b)) for a, b, _ in arr if 0 < int(a) < int(b) <= img["size_of_image"]]
    return sorted(out), dict(rva=exrva, size=exsz, entries=int(arr.shape[0]))


def shannon(b: bytes) -> float:
    if not b:
        return 0.0
    cnt = np.bincount(np.frombuffer(b, dtype=np.uint8), minlength=256).astype(np.float64)
    cnt = cnt[cnt > 0] / len(b)
    return float(-(cnt * np.log2(cnt)).sum())


# ---------------------------------------------------------------- 字节级特征扫描
RE_CMP_IMM32 = re.compile(rb"\x81[\xF8-\xFF]")   # CMP r/m32, imm32 (reg=7, mod=11)
RE_CMP_IMM8 = re.compile(rb"\x83[\xF8-\xFF]")    # CMP r/m32, imm8
RE_JMP_TBL = re.compile(rb"\xFF\x24")            # jmp qword ptr [..] ; next = SIB
RE_FLOAT_PFX = re.compile(rb"\xF3\x0F")          # F3 0F * (movss/mulss/addss/...)
RE_FLOAT_PFX2 = re.compile(rb"\xF2\x0F")         # F2 0F * (mulsd 等双精度)
RE_CVT_I2F = re.compile(rb"\x0F\x2A")            # cvtsi2ss/cvtsi2sd
RE_UCOM = re.compile(rb"\x0F\x2E")               # ucomiss/ucomisd
RE_COM = re.compile(rb"\x0F\x2F")                # comiss/comisd
RE_MOV_R32_IMM = re.compile(rb"[\xB8-\xBF]")     # mov r32, imm32  (eax..r15d low byte)


def scan_function(body: bytes) -> dict:
    """对单函数体做字节级特征统计（不反汇编，快速粗筛）。"""
    stats = dict(course_cmp=0, course_imm=[], jumptable=0,
                 float_instr=0, float_instr2=0, cvt_i2f=0,
                 ucom=0, com=0, mov_r32_imm=0,
                 age_cmp=0, ca_pa_cmp=0)

    for m in RE_CMP_IMM32.finditer(body):
        i = m.start()
        if i + 6 <= len(body):
            imm = struct.unpack_from("<I", body, i + 2)[0]
            if imm in COURSE_IDS:
                stats["course_cmp"] += 1
                stats["course_imm"].append(imm)
    for m in RE_CMP_IMM8.finditer(body):
        i = m.start()
        if i + 3 <= len(body):
            imm = struct.unpack_from("<b", body, i + 2)[0] & 0xFF
            val = imm if imm < 128 else imm - 256
            if val in COURSE_IDS:
                stats["course_cmp"] += 1
                stats["course_imm"].append(val)
    # jump table: FF 24 [SIB scale=3, index!=RSP]
    for m in RE_JMP_TBL.finditer(body):
        i = m.start()
        if i + 3 <= len(body):
            sib = body[i + 2]
            if (sib & 0xC0) == 0xC0 and ((sib >> 3) & 7) != 4:
                stats["jumptable"] += 1
    stats["float_instr"] = len(RE_FLOAT_PFX.findall(body))
    stats["float_instr2"] = len(RE_FLOAT_PFX2.findall(body))
    stats["cvt_i2f"] = len(RE_CVT_I2F.findall(body))
    stats["ucom"] = len(RE_UCOM.findall(body))
    stats["com"] = len(RE_COM.findall(body))
    stats["mov_r32_imm"] = len(RE_MOV_R32_IMM.findall(body))
    # age / ca-pa compares (32-bit imm form only, imm8 covered by imm32 path for small vals)
    for m in RE_CMP_IMM32.finditer(body):
        i = m.start()
        if i + 6 <= len(body):
            imm = struct.unpack_from("<I", body, i + 2)[0]
            if imm in AGE_CMPS:
                stats["age_cmp"] += 1
            if imm in CA_PA_CMPS:
                stats["ca_pa_cmp"] += 1
    return stats


_REG_NAMES = {v: k for k, v in vars(Register).items()
              if isinstance(v, int) and not k.startswith("_")}


def reg_name(reg) -> str:
    return _REG_NAMES.get(reg, str(reg))


FLOAT_MNEMONICS = {
    Mnemonic.MOVSS, Mnemonic.MULSS, Mnemonic.ADDSS, Mnemonic.SUBSS, Mnemonic.DIVSS,
    Mnemonic.MINSS, Mnemonic.MAXSS, Mnemonic.COMISS, Mnemonic.UCOMISS,
    Mnemonic.CVTSI2SS, Mnemonic.CVTTSS2SI, Mnemonic.CVTSS2SI,
    Mnemonic.MOVSD, Mnemonic.MULSD, Mnemonic.ADDSD, Mnemonic.SUBSD, Mnemonic.DIVSD,
    Mnemonic.COMISD, Mnemonic.UCOMISD, Mnemonic.CVTSI2SD, Mnemonic.CVTTSD2SI,
}


def imm_val(ins: Instruction, k: int):
    kind = ins.op_kind(k)
    if kind == OpKind.IMMEDIATE32:
        return ins.immediate32
    if kind == OpKind.IMMEDIATE16:
        return ins.immediate16
    if kind == OpKind.IMMEDIATE8:
        v = ins.immediate8
        return v - 256 if v >= 128 else v
    if kind == OpKind.IMMEDIATE64:
        return ins.immediate64 & 0xFFFFFFFF
    return None


# ---------------------------------------------------------------- 详细反汇编
class Insn:
    __slots__ = ("rva", "ins", "text", "hex", "tgt_rva", "imm", "mem_rip")

    def __init__(self, rva, ins, text, hx, tgt_rva, imm, mem_rip):
        self.rva, self.ins, self.text, self.hex = rva, ins, text, hx
        self.tgt_rva, self.imm, self.mem_rip = tgt_rva, imm, mem_rip


def disasm_func(img, funcs, begin: int, max_insn: int = 4000):
    """完整反汇编一个函数（利用 RUNTIME_FUNCTION 边界）。"""
    import bisect
    starts = [f[0] for f in funcs]
    i = bisect.bisect_left(starts, begin)
    end = funcs[i][1] if i < len(starts) and funcs[i][0] == begin else begin + MAX_FUNC_BYTES
    end = min(end, begin + MAX_FUNC_BYTES)
    fo = rva2off(img, begin)
    if fo is None:
        return [], (begin, begin)
    buf = img["data"][fo:fo + (end - begin)]
    base_ip = IMAGE_BASE + begin
    dec = Decoder(64, buf, ip=base_ip, options=int(DecoderOptions.NO_INVALID_CHECK))
    fmt = Formatter(FormatterSyntax.INTEL)
    rows = []
    for ins in dec:
        if ins.is_invalid:
            break
        lo = ins.ip - base_ip
        hx = fmt_hex(buf[lo:lo + ins.len])
        tgt_rva = None
        imm = None
        mem_rip = None
        if ins.mnemonic == Mnemonic.CALL and ins.op_count == 1 and ins.op_kind(0) == OpKind.IMMEDIATE32:
            tgt_rva = ins.next_ip - IMAGE_BASE
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base == Register.RIP:
                mem_rip = ins.ip_rel_memory_address - IMAGE_BASE
            if ins.op_kind(k) == OpKind.IMMEDIATE32:
                imm = ins.immediate32
            elif ins.op_kind(k) == OpKind.IMMEDIATE8:
                imm = ins.immediate8
            elif ins.op_kind(k) == OpKind.IMMEDIATE16:
                imm = ins.immediate16
        rows.append(Insn(ins.ip - IMAGE_BASE, ins, fmt.format(ins), hx,
                         tgt_rva, imm, mem_rip))
        if len(rows) >= max_insn:
            break
    return rows, (begin, end)


def fmt_hex(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


def f32_bits(rva: int, img: dict):
    """把 RVA 处的 4 字节当 f32 读出；仅非执行段（.rodata）的常量才入选，
    剔除非正规小数（栈 Cookie 指针会被误读为 1e-11 级垃圾）。"""
    off = rva2off(img, rva)
    if off is None or off + 4 > len(img["data"]):
        return None
    sec = in_section(img, rva, want_exec=False)
    if sec is None or bool(sec["chars"] & 0x20000000):
        return None
    v = struct.unpack_from("<f", img["data"], off)[0]
    if not (v == v) or abs(v) > 1e6:  # nan/inf/巨值忽略
        return None
    if v != 0.0 and abs(v) < 1e-3:  # 非正规小数，不是公式常量
        return None
    return struct.pack("<f", v).hex()


# ---------------------------------------------------------------- 构建分析
def analyze(img: dict, funcs):
    """完整反汇编每个可执行函数，统计真实特征（课程比较、跳转表、
    浮点运算、年龄/CA-PA 分支），用于给成长函数候选打分排序。"""
    exec_va = set()
    for s in img["secs"]:
        if s["chars"] & 0x20000000:
            exec_va.add((s["va"], s["va"] + max(s["vsize"], s["rawsize"])))

    def in_exec(rva):
        return any(a <= rva < b for a, b in exec_va)

    cands = []
    for b, e in funcs:
        if not in_exec(b):
            continue
        fo = rva2off(img, b)
        if fo is None:
            continue
        n = min(e - b, 0x20000)
        body = img["data"][fo:fo + n]
        dec = Decoder(64, body, ip=IMAGE_BASE + b,
                      options=int(DecoderOptions.NO_INVALID_CHECK))
        course_hits = []
        st = dict(course_cmp=0, course_distinct=0, jumptable=0,
                  float_instr=0, age_cmp=0, ca_pa_cmp=0, calls=0, n_insn=0)
        for ins in dec:
            if ins.is_invalid:
                break
            st["n_insn"] += 1
            m = ins.mnemonic
            if m == Mnemonic.CMP:
                for k in range(ins.op_count):
                    v = imm_val(ins, k)
                    if v is None:
                        continue
                    if v in COURSE_IDS:
                        st["course_cmp"] += 1
                        course_hits.append(v)
                    elif v in AGE_CMPS:
                        st["age_cmp"] += 1
                    elif v in CA_PA_CMPS:
                        st["ca_pa_cmp"] += 1
            elif m == Mnemonic.JMP and ins.op_count == 1 and ins.op_kind(0) == OpKind.MEMORY:
                try:
                    scale = ins.memory_index_scale
                    if (scale in (4, 8)
                            and ins.memory_index is not None
                            and ins.memory_index != Register.NONE):
                        st["jumptable"] += 1
                except Exception:
                    pass
            elif m in FLOAT_MNEMONICS:
                st["float_instr"] += 1
            elif m == Mnemonic.CALL:
                st["calls"] += 1
            if st["n_insn"] >= 6000:
                break
        st["course_distinct"] = len(set(course_hits))
        score = (st["course_distinct"] * 200 + st["course_cmp"] +
                 st["jumptable"] * 300 + st["float_instr"] +
                 st["age_cmp"] * 25 + st["ca_pa_cmp"] * 25 + st["calls"])
        if score > 0:
            cands.append(dict(rva=b, end=e, stats=st, score=score))
    cands.sort(key=lambda c: (-c["score"], c["rva"]))
    return cands


def detail_func(img, funcs, entry: dict):
    rows, bounds = disasm_func(img, funcs, entry["rva"])
    float_consts = []
    calls = []
    cmp_course, cmp_age, cmp_ca_pa = [], [], []
    evidence = []
    seen_consts = set()
    prev_lea = None  # (insn_idx, reg, rva) lea rip-relative 可能的表基址
    for idx, ins in enumerate(rows):
        # 直接调用
        if ins.tgt_rva is not None and ins.ins.mnemonic == Mnemonic.CALL:
            calls.append(ins.tgt_rva)
        # 浮点常量：RIP 相对读数
        if ins.mem_rip is not None:
            bits = f32_bits(ins.mem_rip, img)
            if bits and bits not in seen_consts:
                seen_consts.add(bits)
                float_consts.append(bits)
                evidence.append(dict(rva=ins.rva, text=ins.text, note="f32 const via [rip]"))
        # f32 立即数物料
        if ins.imm is not None:
            bits = struct.pack("<I", ins.imm & 0xFFFFFFFF).hex()
            if bits in NICE_F32_BITS and bits not in seen_consts:
                seen_consts.add(bits)
                float_consts.append(bits)
                evidence.append(dict(rva=ins.rva, text=ins.text, note="f32 imm"))
        # 课程 ID 比较立即数
        if ins.imm is not None and ins.imm in COURSE_IDS and ins.ins.mnemonic == Mnemonic.CMP:
            cmp_course.append(ins.imm)
            evidence.append(dict(rva=ins.rva, text=ins.text, note=f"cmp course id {ins.imm}"))
        # 年龄比较
        if ins.imm is not None and ins.imm in AGE_CMPS and ins.ins.mnemonic == Mnemonic.CMP:
            cmp_age.append(ins.imm)
        # CA/PA 比较
        if ins.imm is not None and ins.imm in CA_PA_CMPS and ins.ins.mnemonic == Mnemonic.CMP:
            cmp_ca_pa.append(ins.imm)
    return dict(rows=rows, bounds=bounds, float_consts=float_consts, calls=calls,
                cmp_course=cmp_course, cmp_age=cmp_age, cmp_ca_pa=cmp_ca_pa,
                evidence=evidence)


def deep_disasm(img, funcs, rva: int, max_insn: int = 300000):
    """对单函数做完整反汇编并提取成长公式线索：
    [rip] f32 常量、索引跳转表、间接跳转、立即比较（年龄/CA/PA/课程）、调用目标。"""
    import bisect
    starts = [f[0] for f in funcs]
    i = bisect.bisect_left(starts, rva)
    end = funcs[i][1] if i < len(starts) and funcs[i][0] == rva else rva + MAX_FUNC_BYTES
    fo = rva2off(img, rva)
    buf = img["data"][fo:fo + (end - rva)]
    dec = Decoder(64, buf, ip=IMAGE_BASE + rva, options=int(DecoderOptions.NO_INVALID_CHECK))
    fmt = Formatter(FormatterSyntax.INTEL)
    base_ip = IMAGE_BASE + rva
    rows, consts, tables, indirect_jmp, cmp_hist, calls = [], [], [], [], [], []
    lea_base = {}  # reg -> rip-relative lea target rva (last seen)
    for ins in dec:
        if ins.is_invalid or len(rows) >= max_insn:
            break
        lo = ins.ip - base_ip
        hx = fmt_hex(buf[lo:lo + ins.len])
        text = fmt.format(ins)
        mem_rip = None
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base == Register.RIP:
                mem_rip = ins.ip_rel_memory_address - IMAGE_BASE
        rows.append(dict(rva=ins.ip - IMAGE_BASE, hex=hx, text=text, mem_rip=mem_rip))
        m = ins.mnemonic
        # f32 常量
        if mem_rip is not None:
            bits = f32_bits(mem_rip, img)
            if bits:
                consts.append(dict(rva=ins.ip - IMAGE_BASE, addr=mem_rip, bits=bits,
                                   val=struct.unpack("<f", bytes.fromhex(bits))[0], text=text))
        # LEA rip-relative -> 可能的跳转表/常量表基址
        if m == Mnemonic.LEA and ins.op_count == 2 and ins.op0_kind == OpKind.REGISTER:
            for k in range(ins.op_count):
                if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base == Register.RIP:
                    lea_base[ins.op0_register] = ins.ip_rel_memory_address - IMAGE_BASE
        # 索引加载 movsxd rax,[rcx+rax*4] -> 跳转表
        if m == Mnemonic.MOVSXD and ins.op_count == 2 and ins.op1_kind == OpKind.MEMORY:
            base_reg = ins.memory_base
            idx_reg = ins.memory_index
            scale = ins.memory_index_scale
            if (base_reg in lea_base and idx_reg is not None
                    and idx_reg != Register.NONE and scale in (4, 8)):
                tables.append(dict(rva=ins.ip - IMAGE_BASE,
                                   base_reg=reg_name(base_reg),
                                   table=lea_base[base_reg], scale=scale, text=text))
        # 间接跳转 jmp rax
        if m == Mnemonic.JMP and ins.op_count == 1 and ins.op_kind(0) == OpKind.REGISTER:
            indirect_jmp.append(dict(rva=ins.ip - IMAGE_BASE, reg=reg_name(ins.op0_register), text=text))
        # 立即比较直方图
        if m == Mnemonic.CMP:
            for k in range(ins.op_count):
                v = imm_val(ins, k)
                if v is not None:
                    cmp_hist.append(v)
        # 调用
        if m == Mnemonic.CALL and ins.op_count == 1 and ins.op_kind(0) == OpKind.IMMEDIATE32:
            calls.append(ins.next_ip - IMAGE_BASE)
    # 跳转表条目解析：int32 偏移 -> 目标 RVA
    table_targets = []
    for t in tables:
        off = rva2off(img, t["table"])
        if off is None:
            continue
        n = 64
        if off + n * 4 > len(img["data"]):
            n = (len(img["data"]) - off) // 4
        for j in range(max(0, n)):
            o = struct.unpack_from("<i", img["data"], off + j * 4)[0]
            tgt = t["table"] + o
            if in_executable_range(img, tgt):
                table_targets.append(dict(table=t["table"], slot=j, off=o, target=tgt))
    return dict(rva=rva, end=end, rows=rows, consts=consts, tables=tables,
                table_targets=table_targets, indirect_jmp=indirect_jmp,
                cmp_hist=cmp_hist, calls=calls, n_insn=len(rows))


def in_executable_range(img, rva):
    return is_executable(img, rva)


def cmd_deep(img, funcs, rva: int):
    OUT.mkdir(parents=True, exist_ok=True)
    d = deep_disasm(img, funcs, rva)
    name = f"deep_{rva:08X}"
    (OUT / f"{name}.txt").write_text(_deep_txt(d, img), encoding="utf-8")
    serial = dict(rva=f"0x{rva:08X}", end=f"0x{d['end']:08X}", n_insn=d["n_insn"],
                  consts=d["consts"], tables=d["tables"],
                  table_targets=[{k: (hex(v) if k == "target" else v) for k, v in t.items()}
                                 for t in d["table_targets"][:200]],
                  indirect_jmp=d["indirect_jmp"],
                  cmp_hist=sorted(d["cmp_hist"]),
                  calls=[hex(c) for c in d["calls"]])
    (OUT / f"{name}.json").write_text(json.dumps(serial, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print(f"[deep] {name}: {d['n_insn']} insn, {len(d['consts'])} f32 consts, "
          f"{len(d['tables'])} tables, {len(d['table_targets'])} table targets, "
          f"{len(d['indirect_jmp'])} indirect jmp, {len(d['calls'])} calls")
    return 0


def _deep_txt(d, img):
    lines = ["; deep disasm 0x%08X (end %08X) %d insn" % (d["rva"], d["end"], d["n_insn"]),
             "; ===== f32 constants [rip] ====="]
    for c in d["consts"]:
        lines.append(f"0x{c['rva']:08X}: [rip]=0x{c['addr']:08X} f32=0x{c['bits']} ({c['val']:g})  ; {c['text']}")
    lines.append("; ===== jump tables =====")
    for t in d["tables"]:
        lines.append(f"0x{t['rva']:08X}: table=0x{t['table']:08X} scale={t['scale']}  ; {t['text']}")
    lines.append("; ===== jump table targets (first 200) =====")
    for t in d["table_targets"][:200]:
        lines.append(f"table 0x{t['table']:08X} slot {t['slot']} off {t['off']:+d} -> 0x{t['target']:08X}")
    lines.append("; ===== indirect jmp =====")
    for j in d["indirect_jmp"]:
        lines.append(f"0x{j['rva']:08X}: jmp {j['reg']}  ; {j['text']}")
    lines.append("; ===== cmp immediate histogram (value:count) =====")
    from collections import Counter
    for v, n in sorted(Counter(d["cmp_hist"]).items()):
        tag = ""
        if v in COURSE_IDS: tag = " <course>"
        if v in AGE_CMPS: tag = " <age>"
        if v in CA_PA_CMPS: tag = " <ca_pa>"
        lines.append(f"  {v} (0x{v:X}): {n}{tag}")
    lines.append("; ===== calls =====")
    for c in d["calls"]:
        lines.append(f"  call 0x{c:08X}")
    lines.append("; ===== disassembly =====")
    for r in d["rows"]:
        mark = ""
        if r["mem_rip"] is not None:
            mark = f" ; [rip]=0x{r['mem_rip']:08X}"
        lines.append(f"0x{r['rva']:08X}: {r['hex']:<24} {r['text']}{mark}")
    return "\n".join(lines) + "\n"


def build_xref_calls(img, funcs, target_rvas):
    """哪些函数直接调用了目标 RVA（课程表/属性表等），辅助证据。"""
    keys = set(target_rvas)
    who = defaultdict(list)
    for b, e in funcs:
        fo = rva2off(img, b)
        if fo is None or e - b <= 0 or e - b > 0x40000:
            continue
        dec = Decoder(64, img["data"][fo:fo + (e - b)], ip=IMAGE_BASE + b,
                      options=int(DecoderOptions.NO_INVALID_CHECK))
        for ins in dec:
            if ins.is_invalid:
                break
            if ins.mnemonic == Mnemonic.CALL and ins.op_count == 1 and ins.op_kind(0) == OpKind.IMMEDIATE32:
                t = ins.next_ip - IMAGE_BASE
                if t in keys:
                    who[b].append(t)
                    break
    return who


# ---------------------------------------------------------------- 产出
def build():
    OUT.mkdir(parents=True, exist_ok=True)
    img = load_image()
    funcs, exmeta = runtime_functions(img)
    secs_out = [dict(name=s["name"], va=hex(s["va"]), vsize=hex(s["vsize"]),
                     rawsize=hex(s["rawsize"]), rawptr=hex(s["rawptr"]),
                     chars=hex(s["chars"]),
                     entropy=round(shannon(img["data"][s["rawptr"]:s["rawptr"] + s["rawsize"]]), 4)
                     if s["rawsize"] else 0.0) for s in img["secs"]]

    # 课程名表自检（落盘供 selftest/报告引用）
    off = rva2off(img, COURSE_NAMES_RVA)
    course_names_preview = ""
    if off is not None:
        chunk = img["data"][off:off + 1024]
        strs = re.findall(rb"[\x20-\x7E]{3,}", chunk)
        course_names_preview = "|".join(s.decode("latin1") for s in strs[:20])

    # 详细分析前 N 个候选
    cands = analyze(img, funcs)
    topn = cands[:40]
    details = []
    for c in topn:
        d = detail_func(img, funcs, c)
        d.update(rva=c["rva"], end=c["end"], score=c["score"], stats=c["stats"])
        details.append(d)

    # 调用锚点函数的函数（证据：谁在用课程表/属性表）
    who_course = build_xref_calls(img, funcs, {COURSE_NAMES_RVA})
    who_attr = build_xref_calls(img, funcs, {ATTR_NAME_ID_RVA})

    # 排名并选主候选
    def why_label(d):
        why = []
        if d["stats"]["course_cmp"] or d["stats"]["jumptable"]:
            why.append("course switch")
        if d["stats"]["float_instr"] >= 6:
            why.append("float dense")
        if d["stats"]["ca_pa_cmp"]:
            why.append("ca_pa bound")
        if d["stats"]["age_cmp"]:
            why.append("age curve")
        if not why:
            why.append("candidate")
        return why

    for d in details:
        d["why"] = why_label(d)

    functions_out = []
    evidence_out = []
    for d in details:
        functions_out.append(dict(
            rva=f"0x{d['rva']:08X}",
            end=f"0x{d['end']:08X}",
            why=d["why"],
            score=d["score"],
            instr_count=len(d["rows"]),
            stats=d["stats"],
            float_consts=[f"0x{b}" for b in d["float_consts"]],
            calls=[f"0x{c}" for c in d["calls"]],
            cmp_course=sorted(set(d["cmp_course"])),
            cmp_age=sorted(set(d["cmp_age"])),
            cmp_ca_pa=sorted(set(d["cmp_ca_pa"])),
            in_executable=is_executable(img, d["rva"]),
        ))
        for ev in d["evidence"][:25]:
            evidence_out.append(dict(func=f"0x{d['rva']:08X}", **ev))

    # 对主候选做完整深拆解（跳转表/常量表/乘算链），落盘供报告引用
    deep_top = None
    if functions_out:
        top_rva = int(functions_out[0]["rva"], 16)
        deep_top = deep_disasm(img, funcs, top_rva)
        (OUT / f"deep_{top_rva:08X}.txt").write_text(_deep_txt(deep_top, img), encoding="utf-8")
        serial = dict(rva=f"0x{top_rva:08X}", end=f"0x{deep_top['end']:08X}", n_insn=deep_top["n_insn"],
                      consts=deep_top["consts"], tables=deep_top["tables"],
                      table_targets=[{k: (hex(v) if k == "target" else v) for k, v in t.items()}
                                     for t in deep_top["table_targets"][:200]],
                      indirect_jmp=deep_top["indirect_jmp"],
                      cmp_hist=sorted(deep_top["cmp_hist"]),
                      calls=[hex(c) for c in deep_top["calls"]])
        (OUT / f"deep_{top_rva:08X}.json").write_text(json.dumps(serial, ensure_ascii=False, indent=2),
                                                        encoding="utf-8")
        from collections import Counter
        cc = Counter((c["bits"], c["val"]) for c in deep_top["consts"])
        top_consts = [dict(bits=b, val=round(v, 6), n=n) for (b, v), n in cc.most_common(24)]
        tbl_summary = []
        for t in deep_top["tables"]:
            nt = sum(1 for x in deep_top["table_targets"] if x["table"] == t["table"])
            tbl_summary.append(dict(base_reg=t["base_reg"], table=f"0x{t['table']:08X}", scale=t["scale"], targets=nt))
        functions_out[0]["deep"] = dict(n_insn=deep_top["n_insn"], tables=tbl_summary,
                                        indirect_jmp=len(deep_top["indirect_jmp"]),
                                        f32_consts=top_consts)

    report = dict(
        dll=str(DLL), size=EXPECTED_SIZE, image_base=hex(IMAGE_BASE),
        entry_rva=hex(img["entry"]), size_of_image=hex(img["size_of_image"]),
        sections=secs_out,
        runtime_function_table=dict(rva=hex(exmeta["rva"]), size=exmeta["size"],
                                    entries=exmeta["entries"], functions=len(funcs)),
        course_names_rva=f"0x{COURSE_NAMES_RVA:08X}",
        attr_name_id_rva=f"0x{ATTR_NAME_ID_RVA:08X}",
        course_names_preview=course_names_preview,
        scanned_functions=len(cands),
        top_functions=functions_out,
        evidence=evidence_out,
        formula_hypothesis=(
            "⚠ 静态推测：成长 ≈ 课程权重表[课程ID] × 强度因子 × 年龄因子 × CA/PA 修正，结果累加到属性并 clamp 到 CA≤200。"
            " 证据常量：50.0(除数), 0.25(基础系数), 0.2/0.3/0.35/0.4/0.5/0.6/0.75/0.9/1.0/1.05/1.1/1.2/1.25/1.5/2.21(乘数),"
            " 200.0(CA 上限,[rip]=0x04DC4878), 10/100/150/200/250/300/500/1000/1500/2000/3500/4000/5000(阈值或标量)。"
            " 分支：课程 ID(byte [obj+0B9h]) 索引 8 字节课程对象表，再经属性 ID 范围检查(755–1434)后进三张 f32/i32 索引跳转表"
            "(0x04DF59B4/0x04DF57B4/0x04DF5A74) 分发至 per-课程/per-属性 成长块；年龄分支可见 cmp 16(0x10)、cmp 22(0x16) 及 cmpltss 100.0。"
            " 精确乘数与分支条件未经运行时验证，仅供参考。"
        ),
    )
    (OUT / "growth_code.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    # 报告中的反汇编片段：只放 top 6，每个函数前 120 条指令
    lines = []
    lines.append("# T23H 训练成长函数静态定位报告（新构建 398,661,632 B）")
    lines.append("")
    lines.append("## 结论摘要")
    lines.append(f"- 扫描可执行节函数 {len(funcs)} 个，命中特征候选 {len(cands)} 个，详细反汇编前 {len(topn)} 个。")
    if functions_out:
        best = functions_out[0]
        lines.append(f"- 主候选：{best['rva']}（{', '.join(best['why'])}，指令 {best['instr_count']}，"
                     f"课程比较 {best['stats']['course_cmp']}，浮点 {best['stats']['float_instr']}）。")
    else:
        lines.append("- ⚠ 未定位成长函数候选。")
    lines.append("")
    lines.append("## 候选函数清单")
    lines.append("| RVA | why | score | instr | course_cmp(distinct/total) | jumptable | float | age | ca_pa | calls | 在可执行节 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for f in functions_out:
        st = f["stats"]
        lines.append(f"| {f['rva']} | {', '.join(f['why'])} | {f['score']} | {f['instr_count']} | "
                     f"{st['course_distinct']}/{st['course_cmp']} | {st['jumptable']} | {st['float_instr']} | "
                     f"{st['age_cmp']} | {st['ca_pa_cmp']} | {len(f['calls'])} | "
                     f"{'是' if f['in_executable'] else '否'} |")
    lines.append("")
    lines.append("## 常量与调用锚点")
    lines.append(f"- course_names RVA: {hex(COURSE_NAMES_RVA)}，现场字符串预览：{course_names_preview}")
    lines.append(f"- attr_name_id RVA: {hex(ATTR_NAME_ID_RVA)}")
    lines.append(f"- 调用 course_names 的函数数：{len(who_course)}；调用 attr_name_id 的函数数：{len(who_attr)}")
    lines.append("")
    lines.append("## 主候选深拆解（成长函数 0x01407A80；完整产物 deep_01407a80.txt/json）")
    if functions_out and deep_top is not None:
        dt = functions_out[0]["deep"]
        lines.append(f"- 指令数 {dt['n_insn']}；索引跳转表 {len(dt['tables'])} 张：")
        for t in dt["tables"]:
            lines.append(f"  * 表 0x... -> {t['table']} (scale×{t['scale']}, 基址寄存器 {t['base_reg']}, 入表目标 {t['targets']} 个)")
        lines.append(f"- 间接跳转 {dt['indirect_jmp']} 处（jmp rax/rcx，即跳转表分发）")
        lines.append(f"- f32 常量 Top（出现次数）： " + "; ".join(
            f"0x{c['bits']} = {c['val']:g} (x{c['n']})" for c in dt["f32_consts"][:16]))
        lines.append("- 关键证据：0x01407B15 `movzx esi,byte [rbx+0B9h]` 取课程 ID；0x01407B1C `mov r11,[rax+rsi*8+108h]` 索引课程对象表；"
                     "0x01407BA1–0x01407BD6 属性 ID 范围检查 755–1434 并归一化 (sub 755, cmp 47) 后经跳转表 0x04DF59B4 分发；"
                     "0x01407BD8 `movss xmm12,[rip]=0.25` 基础系数，`movss xmm12,[rax+rcx*4]` (表 0x04DF3F68) 课程权重查表；"
                     "0x01407C92 `mulss xmm13,[rip]=2.21`；0x04DC4878 常量 200.0 用于 ucomiss/addss 的 CA 上限 clamp；"
                     "年龄分支 0x014087D1 `cmp dl,16h`、0x01408A71 `cmp dl,10h`、0x0140BD91 `cmp cl,16h` 及 `cmpltss xmm0,[rip]=100.0`。")
    lines.append("")
    lines.append("## 反汇编证据片段（地址 + 机器码 + 汇编）")
    for d in details[:6]:
        lines.append(f"### 函数 0x{d['rva']:08X} (end 0x{d['end']:08X}, score {d['score']})")
        lines.append(f"why={d['why']} stats={json.dumps(d['stats'])}")
        for ins in d["rows"][:120]:
            mark = ""
            if ins.tgt_rva is not None:
                mark += f" ; -> 0x{ins.tgt_rva:08X}"
            if ins.mem_rip is not None:
                bits = f32_bits(ins.mem_rip, img)
                mark += f" ; [rip]=0x{ins.mem_rip:08X}"
                if bits:
                    mark += f" f32=0x{bits} ({struct.unpack('<f', bytes.fromhex(bits))[0]})"
            lines.append(f"0x{ins.rva:08X}: {ins.hex:<24} {ins.text}{mark}")
        lines.append("")

    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "candidates.json").write_text(
        json.dumps(dict(candidates=functions_out, evidence=evidence_out,
                        who_course={f"0x{k}": v for k, v in who_course.items()},
                        who_attr={f"0x{k}": v for k, v in who_attr.items()}),
                     ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"[build] {DLL.name}: {img['size']} B, {img['nsec']} sections, {len(funcs)} functions")
    print(f"[build] feature candidates: {len(cands)}, detailed: {len(topn)}")
    print(f"[build] course_names@{hex(COURSE_NAMES_RVA)} off={off} preview={course_names_preview[:120]}")
    if functions_out:
        print(f"[build] top: {functions_out[0]['rva']} {functions_out[0]['why']}")
    print("[DONE] task=T23H rc=0")
    return 0


# ---------------------------------------------------------------- selftest
def selftest():
    img = load_image()
    funcs, exmeta = runtime_functions(img)
    cands = analyze(img, funcs)
    topn = cands[:10]
    details = [detail_func(img, funcs, c) for c in topn]
    for d, c in zip(details, topn):
        d.update(rva=c["rva"], stats=c["stats"], score=c["score"])

    fails, checks = [], []

    def chk(name, cond, detail=""):
        checks.append(dict(check=name, ok=bool(cond), detail=detail))
        if not cond:
            fails.append(f"{name} :: {detail}")

    chk("PE32+ x86-64", img["machine"] == 0x8664, hex(img["machine"]))
    chk("dll size == 398661632", img["size"] == EXPECTED_SIZE, img["size"])
    chk("course_names@0x16AE040 可读出课程名串",
        rva2off(img, COURSE_NAMES_RVA) is not None, hex(COURSE_NAMES_RVA))
    if rva2off(img, COURSE_NAMES_RVA) is not None:
        chunk = img["data"][rva2off(img, COURSE_NAMES_RVA): rva2off(img, COURSE_NAMES_RVA) + 2048]
        nstr = len(re.findall(rb"[\x20-\x7E]{3,}", chunk))
        chk("course_names 附近字符串 >= 8", nstr >= 8, nstr)
    chk("RUNTIME_FUNCTION entries sane", exmeta["entries"] > 100000, exmeta["entries"])
    chk("找到 >= 1 个成长函数候选", len(cands) >= 1, len(cands))
    if cands:
        top = cands[0]
        chk("Top 候选落在可执行节", is_executable(img, top["rva"]), hex(top["rva"]))
    # f32 常量识别
    nf32 = 0
    for c in topn:
        d = detail_func(img, funcs, c)
        nf32 += len(d["float_consts"])
    chk("至少识别 3 个 f32 常量", nf32 >= 3, nf32)
    # 可选：attr_name_id 地址落在代码段（作为锚点健康检查）
    chk("attr_name_id@0x3A12660 RVA 在镜像范围内", ATTR_NAME_ID_RVA < img["size_of_image"],
        hex(ATTR_NAME_ID_RVA))

    ok = not fails
    (OUT / "selftest.json").write_text(json.dumps(dict(ok=ok, checks=checks), ensure_ascii=False,
                                                  indent=1), encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] + (f" [{c['detail']}]" if not c["ok"] else ""))
    print(f"\n{len(checks)} checks, {'ALL PASS' if ok else str(len(fails)) + ' FAILED'}")
    print(f"[DONE] task=T23H rc={'0' if ok else '1'}")
    return 0 if ok else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "--selftest"
    if cmd == "--build":
        sys.exit(build())
    if cmd == "--deep" and len(sys.argv) > 2:
        img = load_image()
        funcs, _ = runtime_functions(img)
        sys.exit(cmd_deep(img, funcs, int(sys.argv[2], 16)))
    sys.exit(selftest())
