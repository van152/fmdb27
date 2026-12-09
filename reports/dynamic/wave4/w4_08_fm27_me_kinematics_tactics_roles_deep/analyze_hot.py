"""
analyze_hot.py -- W4-08 step 1: full instruction-level profile of the 18 unique
match-engine hot functions in 0x4700000-0x4980000.

Detects recurring numeric idioms directly from instruction sequences:
  * vector normalise   sqrtss/rsqrtss followed by divss/mulss on the same reg
  * clamp              maxss+minss (either order) within a 12-instruction window
  * lerp               subss -> mulss -> addss chain
  * round-half-away    addss 0.5 -> cvttss2si
  * dt scaling         mulss by a known tick length
  * dot product        mulps + horizontal add shuffle chain

Outputs out/hot_functions_profile.json
"""
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import me_lib as M

HOT_RIPS = [
    0x48BCBA0, 0x479BC2F, 0x480FDB3, 0x9805BA5, 0x47476DC, 0x48AF547,
    0x4709802, 0x477A89C, 0x48AFE45, 0x488568F, 0x470D6C5, 0x02E2A3,
    0x49796D7, 0x481B110, 0x47FAA95, 0x499C4F5, 0x48667CA, 0x4742023,
    0x47E342A, 0x48BD6FE, 0x4817980, 0x47C29F2,
]

DT_VALUES = {
    "1/24": 0.041666666666666664,
    "1/30": 0.03333333333333333,
    "1/50": 0.02,
    "1/60": 0.016666666666666666,
    "1/100": 0.01,
    "1/120": 0.008333333333333333,
    "1/240": 0.004166666666666667,
    "1/90": 0.011111111111111112,
}

INTERESTING = [1 / 60, 1 / 120, 1 / 30, 0.0166667, 0.0083333, 0.02, 0.025,
               0.04, 0.0333333, 1 / 24, 0.05, 1 / 90, 1 / 240, 9.81, 9.8,
               105.0, 68.0, 52.5, 34.0, 0.5, 0.25, 0.1, 0.2, 0.75, 0.9,
               0.95, 0.98, 0.99, 0.995, 0.999, 100.0, 10.0, 20.0, 0.0, 1.0,
               2.0, 0.35, 0.7, 0.15, 0.3, 0.6, 0.8, 0.45, 0.55, 0.65, 0.85,
               12.0, 15.0, 25.0, 30.0, 40.0, 50.0, 60.0, 80.0, 90.0, 120.0,
               0.70710678, 1.41421356, 16.4592, 5.4864, 7.3152, 11.0, 0.9144,
               0.3048, 3.14159265, 0.0174533, 57.29578, 0.11, 0.22, 0.45]


def near_known(v, tol=3e-4):
    if not isinstance(v, float):
        return None
    if v != v or abs(v) == float("inf"):
        return None
    for c in INTERESTING:
        if c == 0:
            continue
        if abs(v - c) <= tol * max(1.0, abs(c)):
            return c
    return None


def detect_idioms(insns, consts_by_at):
    ids = Counter()
    examples = defaultdict(list)
    n = len(insns)

    def mn(i):
        return insns[i].mnemonic if 0 <= i < n else ""

    for i, ins in enumerate(insns):
        m = ins.mnemonic
        # normalise: sqrtss then divss within 6
        if m in ("sqrtss", "rsqrtss"):
            for j in range(i + 1, min(i + 7, n)):
                if insns[j].mnemonic in ("divss", "mulss"):
                    ids["normalise"] += 1
                    if len(examples["normalise"]) < 6:
                        examples["normalise"].append(ins.address - M.IMAGEBASE)
                    break
        # clamp
        if m in ("maxss", "minss"):
            for j in range(i + 1, min(i + 13, n)):
                if insns[j].mnemonic in ("maxss", "minss") and insns[j].mnemonic != m:
                    ids["clamp"] += 1
                    if len(examples["clamp"]) < 6:
                        examples["clamp"].append(ins.address - M.IMAGEBASE)
                    break
        # lerp / mad
        if m == "subss":
            a, b = mn(i + 1), mn(i + 2)
            if a == "mulss" and b == "addss":
                ids["lerp"] += 1
                if len(examples["lerp"]) < 6:
                    examples["lerp"].append(ins.address - M.IMAGEBASE)
        # round-to-int
        if m == "cvttss2si":
            for j in range(max(0, i - 5), i):
                if insns[j].mnemonic == "cmp":
                    break
                c = consts_by_at.get(insns[j].address - M.IMAGEBASE)
                if c and c["kind"] == "f32" and abs(c["value"] - 0.5) < 1e-6:
                    ids["round_half"] += 1
                    if len(examples["round_half"]) < 6:
                        examples["round_half"].append(ins.address - M.IMAGEBASE)
                    break
        # dt
        c = consts_by_at.get(ins.address - M.IMAGEBASE)
        if c and c["kind"] == "f32" and m in ("mulss", "divss"):
            for k, dv in DT_VALUES.items():
                if abs(c["value"] - dv) <= 1e-7 * max(1, dv):
                    ids["dt_" + k] += 1
                    if len(examples["dt_" + k]) < 4:
                        examples["dt_" + k].append(ins.address - M.IMAGEBASE)
        # dot / horizontal add
        if m in ("haddps",):
            ids["hadd"] += 1
        if m == "mulps":
            for j in range(i + 1, min(i + 8, n)):
                if insns[j].mnemonic == "addss":
                    ids["dot3"] += 1
                    if len(examples["dot3"]) < 6:
                        examples["dot3"].append(ins.address - M.IMAGEBASE)
                    break
    return ids, examples


