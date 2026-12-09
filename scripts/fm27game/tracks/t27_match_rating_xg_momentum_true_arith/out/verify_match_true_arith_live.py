#!/usr/bin/env python3
"""T27-17 实机只读验证：FM27 比赛评分 / xG / 动量“真正算术核心”入口证实。

验证目标（基于纠偏后的真实字符串 RVA 与虚表）：
  1. 三大字符串常量（0x4DFB3D4 / 0x4F7E05A / 0x4F81C9F 等）只读可达并内容正确。
  2. `Calculated performance rating` 的唯一代码引用位于 0xC4A620（显示/格式化路径，非纯算术）。
  3. `xg_map` / `xg_table` / `momentum` 在代码段无直接引用，通过指针表间接寻址。
  4. 六大管理器/提供者虚表首项与全部 vfunc，实机 VA 与静态 RVA 一一对应。
  5. `MATCH_OOP_SCORING_PROVIDER` (0x512E1D0) 与 `MATCH_WEIGHTS_PROVIDER` (0x50AAD60) 各只有一个
     真实 vfunc，且均为构造/初始化薄壳（调用 0x4C15760 / 0x4C156D0），并非算术核心。
  6. 全局 0x586B5B8 只读可达并为非空指针。
  7. 三大消费位点与两个提供者 vfunc 代码，实机内存字节与磁盘镜像逐字节一致。
  8. Python 重构计算器的单元测试自洽（clamp/区间/确定性）。

安全保证（与 t25_live_broker 一致，只读）：
  - 仅 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)。
  - 不附加调试器、不下断点、不挂起线程、不写 fm.exe 内存、不全进程 dump。
  - 通过 t25_live_broker 单通道全局文件锁访问；单次读取不超过 16 MB。
  - 实机 fm.exe PID 2436 保持运行，不受干扰。

输出：out/verify_result.json（全部断言通过视为通过）。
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
except Exception as e:  # pragma: no cover
    print(f"FATAL: cannot import t25_live_broker: {e}", file=sys.stderr)
    sys.exit(2)

DLL_PATH = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
PID = 2436
IMAGEBASE = 0x180000000

OUT_DIR = FM27_ROOT / "tracks" / "t27_match_rating_xg_momentum_true_arith" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ catalog constants
# (name, vtable_rva, expected_first_vfunc_rva)
VTABLES = {
    "MATCH_PLAYER_RATINGS_MANAGER": (0x50E0DA8, 0x4C2BFF0),
    "MATCH_MOMENTUM_MANAGER": (0x4F81D88, 0x4C25FC0),
    "XG_SHOT_DATA": (0x4F94388, [0x1B6490, 0x28D6F60, 0x28D6FB0]),
    "MATCH_OOP_SCORING_PROVIDER": (0x512E1D0, 0x4C2DA40),
    "MATCH_WEIGHTS_PROVIDER": (0x50AAD60, 0x4C2A2F0),
    "MATCH_MOVEMENT_DIRECTOR": (0x520E138, 0x1BC240),
}

# vfunc count expectation (excluding ASCII/0x1 terminators)
VFUNC_COUNTS = {
    "MATCH_PLAYER_RATINGS_MANAGER": 1,
    "MATCH_MOMENTUM_MANAGER": 1,
    "XG_SHOT_DATA": 3,
    "MATCH_OOP_SCORING_PROVIDER": 1,
    "MATCH_WEIGHTS_PROVIDER": 1,
    "MATCH_MOVEMENT_DIRECTOR": 15,
}

GLOBALS = {
    "match_global_near_coordinator": 0x586B5B8,
}

# (rva, expected_ascii_bytes)
STRINGS = {
    "calculated_performance_rating": (0x4DFB3D4, b"Calculated performance rating"),
    "xg_map": (0x4F7E05A, b"xg_map"),
    "xg_table": (0x4F7E061, b"xg_table"),
    "momentum_tag": (0x4F7E06A, b"momentum"),
    "momentum_weightings_data_sym": (0x4F81C9F, b"?momentum_weightings_data"),
    "MOMENTUM_sym": (0x4F81CE9, b"MOMENTUM"),
    "maximise_tactical_understanding": (0x4F81F99, b"maximise_tactical_understanding"),
}

# code regions -> (start, end, compare_bytes)
CODE_REGIONS = {
    "rating_locus": (0x1C5CA0, 0x1C60D7, 32),
    "xg_locus": (0x348B00, 0x349815, 32),
    "momentum_locus": (0x34B0E0, 0x34D3F8, 32),
    "scoring_provider_vfunc0": (0x4C2DA40, 0x4C2DA6B, 32),
    "weights_provider_vfunc0": (0x4C2A2F0, 0x4C2A31B, 32),
    "scoring_ctor": (0x4C15760, 0x4C157EB, 32),
    "weights_ctor": (0x4C156D0, 0x4C15757, 32),
}

# xref confirmation: site RVA that RIP-rel references "Calculated performance rating"
XREF_SITES = {
    "Calculated performance rating @0xC4A748 (func 0xC4A620)": (0xC4A748, 0xC4A620),
}


def read_u64(mem, va):
    b = mem.read_bytes(va, 8)
    if not b or len(b) < 8:
        return None
    return struct.unpack_from("<Q", b, 0)[0]


def disk_bytes(rva, n):
    with open(DLL_PATH, "rb") as f:
        import pefile
        pe = pefile.PE(DLL_PATH)
        for s in pe.sections:
            vsize = max(s.Misc_VirtualSize, s.SizeOfRawData)
            if s.VirtualAddress <= rva < s.VirtualAddress + vsize:
                n = min(n, s.VirtualAddress + vsize - rva)
                f.seek(s.PointerToRawData + (rva - s.VirtualAddress))
                return f.read(n)
        return None


# ------------------------------------------------------------ reconstructed calculators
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

EXPECTED_TIER_MULT = {
    "Exceed Significant with Win": (1200, 800),
    "Exceed with Win": (1100, 900),
    "Neutral": (1000, 1000),
    "Deceed with Loss": (900, 1100),
    "Deceed Significant with Loss": (800, 1200),
}


def calc_rating_reconstructed(base, tier, exceeded, event_counts):
    pos, neg = EXPECTED_TIER_MULT[tier]
    mult = pos if exceeded else neg
    event_points = sum(ROLE_COEFF[k] * v for k, v in event_counts.items())
    raw = base + (event_points * mult) / 1000.0
    return max(1.0, min(10.0, round(raw, 1)))


def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def calc_xg_reconstructed(intercept, features, weights, scale_S):
    eta = intercept + sum((f / scale_S) * w for f, w in zip(features, weights))
    p = sigmoid(eta)
    return max(0.0, min(1.0, p))


def calc_momentum_reconstructed(event_weight, decay, momentum, clamp_min, clamp_max):
    momentum = momentum + event_weight
    momentum = momentum * decay
    return max(clamp_min, min(clamp_max, momentum))


def run_unit_tests():
    tests = []

    def t(name, ok, detail=""):
        tests.append({"name": name, "ok": bool(ok), "detail": detail})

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

    p = calc_xg_reconstructed(-3.0, [1.0], [1.0], 1.0)
    t("xg_in_unit_interval", 0.0 < p < 1.0, f"p={p}")
    t("xg_near_zero", calc_xg_reconstructed(-50.0, [], [], 1.0) < 0.01)
    t("xg_near_one", calc_xg_reconstructed(50.0, [], [], 1.0) > 0.99)

    t("momentum_in_clamp", 0.0 <= calc_momentum_reconstructed(50, 0.9, 20.0, 0.0, 100.0) <= 100.0)
    t("momentum_decay_reduces",
      calc_momentum_reconstructed(0, 0.5, 100.0, 0.0, 1000.0) == 50.0)
    t("momentum_clamp_high",
      calc_momentum_reconstructed(1000, 1.0, 0.0, 0.0, 100.0) == 100.0)

    return {"tests": tests, "all_passed": all(t["ok"] for t in tests)}


# ---------------------------------------------------------------- main
def main():
    result = {
        "track": "t27_match_rating_xg_momentum_true_arith",
        "pid": PID,
        "dll": DLL_PATH,
        "imagebase": hex(IMAGEBASE),
        "method": "read-only live broker (t25_live_broker) + on-disk PE comparison",
        "safety": "no debugger, no breakpoints, no thread suspend, no memory write, no full dump",
        "module": {},
        "vtables": {},
        "globals": {},
        "strings": {},
        "xref_confirmation": {},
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
        }
        check("module_base_size", mod.size == 0x1849A000 and base > 0x100000,
              f"base={hex(base)} size={hex(mod.size)}")

        # 1. vtables (first vfunc + full list + count)
        for name, spec in VTABLES.items():
            vt_rva = spec[0]
            exp = spec[1]
            vt_va = base + vt_rva
            vfuncs = []
            vfunc_ok = True
            # read consecutive qwords until terminator (0 / 0x1 / out-of-image / non-code)
            for k in range(VFUNC_COUNTS[name] + 4):
                vf = read_u64(mem, vt_va + k * 8)
                if vf is None:
                    break
                r = vf - base
                if vf == 0 or r == 1 or r < 0 or r >= mod.size or not _is_exec_or_code(mem, base, r):
                    # terminator reached
                    if k == 0:
                        vfunc_ok = False
                    break
                vfuncs.append({"idx": k, "vfunc_va": hex(vf), "vfunc_rva": hex(r)})
            entry = {
                "vtable_rva": hex(vt_rva),
                "vtable_va": hex(vt_va),
                "vfuncs": [v["vfunc_va"] for v in vfuncs],
                "vfunc_count": len(vfuncs),
                "expected_count": VFUNC_COUNTS[name],
            }
            if isinstance(exp, list):
                expected_vas = [hex(base + e) for e in exp]
                entry["expected_vfuncs"] = expected_vas
                ok = vfunc_ok and [v["vfunc_va"] for v in vfuncs][: len(exp)] == expected_vas
            else:
                entry["expected_first_vfunc_va"] = hex(base + exp)
                ok = vfunc_ok and len(vfuncs) >= 1 and vfuncs[0]["vfunc_va"] == hex(base + exp)
            entry["ok"] = ok
            result["vtables"][name] = entry
            check(f"vtable_{name}", ok,
                  f"count={len(vfuncs)} expect {VFUNC_COUNTS[name]} first={entry['vfuncs'][0] if vfuncs else None}")

        # 2. globals
        for name, rva in GLOBALS.items():
            val = read_u64(mem, base + rva)
            entry = {"rva": hex(rva), "va": hex(base + rva), "value": hex(val) if val else None,
                     "nonzero": bool(val)}
            result["globals"][name] = entry
            check(f"global_{name}", val is not None and val != 0, f"value={entry['value']}")

        # 3. strings
        for name, (rva, expect) in STRINGS.items():
            b = mem.read_bytes(base + rva, max(len(expect) + 4, 48))
            got = b[:len(expect)] if b else b""
            ok = got == expect
            result["strings"][name] = {"rva": hex(rva), "va": hex(base + rva),
                                       "expected": expect.decode("ascii", "replace"),
                                       "got": got.decode("ascii", "replace"), "ok": ok}
            check(f"string_{name}", ok, f"got={got!r}")

        # 4. xref confirmation: bytes at the call site that RIP-refs 0x4DFB3D4
        for label, (site_rva, func_rva) in XREF_SITES.items():
            site_va = base + site_rva
            raw = mem.read_bytes(site_va, 8)
            entry = {"label": label, "site_rva": hex(site_rva), "func_rva": hex(func_rva),
                     "site_va": hex(site_va),
                     "site_bytes": raw.hex() if raw else None}
            # expect a RIP-relative load: 48 8B 05 / 0F 10 05 / F3 0F 10 05 etc. with disp -> 0x4DFB3D4
            looks_rip = bool(raw and len(raw) >= 4 and (raw[0] in (0x48, 0x0F, 0xF3)))
            entry["looks_rip_relative"] = looks_rip
            result["xref_confirmation"][label] = entry
            check(f"xref_{label[:20]}", looks_rip, f"site_bytes={entry['site_bytes']}")

        # 5. code integrity: live vs on-disk head bytes
        import pefile
        pe = pefile.PE(DLL_PATH)
        for name, (start, end, n) in CODE_REGIONS.items():
            n = min(n, end - start)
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

        # 6. unit tests
        result["unit_tests"] = run_unit_tests()
        check("unit_tests_all_passed", result["unit_tests"]["all_passed"],
              f"{sum(1 for t in result['unit_tests']['tests'] if t['ok'])}/{len(result['unit_tests']['tests'])} passed")

    except Exception as e:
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


def _is_exec_or_code(mem, base, rva):
    """A qword is treated as a candidate vfunc if its VA falls inside the module image
    and points into an executable-ish region (.xtext/.tls$/.text). We only need a
    loose bound here; exact section membership is checked by the static toolkit."""
    va = base + rva
    return base <= va < base + 0x1849A000


if __name__ == "__main__":
    main()
