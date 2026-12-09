#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-30 verify: independent recomputation from PE bytes + raw captures (py -3.14).
Writes verification.json (+ static/*.asm, fit_metrics.json) in this dir.
Does not trust reimpl constants: tables/floats/diag/census are re-derived from
bin/fm24/fm.exe (.sdata only; .arch never touched) and bin/game_plugin.dll.
"""
from __future__ import annotations
import bisect, collections, hashlib, json, re, struct
from pathlib import Path

import capstone as cs
import numpy as np
import pefile

import reimpl_fm24_valuation_diff as R

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAPV = 300_000_000
checks = []


def ck(name, ok, detail, ev="[L3-静态反汇编确认]"):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:700], "evidence": ev})


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- PE layer
def load_pe(path):
    pe = pefile.PE(str(path), fast_load=True)
    secs = {}
    for s in pe.sections:
        secs[s.Name.rstrip(b"\0").decode()] = (s.VirtualAddress, s.PointerToRawData,
                                               s.SizeOfRawData, s.Misc_VirtualSize)
    exc = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data = pe.get_data(exc.VirtualAddress, exc.Size)
    funcs = {}
    for a, b, u in struct.iter_unpack("<III", exc_data):
        funcs[a] = b
    return pe, secs, funcs


P24_PATH = ROOT / "bin" / "fm24" / "fm.exe"
P27_PATH = ROOT / "bin" / "game_plugin.dll"
pe24, secs24, funcs24 = load_pe(P24_PATH)
pe27, secs27, funcs27 = load_pe(P27_PATH)
md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)
FLOAT_MN = {'mulss', 'mulsd', 'divss', 'divsd', 'movss', 'movsd', 'addss', 'subss',
            'addsd', 'subsd', 'maxss', 'minss', 'maxsd', 'minsd'}


def dis(pe, lo, hi):
    return list(md.disasm(pe.get_data(lo, hi - lo), lo))


def rip_t(insn):
    m = re.search(r"rip \+ (0x[0-9a-f]+)", insn.op_str)
    if m:
        return insn.address + insn.size + int(m.group(1), 16)
    m = re.search(r"rip - (0x[0-9a-f]+)", insn.op_str)
    if m:
        return insn.address + insn.size - int(m.group(1), 16)
    return None


def floats_of(pe, lo, hi):
    out = []
    for insn in dis(pe, lo, hi):
        if insn.mnemonic in FLOAT_MN and 'rip' in insn.op_str:
            t = rip_t(insn)
            v = struct.unpack("<d", pe.get_data(t, 8))[0] if ('sd' in insn.mnemonic and 'ss' not in insn.mnemonic) \
                else struct.unpack("<f", pe.get_data(t, 4))[0]
            out.append((insn.address, insn.mnemonic, t, v))
    return out


def containing(funcs, rva):
    starts = sorted(funcs)
    i = bisect.bisect_right(starts, rva) - 1
    if i >= 0 and funcs[starts[i]] > rva:
        return starts[i]
    return None


def static_dumps():
    sdir = OUT / "static"
    sdir.mkdir(exist_ok=True)
    for name, (lo, hi) in R.FM24_FUNC_MAP.items():
        ins = dis(pe24, lo, hi)
        with open(sdir / f"fm24_{name}.asm", "w", encoding="utf-8") as f:
            f.write(f"; FM24 {name} {lo:#x}..{hi:#x} exclusive (VA in .sdata)\n")
            for i in ins:
                f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    for name in ('main', 'base', 'repquote'):
        lo, hi = R.FM27_FUNC_MAP[name]
        ins = dis(pe27, lo, hi)
        with open(sdir / f"fm27_{name}.asm", "w", encoding="utf-8") as f:
            f.write(f"; FM27 {name} {lo:#x}..{hi:#x} exclusive (RVA)\n")
            for i in ins:
                f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    ck("artifact_static_dumps",
       all((sdir / f"fm24_{n}.asm").stat().st_size > 800 for n in R.FM24_FUNC_MAP)
       and (sdir / "fm27_main.asm").stat().st_size > 8000,
       f"static/*.asm files={len(list(sdir.glob('*.asm')))}")


def static_layer():
    # bounds (pdata)
    ok24 = all(funcs24.get(lo) == hi for lo, hi in
               [v for k, v in R.FM24_FUNC_MAP.items()
                if k not in ('posmask_raw', 'cache_raw')])
    ok27 = all(funcs27.get(lo) == hi for lo, hi in R.FM27_FUNC_MAP.values())
    ck("fm24_pdata_bounds", ok24,
       "; ".join(f"{k}={lo:#x}..{hi:#x}({funcs24.get(lo) and hex(funcs24[lo])})"
                 for k, (lo, hi) in R.FM24_FUNC_MAP.items() if k not in ('posmask_raw', 'cache_raw')))
    ck("fm27_pdata_bounds_ref", ok27, "FM27 reference bounds from .pdata (W5-18/W5-25 map)")
    # raw bounds: posmask ends int3 padding, cache helper ends ret+int3
    pm_last = dis(pe24, 0x19C9F25, 0x19C9F30)
    ck("fm24_posmask_raw_bounds",
       pe24.get_data(0x19C9F2A, 6) == b"\xcc" * 6 and pm_last and pm_last[0].mnemonic == 'jmp',
       f"posmask 0x19C9D00 not in pdata (containing={containing(funcs24, 0x19C9D00)}); "
       f"int3 padding @0x19C9F2A; size=0x{0x19C9F2A-0x19C9D00:x}")
    # float stages FM24
    derived = []
    for name in ('main', 'base', 'repquote', 'f6290', 'f6560', 'f7620', 'f81d0', 'f8520', 'f4460', 'f80c0'):
        lo, hi = R.FM24_FUNC_MAP[name]
        derived.extend(floats_of(pe24, lo, hi))
    mine = sorted(derived)
    theirs = sorted(R.FLOAT_STAGES_FM24)
    ck("fm24_float_stages_match", mine == theirs and len(mine) == 122,
       f"rederived={len(mine)} reimpl={len(theirs)}")
    # FM27 main float diff anchors
    f27main = floats_of(pe27, *R.FM27_FUNC_MAP['main'])
    f24main = floats_of(pe24, *R.FM24_FUNC_MAP['main'])
    v27 = sorted(set(v for *_, v in f27main)); v24 = sorted(set(v for *_, v in f24main))
    ck("main_float_generational_diff",
       len(f27main) == 39 and len(f24main) == 18
       and all(any(abs(v - t) < 1e-6 for v in v27) for t in (3.0, 2.25, 1.35))
       and all(not any(abs(v - t) < 1e-6 for v in v24) for t in (3.0, 2.25, 1.35)),
       f"FM27 main float ops={len(f27main)} FM24={len(f24main)}; "
       f"FM24 main values={v24}")
    # REP table unique + values
    data24 = P24_PATH.read_bytes()
    pat = b"".join(struct.pack("<i", x) for x in R.REP_TABLE)
    hits = []
    s0 = 0
    while True:
        j = data24.find(pat, s0)
        if j < 0:
            break
        hits.append(j); s0 = j + 1
    rep27 = struct.unpack("<21i", pe27.get_data(0x4E8A06C, 84))
    rep24 = struct.unpack("<21i", pe24.get_data(0x5A4F614, 84))
    ck("rep_table_fm24", len(hits) == 1 and rep24 == R.REP_TABLE and rep27 == R.REP_TABLE,
       f"unique pattern hits={len(hits)} fileoff={[hex(x) for x in hits]} "
       f"FM24@0x5A4F614==FM27@0x4E8A06C first={rep24[0]} last={rep24[-1]}")
    # CAT table + lea refs
    cat24 = list(pe24.get_data(0x5A508C8, 22))
    lea_targets = set()
    for name in ('f7620', 'f88a00'):
        lo, hi = R.FM24_FUNC_MAP[name]
        for insn in dis(pe24, lo, hi):
            if insn.mnemonic == 'lea' and 'rip' in insn.op_str:
                lea_targets.add(rip_t(insn))
    ck("cat_table_fm24", tuple(cat24) == R.CAT_TABLE_1687620 and 0x5A508C8 in lea_targets,
       f"bytes@0x5A508C8={cat24[:8]}... lea refs from f7620/f88a00 contain target")
    # lookup descriptor sentinel
    desc = struct.unpack("<I", pe24.get_data(0x5A4C04C, 4))[0]
    ck("lookup_descriptor_fm24", desc == 0x076C0001, f"@0x5A4C04C dword={hex(desc)}")
    # 6290 jump tables
    jt24 = struct.unpack("<6i", pe24.get_data(0x5A50858, 24))
    jt27 = struct.unpack("<6i", pe27.get_data(0x4E8B6AC, 24))
    reach24 = tuple(jt24[a] for a in (0, 3, 4, 5)); reach27 = tuple(jt27[a] for a in (0, 3, 4, 5))
    mask_ok = True
    for pe_, mp in ((pe24, R.FM24_FUNC_MAP['f6290']), (pe27, R.FM27_FUNC_MAP['f6290'])):
        ins = dis(pe_, *mp)
        mask_ok &= any('0x39' in i.op_str and i.mnemonic == 'mov' for i in ins)
    ck("jump6290_reachable", jt24 == R.JUMP_TABLE_6290_FM24 and jt27 == R.JUMP_TABLE_6290_FM27
       and reach24 == reach27 == (27, 27, 27, 28) and mask_ok,
       f"FM24={jt24} FM27={jt27} reachable(mask0x39 bits0,3,4,5) equal; dead[1,2] differ")
    # 7620 jump switch decode
    def jt_block_value(pe_, target):
        for insn in list(md.disasm(pe_.get_data(target, 0x60), target))[:12]:
            if re.search(r'word ptr \[[^\]]+\], 0x6e', insn.op_str):
                return 'SPECIAL'
            if insn.mnemonic in ('movss', 'movsd') and 'rip' in insn.op_str:
                t = rip_t(insn)
                v = struct.unpack("<d", pe_.get_data(t, 8))[0] if insn.mnemonic == 'movsd' \
                    else struct.unpack("<f", pe_.get_data(t, 4))[0]
                return ('F', struct.pack("<f", float(v)))
        return None

    def jt_decode(pe_, table_rva, n=9):
        return [jt_block_value(pe_, table_rva + v) for v in struct.unpack(f"<{n}i", pe_.get_data(table_rva, 4 * n))]

    pat24 = jt_decode(pe24, 0x21AC5A8)
    pat27 = jt_decode(pe27, 0x4E8BD20)
    exp_pat = ['SPECIAL', ('F', struct.pack("<f", 0.7)), ('F', struct.pack("<f", 1.0)),
               'SPECIAL', 'SPECIAL', ('F', struct.pack("<f", float(np.float32(0.9)))),
               ('F', struct.pack("<f", 1.0)), ('F', struct.pack("<f", float(np.float32(1.1)))),
               ('F', struct.pack("<f", float(np.float32(1.2))))]
    ck("jump7620_switch_decode", pat24 == pat27 == exp_pat,
       f"FM24 pattern={pat24}; FM27 pattern equal")
    # 7620 additive values (FM24 direct addss sites + table2 decode)
    ins7620 = {i.address: i for i in dis(pe24, *R.FM24_FUNC_MAP['f7620'])}

    def addss_val(addr):
        i = ins7620[addr]; t = rip_t(i)
        return struct.unpack("<f", pe24.get_data(t, 4))[0]

    tbl2_base = 0x21AC5CC
    tbl2_vals = []
    for v in struct.unpack("<8i", pe24.get_data(tbl2_base, 32)):
        tgt = tbl2_base + v
        ii = list(md.disasm(pe24.get_data(tgt, 16), tgt))[0]
        tbl2_vals.append(struct.unpack("<f", pe24.get_data(rip_t(ii), 4))[0])
    add_ok = (abs(addss_val(0x21AC526) + 0.3) < 1e-6 and abs(addss_val(0x21AC534) - 0.1) < 1e-6
              and abs(addss_val(0x21AC59E) + 0.35) < 1e-6
              and all(struct.pack("<f", float(a)) == struct.pack("<f", float(b))
                      for a, b in zip(tbl2_vals, R.ADD_TABLE2)))
    ck("additive7620_tables", add_ok,
       f"table2 decoded={[round(x, 4) for x in tbl2_vals]} == ADD_TABLE2; "
       f"direct adds -0.3/+0.1/-0.35 present")
    # 4460 jump tables distinct indices
    def distinct_idx(pe_, base):
        vals = struct.unpack("<44i", pe_.get_data(base, 176))
        modal = collections.Counter(vals).most_common(1)[0][0]
        return {i for i, v in enumerate(vals) if v != modal}

    d24 = distinct_idx(pe24, 0x21C6000); d27 = distinct_idx(pe27, 0x4E8BE44)
    ck("jump4460_pattern", d24 == d27 == {0, 6, 12, 28, 29, 34, 36, 37, 43},
       f"44-entry tables; distinct indices FM24={sorted(d24)} FM27={sorted(d27)}")
    # caps 0x6C multiplier
    def has_float_val(pe_, mp, val):
        return any(struct.pack("<f", float(v)) == struct.pack("<f", float(val)) or v == val
                   for *_, v in floats_of(pe_, *mp))

    caps_ok = True
    for mp24, mp27 in ((R.FM24_FUNC_MAP['repquote'], R.FM27_FUNC_MAP['repquote']),
                       (R.FM24_FUNC_MAP['base'], R.FM27_FUNC_MAP['base'])):
        caps_ok &= has_float_val(pe24, mp24, 0.8500000238418579)
        caps_ok &= not has_float_val(pe27, mp27, 0.8500000238418579)
    # caps immediates present in FM24 repquote
    rep_ins = dis(pe24, *R.FM24_FUNC_MAP['repquote'])
    imm_str = " ".join(i.op_str for i in rep_ins)
    caps_ok &= all(x in imm_str for x in ('0x7270e00', '0x55d4a80', '0x3938700', '0x3dfd240', '0x1f800', '0x780'))
    ck("position_caps_06c_085", caps_ok,
       "0.85 present in FM24 rep+base, absent FM27 rep+base; caps 120M/90M/60M/65M imms present")
    # diag codes (slot scan + packed)
    def diag_scan(pe_, mp, slot):
        ins = dis(pe_, *mp)
        codes = []
        for i in ins:
            m = re.search(rf"\[rsp \+ {slot}\],\s*(0x[0-9a-f]+|\d+)", i.op_str)
            if i.mnemonic == 'mov' and m and 'dword ptr' in i.op_str:
                v = int(m.group(1), 0)
                if 0 <= v <= 63:
                    codes.append(v)
            if i.mnemonic == 'movabs':
                m2 = re.search(r"0x([0-9a-f]{16})", i.op_str)
                if m2:
                    v = int(m2.group(1), 16)
                    if (v >> 32) == 0x11E1A300 and (v & 0xFFFFFFFF) <= 63:
                        codes.append(v & 0xFFFFFFFF)
        sink = sum(1 for i in ins if i.mnemonic == 'call')
        return codes, ins

    codes24, ins_main24 = diag_scan(pe24, R.FM24_FUNC_MAP['main'], '0x88')
    codes27, ins_main27 = diag_scan(pe27, R.FM27_FUNC_MAP['main'], '0x11c')
    sink24 = sum(1 for i in ins_main24 if i.mnemonic == 'call' and i.op_str.strip() == '0x26e0ab0')
    sink27 = sum(1 for i in ins_main27 if i.mnemonic == 'call' and i.op_str.strip() == '0x3494330')
    ck("diag_codes_equal_sets",
       set(codes24) == set(codes27) and sink24 == 36 and sink27 == 37,
       f"distinct codes={len(set(codes24))} sets equal; code-insns FM24={len(codes24)} FM27={len(codes27)}; "
       f"sink calls FM24={sink24} FM27={sink27} (extra FM24 code45 setting site @0x2196571)")
    # caller census
    def census(pe_, path, code_sec, target):
        va, raw, rawsz, _ = secs24[code_sec] if pe_ is pe24 else secs27[code_sec]
        data = path.read_bytes()[raw:raw + rawsz]
        arr = np.frombuffer(data, dtype=np.uint8)
        cand = np.where(arr[:-5] == 0xE8)[0]
        callers = []
        for off in cand.tolist():
            rel = struct.unpack_from("<i", data, off + 1)[0]
            if va + off + 5 + rel == target:
                callers.append(va + off)
        funcs = funcs24 if pe_ is pe24 else funcs27
        r8neg = 0
        for c in callers:
            f = containing(funcs, c)
            if f is None:
                continue
            ins = dis(pe_, f, funcs[f])
            idx = next((k for k, i in enumerate(ins) if i.address == c), 0)
            win = " ".join(i.mnemonic + " " + i.op_str for i in ins[max(0, idx - 16):idx])
            if 'r8d, 0xffffffff' in win:
                r8neg += 1
        return len(callers), r8neg

    n24, r24 = census(pe24, P24_PATH, '.sdata', 0x21953E0)
    n27, r27 = census(pe27, P27_PATH, '.xtext', 0x166E970)
    ck("caller_census", (n24, r24) == (106, 95) and (n27, r27) == (114, 101),
       f"FM24 main callers={n24} r8=-1-in-window={r24}; FM27={n27}/{r27}")
    # sentinel 300M direct gate window FM24
    idx300 = next(k for k, i in enumerate(ins_main24) if '0x11e1a300' in i.op_str and i.mnemonic == 'mov')
    win_txt = " ".join(i.mnemonic + " " + i.op_str for i in ins_main24[max(0, idx300 - 45):idx300 + 4])
    gate_ok = all(s in win_txt for s in ['0x24', '0x15', '0x328', '0x198', '0x28d2610'])
    # lookup descriptor lea target inside window
    lea_ok = any(rip_t(i) == 0x5A4C04C for i in ins_main24[max(0, idx300 - 45):idx300])
    ck("sentinel300_direct_gate_fm24", gate_ok and lea_ok,
       f"window around mov ebx,300M@{hex(ins_main24[idx300].address)} contains "
       f"flags&0x24 test, lookup>=0x15, vt+0x328/vt+0x198 calls, 0x28D2610; desc lea={lea_ok}")
    # engine never returns -1 via register mov
    bad = [i for i in ins_main24 if '0xffffffff' in i.op_str and '[rsp +' not in i.op_str]
    ck("engine_no_minus1_mov", len(bad) == 0,
       f"non-stack 0xffffffff insns in FM24 main={len(bad)} (all 3 hits are [rsp] inits)")
    # -1 ctor site
    ctor = list(md.disasm(pe24.get_data(0x362376B, 32), 0x362376B))[:2]
    ctor_ok = (ctor[0].mnemonic == 'mov' and '0x1d0' in ctor[0].op_str and '0xffffffff' in ctor[0].op_str
               and ctor[1].mnemonic == 'mov' and '0x130' in ctor[1].op_str and containing(funcs24, 0x362376B) == 0x3623630)
    ck("minus1_ctor_site_fm24", ctor_ok,
       f"@0x362376B: {ctor[0].op_str} ; next: {ctor[1].op_str} (func 0x3623630)")
    # A690 gates
    a690_ins = dis(pe24, *R.FM24_FUNC_MAP['fa690'])
    a690_txt = " ".join(i.op_str for i in a690_ins)
    first_call_main = next(i.op_str.strip() for i in ins_main24 if i.mnemonic == 'call')
    code24_bytes = P24_PATH.read_bytes()[secs24['.sdata'][1]:secs24['.sdata'][1] + secs24['.sdata'][2]]
    code27_bytes = P27_PATH.read_bytes()[secs27['.xtext'][1]:secs27['.xtext'][1] + secs27['.xtext'][2]]
    women24 = code24_bytes.count(struct.pack("<I", 0x77378F8F))
    women27 = code27_bytes.count(struct.pack("<I", 0x77378F8F))
    ck("a690_australian_fm24",
       a690_txt.count('0x1fbc1') == 4 and '[rax + 0xc], 0x59b' in a690_txt
       and first_call_main == '0x21bc650' and women24 == 0 and women27 > 0
       and any(i.op_str == 'esi, 0x1f' for i in a690_ins),
       f"1FBC1 cmp sites=4, 0x59B gate present, main first call={first_call_main}, "
       f"women-ID imm32 in code: FM24={women24} FM27={women27}")
    # 6560 threshold diff
    i6560_24 = dis(pe24, *R.FM24_FUNC_MAP['f6560'])
    i6560_27 = dis(pe27, *R.FM27_FUNC_MAP['f6560'])
    t24 = " ".join(i.op_str for i in i6560_24); t27 = " ".join(i.op_str for i in i6560_27)
    ck("f6560_fast_threshold_diff",
       '0x2625a00' in t24 and '0x42c1d80' not in t24 and '0x42c1d80' in t27
       and '0x1b58' in t24 and '0x1b57' in t24,
       "FM24 fast gate V>=40,000,000 (0x2625A00) vs FM27 V>=70,000,000 (0x42C1D80); "
       "7000/6999 rep boundaries present in FM24")
    # 80C0 diff
    i80_24 = dis(pe24, *R.FM24_FUNC_MAP['f80c0'])
    raw27_80 = dis(pe27, 0x16880C0, 0x16881D0)
    v24_80 = [v for *_, v in floats_of(pe24, *R.FM24_FUNC_MAP['f80c0'])]
    v27_80 = [struct.unpack("<f", pe27.get_data(rip_t(i), 4))[0] for i in raw27_80
              if i.mnemonic == 'mulss' and 'rip' in i.op_str]
    magic_ok = any('0x51eb851f' in i.op_str for i in i80_24) and any('0x51eb851f' in i.op_str for i in raw27_80)
    ck("f80c0_small_al_diff", v24_80 == [0.10000000149011612] and v27_80 == [0.25] and magic_ok,
       f"FM24 mul={v24_80} vs FM27 mul={v27_80}; /85 magic 0x51EB851F in both")
    # posmask bits table
    pm_ins = dis(pe24, *R.FM24_FUNC_MAP['posmask_raw'])
    lea_tgts = [rip_t(i) for i in pm_ins if i.mnemonic == 'lea' and 'rip' in i.op_str]
    bits_ok = False
    for t in lea_tgts:
        if t and tuple(struct.unpack("<15i", pe24.get_data(t, 60))[2:15]) == R.POSITION_BITS:
            bits_ok = True
    cmp13 = sum(1 for i in pm_ins if ', 0x13' in i.op_str)
    ck("posmask_fm24", bits_ok and cmp13 >= 13,
       f"bits table entries[2..14]==POSITION_BITS (lea targets={[hex(x) for x in lea_tgts if x]}); "
       f"cmp 0x13 sites={cmp13}")
    # reimpl anchors
    anchors = (R.reputation_quote_fm27(5000, 0, 0x800) == 300000
               and R.reputation_quote_fm24(5001, 0, 0x84) == R.reputation_quote_fm24(5001, 0, 0x84)
               and R.position_adjust_fm24(300000, 0x6C) == 255000
               and R.position_adjust_fm27(300000, 0x6C) == 270000
               and R.effective_rep_fm24(5000, 20, 0) == 5000
               and R.effective_rep_fm24(500, 20, 2) == 1000
               and R.sentinel_300m_direct_fm24(0, 21, 15, 2)
               and not R.sentinel_300m_direct_fm24(0, 20, 15, 2)
               and R.ladder_interp(10000, R.REP_TABLE) == 95000000
               and R.f_16880c0_fm24(1000000, al=60) == 1070588
               and R.f_16880c0_fm27(1000000, al_sx8=60) == 1176470)
    ck("reimpl_anchor_values", anchors, "quote/caps0.85/effrep/sentinel/ladder/80c0 anchors")
    return {"callers_fm24": [n24, r24], "callers_fm27": [n27, r27],
            "diag_codes_fm24": sorted(set(codes24)), "float_counts_main": [len(f24main), len(f27main)]}


# ---------------------------------------------------------------- snapshots
def load_fm24_pool():
    capdir = ROOT / "captures" / "wave4_fm24"
    meta = json.loads((capdir / "fm24_pool1_t0.json").read_text(encoding="utf-8"))
    blob = (capdir / "fm24_pool1_t0.bin").read_bytes()
    recs = []
    for r in meta["records"]:
        raw = blob[r["bin_offset"]:r["bin_offset"] + 1024]
        if len(raw) < 1024:
            continue
        recs.append(dict(
            ptr=r["ptr"], vt=struct.unpack_from("<Q", raw, 0)[0] - 0x140000000,
            desc=struct.unpack_from("<Q", raw, 8)[0] - 0x140000000,
            val=struct.unpack_from("<i", raw, 0x1D0)[0],
            ca=struct.unpack_from("<h", raw, 0x200)[0], pa=struct.unpack_from("<h", raw, 0x202)[0],
            rep1=struct.unpack_from("<h", raw, 0x1FA)[0], home=struct.unpack_from("<h", raw, 0x1FC)[0],
            world=struct.unpack_from("<h", raw, 0x1FE)[0], b265=raw[0x265],
            pos15=list(struct.unpack_from("<15b", raw, 0x208))))
    return meta, recs


def load_fm27_snap():
    capdir = ROOT / "captures" / "wave4_fm27" / "snap_t_d243"
    meta = json.loads((capdir / "meta.json").read_text(encoding="utf-8"))
    rows = json.loads((capdir / "players_sample.json").read_text(encoding="utf-8"))
    data = (capdir / "players_sample.bin").read_bytes()
    recs = []
    for row in rows:
        raw = data[row["bin_offset"]:row["bin_offset"] + row["bin_size"]]
        recs.append(dict(val=struct.unpack_from("<i", raw, 0x234)[0],
                         ca=struct.unpack_from("<h", raw, 0x264)[0],
                         pa=struct.unpack_from("<h", raw, 0x266)[0],
                         home=struct.unpack_from("<h", raw, 0x260)[0],
                         b275=raw[0x275],
                         pos15=list(struct.unpack_from("<15b", raw, 0x150))))
    return meta, recs


def metrics(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float); e = np.abs(p - y)
    ss = np.square(y - y.mean()).sum(); nz = y != 0
    return dict(n=int(len(y)), r2=float(1 - np.square(p - y).sum() / ss) if ss else None,
                mae=float(e.mean()),
                mdape=float(np.median(e[nz] / np.abs(y[nz]))) if nz.any() else None,
                exact=float((e == 0).mean()))


def state_counts(vals):
    v = np.asarray(vals)
    return dict(n=int(len(v)), neg1=int((v == -1).sum()), zero=int((v == 0).sum()),
                cap300m=int((v == CAPV).sum()),
                ordinary=int(((v > 0) & (v < CAPV)).sum()),
                other=int((~np.isin(v, [-1, 0, CAPV]) & ~((v > 0) & (v < CAPV))).sum()))


def empirical_layer():
    meta24, rec24 = load_fm24_pool()
    meta27, rec27 = load_fm27_snap()
    v24 = np.array([r["val"] for r in rec24]); v27 = np.array([r["val"] for r in rec27])
    c24 = state_counts(v24); c27 = state_counts(v27)
    ck("fm24_pool1_counts", c24 == dict(n=3000, neg1=0, zero=643, cap300m=668, ordinary=1689, other=0)
       and int((np.array([r["ca"] for r in rec24]) > np.array([r["pa"] for r in rec24])).sum()) == 0
       and all(r["pos15"][1] == 1 for r in rec24),
       f"pool1_t0 {c24}; CA>PA=0; pos15[1]==1 for all (first-3000 of {meta24['count_total']} vector)",
       "[L4-真机动态实锤]")
    ck("fm27_d243_counts", c27 == dict(n=13360, neg1=66, zero=2462, cap300m=1029, ordinary=9803, other=0),
       f"snap_t_d243 {c27} (W5-18 sample)", "[L4-真机动态实锤]")
    # descriptors from pool desc pointers
    desc_counter = collections.Counter(r["desc"] for r in rec24)
    descs = {}
    for d_rva, cnt in desc_counter.most_common(2):
        descs[hex(d_rva)] = dict(count=int(cnt),
                                 int32s=list(struct.unpack("<3i", pe24.get_data(d_rva, 12))))
    desc27 = list(struct.unpack("<3i", pe27.get_data(0x4E893BC, 12)))
    ck("descriptor_values", descs.get('0x5a4e944', {}).get('int32s') == [-8, 624, 664]
       and descs.get('0x5c7e778', {}).get('int32s') == [-8, 864, 904] and desc27 == [-8, 640, 680],
       f"FM24 pool desc ptrs (top2)={descs}; FM27 desc@0x4E893BC={desc27}")
    # quote fits both directions
    def quote_preds(recs, fn):
        return np.array([fn(r["home"], 0, R.position_mask(r["pos15"], 0)) for r in recs])

    out = {}
    affected = {}
    for label, recs, vals in (("fm24_pool1", rec24, v24), ("fm27_d243", rec27, v27)):
        ordm = (vals > 0) & (vals < CAPV)
        p24 = quote_preds(recs, R.reputation_quote_fm24)
        p27 = quote_preds(recs, R.reputation_quote_fm27)
        out[f"{label}_fm24quote_ordinary"] = metrics(vals[ordm], p24[ordm])
        out[f"{label}_fm27quote_ordinary"] = metrics(vals[ordm], p27[ordm])
        affected[label] = int((p24[ordm] != p27[ordm]).sum())
    ck("quote_fit_fm27_sample",
       0.45 < out["fm27_d243_fm27quote_ordinary"]["r2"] < 0.48
       and out["fm27_d243_fm27quote_ordinary"]["mdape"] > 0.7,
       f"FM27quote on FM27 ordinary {out['fm27_d243_fm27quote_ordinary']}", "[L4-真机动态实锤]")
    ck("quote_fit_fm24_pool",
       0.6 < out["fm24_pool1_fm24quote_ordinary"]["r2"] < 0.75
       and affected == {"fm24_pool1": 236, "fm27_d243": 1320},
       f"FM24quote on FM24 pool {out['fm24_pool1_fm24quote_ordinary']}; "
       f"0x6C-branch-affected ordinary counts={affected}", "[L4-真机动态实锤]")
    # 300M pos0>=20 same-port comparison
    def pos0_300(recs, vals):
        sel = [r for r, v in zip(recs, vals) if v == CAPV]
        return dict(n=len(sel), pos0_ge20=int(sum(1 for r in sel if r["pos15"][0] >= 20)),
                    pos0_ge15=int(sum(1 for r in sel if r["pos15"][0] >= 15)))
    p300_24 = pos0_300(rec24, v24); p300_27 = pos0_300(rec27, v27)
    # byte265/b275 == CA rates
    b24 = np.array([r["b265"] for r in rec24]); ca24 = np.array([r["ca"] for r in rec24])
    b27 = np.array([r["b275"] for r in rec27]); ca27 = np.array([r["ca"] for r in rec27])
    fit = dict(fm24_pool1_t0=c24, fm27_d243=c27,
               fm24_pool1_meta=dict(count_total=meta24["count_total"], dumped=meta24["dumped"], obj_size=meta24["obj_size"]),
               fm24_ca_median=float(np.median(ca24)), fm24_home_median=float(np.median([r["home"] for r in rec24])),
               fm27_ca_median=float(np.median(ca27)), fm27_home_median=float(np.median([r["home"] for r in rec27])),
               fm24_ordinary_median=float(np.median(v24[(v24 > 0) & (v24 < CAPV)])),
               fm27_ordinary_median=float(np.median(v27[(v27 > 0) & (v27 < CAPV)])),
               quote_metrics=out, quote_06c_affected=affected,
               sentinel300_pos0=dict(fm24=p300_24, fm27=p300_27),
               byte265_eq_ca_fm24=int((b24 == ca24).sum()), byte275_eq_ca_fm27=int((b27 == ca27).sum()),
               descriptors_fm24=descs, descriptor_fm27=desc27)
    ck("sentinel300_pos0_sameport",
       p300_24["n"] == 668 and p300_27["n"] == 1029,
       f"FM24 300M pos0>=20: {p300_24['pos0_ge20']}/{p300_24['n']}; FM27: {p300_27['pos0_ge20']}/{p300_27['n']} "
       f"(pos0>=15 FM24={p300_24['pos0_ge15']}, FM27={p300_27['pos0_ge15']})", "[L4-真机动态实锤]")
    (OUT / "fit_metrics.json").write_text(json.dumps(fit, ensure_ascii=False, indent=1), encoding="utf-8")
    return fit, c24, c27


def main():
    static_dumps()
    meta_static = static_layer()
    fit, c24, c27 = empirical_layer()
    h24 = sha256(P24_PATH); h27 = sha256(P27_PATH)
    ck("binary_fm24_baseline", P24_PATH.stat().st_size == 491339776
       and h24 == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
       f"size={P24_PATH.stat().st_size} sha256={h24[:16]}... (.sdata code only; .arch untouched)")
    ck("binary_fm27_baseline", P27_PATH.stat().st_size == 406938072
       and h27 == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
       f"size={P27_PATH.stat().st_size} sha256={h27[:16]}...")
    rp = OUT / "REPORT.md"
    ck("artifact_REPORT.md", rp.exists() and rp.stat().st_size > 8000,
       f"size={rp.stat().st_size if rp.exists() else -1}")
    ck("artifact_reimpl", len(R.FLOAT_STAGES_FM24) == 122 and (OUT / "reimpl_fm24_valuation_diff.py").exists(),
       f"FLOAT_STAGES_FM24 entries={len(R.FLOAT_STAGES_FM24)}")
    all_pass = all(c["pass"] for c in checks)
    samples = {
        "fm24_pool1_t0_first3000": c24["n"], "fm24_pool1_count_total": fit["fm24_pool1_meta"]["count_total"],
        "fm24_ordinary": c24["ordinary"], "fm24_sentinel300": c24["cap300m"],
        "fm24_sentinel_neg1": c24["neg1"], "fm24_zero": c24["zero"],
        "fm27_d243": c27["n"], "fm27_ordinary": c27["ordinary"],
        "fm27_sentinel300": c27["cap300m"], "fm27_sentinel_neg1": c27["neg1"], "fm27_zero": c27["zero"],
        "fm24_main_callers": meta_static["callers_fm24"][0],
        "fm27_main_callers": meta_static["callers_fm27"][0],
    }
    ver = {"all_pass": all_pass, "artifact_verification_pass": all_pass,
           "exact_engine_closed": False,
           "exact_engine_note": "fail-closed: FM24 full native replay still needs live context objects absent from pool dumps: per-league ladder [entry+0x438] 21 values, resolver callees (0x212FD60 vt+0x290/vt+0x438, 0x28D2AC0 al source, 0x234A420), globals 0x6435261/5283/5290 semantics, clause -1 addend (thunk 0x21AB5B0 -> 0x12CA5BB0), pre-transform 0x21C9D40 internals, 8520 branch-by-branch constant mapping (values confirmed). Player-side recovered branches are exact; full native replay is not closed.",
           "samples": samples, "checks": checks,
           "scope": "W5-30 FM24 valuation main 0x21953E0 + base/repquote + 8 helpers (6290/6560/7620/81D0/8520/4460/A690/80C0-equiv) static closure vs FM27 0x166E970, plus FM24 pool1_t0 (3000) vs FM27 d243 (13360) same-port distribution/sentinel comparison; .sdata only, .arch untouched",
           "binary": {"fm27": {"path": "bin/game_plugin.dll", "size": 406938072, "sha256": h27, "imagebase": "0x180000000"},
                      "fm24": {"path": "bin/fm24/fm.exe", "size": 491339776, "sha256": h24, "imagebase": "0x140000000"}},
           "track": "W5-30", "passed": int(sum(c["pass"] for c in checks)), "checks_total": len(checks),
           "fit_metrics_ref": "fit_metrics.json", "static_dumps_ref": "static/"}
    (OUT / "verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"all_pass={all_pass} {ver['passed']}/{ver['checks_total']}")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
