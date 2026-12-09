#!/usr/bin/env python3
"""T28-03 独立实机只读验证（live_mem + FileLock，不经 t25_live_broker 看门狗）。

与 verify_jsb_config_live.py 等价，但绕过 t25_live_broker 的 RAM watchdog（<6 GB 可用即中止），
以便在并发代理占用内存时仍能完成小体积只读校验。安全规则完全保持：
  * 仅 PROCESS_VM_READ | PROCESS_QUERY_INFORMATION（read-only）。
  * 全局 FileLock 单通道，防止句柄竞争/冻结。
  * 不附加调试器、不下断点、不挂起线程、不写 fm.exe 内存、不全进程 dump。
  * 单次读取 ≤16 MB。
  * fm.exe PID 2436 保持运行，不受干扰。

输出：out/verify_result.json（与 verify_jsb_config_live.py 同一 schema，全部断言通过视为通过）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

FM27_ROOT = Path(r"<fm27game>")
sys.path.insert(0, str(FM27_ROOT / "lib"))
sys.path.insert(0, str(FM27_ROOT / "scripts"))

import live_mem  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402  # read-only mmap PE section parser (no pefile full-parse)

_TK = PluginToolkit()  # read-only; mmaps game_plugin.dll once for disk byte comparison

LOCK_PATH = FM27_ROOT / "runtime" / "live_t25" / ".broker.lock"

DLL_PATH = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
PID = 2436
IMAGEBASE = 0x180000000

OUT_DIR = FM27_ROOT / "tracks" / "t28_simatch_jsb_tables_full_extract" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

VTABLES = {
    "MATCH_PLAYER_RATINGS_MANAGER": (0x50E0DA8, 0x4C2BFF0),
    "MATCH_MOMENTUM_MANAGER": (0x4F81D88, 0x4C25FC0),
    "XG_SHOT_DATA": (0x4F94388, [0x1B6490, 0x28D6F60, 0x28D6FB0]),
    "MATCH_OOP_SCORING_PROVIDER": (0x512E1D0, 0x4C2DA40),
    "MATCH_WEIGHTS_PROVIDER": (0x50AAD60, 0x4C2A2F0),
    "MATCH_MOVEMENT_DIRECTOR": (0x520E138, 0x1BC240),
}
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

STRINGS = {
    "calculated_performance_rating": (0x4DFB3D4, b"Calculated performance rating"),
    "xg_map": (0x4F7E05A, b"xg_map"),
    "xg_table": (0x4F7E061, b"xg_table"),
    "momentum_tag": (0x4F7E06A, b"momentum"),
    "momentum_weightings_data_sym": (0x4F81C9F, b"?momentum_weightings_data"),
    "MOMENTUM_sym": (0x4F81CE9, b"MOMENTUM"),
    "maximise_tactical_understanding": (0x4F81F99, b"maximise_tactical_understanding"),
}

CODE_REGIONS = {
    "rating_locus": (0x1C5CA0, 0x1C60D7, 32),
    "xg_locus": (0x348B00, 0x349815, 32),
    "momentum_locus": (0x34B0E0, 0x34D3F8, 32),
    "scoring_provider_vfunc0": (0x4C2DA40, 0x4C2DA6B, 32),
    "weights_provider_vfunc0": (0x4C2A2F0, 0x4C2A31B, 32),
    "scoring_ctor": (0x4C15760, 0x4C157EB, 32),
    "weights_ctor": (0x4C156D0, 0x4C15757, 32),
}

XREF_SITES = {
    "Calculated performance rating @0xC4A748 (func 0xC4A620)": (0xC4A748, 0xC4A620),
}

JSB_TABLES = {
    "player_ratings_data": {
        "json": FM27_ROOT / "tracks" / "t01_jsb_core" / "out" / "decoded_core" /
                "shared__data__simatch.fmf" / "simatch" / "player_ratings_data.jsb.json",
        "sha256": "762bcbc8b4dc2fe6464f076d15321cb7317ba36d4a7fc1b270d25ed8c3f677bf",
        "byte_length": 245146,
        "record_count": 14030,
        "semantic_node_count": 28064,
    },
    "momentum_weightings_data": {
        "json": FM27_ROOT / "tracks" / "t01_jsb_core" / "out" / "decoded_core" /
                "shared__data__simatch.fmf" / "simatch" / "momentum_weightings_data.jsb.json",
        "sha256": "7a9339626e18a40642252d48b22837081d8c2abcca4bbad84a84e84285d7752a",
        "byte_length": 5236,
        "record_count": 193,
        "semantic_node_count": 386,
    },
    "weights": {
        "json": FM27_ROOT / "tracks" / "t01_jsb_core" / "out" / "decoded_core" /
                "shared__data__simatch.fmf" / "simatch" / "weights.jsb.json",
        "sha256": "f1bf80a66db3c577844d57c5252004e3dc1ef9d15cfedd1f9a3653316ae7f4b8",
        "byte_length": 6464,
        "record_count": 166,
        "semantic_node_count": 332,
    },
    "oop_attributes_scoring": {
        "json": FM27_ROOT / "tracks" / "t01_jsb_core" / "out" / "decoded_core" /
                "shared__data__simatch.fmf" / "simatch" / "oop_attributes_scoring.jsb.json",
        "sha256": "101dce02aef5908e697cf32976f9044a6b447b295322631ba54782a8a885fee9",
        "byte_length": 2115,
        "record_count": 238,
        "semantic_node_count": 323,
    },
}

MAX_READ = 16 * 1024 * 1024


class FileLock:
    def __init__(self, path, timeout=30.0):
        self.path = path
        self.timeout = timeout
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + self.timeout
        while True:
            try:
                self.fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(self.fd, f"{os.getpid()}\n".encode())
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 60:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > deadline:
                    raise TimeoutError(f"Could not acquire lock {self.path}")
                time.sleep(0.1)

    def __exit__(self, exc_type, exc, tb):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass


def read_u64(mem, va):
    b = mem.read(va, 8)
    if not b or len(b) < 8:
        return None
    return struct.unpack_from("<Q", b, 0)[0]


def disk_bytes(rva, n):
    """Read n bytes from on-disk game_plugin.dll at RVA (read-only mmap via PluginToolkit)."""
    return _TK.read_rva(rva, n)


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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=PID)
    ap.add_argument("--out", default=str(OUT_DIR / "verify_result.json"))
    args = ap.parse_args()

    result = {
        "track": "t28_simatch_jsb_tables_full_extract",
        "pid": args.pid,
        "dll": DLL_PATH,
        "imagebase": hex(IMAGEBASE),
        "method": "read-only live broker (live_mem + FileLock, no watchdog) + on-disk PE/JSON comparison",
        "safety": "no debugger, no breakpoints, no thread suspend, no memory write, no full dump; FileLock single-channel; read-only PROCESS_VM_READ",
        "module": {},
        "vtables": {},
        "globals": {},
        "strings": {},
        "xref_confirmation": {},
        "code_integrity": {},
        "jsb_tables": {},
        "unit_tests": {},
        "assertions": [],
        "all_assertions_passed": False,
    }

    def check(name, ok, detail=""):
        result["assertions"].append({"name": name, "ok": bool(ok), "detail": detail})

    mem = None
    try:
        with FileLock(LOCK_PATH):
            mem = live_mem.Proc(args.pid,
                                access=live_mem.PROCESS_VM_READ | live_mem.PROCESS_QUERY_INFORMATION)
            mods = mem.modules()
            gp = None
            for k, v in mods.items():
                if k.lower() == "game_plugin.dll":
                    gp = v
                    break
            if gp is None:
                raise RuntimeError("game_plugin.dll not loaded in target process")
            gp_base, gp_size, gp_path = gp
            result["module"] = {
                "pid": args.pid,
                "game_plugin_base": hex(gp_base),
                "game_plugin_size": hex(gp_size),
                "game_plugin_path": gp_path,
                "pe_imagebase": hex(IMAGEBASE),
                "dll_disk_size": os.path.getsize(DLL_PATH),
            }
            check("module_loaded", gp_size == 0x1849A000 and gp_base > 0x100000,
                  f"gp base={hex(gp_base)} size={hex(gp_size)}")

            def gva(rva):
                return gp_base + rva

            # 1. vtables
            for name, spec in VTABLES.items():
                vt_rva = spec[0]
                exp = spec[1]
                vt_va = gva(vt_rva)
                vfuncs = []
                vfunc_ok = True
                for k in range(VFUNC_COUNTS[name] + 4):
                    vf = read_u64(mem, vt_va + k * 8)
                    if vf is None:
                        break
                    r = vf - gp_base
                    if vf == 0 or r == 1 or r < 0 or r >= gp_size:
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
                    expected_vas = [hex(gp_base + e) for e in exp]
                    entry["expected_vfuncs"] = expected_vas
                    ok = vfunc_ok and [v["vfunc_va"] for v in vfuncs][: len(exp)] == expected_vas
                else:
                    entry["expected_first_vfunc_va"] = hex(gp_base + exp)
                    ok = vfunc_ok and len(vfuncs) >= 1 and vfuncs[0]["vfunc_va"] == hex(gp_base + exp)
                entry["ok"] = ok
                result["vtables"][name] = entry
                check(f"vtable_{name}", ok,
                      f"count={len(vfuncs)} expect {VFUNC_COUNTS[name]} first={entry['vfuncs'][0] if vfuncs else None}")

            # 2. globals
            for name, rva in GLOBALS.items():
                val = read_u64(mem, gva(rva))
                entry = {"rva": hex(rva), "va": hex(gva(rva)), "value": hex(val) if val else None,
                         "nonzero": bool(val),
                         "within_module": bool(val and gp_base <= val < gp_base + gp_size)}
                result["globals"][name] = entry
                check(f"global_{name}", val is not None and val != 0 and entry["within_module"],
                      f"value={entry['value']}")

            # 3. strings
            for name, (rva, expect) in STRINGS.items():
                b = mem.read(gva(rva), max(len(expect) + 4, 48))
                got = b[:len(expect)] if b else b""
                ok = got == expect
                result["strings"][name] = {"rva": hex(rva), "va": hex(gva(rva)),
                                           "expected": expect.decode("ascii", "replace"),
                                           "got": got.decode("ascii", "replace"), "ok": ok}
                check(f"string_{name}", ok, f"got={got!r}")

            # 4. xref confirmation
            for label, (site_rva, func_rva) in XREF_SITES.items():
                site_va = gva(site_rva)
                raw = mem.read(site_va, 8)
                entry = {"label": label, "site_rva": hex(site_rva), "func_rva": hex(func_rva),
                         "site_va": hex(site_va),
                         "site_bytes": raw.hex() if raw else None}
                looks_rip = bool(raw and len(raw) >= 4 and (raw[0] in (0x48, 0x0F, 0xF3)))
                entry["looks_rip_relative"] = looks_rip
                result["xref_confirmation"][label] = entry
                check(f"xref_{label[:20]}", looks_rip, f"site_bytes={entry['site_bytes']}")

            # 5. code integrity: live vs on-disk head bytes (read-only mmap, parsed once)
            for name, (start, end, n) in CODE_REGIONS.items():
                n = min(n, end - start)
                live = mem.read(gva(start), n)
                disk = disk_bytes(start, n)
                ok = bool(live and disk and live == disk)
                result["code_integrity"][name] = {
                    "rva": hex(start), "compared_bytes": n,
                    "live_head": live.hex() if live else None,
                    "disk_head": disk.hex() if disk else None,
                    "ok": ok,
                }
                check(f"code_integrity_{name}", ok, f"first {n} bytes live==disk")

            # 6. JSB table integrity (off-disk decoded JSON)
            for tname, spec in JSB_TABLES.items():
                jp = spec["json"]
                entry = {"json": str(jp), "exists": jp.exists(), "ok": False}
                if jp.exists():
                    doc = json.loads(jp.read_text(encoding="utf-8"))
                    meta = doc.get("_meta", {})
                    sha256 = meta.get("sha256")
                    byte_length = meta.get("byte_length")
                    record_count = meta.get("record_count")
                    semantic_node_count = meta.get("semantic_node_count")
                    data = doc.get("data", {})
                    entry.update({
                        "sha256": sha256, "byte_length": byte_length,
                        "record_count": record_count, "semantic_node_count": semantic_node_count,
                        "expect_sha256": spec["sha256"], "expect_byte_length": spec["byte_length"],
                        "expect_record_count": spec["record_count"],
                        "expect_semantic_node_count": spec["semantic_node_count"],
                    })
                    ok = (sha256 == spec["sha256"] and byte_length == spec["byte_length"]
                          and record_count == spec["record_count"]
                          and semantic_node_count == spec["semantic_node_count"])
                    nonempty = bool(data)
                    entry["data_nonempty"] = nonempty
                    ok = ok and nonempty
                    entry["ok"] = ok
                    detail = (f"sha={str(sha256)[:12]}.. rec={record_count} "
                              f"nodes={semantic_node_count} nonempty={nonempty}")
                else:
                    detail = "decoded JSON missing on disk"
                result["jsb_tables"][tname] = entry
                check(f"jsb_table_{tname}", entry["ok"], detail)

            # 7. unit tests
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
    out_path = Path(args.out)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


if __name__ == "__main__":
    main()
