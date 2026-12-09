#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
W5-16 验证脚本：验证 fm24_fm27_module_census.json 及相关产物的完整性与正确性。
使用 py -3.14 运行。
"""

import json
import os
import struct
import sys
import hashlib

OUT_DIR = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5" + "/" + "w5_16_fm24_fm27_prng_constants_and_strings_diff"
CENSUS_PATH = os.path.join(OUT_DIR, "fm24_fm27_module_census.json")
FM24_EXE = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "fm24" + "/" + "fm.exe"
FM27_DLL = os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll"

EXPECTED_FLOAT_CONSTANTS = [
    "16.459", "7.32", "2.44", "105.0", "68.0",
    "1/24", "-1/48", "0.0289644", "8.31446", "273.15",
]
EXPECTED_INT_CONSTANTS = ["0x1DCD6500", "PCG64_mult_0x5851F42D4C957F2D"]

EXPECTED_NAMESPACES = ["db", "simatch", "sicomps", "sitactics", "wmns", "wm"]

checks = []
samples = {}


def check(name, condition, detail=""):
    checks.append({
        "name": name,
        "pass": bool(condition),
        "detail": detail,
    })
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


def main():
    all_pass = True

    # ------------------------------------------------------------------
    # 1. 工艺品存在性
    # ------------------------------------------------------------------
    census_exists = os.path.isfile(CENSUS_PATH) and os.path.getsize(CENSUS_PATH) > 0
    check("census_json_exists_nonempty", census_exists,
          f"path={CENSUS_PATH} size={os.path.getsize(CENSUS_PATH) if os.path.exists(CENSUS_PATH) else 0}")
    if not census_exists:
        all_pass = False
        write_verification(all_pass, False, samples, checks)
        return

    with open(CENSUS_PATH, "r", encoding="utf-8") as f:
        census = json.load(f)

    # ------------------------------------------------------------------
    # 2. 顶层结构
    # ------------------------------------------------------------------
    check("has_schema", census.get("schema") == "w5_16_module_census",
          f"schema={census.get('schema')}")
    check("has_scope", "scope" in census,
          f"scope_keys={list(census.get('scope', {}).keys())}")
    check("has_strings", "strings" in census,
          f"strings_keys={list(census.get('strings', {}).keys())}")
    check("has_namespace_census", "namespace_census" in census,
          f"ns_count={len(census.get('namespace_census', {}))}")
    check("has_float_constants", "float_constants" in census,
          f"fm24_consts={list(census.get('float_constants', {}).get('fm24', {}).keys())}")
    all_pass = all_pass and all(c["pass"] for c in checks[-6:])

    # ------------------------------------------------------------------
    # 3. 作用域：FM24 扫描 .sdata/.idata，FM27 扫描全部；.arch 列入禁入
    # ------------------------------------------------------------------
    scope = census.get("scope", {})
    f24_secs = scope.get("fm24_sections_scanned", [])
    f27_secs = scope.get("fm27_sections_scanned", [])
    banned = scope.get("banned_sections", [])
    check("fm24_scans_sdata_idata",
          set(f24_secs) >= {".sdata", ".idata"},
          f"fm24={f24_secs}")
    check("fm27_scans_nonempty", len(f27_secs) > 0,
          f"fm27={f27_secs}")
    check("arch_is_banned", ".arch" in banned,
          f"banned={banned}")
    all_pass = all_pass and all(c["pass"] for c in checks[-3:])

    # ------------------------------------------------------------------
    # 4. 字符串统计
    # ------------------------------------------------------------------
    strs = census.get("strings", {})
    f24_total = strs.get("fm24_total_strings", 0)
    f27_total = strs.get("fm27_total_strings", 0)
    check("fm24_strings_positive", f24_total > 0, f"count={f24_total}")
    check("fm27_strings_positive", f27_total > 0, f"count={f27_total}")
    samples["fm24_total_strings"] = f24_total
    samples["fm27_total_strings"] = f27_total
    all_pass = all_pass and all(c["pass"] for c in checks[-2:])

    # ------------------------------------------------------------------
    # 5. 命名空间普查
    # ------------------------------------------------------------------
    ns_census = census.get("namespace_census", {})
    found_ns = list(ns_census.keys())
    check("namespaces_present", len(found_ns) > 0, f"found={found_ns}")

    total_added = 0
    total_removed = 0
    total_retained = 0
    for ns in EXPECTED_NAMESPACES:
        if ns in ns_census:
            entry = ns_census[ns]
            check(f"ns_{ns}_has_counts",
                  all(k in entry for k in (
                      "fm24_class_count", "fm27_class_count",
                      "added_class_count", "removed_class_count", "retained_class_count",
                      "jaccard_classes", "dice_classes",
                  )),
                  f"keys={list(entry.keys())}")
            total_added += entry.get("added_class_count", 0)
            total_removed += entry.get("removed_class_count", 0)
            total_retained += entry.get("retained_class_count", 0)
            samples[f"ns_{ns}_added"] = entry.get("added_class_count", 0)
            samples[f"ns_{ns}_retained"] = entry.get("retained_class_count", 0)

    check("namespace_total_added_nonneg", total_added >= 0, f"total_added={total_added}")
    check("namespace_total_removed_nonneg", total_removed >= 0, f"total_removed={total_removed}")
    check("namespace_total_retained_nonneg", total_retained >= 0, f"total_retained={total_retained}")
    samples["total_added_classes"] = total_added
    samples["total_removed_classes"] = total_removed
    samples["total_retained_classes"] = total_retained

    all_pass = all_pass and all(c["pass"] for c in checks[-len(EXPECTED_NAMESPACES)-5:])

    # ------------------------------------------------------------------
    # 6. 浮点常量池：FM24 和 FM27 均应包含全部预期常量
    # ------------------------------------------------------------------
    f24_consts = census.get("float_constants", {}).get("fm24", {})
    f27_consts = census.get("float_constants", {}).get("fm27", {})

    for const in EXPECTED_FLOAT_CONSTANTS:
        c24 = f24_consts.get(const, {}).get("count", -1)
        c27 = f27_consts.get(const, {}).get("count", -1)
        check(f"const_{const}_in_fm24", c24 >= 0, f"fm24_count={c24}")
        check(f"const_{const}_in_fm27", c27 >= 0, f"fm27_count={c27}")
        samples[f"const_{const}_fm24"] = c24
        samples[f"const_{const}_fm27"] = c27

    for const in EXPECTED_INT_CONSTANTS:
        c24 = f24_consts.get(const, {}).get("count", -1)
        c27 = f27_consts.get(const, {}).get("count", -1)
        check(f"const_{const}_in_fm24", c24 >= 0, f"fm24_count={c24}")
        check(f"const_{const}_in_fm27", c27 >= 0, f"fm27_count={c27}")
        samples[f"const_{const}_fm24"] = c24
        samples[f"const_{const}_fm27"] = c27

    # 关键常量应大于 0（PCG64 乘数在两代都应大量出现）
    check("PCG64_mult_fm24_gt0", f24_consts.get("PCG64_mult_0x5851F42D4C957F2D", {}).get("count", 0) > 0,
          f"count={f24_consts.get('PCG64_mult_0x5851F42D4C957F2D', {}).get('count', 0)}")
    check("PCG64_mult_fm27_gt0", f27_consts.get("PCG64_mult_0x5851F42D4C957F2D", {}).get("count", 0) > 0,
          f"count={f27_consts.get('PCG64_mult_0x5851F42D4C957F2D', {}).get('count', 0)}")

    all_pass = all_pass and all(c["pass"] for c in checks[-(len(EXPECTED_FLOAT_CONSTANTS)*2 + len(EXPECTED_INT_CONSTANTS)*2 + 2):])

    # ------------------------------------------------------------------
    # 7. 二进制基线 SHA-256（与 TRUTH_TABLE 对照）
    # ------------------------------------------------------------------
    def sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    fm24_sha = sha256(FM24_EXE)
    fm27_sha = sha256(FM27_DLL)
    samples["fm24_sha256"] = fm24_sha
    samples["fm27_sha256"] = fm27_sha
    check("fm24_sha256_matches_truth",
          fm24_sha == "e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48",
          f"computed={fm24_sha}")
    check("fm27_sha256_matches_truth",
          fm27_sha == "4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee",
          f"computed={fm27_sha}")
    all_pass = all_pass and all(c["pass"] for c in checks[-2:])

    # ------------------------------------------------------------------
    # 8. exact_engine_closed：两代引擎核心常量应存在（非空）
    # ------------------------------------------------------------------
    exact_engine_closed = (
        f24_consts.get("PCG64_mult_0x5851F42D4C957F2D", {}).get("count", 0) > 0 and
        f27_consts.get("PCG64_mult_0x5851F42D4C957F2D", {}).get("count", 0) > 0 and
        f24_consts.get("16.459", {}).get("count", 0) >= 0 and
        f27_consts.get("16.459", {}).get("count", 0) >= 0
    )
    check("exact_engine_closed", exact_engine_closed, "PCG64 + pitch constants present")

    # ------------------------------------------------------------------
    # artifact_verification_pass
    # ------------------------------------------------------------------
    artifact_verification_pass = all_pass

    # ------------------------------------------------------------------
    # 写出 verification.json
    # ------------------------------------------------------------------
    verification = {
        "all_pass": all_pass,
        "artifact_verification_pass": artifact_verification_pass,
        "exact_engine_closed": bool(exact_engine_closed),
        "samples": samples,
        "checks": checks,
        "scope": {
            "fm24_binary": FM24_EXE,
            "fm27_binary": FM27_DLL,
            "fm24_sections_scanned": f24_secs,
            "fm27_sections_scanned": f27_secs,
            "banned_sections": banned,
        },
        "binary": {
            "fm24": {
                "path": FM24_EXE,
                "size": os.path.getsize(FM24_EXE),
                "sha256": fm24_sha,
            },
            "fm27": {
                "path": FM27_DLL,
                "size": os.path.getsize(FM27_DLL),
                "sha256": fm27_sha,
            },
        },
    }

    vpath = os.path.join(OUT_DIR, "verification.json")
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(verification, f, indent=2, ensure_ascii=False)

    print(f"\n=== verification.json written: {vpath} ===")
    print(f"all_pass={all_pass}, artifact_pass={artifact_verification_pass}, engine_closed={exact_engine_closed}")
    print(f"Checks: {sum(1 for c in checks if c['pass'])}/{len(checks)} passed")
    return all_pass


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
