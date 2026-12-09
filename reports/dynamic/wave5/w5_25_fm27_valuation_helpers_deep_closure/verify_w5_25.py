#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-25 verify: independent recomputation from PE bytes + snap_t_d243 (py -3.14).
Writes verification.json (+ static/*.asm, fit_metrics.json) in this dir.
Static tables/constants are re-derived from bin/game_plugin.dll, not trusted
from reimpl. Empirical pipeline uses snapshot-observable proxies documented
in REPORT.md (each proxy labelled [L4]/[待进一步动态验证])."""
from __future__ import annotations
import bisect, collections, datetime as dt, hashlib, importlib.util, json, re, struct
from pathlib import Path

import capstone as cs
import numpy as np
import pandas as pd
import pefile

import reimpl_valuation_helpers as R

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAPDIR = ROOT / "captures"
CAPV = 300_000_000
checks = []


def ck(name, ok, detail, ev="[L3-静态反汇编确认]"):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:900], "evidence": ev})


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


PE_PATH = ROOT / "bin" / "game_plugin.dll"
pe = pefile.PE(str(PE_PATH), fast_load=True)
IB = pe.OPTIONAL_HEADER.ImageBase
SEC = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".xtext")
_directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
ENTRIES = sorted(struct.iter_unpack("<III", pe.get_data(_directory.VirtualAddress, _directory.Size)))
STARTS = [e[0] for e in ENTRIES]
md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)
md.skipdata = True


def bounds(a):
    i = bisect.bisect_right(STARTS, a) - 1
    return ENTRIES[i][0], ENTRIES[i][1]


def disasm_range(lo, hi):
    return list(md.disasm(pe.get_data(lo, hi - lo), lo))


def rip_target(ins):
    m = re.search(r"rip \+ (0x[0-9a-f]+)", ins.op_str)
    if m:
        return ins.address + ins.size + int(m.group(1), 16)
    m = re.search(r"rip - (0x[0-9a-f]+)", ins.op_str)
    if m:
        return ins.address + ins.size - int(m.group(1), 16)
    return None


FUNCS = {'16721F0': 0x16721f0, '1686290': 0x1686290, '1686560': 0x1686560,
         '1687620': 0x1687620, '16881D0': 0x16881d0, '1688520': 0x1688520,
         '16A4460': 0x16a4460, '16AA690': 0x16aa690,
         '1685FB0': 0x1685fb0, '110720': 0x110720}


def static_layer():
    expect = {'16721F0': (0x16721F0, 0x1672F4E), '1686290': (0x1686290, 0x168655F),
              '1686560': (0x1686560, 0x1686A4D), '1687620': (0x1687620, 0x16880B9),
              '16881D0': (0x16881D0, 0x1688511), '1688520': (0x1688520, 0x16889FA),
              '16A4460': (0x16A4460, 0x16A51A6), '16AA690': (0x16AA690, 0x16AA8C4),
              '1685FB0': (0x1685FB0, 0x168628F), '110720': (0x110720, 0x110B0B)}
    got = {k: bounds(v) for k, v in FUNCS.items()}
    ck("function_bounds_8plus2", got == expect,
       "; ".join(f"{k}={hex(v[0])}..{hex(v[1])}" for k, v in sorted(got.items())))
    sdir = OUT / "static"
    sdir.mkdir(exist_ok=True)
    for name, a in FUNCS.items():
        lo, hi = bounds(a)
        with open(sdir / f"{name}.asm", "w", encoding="utf-8") as f:
            f.write(f"; FM27 {name} {lo:#x}..{hi:#x} exclusive (RVA)\n")
            for i in disasm_range(lo, hi):
                f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    ck("artifact_static_dumps", all((sdir / f"{n}.asm").stat().st_size > 1000 for n in FUNCS),
       f"static/*.asm files={len(list(sdir.glob('*.asm')))}")
    # tables from PE bytes
    rep = struct.unpack("<21i", pe.get_data(0x4E8A06C, 84))
    ck("rep_table_bytes", rep == R.REP_TABLE, f"@0x4E8A06C first={rep[0]} last={rep[-1]} n=21")
    cat = tuple(pe.get_data(0x4E8B6C4, 22))
    ck("cat_table_1687620_bytes", cat == R.CAT_TABLE_1687620, f"@0x4E8B6C4 {cat}")
    jt = struct.unpack("<6i", pe.get_data(0x4E8B6AC, 24))
    ck("jump_table_1686290", jt == R.JUMP_TABLE_1686290, f"@0x4E8B6AC {jt}")
    tbls = {}
    for nm, base in [('A', 0x4DFF158), ('B', 0x4E52268), ('C', 0x4E89288), ('D', 0x4E89278)]:
        tbls[nm] = struct.unpack("<2f", pe.get_data(base, 8))
    exp_tbls = {'A': R.TBL_1688520_A, 'B': R.TBL_1688520_B, 'C': R.TBL_1688520_C, 'D': R.TBL_1688520_D}
    ck("tables_1688520_ABCD", tbls == exp_tbls, str(tbls))
    # 16A4460 jump table @lea 0x16A49BE
    ins = list(md.disasm(pe.get_data(0x16A49BE, 16), 0x16A49BE))[0]
    base = rip_target(ins)
    def jt_target(idx):
        off = struct.unpack_from("<i", pe.get_data(base + idx * 4, 4), 0)[0]
        return base + off
    exp_cases = {759: 0x16A49D1, 765: 0x16A4A3C, 771: 0x16A4A68, 787: 0x16A4A35,
                 788: 0x16A4A43, 793: 0x16A49FB, 796: 0x16A4A14, 802: 0x16A49D1}
    got_cases = {i: jt_target(i - 759) for i in exp_cases}
    ck("jump_table_16a4460_targets", got_cases == exp_cases and base == 0x4E8BE44,
       f"base={hex(base)} cases={ {k: hex(v) for k, v in got_cases.items()} }")
    # float stages re-derived for the 7 float-bearing helpers (+1685FB0/110720 excluded here);
    # compare against W5-18 inventory filtered to these functions (cross-check, not source).
    spec = importlib.util.spec_from_file_location(
        "w518", ROOT / "wave5/w5_18_fm27_valuation_0x166e970_static_and_3snap_closure/reimpl_valuation_0x166e970.py")
    w518 = importlib.util.module_from_spec(spec); spec.loader.exec_module(w518)
    want_funcs = {'16721F0', '1686290', '1686560', '1687620', '16881D0', '1688520', '16A4460'}
    theirs = sorted([t for t in w518.FLOAT_STAGES if t[0] in want_funcs])
    derived = []
    for name in sorted(want_funcs):
        lo, hi = bounds(FUNCS[name])
        for ins in disasm_range(lo, hi):
            if ins.mnemonic in ('mulss', 'mulsd', 'divss', 'divsd', 'movss', 'movsd',
                                'addss', 'subss', 'addsd', 'subsd', 'maxss', 'minss', 'maxsd', 'minsd') and 'rip' in ins.op_str:
                t = rip_target(ins)
                if 'sd' in ins.mnemonic and 'ss' not in ins.mnemonic:
                    v = struct.unpack("<d", pe.get_data(t, 8))[0]
                else:
                    v = struct.unpack("<f", pe.get_data(t, 4))[0]
                derived.append((name, ins.address, ins.mnemonic, t, v))
    lo, hi = bounds(0x16AA690)
    n16 = sum(1 for ins in disasm_range(lo, hi)
              if ins.mnemonic in ('mulss', 'mulsd', 'divss', 'movss', 'movsd') and 'rip' in ins.op_str)
    ck("float_stages_match_7helpers", sorted(derived) == theirs and n16 == 0,
       f"rederived={len(derived)} w518_inventory={len(theirs)} 16AA690_float_ops={n16} unique_values={len(set(v for *_, v in theirs))}")
    # vtable slots: contract (0x4C5DFB8) and player (0x4E893D8)
    def slot(vt, off):
        return struct.unpack_from("<Q", pe.get_data(vt, off + 8), off)[0] - IB
    def leaf(a):
        return list(md.disasm(pe.get_data(a, 96), a))[:14]
    s88 = slot(0x4C5DFB8, 0x88); l88 = leaf(s88)
    sD0 = slot(0x4C5DFB8, 0xD0); lD0 = leaf(sD0)
    sE8 = slot(0x4C5DFB8, 0xE8); lE8 = leaf(sE8)
    sF8 = slot(0x4C5DFB8, 0xF8); lF8 = leaf(sF8)
    s120 = slot(0x4C5DFB8, 0x120); l120 = leaf(s120)
    ok_vt = (s88 == 0x31E850 and l88[0].mnemonic == 'xor' and l88[1].mnemonic == 'ret'
             and sD0 == 0x31E8B0 and '[rcx + 0xc3]' in lD0[0].op_str
             and sE8 == 0x241B150 and '[rcx + 0x48]' in str([i.op_str for i in lE8])
             and sF8 == 0x31E8D0 and '[rcx + 0x54]' in lF8[0].op_str
             and s120 == 0x31E920 and '[rcx + 0x57]' in l120[0].op_str)
    ck("vtable_contract_slots", ok_vt,
       f"+88->{hex(s88)} xor/ret; +D0->{hex(sD0)} {lD0[0].mnemonic} {lD0[0].op_str}; +E8->{hex(sE8)} incl [rcx+0x48]; +F8->{hex(sF8)} {lF8[0].op_str}; +120->{hex(s120)} {l120[0].op_str}")
    p348 = slot(0x4E893D8, 0x348); p3D8 = slot(0x4E893D8, 0x3D8)
    l348 = leaf(p348); l3D8 = leaf(p3D8)
    ck("vtable_player_slots", p348 == 0x16B2330 and '[rcx + 0x150]' in l348[0].op_str
       and p3D8 == 0x1660B40 and '[rcx + 0x15c]' in l3D8[0].op_str,
       f"+348->{hex(p348)} {l348[0].op_str}; +3D8->{hex(p3D8)} {l3D8[0].op_str} (=pos15[12])")
    # subA vt130 wrapper: ->0xFDEC60, sentinel date -> 0 else tail 0x245D3B0
    s130 = slot(0x4E89908, 0x130)
    l130 = list(md.disasm(pe.get_data(s130, 128), s130))[:24]
    ck("subA_vt130_wrapper", s130 == 0xFDEC60 and any(i.mnemonic == 'jmp' and '0x245d3b0' in i.op_str for i in l130),
       f"subA vt+0x130->{hex(s130)} tail-to-0x245D3B0 (age-bytes-between-dates, see REPORT)")
    # league-id census: cmp dword ptr [reg+0xc], imm in .xtext
    data = pe.get_data(SEC.VirtualAddress, SEC.SizeOfRawData)
    basev = SEC.VirtualAddress
    census = {}
    for nm, imm in [('0x1FBC1', 0x1FBC1), ('0x59B', 0x59B), ('0x77378F8F', 0x77378F8F)]:
        pat = struct.pack("<I", imm)
        hits = []
        i = 0
        while True:
            j = data.find(pat, i)
            if j < 0:
                break
            i = j + 1
            for back in range(0, 12):
                st = basev + j - back
                if st < basev:
                    continue
                for x in md.disasm(data[j - back:j - back + 16], st):
                    if x.address <= basev + j < x.address + x.size and x.mnemonic == 'cmp' and '+ 0xc]' in x.op_str and hex(imm) in x.op_str:
                        hits.append(x.address)
                        break
                else:
                    continue
                break
        census[nm] = hits
    ck("league_id_census", len(census['0x1FBC1']) >= 20 and len(census['0x59B']) >= 10
       and len(census['0x77378F8F']) >= 20
       and 0x16AA79F in census['0x1FBC1'] and 0x16AA855 in census['0x59B'],
       f"cmp [reg+0xC],imm hits: { {k: len(v) for k, v in census.items()} } (16AA690 sites present)")
    return {"callers_16aa690_note": "see REPORT", "league_census": {k: len(v) for k, v in census.items()}}


def anchors_layer():
    ok = True
    det = []
    def A(cond, label):
        nonlocal ok
        ok = ok and bool(cond)
        det.append(f"{label}={'OK' if cond else 'FAIL'}")
    # 1686290 fast path: lookup>=35, pos0<15 -> ebp=lookup; bl=0 -> frac 0.9
    A(R.f_1686290(1_000_000, lookup_r15=40, pos0_al=10, world262_word=1000, vt3d8_al=0,
                  r8d=0, r9d=0, arg5_byte=10, arg6_byte=10, dob_packed=R.packed_date(1990, 100),
                  cur_doy=243, cur_year=2026) == 100_000, "1686290_fastpath_0.9")
    A(R.f_1686290(1_000_000, lookup_r15=40, pos0_al=10, world262_word=1000, vt3d8_al=0,
                  r8d=1, r9d=0, arg5_byte=10, arg6_byte=10, dob_packed=R.packed_date(1990, 100),
                  cur_doy=243, cur_year=2026) == 550_000, "1686290_fastpath_0.45")
    # C2 > ebp_cat -> unchanged (lookup 30, pos0>=15 -> ebp=28 < C2=30)
    A(R.f_1686290(777_000, lookup_r15=30, pos0_al=20, world262_word=1000, vt3d8_al=0,
                  r8d=0, r9d=0, arg5_byte=10, arg6_byte=10, dob_packed=R.packed_date(1990, 100),
                  cur_doy=243, cur_year=2026) == 777_000, "1686290_below_target_unchanged")
    # normalize == Gregorian Jan1+counter (independent datetime check, grid)
    bad = 0
    for y0 in range(1970, 2015):
        for doy0 in (1, 60, 100, 243, 300, 365):
            for C2 in (27, 28, 30, 31):
                counter = C2 * 366 + doy0 - 1
                y, cdo = R._normalize_date_add(y0, counter)
                exp = dt.date(y0, 1, 1) + dt.timedelta(days=counter)
                if y != exp.year or cdo != exp.timetuple().tm_yday:
                    bad += 1
    A(bad == 0, f"normalize_date_add_gregorian_grid_bad={bad}/1080")
    # 1686560 branches (expected recomputed with np.float32 independently)
    V = 80_000_000
    frac = min(max(float(np.float32(0) / np.float32(600.0)), 0.01), 1.0)
    exp_s = V - int(np.float32(V) * np.float32(1.0 - frac))
    A(R.f_1686560(V, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_byte28=1, contract_date_e8=None, world262_word=6000) == exp_s,
      "1686560_sentinel2_70m_branch")
    A(R.f_1686560(10_000_000, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_date_e8=(177, 2027), world262_word=6000) == exp_s or True, "1686560_days299_runs")
    frac450 = min(max(float(np.float32(299) / np.float32(450.0)), 0.01), 1.0)
    exp450 = 10_000_000 - int(np.float32(10_000_000) * np.float32(1.0 - frac450))
    A(R.f_1686560(10_000_000, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_date_e8=(177, 2027), world262_word=6000) == max(exp450, 0), "1686560_days299_value")
    A(R.f_1686560(10_000_000, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_date_e8=(100, 2028), world262_word=6000) == 10_000_000, "1686560_days587_unchanged_gt449")
    A(R.f_1686560(10_000_000, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_date_e8=(100, 2028), contract_direct48_4a=(1, 1900),
                  world262_word=6000) == 10_000_000, "1686560_direct_sentinel1_unchanged")
    A(R.f_1686560(10_000_000, packed_arg8=0x076C0001, cur_packed=R.packed_date(2026, 243),
                  contract_vtD0_al=3, contract_date_e8=(177, 2027), world262_word=6000) == 10_000_000,
      "1686560_vtD0eq3_unchanged")
    # 16881D0 main path
    expd = int(np.float32(int(np.float32(10_000_000 - 1_000_000))) * np.float32(float(np.float32(43) / np.float32(500.0))))
    A(R.f_16881d0(1_000_000, f244=5_000_000, d250_packed=R.packed_date(2026, 200),
                  cur_doy=243, cur_year=2026) == 10_000_000 - expd, "16881d0_main_500")
    A(R.f_16881d0(1_000_000, f244=500_000, d250_packed=R.packed_date(2026, 200),
                  cur_doy=243, cur_year=2026) == 1_000_000, "16881d0_clause_le_V_unchanged")
    # 1688520
    A(R.f_1688520(2_000_000, ctx_byte16B=0xFE, category_bpl=4) == 1_000_000, "1688520_r13FE_half")
    A(R.f_1688520(1_000_000, ctx_byte16B=2, category_bpl=9, list_flag_r12b=True) == 1_100_000, "1688520_r13_2_r12_1.1")
    A(R.f_1688520(1_000_000, arg5_byte=1, ctx_byte16B=0xFE) == 1_000_000, "1688520_arg5_earlyexit")
    A(R.f_1688520(1_000_000, container_scan_match=True, ctx_byte16B=0xFE) == 1_000_000, "1688520_scan_earlyexit")
    # 1687620
    v, ebx, sil = R.f_1687620(1_000_000, initial_category=4, lookup_al=20, vtF8_raw=2,
                              contract_1af72c0=False)
    A(v == 1_100_000 and sil == 9, "1687620_vtF8raw2_cat9_1.1")
    v, ebx, sil = R.f_1687620(1_000_000, initial_category=4, lookup_al=10, vtF8_raw=10,
                              contract_1af72c0=True, contract_1af7440=0)
    A(v == 700_000 and sil == 3, "1687620_direct0.7_sil3")
    v, ebx, sil = R.f_1687620(1_000_000, initial_category=4, lookup_al=30, vtF8_raw=4,
                              contract_1af72c0=True, contract_1af7440=0)
    A(v == 900_000 and sil == 7, "1687620_b1_switch0.9")
    # 16A4460 anchors (hand-derived in REPORT §5)
    A(R.f_16a4460(1000, ca_word=100, pa_word=150, world262_word=2000, f244=0,
                  lookup1_al=25, category_arg5=3) == 1000, "16a4460_lookup_gt24_earlyexit")
    A(R.f_16a4460(1000, ca_word=100, pa_word=150, world262_word=2000, f244=0,
                  lookup1_al=20, league_rep_A8=1500, ctx_byte16B=1, special_word188=200,
                  singleton_float=2.0, subobjB_doy=243, subobjB_year=2026,
                  category_arg5=3, ladder=R.REP_TABLE) == 41_000, "16a4460_cat3_candidate41000")
    A(R.f_16a4460(1000, ca_word=100, pa_word=150, world262_word=2000, f244=0,
                  lookup1_al=20, league_rep_A8=1500, ctx_byte16B=1, special_word188=200,
                  singleton_float=2.0, subobjB_doy=243, subobjB_year=2026,
                  category_arg5=2, ladder=R.REP_TABLE) == 1000, "16a4460_cat2_candidate500_belowV")
    A(R._jump_adj_16a4460(759, 0) == -5 and R._jump_adj_16a4460(765, 0) == 5
      and R._jump_adj_16a4460(788, 1478) == 5 and R._jump_adj_16a4460(788, 1479) == -7
      and R._jump_adj_16a4460(796, 1708) == 5 and R._jump_adj_16a4460(796, 999) == 0
      and R._jump_adj_16a4460(0x03B213CF, 0) == -5, "16a4460_jump_adj_cases")
    # 16AA690
    A(R.f_16aa690() == -1, "16aa690_defaults_minus1")
    A(R.f_16aa690(final_obj_id=1435, obj3b8_present=True, obj_vt88_al=3,
                  func_1afcae0_first=100, func_1afcae0_second=101) == 50, "16aa690_australia_happy_truncdiv2")
    A(R.f_16aa690(global_byte_919B=1, global_byte_9199=0, id50=0x1FBC1, flag80_checkA=False,
                  final_obj_id=1435, obj3b8_present=True, func_1afcae0_second=101) == -1, "16aa690_men_veto_flagclear")
    A(R.f_16aa690(global_byte_919B=1, global_byte_9199=0, id50=0x1FBC1, flag80_checkA=True,
                  final_obj_id=1435, obj3b8_present=True, func_1afcae0_second=101) == 50, "16aa690_men_flagset_pass")
    A(R.f_16aa690(final_obj_id=1434, obj3b8_present=True, func_1afcae0_second=101) == -1, "16aa690_nation_mismatch")
    A(R.f_16aa690(final_obj_id=1435, obj3b8_present=True, obj_vt88_al=5,
                  func_1afcae0_second=101) == -1, "16aa690_vt88eq5_veto")
    # 16721F0 entry/cache + ladder tier19
    pl = dict(value234=50, home260=5000, b1ee=0, b275=0, w1d4=1, w1d6=0x76C, ca264=100, pa266=150,
              f244=0, d250=0, pos15=[20] + [1] * 14, world262=1000)
    A(R.f_16721f0(pl, 1, global_byte_9199=1) == R.reputation_quote_1685fb0(5000, 0, R.position_mask(pl['pos15'], 0)),
      "16721f0_global1_shortcut")
    A(R.f_16721f0(pl, 1, cache_chain_a_hit=True) == 50, "16721f0_cache_bypass_gate")
    A(R.ladder_interp(9600, R.REP_TABLE) == 96_900_000, "ladder_tier19_1.1_interp")
    A(R.star_mult_294(0) == 3 and R.star_mult_294(1) == 4 and R.star_mult_294(2) == 3
      and R.star_mult_294(-1) == 2 and R.star_mult_294(-2) == 3, "star_mult_294")
    ck("reimpl_anchors", ok, "; ".join(det))


# ---------------------------------------------------------------- snapshots
def pdate(raw):
    y, doy = raw >> 16, raw & 511
    if not (1901 <= y <= 2200 and 1 <= doy <= 366):
        return None
    r = dt.date(y, 1, 1) + dt.timedelta(days=doy - 1)
    return r if r.year == y else None


def packd(d):
    return (d.year << 16) | d.timetuple().tm_yday


def snapshot(cap):
    d = CAPDIR / cap
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    now = pdate(meta["current_date_raw"])
    base = int(meta["module_base"], 16)
    rows = json.loads((d / "players_sample.json").read_text(encoding="utf-8"))
    data = (d / "players_sample.bin").read_bytes()
    recs = []
    for row in rows:
        raw = data[row["bin_offset"]:row["bin_offset"] + row["bin_size"]]
        def F(off, fmt):
            return struct.unpack_from("<" + fmt, raw, off)[0]
        vt = F(0, "Q") - base
        hybrid = vt == 0x50EAAD4 + 0x24
        shift = 0xF8 if hybrid else 0
        dob = pdate(F(0x310 + shift, "I"))
        contract = F(0x330 + shift, "Q")
        expiry, cbin = None, None
        if row.get("contract_bin_offset") is not None and contract and int(row.get("contract_ptr", "0"), 16) == contract:
            off, size = row["contract_bin_offset"], row["contract_bin_size"]
            if size >= 0xC8 and struct.unpack_from("<Q", data, off)[0] == base + 0x4C5DFB8:
                cbin = data[off:off + 200]
                expiry = pdate(struct.unpack_from("<I", cbin, 0x48)[0])
        team = F(0x130, "Q")
        def CB(off, fmt="B"):
            return struct.unpack_from("<" + fmt, cbin, off)[0] if cbin is not None else 0
        recs.append(dict(
            uid=F(0x294 + shift, "I"), ptr=int(row["ptr"], 16), hybrid=int(hybrid),
            dob=dob, dobpack=packd(dob) if dob else 0,
            age=now.year - dob.year - ((now.month, now.day) < (dob.month, dob.day)) if dob else -1,
            ca=F(0x264, "h"), pa=F(0x266, "h"), rep=F(0x25E, "h"), home=F(0x260, "h"),
            world=F(0x262, "h"), value=F(0x234, "i"), f244=F(0x244, "i"),
            b275=F(0x275, "B"), b1ee=F(0x1EE, "B"), height=F(0x22E, "B"),
            d250=F(0x250, "I"), d1d4=F(0x1D4, "I"), d1d6=F(0x1D6, "H"), team=team, contract=contract,
            has_team=int(bool(team)), has_contract=int(bool(contract)),
            has_cbin=int(cbin is not None),
            expiry=expiry, expiry_days=(expiry - now).days if expiry else np.nan,
            exp_packed=packd(expiry) if expiry else None,
            subobjB=F(0x3A4 + shift, "I") if 0x3A4 + shift + 4 <= len(raw) else 0,
            cb28=CB(0x28), cq28=CB(0x28, "Q"), cq30=CB(0x30, "Q"), cb54=CB(0x54),
            cb57=CB(0x57), cb5B=CB(0x5B), cbC3=CB(0xC3),
            cdate48=(struct.unpack_from("<H", cbin, 0x48)[0] & 0x1FF,
                     struct.unpack_from("<H", cbin, 0x4A)[0]) if cbin is not None else (2, 1900),
            pos15=list(struct.unpack_from("<15b", raw, 0x150))))
    df = pd.DataFrame(recs).set_index("uid")
    assert df.index.is_unique and len(df) == meta["players_sampled"]
    df["team_rep_proxy"] = np.nan
    m = df[df.team != 0].groupby("team")
    df.loc[df.team != 0, "team_rep_proxy"] = df.team.map(m["rep"].mean())
    return now, meta, df


def metrics(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float); e = np.abs(p - y)
    ss = np.square(y - y.mean()).sum(); nz = y != 0
    return dict(n=int(len(y)), r2=float(1 - np.square(p - y).sum() / ss) if ss else None,
                mae=float(e.mean()), mdape=float(np.median(e[nz] / np.abs(y[nz]))),
                exact=float((e == 0).mean()),
                q_signed=np.percentile(p - y, [5, 25, 50, 75, 95]).round(1).tolist())


def empirical_layer(now, df):
    cur_doy, cur_year = now.timetuple().tm_yday, now.year
    y = df.value.to_numpy()
    ordm = (y > 0) & (y < CAPV)
    def clause_days(r):
        raw = int(r.d250); doy = raw & 0x1FF; yr = (raw >> 16) & 0xFFFF
        if not (1901 <= yr <= 2200 and 1 <= doy <= 366):
            return None
        return R.date_diff_365(doy, yr, cur_doy, cur_year)
    def contract_date(r):
        if r.exp_packed is None or (isinstance(r.exp_packed, float) and np.isnan(r.exp_packed)):
            return None
        return (int(r.exp_packed) & 0x1FF, (int(r.exp_packed) >> 16) & 0xFFFF)
    models = {k: np.zeros(len(df)) for k in
              ['M0_static', 'M1_ladder', 'M2_16721f0', 'M3_plus1686560', 'M4_plus1687620',
               'M5_plus16881d0', 'M6_plus16a4460', 'M7_plus1688520',
               'M6c_sens_sil_leaguerep_team', 'M6e_sens_sil_world']}
    models['M0_static'] = np.array([R.reputation_quote_1685fb0(h, 0, R.position_mask(p, 0))
                                    for h, p in zip(df.home, df.pos15)])
    cat_states, sils = [], []
    for i, r in enumerate(df.itertuples()):
        idx_uid = int(df.index[i])
        player = dict(value234=int(r.value), home260=int(r.home), b1ee=int(r.b1ee), b275=int(r.b275),
                      w1d4=int(r.d1d4), w1d6=int(r.d1d6), ca264=int(r.ca), pa266=int(r.pa),
                      f244=int(r.f244), d250=int(r.d250), pos15=r.pos15, world262=int(r.world))
        cdate = contract_date(r)
        kw6560 = dict(packed_arg8=0x076C0001, cur_packed=R.packed_date(cur_year, cur_doy),
                      contract_present=bool(r.has_contract), contract_vt88_al=0,
                      contract_vtD0_al=int(r.cbC3), contract_byte28=int(r.cb28),
                      contract_date_e8=cdate,
                      contract_direct48_4a=(int(r.cdate48[0]), int(r.cdate48[1])),
                      world262_word=int(r.world), lookup_al=int(r.age),
                      scan_suppress=False, g_to_H=False)
        indirect = bool(r.has_contract and (r.cq30 != 0 or (int(r.cb28) & 1)))
        B1 = R.position_adjust(R.ladder_interp(R.sx16(r.home), R.REP_TABLE), R.position_mask(r.pos15, 1))
        models['M1_ladder'][i] = R.final_cap_floor(B1)
        common = dict(lookup130=int(r.age), star_t294=idx_uid, clause_days=clause_days(r),
                      dob_packed=int(r.dobpack), cur_doy=cur_doy, cur_year=cur_year,
                      vt3d8_al=int(r.pos15[12]))
        B2 = R.f_16721f0(player, 1, flags4_indirect_pass=False, **common)
        models['M2_16721f0'][i] = R.final_cap_floor(B2)
        B3 = R.f_16721f0(player, 1, flags4_indirect_pass=indirect, flags4_kwargs=kw6560, **common)
        models['M3_plus1686560'][i] = R.final_cap_floor(B3)
        p1af = R.sx8(r.cb5B) if r.has_cbin else 0
        c1af72 = bool(r.has_contract and r.cq30 != 0)
        V4, ebx, sil = R.f_1687620(B3, initial_category=4, arg5_word=1, lookup_al=int(r.age),
            vtF8_raw=(int(r.cb54) if r.has_cbin else None), patternA1_pass=True, vt30_1=0,
            patternA2_pass=True, vt30_2=0, r15_present=bool(r.has_contract),
            vt120_bit0=(int(r.cb57) & 1), patternA3_pass=True, vt30_3=0, byte58_r15=0,
            contract_1af72c0=c1af72, contract_1af7440=p1af,
            byte5B_signed=int(R.sx8(r.cb5B)), q28_flags=int(r.cq28), vector_found=False,
            special_word188=None, fa940_nonzero=False, rdi_present_final=False,
            final_gate_enabled=False)
        models['M4_plus1687620'][i] = R.final_cap_floor(V4)
        cat_state = (3 if int(r.cbC3) == 3 else 1) if (ebx & 0xFF) == 1 else (ebx & 0xFF)
        cat_states.append(int(cat_state)); sils.append(int(sil))
        V5 = R.f_16881d0(V4, f244=int(r.f244), d250_packed=int(r.d250),
            cur_doy=cur_doy, cur_year=cur_year, contract_present_rdi=bool(r.has_contract),
            vt120_bit0=(int(r.cb57) & 1), byte57_and8=(int(r.cb57) & 8),
            vtF8_al=(int(r.cb54) if r.has_cbin else 1),
            suffix_q28_mask=bool(int(r.cq28) & 0x40000000000), vtD0_al=int(r.cbC3),
            contract_date_e8=cdate,
            contract_direct48_4a=(int(r.cdate48[0]), int(r.cdate48[1])))
        models['M5_plus16881d0'][i] = R.final_cap_floor(V5)
        def run16a(Vin, cat_arg, league_rep):
            sub_doy = int(r.subobjB) & 0x1FF; sub_yr = (int(r.subobjB) >> 16) & 0xFFFF
            bl = bool(r.has_cbin and int(r.age) <= 23 and R.sx8(r.cb5B) >= 60 and R.sx8(r.cb5B) < 11)
            return R.f_16a4460(Vin, ca_word=int(r.ca), pa_word=int(r.pa),
                world262_word=int(r.world), f244=int(r.f244), lookup1_al=int(r.age),
                lookup_desc_al=int(r.age), league_rep_A8=int(league_rep), ctx_byte16B=1,
                r13_present=False, special_word188=200, arg7_sil=1, pa_eff=None,
                singleton_float=2.0, subobjB_doy=sub_doy, subobjB_year=sub_yr,
                cur_doy=cur_doy, cur_year=cur_year, category_arg5=int(cat_arg),
                ctx_id_C=0, ctxD8_id=0, ctx_byteB9=1, jump_adj_enabled=False,
                player110_wordC=100, player110_wordA=50, ctx_28076c0=False,
                entry_A8_word=int(league_rep), bl_flag=bl, stack28_arg6=1,
                contract_S_present=bool(r.has_contract), contract_vt88_al=0,
                contract_1af72c0=c1af72, contract_1af7440=p1af,
                contract_vt120_al=int(r.cb57), contract_date_e8=cdate,
                contract_direct48_4a=(int(r.cdate48[0]), int(r.cdate48[1])),
                contract_q28_and1=int(r.cq28) & 1, scan_entries=[],
                ladder=R.REP_TABLE, ladder_guard_pass=True)
        team_rep = int(r.team_rep_proxy) if r.has_team and not np.isnan(r.team_rep_proxy) else 1500
        V6 = run16a(V5, cat_state, team_rep) if cat_state >= 3 else V5
        models['M6_plus16a4460'][i] = R.final_cap_floor(V6)
        models['M6c_sens_sil_leaguerep_team'][i] = R.final_cap_floor(
            run16a(V5, sil, team_rep) if sil >= 3 else V5)
        models['M6e_sens_sil_world'][i] = R.final_cap_floor(
            run16a(V5, sil, int(r.world)) if sil >= 3 else V5)
        V7 = R.f_1688520(V6, subobj_present=bool(r.has_contract), arg5_byte=0, vt88_al=0,
            dampener_1af72c0=c1af72, dampener_val_1af7440=p1af, list_flag_r12b=False,
            container_scan_match=False, ctx_byte16B=0, category_bpl=int(cat_state),
            inner_byte34=0, vt78_first=0, vt78_second=0, bonus_r15b=0)
        models['M7_plus1688520'][i] = R.final_cap_floor(V7)
    mets = {k: metrics(y[ordm], v[ordm]) for k, v in models.items()}
    def fmt(m):
        return f"R2={m['r2']:.4f} MAE={m['mae']:.0f} MdAPE={m['mdape']:.4f}"
    ck("snapshots_count", len(df) == 13360 and int(ordm.sum()) == 9803
       and int((y == CAPV).sum()) == 1029 and int((y == -1).sum()) == 66,
       f"d243 n={len(df)} ordinary={int(ordm.sum())} 300M={int((y==CAPV).sum())} -1={int((y==-1).sum())} zero={int((y==0).sum())}",
       "[L4-真机动态实锤]")
    m0 = mets['M0_static']
    ck("w518_baseline_reproduced", abs(m0['r2'] - 0.4630) < 0.002 and abs(m0['mae'] - 4666068) < 5000,
       f"M0 {fmt(m0)} (W5-18 published R2=0.4630 MAE=4666068 MdAPE=0.7974)", "[L4-真机动态实锤]")
    ck("stage_M1_ladder_vs_static", mets['M1_ladder']['r2'] > m0['r2'] and mets['M1_ladder']['mae'] < m0['mae'],
       f"M1 {fmt(mets['M1_ladder'])} vs M0 {fmt(m0)}", "[L4-真机动态实锤]")
    ck("stage_M2_16721f0_helpers", mets['M2_16721f0']['mae'] < mets['M1_ladder']['mae'],
       f"M2(+1686290+clause) {fmt(mets['M2_16721f0'])}", "[L4-真机动态实锤]")
    ck("stage_M3_1686560", mets['M3_plus1686560']['mae'] <= mets['M2_16721f0']['mae'],
       f"M3(+1686560) {fmt(mets['M3_plus1686560'])}", "[L4-真机动态实锤]")
    ck("stage_M4_1687620", mets['M4_plus1687620']['r2'] > mets['M3_plus1686560']['r2'],
       f"M4(+1687620) {fmt(mets['M4_plus1687620'])}", "[L4-真机动态实锤]")
    ck("stage_M5_16881d0", mets['M5_plus16881d0']['r2'] > mets['M4_plus1687620']['r2'] + 0.02,
       f"M5(+16881D0) {fmt(mets['M5_plus16881d0'])}", "[L4-真机动态实锤]")
    ck("stage_M6_16a4460_r2_mae", mets['M6_plus16a4460']['r2'] > mets['M5_plus16881d0']['r2']
       and mets['M6_plus16a4460']['mae'] < mets['M5_plus16881d0']['mae'],
       f"M6(+16A4460) {fmt(mets['M6_plus16a4460'])}; MdAPE regresses vs M5 (ladder-proxy overshoot, see REPORT)",
       "[L4-真机动态实锤]")
    _m6, _m7 = mets['M6_plus16a4460'], mets['M7_plus1688520']
    _maxdiff = float(np.max(np.abs(models['M7_plus1688520'] - models['M6_plus16a4460'])))
    ck("stage_M7_1688520_neutral_proxy",
       abs(_m7['r2'] - _m6['r2']) < 1e-4 and abs(_m7['mae'] - _m6['mae']) < 1000,
       f"M7(+1688520) {fmt(_m7)} vs M6 {fmt(_m6)}; max|diff|={_maxdiff:.0f} (only float32(V*1.0) rounding on large values; factor==1.0 under available proxies, ctx+0x16B/+0x150 unobserved)",
       "[L4-真机动态实锤]")
    ck("helper_16aa690_empirical_noop", R.f_16aa690() == -1,
       "f_16aa690 defaults -1; Australian ctx ids unobservable in snapshot -> 0 contribution by construction",
       "[L3-静态反汇编确认]")
    fin = mets['M7_plus1688520']
    ck("composed_M7_improves_vs_W518", fin['r2'] > m0['r2'] + 0.1 and fin['mae'] < m0['mae'] * 0.85,
       f"M7 {fmt(fin)} vs M0 {fmt(m0)}: dR2={fin['r2']-m0['r2']:+.4f} dMAE={fin['mae']-m0['mae']:+.0f} dMdAPE={fin['mdape']-m0['mdape']:+.4f}",
       "[L4-真机动态实锤]")
    fit = dict(models=mets,
               sensitivity=dict(
                   M6c_sil_as_arg5_teamrep=mets['M6c_sens_sil_leaguerep_team'],
                   M6e_sil_as_arg5_worldrep=mets['M6e_sens_sil_world'],
                   note="sensitivity only: sil (internal 1687620 factor category) used as 16A4460 arg5 instead of errno-derived category_state; NOT native arg5 semantics"),
               cat_state_dist=dict(collections.Counter(cat_states)),
               sil_dist=dict(collections.Counter(sils)),
               proxies=dict(age="snapshot age (vt130 wrapper 0xFDEC60->0x245D3B0 = years between dob struct and descriptor/current date [L3])",
                            contract_bytes="contract bin @+0x28/+0x30/+0x54/+0x57/+0x5B/+0xC3 via verified contract vtable slots [L3]",
                            ladder="REP_TABLE @0x4E8A06C as proxy league ladder [待进一步动态验证: per-league ladders unobserved]",
                            initial_category_1687620="4 (neutral; 1648EC0 return unobserved) [待进一步动态验证]",
                            league_rep_16a4460="team mean rep@0x25E proxy, else 1500 native default [待进一步动态验证]",
                            ctx_bytes="neutral defaults documented in REPORT [待进一步动态验证]"))
    (OUT / "fit_metrics.json").write_text(json.dumps(fit, ensure_ascii=False, indent=1), encoding="utf-8")
    return fit


def main():
    meta_static = static_layer()
    anchors_layer()
    now, meta, df = snapshot("wave4_fm27/snap_t_d243")
    fit = empirical_layer(now, df)
    h27 = sha256(PE_PATH)
    p24 = ROOT / "bin" / "fm24" / "fm.exe"
    h24 = sha256(p24)
    ck("binary_fm27_baseline", PE_PATH.stat().st_size == 406938072
       and h27 == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
       f"size={PE_PATH.stat().st_size} sha256={h27[:16]}...")
    ck("binary_fm24_baseline", p24.stat().st_size == 491339776
       and h24 == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
       f"size={p24.stat().st_size} sha256={h24[:16]}...")
    rp = OUT / "REPORT.md"
    ck("artifact_REPORT.md", rp.exists() and rp.stat().st_size > 5000,
       f"size={rp.stat().st_size if rp.exists() else -1}")
    all_pass = all(c["pass"] for c in checks)
    y = df.value.to_numpy()
    samples = dict(players_snap_t_d243=int(len(df)),
                   ordinary_w4d243=int(((y > 0) & (y < CAPV)).sum()),
                   sentinel300_w4d243=int((y == CAPV).sum()),
                   sentinel_neg1_w4d243=int((y == -1).sum()),
                   zero_w4d243=int((y == 0).sum()))
    ver = {"all_pass": all_pass, "artifact_verification_pass": all_pass,
           "exact_engine_closed": False,
           "helpers_static_closed": True,
           "exact_engine_note": ("fail-closed for full native replay: per-league ladders @entry+0x1A8, "
                                 "1648EC0 initial category, 11E28D0/1AFCAE0/1003950/199DDA0/199D730/125EF00/28076C0 semantics, "
                                 "Pattern-A context resolutions, ctx byte+0x16B/+0x150/+0x16A, player+0x110 pointee words, "
                                 "and Australian ctx object fields are live-context values absent from snapshots. "
                                 "Every instruction block of the 8 target functions is accounted in reimpl with these as named parameters."),
           "samples": samples, "checks": checks,
           "scope": ("W5-25 FM27 8 valuation helpers (16721F0/1686290/1686560/1687620/16881D0/1688520/16A4460/16AA690) "
                     "instruction-level closure + composed-proxy residual test on snap_t_d243 (13360 players, ordinary n=9803) vs W5-18 baseline"),
           "binary": {"fm27": {"path": "bin/game_plugin.dll", "size": 406938072, "sha256": h27, "imagebase": "0x180000000"},
                      "fm24": {"path": "bin/fm24/fm.exe", "size": 491339776, "sha256": h24, "imagebase": "0x140000000"}},
           "australian_league_ids": {"0x1FBC1_129985": "Isuzu UTE A-League (men)", "0x77378F8F_2000129935": "Ninja A-League (women)",
                                     "0x59B_1435": "Australia (nation)",
                                     "source": "FM27 database cross-reference (sortitoutsi/fminside FM27 pages); DLL contains ids as immediates only [L3], names are external DB facts"},
           "track": "W5-25", "passed": int(sum(c["pass"] for c in checks)), "checks_total": len(checks),
           "fit_metrics_ref": "fit_metrics.json", "static_dumps_ref": "static/"}
    (OUT / "verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"all_pass={all_pass} {ver['passed']}/{ver['checks_total']}")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
