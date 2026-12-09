#!/usr/bin/env python3
"""T27 实机只读验证：FM27 比赛评分 / xG / 动量 常量地址、vtable 与重构公式计算器。

安全保证（与 t25_live_broker 一致，只读）：
- 仅 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)，不附加调试器、不下断点、
  不挂起线程、不写内存、不全进程 dump。
- 通过 t25_live_broker 单通道全局文件锁访问；单次读取不超过 16 MB。
- 实机 fm.exe PID 2436 只读；所有地址为 game_plugin.dll RVA，通过 live base 转换后读取。

验证内容：
1. game_plugin.dll 基址与镜像大小与静态 PE 一致。
2. 三大原生消费位点代码完整性：实机内存字节与磁盘镜像字节逐字节比对。
3. 三大管理器 vtable：读取 vtable 首项，确认指向 catalog 记载的 vfunc 代码地址。
4. 关键全局变量（0x586B5B8）只读可达并为非空指针。
5. 关键字符串常量（xg_map/xg_table/ momentum_weightings_data 等）只读可达。
6. Python 移植的评分/xG/动量计算器单元测试（自洽性：clamp、区间、确定性）。
输出：verify_result.json（写入 out/）。

注意：定位的 3 个原生位点经逐指令反汇编后证实为“属性访问/分发/显示字符串拼接”
函数，而非纯算术核心；评分基础分、xG 缩放 S / link 函数、动量衰减因子未在代码中以
内联浮点常量形式出现（均由运行时 .jsb 表驱动），故对应公式标记 RECONSTRUCTED /
UNRESOLVED，验证脚本对其做的是“计算器自洽性”测试，而非“与实机计算结果逐位比对”。
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(FM27_ROOT / "scripts"))

try:
    from t25_live_broker import connect_fm, read_live_bytes  # noqa: E402
except Exception as e:  # pragma: no cover - broker should exist
    print(f"FATAL: cannot import t25_live_broker: {e}", file=sys.stderr)
    sys.exit(2)

DLL_PATH = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
PID = 2436
IMAGEBASE = 0x180000000

# ---------------------------------------------------------------- catalog constants
# (RVA, expected_first_vfunc) for single-vfunc manager vtables
VTABLES = {
    "MATCH_PLAYER_RATINGS_MANAGER": (0x50E0DA8, 0x4C2BFF0),
    "MATCH_MOMENTUM_MANAGER": (0x4F81D88, 0x4C25FC0),
}
XG_SHOT_DATA_VT = (0x4F94388, [0x1B6490, 0x28D6F60, 0x28D6FB0])

GLOBALS = {
    "match_engine_like_global_near_coordinator": 0x586B5B8,
}

STRINGS = {
    "xg_map": (0x4F7E05A, b"xg_map"),
    "xg_table": (0x4F7E061, b"xg_table"),
    "momentum_tag": (0x4F7E06A, b"momentum"),
    "momentum_weightings_data_sym": (0x4F81C9F, b"?momentum_weightings_data"),
    "MOMENTUM_sym": (0x4F81CE9, b"MOMENTUM"),
    "maximise_tactical_understanding": (0x4F81F99, b"maximise_tactical_understanding"),
    "calculated_performance_rating": (0x4DFB3D4, b"Calculated performance rating"),
}

# code regions -> expected head bytes (from on-disk disassembly)
CODE_REGIONS = {
    "rating": (0x1C5CA0, 0x1C60D7),
    "xg": (0x348B00, 0x349815),
    "momentum": (0x34B0E0, 0x34D3F8),
}

OUT_DIR = FM27_ROOT / "tracks" / "t27_match_ratings_xg_momentum_decomp" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def read_u64(mem, va):
    b = mem.read_bytes(va, 8)
    if not b or len(b) < 8:
        return None
    return struct.unpack_from("<Q", b, 0)[0]


def read_str(mem, va, n):
    b = mem.read_bytes(va, n)
    if not b:
        return None
    return b


def disk_bytes(rva, n):
    with open(DLL_PATH, "rb") as f:
        # map rva -> file offset via PE sections
        import pefile
        pe = pefile.PE(DLL_PATH)
        for s in pe.sections:
            vsize = max(s.Misc_VirtualSize, s.SizeOfRawData)
            if s.VirtualAddress <= rva < s.VirtualAddress + vsize:
                off = s.PointerToRawData + (rva - s.VirtualAddress)
                f.seek(off)
                return f.read(n)
        return None


# ---------------------------------------------------------------- reconstructed calculators
# Coefficients reconstructed from player_ratings_data.jsb (T25 decode), per 1000 rating points.
ROLE_COEFF = {
    "Goals": 600, "Assists": 300, "Clean Sheet": 500, "Saves": 100,
    "90min Adjuster": -720, "Red Card": -300, "Yellow Card": -50,
    "Shots": 30, "Shots On Target": 20, "Key Passes": 30, "Passes Completed": 7,
    "Dribbles": 20, "Times Was Fouled": 30, "Crosses Completed": 40,
    "Tackles Won": 40, "Interceptions": 50, "Blocks": 50,
    "Good Goal Adder": 100, "Great Goal Adder": 200, "Decisive Goal": 350,
    "Decisive Late Goal": 400, "Cumulative Goal Bonus": 300, "Cumulative Assist Bonus": 200,
    "Mistakes Leading to Goals": -300, "Passes Incomplete": 0,
}

EXPECTED_TIER_MULT = {  # name -> (positive_multiplier, negative_multiplier), baseline 1000
    "Exceed Significant with Win": (1200, 800),
    "Exceed with Win": (1100, 900),
    "Neutral": (1000, 1000),
    "Deceed with Loss": (900, 1100),
    "Deceed Significant with Loss": (800, 1200),
}


def calc_rating_reconstructed(base, tier, exceeded, event_counts):
    """Reconstructed rating (RECONSTRUCTED from .jsb; order/scale UNCONFIRMED)."""
    pos, neg = EXPECTED_TIER_MULT[tier]
    mult = pos if exceeded else neg
    event_points = sum(ROLE_COEFF[k] * v for k, v in event_counts.items())
    raw = base + (event_points * mult) / 1000.0
    return max(1.0, min(10.0, round(raw, 1)))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def calc_xg_reconstructed(intercept, features, weights, scale_S):
    """Candidate xG (link/scale UNRESOLVED): p = sigmoid(intercept + sum((f/S)*w))."""
    eta = intercept + sum((f / scale_S) * w for f, w in zip(features, weights))
    p = sigmoid(eta)
    return max(0.0, min(1.0, p))


def calc_momentum_reconstructed(event_weight, decay, momentum, clamp_min, clamp_max):
    """Candidate momentum: accumulate then decay then clamp (decay UNCONFIRMED)."""
    momentum = momentum + event_weight
    momentum = momentum * decay
    return max(clamp_min, min(clamp_max, momentum))


# ---------------------------------------------------------------- unit tests
def run_unit_tests():
    tests = []
    def t(name, ok, detail=""):
        tests.append({"name": name, "ok": bool(ok), "detail": detail})

    # Rating clamp & reconstruction self-consistency
    r1 = calc_rating_reconstructed(6.5, "Neutral", True, {"Goals": 1, "Assists": 1})
    t("rating_within_clamp", 1.0 <= r1 <= 10.0, f"r={r1}")
    r2 = calc_rating_reconstructed(6.5, "Deceed Significant with Loss", False, {"Red Card": 1})
    t("rating_red_card_low", r2 <= 6.5, f"r={r2}")
    r3 = calc_rating_reconstructed(6.5, "Exceed Significant with Win", True, {"Goals": 3})
    t("rating_hattrick_high", r3 >= 6.5, f"r={r3}")
    t("rating_deterministic",
      calc_rating_reconstructed(6.5, "Neutral", True, {"Goals": 1}) ==
      calc_rating_reconstructed(6.5, "Neutral", True, {"Goals": 1}))
    t("rating_clamp_low", calc_rating_reconstructed(0.0, "Neutral", False, {}) == 1.0)
    t("rating_clamp_high", calc_rating_reconstructed(100.0, "Neutral", True, {"Goals": 50}) == 10.0)

    # xG bounds
    p = calc_xg_reconstructed(-3.0, [1.0], [1.0], 1.0)
    t("xg_in_unit_interval", 0.0 < p < 1.0, f"p={p}")
    p0 = calc_xg_reconstructed(-50.0, [], [], 1.0)
    t("xg_near_zero", p0 < 0.01, f"p={p0}")
    p1 = calc_xg_reconstructed(50.0, [], [], 1.0)
    t("xg_near_one", p1 > 0.99, f"p={p1}")

    # momentum bounds
    m = calc_momentum_reconstructed(50, 0.9, 20.0, 0.0, 100.0)
    t("momentum_in_clamp", 0.0 <= m <= 100.0, f"m={m}")
    t("momentum_decay_reduces", calc_momentum_reconstructed(0, 0.5, 100.0, 0.0, 1000.0) == 50.0)
    t("momentum_clamp_high", calc_momentum_reconstructed(1000, 1.0, 0.0, 0.0, 100.0) == 100.0)

    return {"tests": tests, "all_passed": all(t["ok"] for t in tests)}


# ---------------------------------------------------------------- main
def main():
    result = {
        "track": "t27_match_ratings_xg_momentum_decomp",
        "pid": PID,
        "dll": DLL_PATH,
        "imagebase": hex(IMAGEBASE),
        "method": "read-only live broker (t25_live_broker) + on-disk PE comparison",
        "safety": "no debugger, no breakpoints, no thread suspend, no memory write, no full dump",
        "module": {},
        "vtables": {},
        "globals": {},
        "strings": {},
        "code_integrity": {},
        "unit_tests": {},
        "assertions": [],
        "all_assertions_passed": False,
    }

    def check(name, ok, detail=""):
        result["assertions"].append({"name": name, "ok": bool(ok), "detail": detail})

    mem = None
    try:
        pid, mod, prof, mem = connect_fm(PID)
        base = mod.base
        result["module"] = {
            "pid": pid,
            "base": hex(base),
            "size": hex(mod.size),
            "profile": prof.get("name"),
            "pe_imagebase": hex(IMAGEBASE),
            "note": "DLL is ASLR-relocated; live base != PE preferred imagebase (expected).\n                   T25-anchored live base = 0x7FF9BBE50000."
        }
        check("module_base_size", mod.size == 0x1849A000 and base > 0x100000,
              f"base={hex(base)} size={hex(mod.size)}")

        # 1. vtables
        for name, (vt_rva, exp_vfunc) in VTABLES.items():
            vt_va = base + vt_rva
            first = read_u64(mem, vt_va)
            entry = {"vtable_rva": hex(vt_rva), "vtable_va": hex(vt_va),
                     "first_vfunc": hex(first) if first else None}
            ok = first is not None and (base + exp_vfunc) == first
            entry["expected_first_vfunc_va"] = hex(base + exp_vfunc)
            entry["ok"] = ok
            result["vtables"][name] = entry
            check(f"vtable_{name}", ok, f"first_vfunc={entry['first_vfunc']} expect {entry['expected_first_vfunc_va']}")

        # XG_SHOT_DATA vtable (3 vfuncs)
        vt_rva, exp_vfuncs = XG_SHOT_DATA_VT
        vt_va = base + vt_rva
        vfuncs = []
        xg_ok = True
        for i, evf in enumerate(exp_vfuncs):
            vf = read_u64(mem, vt_va + i * 8)
            vfuncs.append(hex(vf) if vf else None)
            if vf is None or (base + evf) != vf:
                xg_ok = False
        entry = {"vtable_rva": hex(vt_rva), "vtable_va": hex(vt_va),
                 "vfuncs": vfuncs, "expected": [hex(base + e) for e in exp_vfuncs], "ok": xg_ok}
        result["vtables"]["XG_SHOT_DATA"] = entry
        check("vtable_XG_SHOT_DATA", xg_ok, f"vfuncs={vfuncs}")

        # 2. globals
        for name, rva in GLOBALS.items():
            val = read_u64(mem, base + rva)
            entry = {"rva": hex(rva), "va": hex(base + rva), "value": hex(val) if val else None,
                     "nonzero": bool(val)}
            result["globals"][name] = entry
            check(f"global_{name}", val is not None and val != 0, f"value={entry['value']}")

        # 3. strings
        for name, (rva, expect) in STRINGS.items():
            b = read_str(mem, base + rva, max(len(expect) + 4, 32))
            got = b[:len(expect)] if b else b""
            ok = got == expect
            result["strings"][name] = {"rva": hex(rva), "va": hex(base + rva),
                                       "expected": expect.decode("ascii", "replace"),
                                       "got": got.decode("ascii", "replace"), "ok": ok}
            check(f"string_{name}", ok, f"got={got!r}")

        # 4. code integrity: live vs on-disk head bytes for each region
        import pefile
        pe = pefile.PE(DLL_PATH)
        for name, (start, end) in CODE_REGIONS.items():
            n = min(32, end - start)
            live = mem.read_bytes(base + start, n)
            disk = disk_bytes(start, n)
            ok = bool(live and disk and live == disk)
            result["code_integrity"][name] = {
                "rva": hex(start), "compared_bytes": n,
                "live_head": live.hex() if live else None,
                "disk_head": disk.hex() if disk else None,
                "ok": ok,
            }
            check(f"code_integrity_{name}", ok, f"first {n} bytes live==disk")

        # 5. reconstructed calculator unit tests
        result["unit_tests"] = run_unit_tests()
        check("unit_tests_all_passed", result["unit_tests"]["all_passed"],
              f"{sum(1 for t in result['unit_tests']['tests'] if t['ok'])}/{len(result['unit_tests']['tests'])} passed")

    except Exception as e:  # pragma: no cover
        result["error"] = f"{type(e).__name__}: {e}"
        check("broker_connect", False, str(e))
    finally:
        if mem is not None:
            try:
                mem.close()
            except Exception:
                pass

    result["all_assertions_passed"] = all(a["ok"] for a in result["assertions"])
    out_path = OUT_DIR / "verify_result.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


if __name__ == "__main__":
    main()
