#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""W5-18 verify: independent recomputation from PE bytes + raw captures (py -3.14).
Writes verification.json (+ static/*.asm, fit_metrics.json) in this dir.
Does not trust reimpl constants: every table is re-derived from bin/game_plugin.dll.
"""
from __future__ import annotations
import bisect, collections, datetime as dt, hashlib, json, re, struct
from pathlib import Path

import capstone as cs
import numpy as np
import pandas as pd
import pefile

import reimpl_valuation_0x166e970 as R

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAPDIR = ROOT / "captures"
CAPV = 300_000_000
checks = []


def ck(name, ok, detail, ev="[L3-静态反汇编确认]"):
    checks.append({"name": name, "pass": bool(ok), "detail": str(detail)[:600], "evidence": ev})


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- PE layer
PE_PATH = ROOT / "bin" / "game_plugin.dll"
pe = pefile.PE(str(PE_PATH), fast_load=True)
IB = pe.OPTIONAL_HEADER.ImageBase
SEC = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".xtext")
_directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
ENTRIES = sorted(struct.iter_unpack("<III", pe.get_data(_directory.VirtualAddress, _directory.Size)))
STARTS = [e[0] for e in ENTRIES]
md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)


def bounds(a):
    i = bisect.bisect_right(STARTS, a) - 1
    return ENTRIES[i][0], ENTRIES[i][1]


def disasm_range(lo, hi):
    return list(md.disasm(pe.get_data(lo, hi - lo), lo))


def disasm_at(a):
    lo, hi = bounds(a)
    return disasm_range(lo, hi), lo, hi


def rip_target(ins):
    m = re.search(r"rip \+ (0x[0-9a-f]+)", ins.op_str)
    if m:
        return ins.address + ins.size + int(m.group(1), 16)
    m = re.search(r"rip - (0x[0-9a-f]+)", ins.op_str)
    if m:
        return ins.address + ins.size - int(m.group(1), 16)
    return None


FUNCS = {'166E970': 0x166e970, '16721F0': 0x16721f0, '1685FB0': 0x1685fb0,
         '110720': 0x110720, '16AA690': 0x16aa690, '1687620': 0x1687620,
         '1688520': 0x1688520, '16881D0': 0x16881d0, '1686290': 0x1686290,
         '1686560': 0x1686560, '16A4460': 0x16a4460}


def static_layer():
    # bounds
    expect = {'166E970': (0x166E970, 0x16721ED), '16721F0': (0x16721F0, 0x1672F4E),
              '1685FB0': (0x1685FB0, 0x168628F), '110720': (0x110720, 0x110B0B),
              '16AA690': (0x16AA690, 0x16AA8C4), '1687620': (0x1687620, 0x16880B9),
              '1688520': (0x1688520, 0x16889FA), '16881D0': (0x16881D0, 0x1688511),
              '1686290': (0x1686290, 0x168655F), '1686560': (0x1686560, 0x1686A4D),
              '16A4460': (0x16A4460, 0x16A51A6)}
    got = {k: bounds(v) for k, v in FUNCS.items()}
    ck("function_bounds", got == expect, "; ".join(f"{k}={hex(v[0])}..{hex(v[1])}" for k, v in sorted(got.items())))
    # asm dumps
    sdir = OUT / "static"
    sdir.mkdir(exist_ok=True)
    ins_all = {}
    for name, a in FUNCS.items():
        ins, lo, hi = disasm_at(a)
        ins_all.update({i.address: i for i in ins})
        with open(sdir / f"{name}.asm", "w", encoding="utf-8") as f:
            f.write(f"; FM27 {name} {lo:#x}..{hi:#x} exclusive (RVA)\n")
            for i in ins:
                f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    raw = disasm_range(0x16880C0, 0x16881D0)
    ins_all.update({i.address: i for i in raw})
    with open(sdir / "16880C0_raw.asm", "w", encoding="utf-8") as f:
        f.write("; FM27 16880C0..16881D0 raw sweep (entry not in .pdata starts)\n")
        for i in raw:
            f.write(f"{i.address:08x}  {i.bytes.hex():<24} {i.mnemonic:<8} {i.op_str}\n")
    ck("artifact_static_dumps", all((sdir / f"{n}.asm").stat().st_size > 1000 for n in list(FUNCS) + ["16880C0_raw"]),
       f"static/*.asm files={len(list(sdir.glob('*.asm')))}")
    # REP table from bytes
    rep = struct.unpack("<21i", pe.get_data(0x4E8A06C, 84))
    ck("rep_table_bytes", rep == R.REP_TABLE, f"@0x4E8A06C first={rep[0]} last={rep[-1]} n=21")
    # float stages re-derived
    derived = []
    for name, a in FUNCS.items():
        lo, hi = bounds(a)
        for ins in disasm_range(lo, hi):
            if ins.mnemonic in ('mulss', 'mulsd', 'divss', 'divsd', 'movss', 'movsd',
                                'addss', 'subss', 'addsd', 'subsd', 'maxss', 'minss', 'maxsd', 'minsd') and 'rip' in ins.op_str:
                t = rip_target(ins)
                if 'sd' in ins.mnemonic and 'ss' not in ins.mnemonic:
                    v = struct.unpack("<d", pe.get_data(t, 8))[0]
                else:
                    v = struct.unpack("<f", pe.get_data(t, 4))[0]
                derived.append((name, ins.address, ins.mnemonic, t, v))
    for ins in raw:
        if ins.mnemonic in ('mulss', 'mulsd', 'divss', 'divsd', 'movss', 'movsd',
                            'addss', 'subss', 'addsd', 'subsd', 'maxss', 'minss', 'maxsd', 'minsd') and 'rip' in ins.op_str:
            t = rip_target(ins)
            if 'sd' in ins.mnemonic and 'ss' not in ins.mnemonic:
                v = struct.unpack("<d", pe.get_data(t, 8))[0]
            else:
                v = struct.unpack("<f", pe.get_data(t, 4))[0]
            derived.append(('16880C0', ins.address, ins.mnemonic, t, v))
    mine = sorted(derived)
    theirs = sorted(R.FLOAT_STAGES)
    ck("float_stages_match", mine == theirs and len(mine) == 142,
       f"rederived={len(mine)} reimpl={len(theirs)} unique_values={len(R.FLOAT_UNIQUE_VALUES)}")
    # diag anchors
    eng = [i for i in ins_all.values() if 0x166E970 <= i.address < 0x16721ED]
    okd = True
    for code, addr in R.DIAG_EVENTS:
        i = ins_all.get(addr)
        if i is None:
            okd = False
            continue
        m = re.search(r"0x([0-9a-f]+)$", i.op_str.strip())
        imm_ok = (str(code) in i.op_str or hex(code) in i.op_str
                  or (m is not None and int(m.group(1), 16) & 0xFFFFFFFF == code))  # movabs packs {code, value}
        if not imm_ok:
            okd = False
    ck("diag_events_match", okd, f"events={len(R.DIAG_EVENTS)} codes={sorted(set(c for c, _ in R.DIAG_EVENTS))}")
    # player reads
    okp = all((ins_all.get(rva) is not None and expr in ins_all[rva].op_str) for rva, _, _, _, expr in R.PLAYER_READS)
    ck("player_reads_match", okp, f"anchors={len(R.PLAYER_READS)}")
    # 300M immediates census in engine
    refs300 = [i for i in eng if '11e1a300' in i.op_str]
    ck("sentinel_300m_imm_census", len(refs300) == 20,
       f"refs={len(refs300)} addrs={[hex(i.address) for i in refs300][:6]}...")
    # -1 never returned by engine: no mov reg,0xffffffff
    bad = [i for i in eng if i.mnemonic in ('mov', 'movabs') and '0xffffffff' in i.op_str
           and not i.op_str.startswith('dword ptr [rsp')]
    ck("sentinel_minus1_absent_in_engine", len(bad) == 0, f"reg=-1 movs={len(bad)} (all -1 imms are [rsp] diag out-params)")
    # -1 writer byte patterns (caller/constructor sites)
    w = {hex(a): pe.get_data(a, n).hex() for a, n in
         [(0xEE72E6, 10), (0x18D9733, 11), (0x316B7DA, 10)]}
    expw = {'0xee72e6': 'c78534020000ffffffff', '0x18d9733': '41c78634020000ffffffff',
            '0x316b7da': 'c78634020000ffffffff'}
    ck("sentinel_minus1_writer_bytes", w == expw, str(w))
    # caller census for 0x166E970 in .xtext (E8 rel32)
    data = pe.get_data(SEC.VirtualAddress, SEC.SizeOfRawData)
    base = SEC.VirtualAddress
    arr = np.frombuffer(data, dtype=np.uint8)
    cand = np.where(arr[:-5] == 0xE8)[0]
    callers = []
    for off in cand.tolist():
        rel = struct.unpack_from("<i", data, off + 1)[0]
        if base + off + 5 + rel == 0x166E970:
            callers.append(base + off)
    r8neg = 0
    for c in callers:
        lo, hi = bounds(c)
        ins = disasm_range(lo, hi)
        idx = next((k for k, i in enumerate(ins) if i.address == c), 0)
        win = " ".join(i.mnemonic + " " + i.op_str for i in ins[max(0, idx - 16):idx])
        if 'r8d, 0xffffffff' in win:
            r8neg += 1
    ck("caller_census_114", len(callers) == 114 and r8neg == 101,
       f"total={len(callers)} r8d=-1-in-window={r8neg}", "[L3-静态反汇编确认]")
    # descriptors + vtable slots from binary bytes
    d1 = struct.unpack_from("<ii", pe.get_data(0x4E893BC, 16), 4)
    d2 = struct.unpack_from("<ii", pe.get_data(0x50EAAD4, 16), 4)
    ck("descriptor_offsets", d1 == (640, 680) and d2 == (888, 928), f"normal={d1} hybrid={d2}")
    slot348 = struct.unpack("<Q", pe.get_data(0x4E893D8 + 0x348, 8))[0] - IB
    leaf = list(md.disasm(pe.get_data(slot348, 16), slot348))
    leaf_ok = slot348 == 0x16B2330 and leaf and leaf[0].mnemonic == 'movzx' and '[rcx + 0x150]' in leaf[0].op_str
    ck("vtable_pos0_getter", leaf_ok, f"vt+0x348 -> {hex(slot348)}: {leaf[0].mnemonic} {leaf[0].op_str}")
    slot130 = struct.unpack("<Q", pe.get_data(0x4E89908 + 0x130, 8))[0] - IB
    ck("subobjA_lookup_slot", slot130 == 0xFDEC60, f"subobjA vt 0x4E89908 +0x130 -> {hex(slot130)}")
    # lookup descriptor bytes
    desc = pe.get_data(0x4C58BBC, 4)
    ck("lookup_descriptor", desc == struct.pack("<I", 0x076C0001), f"@0x4C58BBC dword={hex(struct.unpack('<I', desc)[0])}")
    # reimpl anchor values (W4-verified edges + new mode/sentinel cases)
    anchors = (R.reputation_quote_1685fb0(5000, 0, 0x800) == 300000
               and R.reputation_quote_1685fb0(5001, 0, 0x800) == 400200
               and R.position_mask([20] * 15, 0) == 1
               and R.position_mask([1, 1, 20] + [1] * 12, 1) == 8
               and R.position_mask([1, 1, 15, 20] + [1] * 11, 1) == 16
               and R.final_cap_floor(999) == 0 and R.final_cap_floor(1000) == 1000
               and R.expiry_days_static(2, 1900, 243, 2026) == 0
               and R.expiry_days_static(1, 1900, 243, 2026) == 1825
               and R.sentinel_300m_direct(0, 21, 15, 2)
               and not R.sentinel_300m_direct(0x20, 21, 15, 2)
               and not R.sentinel_300m_direct(0, 20, 15, 2))
    ck("reimpl_anchor_values", anchors, "quote/mask/cap/expiry/sentinel300 edge cases")
    return {"callers_total": len(callers), "callers_r8neg": r8neg,
            "float_unique": R.FLOAT_UNIQUE_VALUES, "diag_codes": sorted(set(c for c, _ in R.DIAG_EVENTS))}


# ---------------------------------------------------------------- snapshots
def pdate(raw):
    y, doy = raw >> 16, raw & 511
    if not (1901 <= y <= 2200 and 1 <= doy <= 366):
        return None
    r = dt.date(y, 1, 1) + dt.timedelta(days=doy - 1)
    return r if r.year == y else None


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
        hybrid = vt == 0x50EAAD4 + 0x24  # 0x50eaaf8
        shift = 0xF8 if hybrid else 0
        dob = pdate(F(0x310 + shift, "I"))
        contract = F(0x330 + shift, "Q")
        expiry, wage = None, np.nan
        if row.get("contract_bin_offset") is not None and contract and int(row.get("contract_ptr", "0"), 16) == contract:
            off, size = row["contract_bin_offset"], row["contract_bin_size"]
            if size >= 0x4C and struct.unpack_from("<Q", data, off)[0] == base + 0x4C5DFB8:
                expiry = pdate(struct.unpack_from("<I", data, off + 0x48)[0])
                wage = struct.unpack_from("<i", data, off + 0x20)[0]
        team = F(0x130, "Q")
        pos15 = list(struct.unpack_from("<15b", raw, 0x150))
        recs.append(dict(uid=F(0x294 + shift, "I"), ptr=int(row["ptr"], 16), hybrid=int(hybrid),
                         dob=dob.toordinal() if dob else 0,
                         age=now.year - dob.year - ((now.month, now.day) < (dob.month, dob.day)) if dob else -1,
                         ca=F(0x264, "h"), pa=F(0x266, "h"), rep=F(0x25E, "h"), home=F(0x260, "h"),
                         world=F(0x262, "h"), value=F(0x234, "i"), f244=F(0x244, "i"),
                         b275=F(0x275, "B"), b1ee=F(0x1EE, "B"), height=F(0x22E, "B"),
                         d250=F(0x250, "I"), d1d4=F(0x1D4, "I"), team=team, contract=contract,
                         has_team=int(bool(team)), has_contract=int(bool(contract)),
                         expiry=expiry.toordinal() if expiry else np.nan,
                         expiry_days=(expiry - now).days if expiry else np.nan,
                         wage=wage, pos0=pos15[0], pos15=pos15))
    df = pd.DataFrame(recs).set_index("uid")
    assert df.index.is_unique and len(df) == meta["players_sampled"]
    df["team_rep_proxy"] = np.nan
    df["team_ca_proxy"] = np.nan
    df["team_n"] = 0
    m = df[df.team != 0].groupby("team")
    df.loc[df.team != 0, "team_rep_proxy"] = df.team.map(m["rep"].mean())
    df.loc[df.team != 0, "team_ca_proxy"] = df.team.map(m["ca"].mean())
    df.loc[df.team != 0, "team_n"] = df.team.map(m["ca"].size())
    df["f244_pos"] = np.clip(df.f244, -1, None)
    df["f244_log"] = np.log1p(np.clip(df.f244, 0, None))
    df["d250sent"] = (df.d250 == 0x076C0001).astype(int)
    df["mask0"] = [R.position_mask(p, 0) for p in df.pos15]
    df["mask1"] = [R.position_mask(p, 1) for p in df.pos15]
    df["pa_ca"] = df.pa - df.ca
    df["wage"] = df.wage.fillna(-1)
    df["static_quote"] = [R.reputation_quote_1685fb0(h, 0, mk) for h, mk in zip(df.home, df.mask0)]
    return now, meta, df


def metrics(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    e = np.abs(p - y)
    ss = np.square(y - y.mean()).sum()
    nz = y != 0
    return dict(n=int(len(y)), r2=float(1 - np.square(p - y).sum() / ss) if ss else None,
                mae=float(e.mean()),
                mdape=float(np.median(e[nz] / np.abs(y[nz]))) if nz.any() else None,
                exact=float((e == 0).mean()),
                q_signed=np.percentile(p - y, [5, 25, 50, 75, 95]).round(1).tolist(),
                q_abs=np.percentile(e, [50, 75, 90, 95, 99]).round(1).tolist())


def state_of(v):
    return np.select([v == -1, v == 0, v == CAPV], ["-1", "0", "300M"], default="ordinary")


def interval(a_df, b_df, days, exclude_ptrs):
    common = a_df.index.intersection(b_df.index)
    a, b = a_df.loc[common], b_df.loc[common]
    same = (a.ptr == b.ptr) & (a.dob == b.dob) & (a.hybrid == b.hybrid)
    keep = same & ~a.ptr.isin(exclude_ptrs)
    a, b = a[keep], b[keep]
    dv = (b.value - a.value).to_numpy()
    cohorts = {
        "all": (np.ones(len(a), bool), 0),
        "ca_up": ((b.ca > a.ca).to_numpy(), +1), "ca_down": ((b.ca < a.ca).to_numpy(), -1),
        "ca_same": ((b.ca == a.ca).to_numpy(), 0),
        "birthday": ((b.age > a.age).to_numpy(), -1), "same_age": ((b.age == a.age).to_numpy(), 0),
        "rep_up": ((b.rep > a.rep).to_numpy(), 0), "rep_down": ((b.rep < a.rep).to_numpy(), 0),
        "team_changed": ((a.team != b.team).to_numpy(), 0),
        "contract_changed": ((a.contract != b.contract).to_numpy(), 0),
        "expiry_extended": ((b.expiry > a.expiry).to_numpy(), +1),
        "expiry_shortened": ((b.expiry < a.expiry).to_numpy(), -1),
        "expiry_le365_start": (a.expiry_days.between(0, 365).to_numpy(), -1),
        "expiry_366_730": (a.expiry_days.between(366, 730).to_numpy(), 0),
        "expiry_gt730": ((a.expiry_days > 730).to_numpy(), 0),
        "baseline_constant": (((a.ca == b.ca) & (a.rep == b.rep) & (a.home == b.home)
                                & (a.world == b.world) & (a.age == b.age) & (a.contract == b.contract)
                                & (a.team == b.team) & (a.expiry == b.expiry)).to_numpy(), 0),
    }
    out = {}
    for name, (mask, expected) in cohorts.items():
        d = dv[mask]
        ch = d[d != 0]
        agree = None
        if expected != 0 and len(ch):
            agree = float((np.sign(ch) == expected).mean())
        out[name] = dict(n=int(len(d)), changed=int(len(ch)), up=int((d > 0).sum()),
                         down=int((d < 0).sum()),
                         median_delta=float(np.median(d)) if len(d) else None,
                         median_abs_change=float(np.median(np.abs(ch))) if len(ch) else None,
                         expected_sign=expected, agree_frac=agree,
                         up_frac_changed=float((ch > 0).mean()) if len(ch) else None)
    ch = dv[dv != 0]
    steps = np.percentile(np.abs(ch), [50, 75, 90, 95, 99]).round(1).tolist() if len(ch) else []
    trans = dict(collections.Counter(zip(state_of(a.value.to_numpy()), state_of(b.value.to_numpy()))))
    trans = {f"{k[0]}->{k[1]}": v for k, v in sorted(trans.items())}
    return dict(days=days, matched=int(keep.sum()), cohorts=out, transitions=trans,
                step_abs_quantiles=dict(zip(["p50", "p75", "p90", "p95", "p99"], steps)))


def empirical_layer(snaps, meta_static):
    w2t0, w2t1, w2t30 = snaps["clean_snap_t0"][2], snaps["clean_snap_t1"][2], snaps["clean_snap_t30"][2]
    w4t0, w4h, w4d = snaps["snap_t0"][2], snaps["snap_t_hook10"][2], snaps["snap_t_d243"][2]
    pert = {int(r["ptr"], 16) for r in json.loads((CAPDIR / "wave2_dynamic" / "perturbations_clean_results.json").read_text())}
    intervals = {
        "W2_8d_t0_t1": interval(w2t0, w2t1, (snaps["clean_snap_t1"][0] - snaps["clean_snap_t0"][0]).days, pert),
        "W2_46d_t0_t30": interval(w2t0, w2t30, (snaps["clean_snap_t30"][0] - snaps["clean_snap_t0"][0]).days, pert),
        "W4_16d_t0_hook10": interval(w4t0, w4h, (snaps["snap_t_hook10"][0] - snaps["snap_t0"][0]).days, set()),
        "W4_33d_t0_d243": interval(w4t0, w4d, (snaps["snap_t_d243"][0] - snaps["snap_t0"][0]).days, set()),
    }
    ck("intervals_recomputed",
       intervals["W4_33d_t0_d243"]["cohorts"]["all"]["changed"] == 6933
       and intervals["W2_46d_t0_t30"]["cohorts"]["all"]["changed"] == 7362
       and intervals["W2_8d_t0_t1"]["cohorts"]["all"]["changed"] == 5601,
       "; ".join(f"{k} changed={v['cohorts']['all']['changed']} up={v['cohorts']['all']['up']} down={v['cohorts']['all']['down']}" for k, v in intervals.items()),
       "[L4-真机动态实锤]")
    # cross-section metrics at W4 d243 (ordinary)
    y = w4d.value.to_numpy()
    ordm = (y > 0) & (y < CAPV)
    m_static0 = metrics(y[ordm], w4d.static_quote.to_numpy()[ordm])
    sq1 = np.array([R.reputation_quote_1685fb0(h, 0, mk) for h, mk in zip(w4d.home, w4d.mask1)])
    m_static1 = metrics(y[ordm], sq1[ordm])
    pred = R.train_empirical_log_gbm(w2t30, w4d)
    m_gbm = metrics(y[ordm], pred[ordm])
    idx = w4t0.index.intersection(w4d.index)
    m_persist = metrics(w4d.loc[idx].value.to_numpy(), w4t0.loc[idx].value.to_numpy())
    ord_idx = idx[(w4d.loc[idx].value > 0) & (w4d.loc[idx].value < CAPV)]
    m_persist_ord = metrics(w4d.loc[ord_idx].value.to_numpy(), w4t0.loc[ord_idx].value.to_numpy())
    ck("static_quote_metrics", 0.3 < m_static0["r2"] < 0.6 and m_static0["mdape"] > 0.5,
       f"1685FB0 DL0 mask0 ordinary test R2={m_static0['r2']:.4f} MAE={m_static0['mae']:.0f} MdAPE={m_static0['mdape']:.4f} exact={m_static0['exact']:.6f}", "[L4-真机动态实锤]")
    ck("empirical_gbm_metrics", m_gbm["r2"] > 0.8 and m_gbm["mdape"] < 0.4,
       f"logGBM(train W2t30->test W4d243) R2={m_gbm['r2']:.4f} MAE={m_gbm['mae']:.0f} MdAPE={m_gbm['mdape']:.4f}", "[L4-真机动态实锤]")
    ck("persistence_baseline", m_persist["r2"] > 0.8,
       f"hold t0->d243 all R2={m_persist['r2']:.4f} MAE={m_persist['mae']:.0f}; ordinary R2={m_persist_ord['r2']:.4f}", "[L4-真机动态实锤]")
    # ratio diagnostics y/static
    df = w4d[ordm].copy()
    df["ratio"] = df.value / np.maximum(df.static_quote, 1)
    by_age = df.groupby(pd.cut(df.age, [14, 17, 20, 23, 26, 29, 60]))["ratio"].median()
    by_exp = df.groupby(pd.cut(df.expiry_days, [-1, 0, 180, 365, 730, 10**9]))["ratio"].median()
    ck("ratio_age_expiry_gradient",
       float(by_age.iloc[0]) > float(by_age.iloc[-1]) and float(by_exp.iloc[-1]) > float(by_exp.iloc[1]),
       f"age med ratio {[round(float(x), 3) for x in by_age]}; expiry {[round(float(x), 3) for x in by_exp]}", "[L4-真机动态实锤]")
    # sentinel -1 rule
    def minus1(df):
        cand = ((df.has_team == 0) & (df.has_contract == 0) & (df.d250 == 0x076C0001)
                & (df.f244 == -1) & (df.age <= 17))
        yy = df.value == -1
        tp = int((cand & yy).sum()); fp = int((cand & ~yy).sum()); fn = int((~cand & yy).sum())
        return dict(tp=tp, fp=fp, fn=fn, precision=tp / max(tp + fp, 1), recall=tp / max(tp + fn, 1))
    m1_tr, m1_te = minus1(w2t30), minus1(w4d)
    ck("sentinel_minus1_rule", m1_te["precision"] >= 0.95 and m1_te["recall"] == 1.0
       and m1_tr["precision"] >= 0.95 and m1_tr["recall"] == 1.0,
       f"train(W2t30) P={m1_tr['precision']:.4f} R={m1_tr['recall']:.4f} tp/fp/fn={m1_tr['tp']}/{m1_tr['fp']}/{m1_tr['fn']}; test(W4d243) P={m1_te['precision']:.4f} R={m1_te['recall']:.4f}", "[L4-真机动态实锤]")
    # sentinel 300M classifier with OOF threshold on train
    from sklearn.ensemble import HistGradientBoostingClassifier
    ytr = (w2t30.value == CAPV).astype(int).to_numpy()
    yte = (w4d.value == CAPV).astype(int).to_numpy()
    oof = np.zeros(len(w2t30))
    for fold in range(5):
        trm = np.asarray(w2t30.index % 5 != fold)
        tem = ~trm
        clf = HistGradientBoostingClassifier(max_iter=300, max_leaf_nodes=63, min_samples_leaf=20,
                                             random_state=42, early_stopping=False)
        clf.fit(w2t30[R.FEATURES].to_numpy()[trm], ytr[trm])
        oof[tem] = clf.predict_proba(w2t30[R.FEATURES].to_numpy()[tem])[:, 1]
    best = (0.0, 0.5, 0.0, 0.0)
    for th in np.arange(0.02, 0.98, 0.01):
        pr = oof >= th
        tp = int((pr & (ytr == 1)).sum()); fp = int((pr & (ytr == 0)).sum()); fn = int((~pr & (ytr == 1)).sum())
        P = tp / max(tp + fp, 1); Rr = tp / max(tp + fn, 1)
        f1 = 2 * P * Rr / max(P + Rr, 1e-9)
        if f1 > best[0]:
            best = (float(f1), float(th), P, Rr)
    clf = HistGradientBoostingClassifier(max_iter=300, max_leaf_nodes=63, min_samples_leaf=20,
                                         random_state=42, early_stopping=False)
    clf.fit(w2t30[R.FEATURES], ytr)
    pte = clf.predict_proba(w4d[R.FEATURES])[:, 1]
    pr = pte >= best[1]
    tp = int((pr & (yte == 1)).sum()); fp = int((pr & (yte == 0)).sum()); fn = int((~pr & (yte == 1)).sum())
    P300 = tp / max(tp + fp, 1); R300 = tp / max(tp + fn, 1)
    ck("sentinel_300m_classifier", P300 >= 0.85 and R300 >= 0.9,
       f"OOF-tuned th={best[1]:.2f} (trainF1={best[0]:.3f}); test P={P300:.4f} R={R300:.4f} tp/fp/fn={tp}/{fp}/{fn}", "[L4-真机动态实锤]")
    corp = json.loads((CAPDIR / "wave1" / "players_corpus_all.json").read_text())
    cvals = np.array([p["valuation"] for p in corp["players"]])
    ck("wave1_corpus_counts", len(cvals) == 12815 and int((cvals == CAPV).sum()) == 0 and int((cvals == -1).sum()) == 0,
       f"corpus n={len(cvals)} 300M={int((cvals == CAPV).sum())} -1={int((cvals == -1).sum())} zero={int((cvals == 0).sum())} (different save, pre-writers)", "[L4-真机动态实锤]")
    fit = dict(intervals=intervals,
               static_quote_mask0_ordinary=m_static0, static_quote_mask1_ordinary=m_static1,
               empirical_log_gbm_ordinary=m_gbm, persistence_all=m_persist, persistence_ordinary=m_persist_ord,
               ratio_by_age={str(k): float(v) for k, v in by_age.items()},
               ratio_by_expiry={str(k): float(v) for k, v in by_exp.items()},
               sentinel_minus1=dict(train_w2t30=m1_tr, test_w4d243=m1_te),
               sentinel_300m=dict(threshold=best[1], oof_train_f1=best[0], oof_train_P=best[2], oof_train_R=best[3],
                                  test_precision=P300, test_recall=R300, tp=tp, fp=fp, fn=fn),
               static_meta=meta_static)
    (OUT / "fit_metrics.json").write_text(json.dumps(fit, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    return fit


def main():
    meta_static = static_layer()
    caps = ["wave2_dynamic/clean_snap_t0", "wave2_dynamic/clean_snap_t1", "wave2_dynamic/clean_snap_t30",
            "wave4_fm27/snap_t0", "wave4_fm27/snap_t_hook10", "wave4_fm27/snap_t_d243"]
    snaps = {}
    for cap in caps:
        now, meta, df = snapshot(cap)
        snaps[Path(cap).name] = (now, meta, df)
    test = snaps["snap_t_d243"][2]
    y = test.value.to_numpy()
    ck("snapshots_count", len(test) == 13360 and int((y == CAPV).sum()) == 1029 and int((y == -1).sum()) == 66,
       f"d243 n=13360 300M={int((y == CAPV).sum())} -1={int((y == -1).sum())} zero={int((y == 0).sum())} ordinary={int(((y > 0) & (y < CAPV)).sum())}", "[L4-真机动态实锤]")
    fit = empirical_layer(snaps, meta_static)
    # binary baselines
    h27 = sha256(PE_PATH)
    p24 = ROOT / "bin" / "fm24" / "fm.exe"
    h24 = sha256(p24)
    ck("binary_fm27_baseline", PE_PATH.stat().st_size == 406938072
       and h27 == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
       f"size={PE_PATH.stat().st_size} sha256={h27[:16]}...", "[L3-静态反汇编确认]")
    ck("binary_fm24_baseline", p24.stat().st_size == 491339776
       and h24 == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
       f"size={p24.stat().st_size} sha256={h24[:16]}...", "[L3-静态反汇编确认]")
    rp = OUT / "REPORT.md"
    ck("artifact_REPORT.md", rp.exists() and rp.stat().st_size > 5000, f"size={rp.stat().st_size if rp.exists() else -1}")
    all_pass = all(c["pass"] for c in checks)
    samples = {f"players_{k}": int(len(v[2])) for k, v in snaps.items()}
    samples.update(dict(ordinary_w4d243=int(((y > 0) & (y < CAPV)).sum()),
                        sentinel300_w4d243=int((y == CAPV).sum()), sentinel_neg1_w4d243=int((y == -1).sum()),
                        zero_w4d243=int((y == 0).sum()), callers_166e970=int(meta_static["callers_total"])))
    ver = {"all_pass": all_pass, "artifact_verification_pass": all_pass, "exact_engine_closed": False,
           "exact_engine_note": "fail-closed: 0x166E970 remainder stages need live context objects absent from snapshots: league ladder [league+0x1A8], subobjA vt+0x130 lookup (0xFDEC60->0x245D3B0), singleton globals, team/league virtuals (+0x88/+0x120/+0x348-contexts), contract clause vectors, helpers 0x1687620/0x1688520/0x16881D0/0x16880C0/0x16A4460/0x1686290/0x1686560 internals, and 0x16AA690 league-id gates (0x1FBC1/0x59B). Player-side recovered branches are exact; full native replay is not closed.",
           "samples": samples, "checks": checks,
           "scope": "W5-18 FM27 0x166E970+0x1685FB0 static branch decomposition + 13360-player multi-snapshot (8d/16d/33d/46d) empirical closure; evidence tags per claim; unobserved factors fail-closed",
           "binary": {"fm27": {"path": "bin/game_plugin.dll", "size": 406938072, "sha256": h27, "imagebase": "0x180000000"},
                      "fm24": {"path": "bin/fm24/fm.exe", "size": 491339776, "sha256": h24, "imagebase": "0x140000000"}},
           "track": "W5-18", "passed": int(sum(c["pass"] for c in checks)), "checks_total": len(checks),
           "fit_metrics_ref": "fit_metrics.json", "static_dumps_ref": "static/"}
    (OUT / "verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"all_pass={all_pass} {ver['passed']}/{ver['checks_total']}")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c["name"], c["detail"])
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