def profile(pe, begin, end, rip_list):
    insns = M.disasm_range(pe, begin, end)
    mn = Counter()
    sse = Counter()
    disp = Counter()
    calls = Counter()
    consts = []
    jmps = 0
    rets = 0
    far_refs = Counter()

    for ins in insns:
        m = ins.mnemonic
        mn[m] += 1
        if m in M.F32_MNEM:
            sse["f32"] += 1
        elif m in M.F64_MNEM:
            sse["f64"] += 1
        if m.startswith("j"):
            jmps += 1
        if m == "ret":
            rets += 1
        if m == "call":
            try:
                op = ins.operands[0]
                if op.type == 2:
                    calls[op.imm - M.IMAGEBASE] += 1
                elif op.type == 3:
                    calls["indirect"] += 1
            except Exception:
                pass
        try:
            ops = ins.operands
        except Exception:
            ops = []
        for op in ops:
            if op.type == 3 and op.mem.base not in (0, 41):
                disp[op.mem.disp] += 1
        t = M.rip_target(ins)
        if t is not None:
            sec = pe.section_of(t)
            if sec:
                if sec["chars"] & 0x20000000:
                    far_refs[t] += 1
                else:
                    try:
                        if m in ("movss", "addss", "subss", "mulss", "divss",
                                 "minss", "maxss", "comiss", "ucomiss", "sqrtss"):
                            v = pe.f32(t)
                            consts.append(dict(at=ins.address - M.IMAGEBASE, rva=t,
                                               kind="f32", value=v, known=near_known(v),
                                               mnem=m))
                        elif m in ("movsd", "addsd", "subsd", "mulsd", "divsd",
                                   "minsd", "maxsd", "comisd", "ucomisd"):
                            v = pe.f64(t)
                            consts.append(dict(at=ins.address - M.IMAGEBASE, rva=t,
                                               kind="f64", value=v, known=None, mnem=m))
                        elif m in ("movaps", "movups", "movdqa", "movdqu",
                                   "andps", "xorps", "orps"):
                            vals = list(struct.unpack("<4f", pe.read(t, 16)))
                            consts.append(dict(at=ins.address - M.IMAGEBASE, rva=t,
                                               kind="f32x4", value=vals, known=None,
                                               mnem=m))
                    except Exception:
                        pass

    consts_by_at = {c["at"]: c for c in consts}
    ids, ex = detect_idioms(insns, consts_by_at)
    return dict(
        begin=begin, end=end, size=end - begin,
        rip_hits=list(rip_list),
        insn_count=len(insns), f32_ops=sse["f32"], f64_ops=sse["f64"],
        jmps=jmps, rets=rets,
        top_mnemonics=mn.most_common(20),
        idioms=dict(ids), idiom_examples={k: v for k, v in ex.items()},
        calls={hex(k) if isinstance(k, int) else k: v
               for k, v in calls.most_common(30)},
        consts=consts,
        known_consts=sorted({c["known"] for c in consts if c["known"] is not None}),
        top_displacements=disp.most_common(20),
    )


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    pe = M.PEImage(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "bin", "game_plugin.dll"))
    funcs = {}
    for r in HOT_RIPS:
        f = pe.func_at(r)
        if f is None:
            continue
        funcs.setdefault(f.begin, dict(begin=f.begin, end=f.end, rips=[]))
        funcs[f.begin]["rips"].append(r)
    result = dict(
        image_base=hex(pe.base), pdata_entries=pe.func_count(),
        hot_rips=len(HOT_RIPS), mapped=len([r for r in HOT_RIPS if pe.func_at(r)]),
        unique_functions=len(funcs), functions=[],
    )
    for b in sorted(funcs):
        d = funcs[b]
        prof = profile(pe, d["begin"], d["end"], d["rips"])
        result["functions"].append(prof)
        print(f"{b:#010x} size={prof['size']:#8x} insn={prof['insn_count']:6d} "
              f"f32={prof['f32_ops']:5d} c={len(prof['consts']):4d} "
              f"norm={prof['idioms'].get('normalise',0):4d} "
              f"clamp={prof['idioms'].get('clamp',0):3d} "
              f"lerp={prof['idioms'].get('lerp',0):3d} "
              f"dot={prof['idioms'].get('dot3',0):3d}")
    M.dump_json(os.path.join(out_dir, "hot_functions_profile.json"), result)


if __name__ == "__main__":
    main()
