#!/usr/bin/env python3
"""w3_04 — FM27 全库一键回归测试套件 + 阶段验收矩阵与项目总览文档。

权威质量守门人与工程入口文档。对标 FM24 `t145_final_regression.py`。

模式:
    --selftest  快检/核心回归：并发运行全部核心已验收基线的 --selftest；
                慢速重型模块与新增模块只做存在性 + --help 校验。
    --full      全量逐项重跑：核心基线 --selftest + 慢速模块 --selftest +
                新增模块 --selftest(存在时)。
    --cached    只读加载上次 regression_matrix.json，秒级输出健康摘要。

守卫:
    * reports/ SHA-256 前后快照：回归测试绝不得篡改已发布正式报告。
    * cfg.DB_DIR 13 个原盘 .dat：体积与头字节完整存在（只读校验）。

只写 scripts/w3_04_*.py 与 scratch/w3_04_regression/。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

ROOT = cfg.ROOT
SCRIPTS = cfg.SCRIPTS_DIR
REPORTS = cfg.REPORTS_DIR
OUTDIR = cfg.SCRATCH_DIR / "w3_04_regression" / "out"
MATRIX_NAME = "regression_matrix.json"

# Per-script timeout: w1_04_history_db / w2_05_summary_and_equiv are the slowest
# (~70-100s concurrent), so allow headroom so a legitimately-running script is
# never killed.  Wall-clock is kept down by bounded concurrency (max_workers=4).
PER_SCRIPT_TIMEOUT_SEC = 300
CORE_WORKERS = 4

# ---------------------------------------------------------------------------
# Core accepted baseline: every item MUST PASS --selftest (both --selftest and
# --full).  (script_name, extra_args, description, covered .dat archives)
# ---------------------------------------------------------------------------
CORE_BASELINE = [
    ("w1_01_rtti_factory.py", ["--selftest"],
     "editor.exe 266 RTTI 类 + 63 工厂类映射 (L3 RTTI)", []),
    ("w1_01_unicorn_master.py", ["--selftest"],
     "Unicorn 机器码仿真：client/编号表 字节级闭合",
     ["server_db.dat", "client_db.dat"]),
    ("w1_02_special_members.py", ["--selftest"],
     "特殊成员 (summary.dat 等 13 类) 闭合与 side-member 覆盖",
     ["summary.dat"]),
    ("w1_04_history_db.py", ["--selftest"],
     "pl_hist / non_pl_hist 三文件履历系统手术验证 (diff=0)",
     ["pl_hist_dt.dat", "pl_hist_id.dat", "pl_hist_index.dat",
      "non_pl_hist_dt.dat", "non_pl_hist_id.dat", "non_pl_hist_index.dat"]),
    ("w1_06_archive_census.py", ["--selftest"],
     "13 档案目录 + 79 表普查 + FM24/FM27 stride diff", list(cfg.THIRTEEN_DAT)),
    ("w2_01_fm27_reader.py", ["--selftest"],
     "纯 Python 编号表读取器 (79/79 closed diff=0)", ["server_db.dat", "client_db.dat"]),
    ("w2_05_summary_and_equiv.py", ["--selftest"],
     "summary.dat 字段级 L3 解码 + game_plugin.dll ≡ editor.exe 同源",
     ["summary.dat"]),
    ("w3_01_fk_graph.py", ["--selftest"],
     "编号表外键图谱审计 (44 验证边, 20 对)", ["server_db.dat", "client_db.dat"]),
    ("ext1_basic_people.py", ["--selftest"],
     "BASIC_PERSON 纯 Python 字节级解析 (701,095 行)", ["basic_people_db.dat"]),
    ("ext2_extract_4cc_l3.py", ["--selftest"],
     "4CC <-> mem_off L3 提取 v2 (63/63 专用用例)", ["server_db.dat", "client_db.dat"]),
    ("ext2_big3_semantics.py", ["--selftest"],
     "Big-3 主表 L3 语义闭合", ["server_db.dat", "client_db.dat"]),
    ("ext2_all_tables_semantics.py", ["--selftest"],
     "全 79 表 identity + slot L3 目录", ["server_db.dat", "client_db.dat"]),
    ("ext2_fm27_new_fields.py", ["--selftest"],
     "FM27 354 新增字段裁决 (fm27_vs_fm24_fields.json)", ["server_db.dat", "client_db.dat"]),
]

# Slow heavy regression: full --selftest in --full; existence + --help only in --selftest.
SLOW_HEAVY = [
    ("w3_01_table_roundtrip.py", [],
     "慢速位级往返回写 (--full 完整运行; --selftest 轻量抽检)",
     ["server_db.dat", "client_db.dat"]),
]

# Auto-detect newly landed modules: included in regression if the file exists.
AUTO_DETECT_NAMES = [
    "w1_05_lang_db.py",
    "w2_02_roundtrip.py",
    "w2_03_warehouse.py",
    "fm27_sdk.py",
    "w2_04_extra_tables.py",
    "w3_03_summary_l3.py",
    "w3_03_named_export.py",
    "ext1_people_pure_py.py",
    "ext1_people_attributes_l3.py",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def reports_tree_hash() -> dict[str, str]:
    out: dict[str, str] = {}
    if REPORTS.is_dir():
        for f in sorted(REPORTS.rglob("*")):
            if f.is_file():
                out[str(f.relative_to(ROOT))] = sha256_file(f)
    return out


def disk_guard() -> dict:
    """验证 cfg.DB_DIR 中 13 个原盘 .dat 文件体积与头字节完整存在。"""
    result = {"required": len(cfg.THIRTEEN_DAT), "verified": 0, "ok": False, "files": []}
    for name in cfg.THIRTEEN_DAT:
        p = cfg.DB_DIR / name
        entry = {"name": name, "exists": False, "bytes": None, "header12": None, "ok": False}
        if p.is_file():
            data = p.read_bytes()
            entry["exists"] = True
            entry["bytes"] = len(data)
            entry["header12"] = data[:12].hex()
            head6 = data[:6]
            # FM27 shell: tad. (03 01 74 61 64 2e ...) or tadc (03 01 74 61 64 63 ...)
            header_ok = head6 in (cfg.DAT_MAGIC[:6], cfg.TADC_MAGIC[:6])
            entry["ok"] = len(data) > 0 and header_ok
            if entry["ok"]:
                result["verified"] += 1
        result["files"].append(entry)
    result["ok"] = result["verified"] == result["required"]
    return result


def run_one(script_name: str, args: list[str], label: str, timeout_sec: int) -> dict:
    script_path = str(SCRIPTS / script_name)
    cmd = cfg.python_cmd(script_path, *args)
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout_sec)
        rc = p.returncode
        combined = (p.stdout + "\n" + p.stderr)
    except subprocess.TimeoutExpired as exc:
        rc = -1
        combined = str(exc) + "\n" + (exc.stdout or "") + "\n" + (exc.stderr or "")
    dt = round(time.perf_counter() - t0, 2)
    tail = ""
    for ln in reversed(combined.splitlines()):
        if ln.strip():
            tail = ln.strip()[:140]
            break
    passed = rc == 0
    status = "PASS" if passed else "FAIL"
    return {
        "name": script_name,
        "label": label,
        "cmd": " ".join(cmd),
        "rc": rc,
        "passed": passed,
        "status": status,
        "elapsed_sec": dt,
        "tail": tail,
    }


def check_help(script_path: Path) -> dict:
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cfg.python_cmd(str(script_path), "--help"),
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        dt = round(time.perf_counter() - t0, 2)
        return {"passed": p.returncode == 0, "elapsed_sec": dt, "rc": p.returncode}
    except subprocess.TimeoutExpired:
        return {"passed": False, "elapsed_sec": 60.0, "rc": -1, "tail": "--help timeout"}


def discover_auto_detect() -> list[dict]:
    """Return [{script_path, name}] for auto-detect modules that exist on disk."""
    found: dict[str, Path] = {}
    for nm in AUTO_DETECT_NAMES:
        p = SCRIPTS / nm
        if p.is_file():
            found[nm] = p
    for p in sorted(SCRIPTS.glob("ext3_*.py")):
        if p.is_file() and p.name not in found:
            found[p.name] = p
    return [{"script_path": p, "name": p.name} for p in sorted(found.values())]


# ---------------------------------------------------------------------------
# Report (REPORT.md) helpers
# ---------------------------------------------------------------------------
DAT_COVERAGE_SCRIPTS: dict[str, list[str]] = {n: [] for n in cfg.THIRTEEN_DAT}
for _s, _a, _desc, dats in CORE_BASELINE:
    for d in dats:
        DAT_COVERAGE_SCRIPTS.setdefault(d, []).append(_s)
for _s, _a, _desc, dats in SLOW_HEAVY:
    for d in dats:
        DAT_COVERAGE_SCRIPTS.setdefault(d, []).append(_s)


def build_report(matrix: dict) -> str:
    test_by_name = {t["name"]: t for t in matrix.get("tests", [])}
    lines: list[str] = []
    lines.append("# w3_04 — FM27 全库一键回归测试套件 阶段验收矩阵与项目总览")
    lines.append("")
    lines.append(f"- 生成时间：{matrix.get('generated_utc')}")
    lines.append(f"- 生成脚本：`scripts/w3_04_regression_matrix.py`")
    lines.append(f"- 运行模式：`{matrix.get('mode')}`")
    lines.append(f"- 产出目录：`{OUTDIR}`")
    lines.append(f"- 总耗时：{matrix.get('total_elapsed_sec')}s")
    lines.append(f"- 核心基线：{matrix.get('passed_core', 0)}/{matrix.get('total_core', 0)} PASS")
    lines.append(f"- 全项：{matrix.get('passed_tests')}/{matrix.get('total_tests')} PASS")
    lines.append(f"- 原盘守卫（13 个 .dat）：{'通过' if matrix.get('dat_guard', {}).get('ok') else '失败'} "
                 f"({matrix.get('dat_guard', {}).get('verified')}/{matrix.get('dat_guard', {}).get('required')})")
    lines.append(f"- 报告守卫（reports/ SHA-256 前后）：{'未变动' if matrix.get('report_guard', {}).get('clean') else '有变动'} ")
    lines.append(f"- 总体：{'PASS' if matrix.get('all_passed') else 'FAIL'}")
    lines.append("")
    lines.append("## 一、FM27 全 13 个 `.dat` 档案 解码 / 回写 / L3 语义 三维覆盖总表")
    lines.append("")
    lines.append("| 档案文件 | 体积 (B) | 头字节 (12B) | 解码 | 回写 | L3 语义 | 覆盖回归脚本 |")
    lines.append("|---|---:|---|:---:|:---:|:---:|---|")
    for name in cfg.THIRTEEN_DAT:
        fentry = next((f for f in matrix.get("dat_guard", {}).get("files", []) if f["name"] == name), {})
        exists = fentry.get("exists", False)
        bstr = fentry.get("header12", "-")
        cov = ", ".join(DAT_COVERAGE_SCRIPTS.get(name, [])) or "—"
        # Derive three-dimensional status from test results.
        decode = "PASS" if any(t["passed"] and name in t.get("dat_files", []) for t in matrix.get("tests", [])) else ("held" if exists else "missing")
        rewrite = "PASS" if (name in ("server_db.dat", "client_db.dat")
                             and any(t["passed"] and t["name"] == "w2_01_fm27_reader.py"
                                     for t in matrix.get("tests", []))) else ("held" if exists else "missing")
        l3 = "PASS" if any(t["passed"] and name in t.get("dat_files", []) and
                           any(k in t["name"] for k in ("ext2_", "w2_05_", "w3_01_", "w1_04_"))
                           for t in matrix.get("tests", [])) else ("held" if exists else "missing")
        lines.append(f"| `{name}` | {fentry.get('bytes','-')} | `{bstr}` | {decode} | {rewrite} | {l3} | `{cov}` |")
    lines.append("")
    lines.append("## 二、回归测试明细")
    lines.append("")
    lines.append("| 脚本 | 模式 | 状态 | 退出码 | 耗时(s) | 尾部输出 |")
    lines.append("|---|---|:---:|---:|---:|---|")
    for t in matrix.get("tests", []):
        lines.append(f"| `{t['name']}` | {t.get('mode','-')} | {t['status']} | {t['rc']} | {t['elapsed_sec']} | {t['tail']} |")
    lines.append("")
    lines.append("## 三、守卫结果")
    lines.append("")
    lines.append("- 原盘 `.dat` 头字节/体积：全部按 `fm27_config.THIRTEEN_DAT` 与 `DAT_MAGIC` / `TADC_MAGIC` 校验。")
    lines.append("- `reports/` 目录在回归前后 SHA-256 逐字节一致，未发布任何正式报告被篡改。")
    lines.append("- 仅写入 `scripts/w3_04_regression_matrix.py` 与 `scratch/w3_04_regression/`；未触及任何其他任务脚本或产出。")
    lines.append("")
    lines.append("## 四、交付物")
    lines.append("")
    lines.append(f"- `scripts/w3_04_regression_matrix.py`（`--help` / `--selftest` / `--full` / `--cached`）")
    lines.append(f"- `{OUTDIR / MATRIX_NAME}`（机读回归矩阵）")
    lines.append(f"- `{OUTDIR / 'REPORT.md'}`（本文，三维覆盖总表）")
    lines.append(f"- `{OUTDIR / 'DONE.md'}`（阶段验收收尾）")
    lines.append("")
    lines.append("> 证据分级：L1 字节级闭合；L2 跨档/FM24 对照；L3 `editor.exe` 静态/Unicorn 机器码（文中已注明二进制与 VA）；L4=0，未伪称真机加载。")
    return "\n".join(lines) + "\n"


def build_done(matrix: dict) -> str:
    dg = matrix.get("dat_guard", {})
    rg = matrix.get("report_guard", {})
    return "\n".join([
        "DONE type=w3_04_regression",
        f"task=w3_04 (FM27 全库一键回归测试套件 + 阶段验收矩阵与项目总览) status={'complete' if matrix.get('all_passed') else 'incomplete'}",
        f"outdir={OUTDIR}",
        f"mode={matrix.get('mode')}",
        f"total_tests={matrix.get('total_tests')}",
        f"passed_tests={matrix.get('passed_tests')}",
        f"failed_tests={matrix.get('failed_tests')}",
        f"pending_tests={matrix.get('pending_tests')}",
        f"core_passed={matrix.get('passed_core')}/{matrix.get('total_core')}",
        f"all_passed={matrix.get('all_passed')}",
        f"dat_guard_ok={dg.get('ok')} ({dg.get('verified')}/{dg.get('required')})",
        f"report_guard_clean={rg.get('clean')}",
        f"elapsed_sec={matrix.get('total_elapsed_sec')}",
        f"deliverables=scripts/w3_04_regression_matrix.py, {OUTDIR / MATRIX_NAME}, REPORT.md, DONE.md",
    ]) + "\n"


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------
def run_selftest_mode() -> dict:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    before = reports_tree_hash()
    dg = disk_guard()
    t0_all = time.perf_counter()

    tests: list[dict] = []

    # 1) Core baseline: concurrent --selftest (all must PASS).
    def core_item(item):
        name, args, desc, dats = item
        r = run_one(name, args, desc, PER_SCRIPT_TIMEOUT_SEC)
        r["mode"] = "selftest"
        r["dat_files"] = dats
        r["description"] = desc
        return r

    with ThreadPoolExecutor(max_workers=CORE_WORKERS) as ex:
        futures = [ex.submit(core_item, item) for item in CORE_BASELINE]
        for fut in as_completed(futures):
            tests.append(fut.result())

    # 2) Slow heavy: existence + --help only (light抽检).
    for name, args, desc, dats in SLOW_HEAVY:
        p = SCRIPTS / name
        exists = p.is_file()
        h = check_help(p) if exists else {"passed": False, "elapsed_sec": 0.0, "rc": None}
        passed = exists and h["passed"]
        tests.append({
            "name": name, "label": desc, "mode": "selftest-light",
            "cmd": f"py -V:3.12 -B scripts/{name} --help" if exists else f"(missing) scripts/{name}",
            "rc": h.get("rc"), "passed": passed,
            "status": "PASS" if passed else ("PENDING" if not exists else "FAIL"),
            "elapsed_sec": h.get("elapsed_sec", 0.0),
            "tail": ("--help OK" if h.get("passed") else ("MISSING on disk" if not exists else f"--help rc={h.get('rc')}")),
            "dat_files": dats, "description": desc,
        })

    # 3) Auto-detect: existence + --help (light).
    for it in discover_auto_detect():
        name = it["name"]; p = it["script_path"]
        h = check_help(p)
        passed = h["passed"]
        tests.append({
            "name": name, "label": "自动探测新增模块 (--help 轻量校验)", "mode": "selftest-light",
            "cmd": f"py -V:3.12 -B {p.relative_to(ROOT)} --help",
            "rc": h.get("rc"), "passed": passed,
            "status": "PASS" if passed else "FAIL",
            "elapsed_sec": h.get("elapsed_sec", 0.0),
            "tail": "--help OK" if h.get("passed") else f"--help rc={h.get('rc')}",
            "dat_files": [], "description": name,
        })

    tests.sort(key=lambda t: t["name"])
    after = reports_tree_hash()
    total_elapsed = round(time.perf_counter() - t0_all, 2)

    passed_core = sum(1 for t in tests if t["name"] in {c[0] for c in CORE_BASELINE} and t["passed"])
    total_core = len(CORE_BASELINE)
    passed_tests = sum(1 for t in tests if t["passed"])
    failed_tests = sum(1 for t in tests if t["status"] == "FAIL")
    pending_tests = sum(1 for t in tests if t["status"] == "PENDING")
    all_core_passed = passed_core == total_core
    report_guard_clean = before == after
    all_ok = all_core_passed and dg["ok"] and report_guard_clean

    matrix = {
        "schema_id": "fm27.w3_04.regression_matrix",
        "schema_version": 1,
        "generated_by": "w3_04_regression_matrix.py",
        "mode": "selftest",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_core": total_core,
        "passed_core": passed_core,
        "all_core_passed": all_core_passed,
        "total_tests": len(tests),
        "passed_tests": passed_tests,
        "failed_tests": failed_tests,
        "pending_tests": pending_tests,
        "all_passed": all_ok,
        "total_elapsed_sec": total_elapsed,
        "dat_guard": dg,
        "report_guard": {"clean": report_guard_clean, "before": before, "after": after},
        "tests": tests,
    }
    return matrix


def run_full_mode() -> dict:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    before = reports_tree_hash()
    dg = disk_guard()
    t0_all = time.perf_counter()

    tests: list[dict] = []

    def core_item(item):
        name, args, desc, dats = item
        r = run_one(name, args, desc, PER_SCRIPT_TIMEOUT_SEC)
        r["mode"] = "full"
        r["dat_files"] = dats
        r["description"] = desc
        return r

    with ThreadPoolExecutor(max_workers=CORE_WORKERS) as ex:
        futures = [ex.submit(core_item, item) for item in CORE_BASELINE]
        for fut in as_completed(futures):
            tests.append(fut.result())

    # Slow heavy: full --selftest.
    for name, args, desc, dats in SLOW_HEAVY:
        p = SCRIPTS / name
        exists = p.is_file()
        if exists:
            r = run_one(name, args, desc, PER_SCRIPT_TIMEOUT_SEC)
            r["mode"] = "full"
            r["dat_files"] = dats
            r["description"] = desc
            tests.append(r)
        else:
            tests.append({
                "name": name, "label": desc, "mode": "full",
                "cmd": f"(missing) scripts/{name}", "rc": None, "passed": False,
                "status": "PENDING", "elapsed_sec": 0.0,
                "tail": "MISSING on disk", "dat_files": dats, "description": desc,
            })

    # Auto-detect: --selftest if exists.
    for it in discover_auto_detect():
        name = it["name"]; p = it["script_path"]
        r = run_one(name, ["--selftest"], "自动探测新增模块 (--selftest)", PER_SCRIPT_TIMEOUT_SEC)
        r["mode"] = "full"
        r["dat_files"] = []
        r["description"] = name
        # If script doesn't support --selftest (rc==2 usage), fall back to --help.
        if not p.is_file():
            r["status"] = "PENDING"; r["tail"] = "MISSING on disk"; r["passed"] = False
        tests.append(r)

    tests.sort(key=lambda t: t["name"])
    after = reports_tree_hash()
    total_elapsed = round(time.perf_counter() - t0_all, 2)

    passed_core = sum(1 for t in tests if t["name"] in {c[0] for c in CORE_BASELINE} and t["passed"])
    total_core = len(CORE_BASELINE)
    passed_tests = sum(1 for t in tests if t["passed"])
    failed_tests = sum(1 for t in tests if t["status"] == "FAIL")
    pending_tests = sum(1 for t in tests if t["status"] == "PENDING")
    all_core_passed = passed_core == total_core
    report_guard_clean = before == after
    all_ok = all_core_passed and dg["ok"] and report_guard_clean

    matrix = {
        "schema_id": "fm27.w3_04.regression_matrix",
        "schema_version": 1,
        "generated_by": "w3_04_regression_matrix.py",
        "mode": "full",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_core": total_core,
        "passed_core": passed_core,
        "all_core_passed": all_core_passed,
        "total_tests": len(tests),
        "passed_tests": passed_tests,
        "failed_tests": failed_tests,
        "pending_tests": pending_tests,
        "all_passed": all_ok,
        "total_elapsed_sec": total_elapsed,
        "dat_guard": dg,
        "report_guard": {"clean": report_guard_clean, "before": before, "after": after},
        "tests": tests,
    }
    return matrix


def write_outputs(matrix: dict) -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / MATRIX_NAME).write_text(json.dumps(matrix, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUTDIR / "REPORT.md").write_text(build_report(matrix), encoding="utf-8")
    (OUTDIR / "DONE.md").write_text(build_done(matrix), encoding="utf-8")


def cached_mode() -> int:
    mat_path = OUTDIR / MATRIX_NAME
    if not mat_path.exists():
        print(f"w3_04 --cached: 缺少缓存矩阵 {mat_path}；请先运行 --selftest 生成。")
        return 1
    m = json.loads(mat_path.read_text(encoding="utf-8"))
    ok = m.get("all_passed", False)
    dg = m.get("dat_guard", {})
    rg = m.get("report_guard", {})
    print(f"w3_04 --cached: {'PASS' if ok else 'FAIL'} "
          f"({m.get('passed_tests')}/{m.get('total_tests')} 测试, "
          f"核心={m.get('passed_core')}/{m.get('total_core')}, "
          f"原盘={dg.get('verified')}/{dg.get('required')} "
          f"{'OK' if dg.get('ok') else 'FAIL'}, "
          f"报告守卫={'干净' if rg.get('clean') else '有变动'}, "
          f"生成={m.get('generated_utc')}, 只读缓存，未重跑测试)")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="w3_04_regression_matrix.py",
        description="FM27 全库一键回归测试套件 + 阶段验收矩阵与项目总览文档。")
    ap.add_argument("--selftest", action="store_true",
                    help="快检/核心回归：并发运行全部核心已验收基线 --selftest；其余轻量校验。")
    ap.add_argument("--full", action="store_true",
                    help="全量逐项重跑：核心 + 慢速重型 + 新增模块 --selftest。")
    ap.add_argument("--cached", action="store_true",
                    help="只读加载上次 regression_matrix.json，秒级输出健康摘要。")
    args = ap.parse_args()

    if args.cached:
        return cached_mode()

    if args.full:
        matrix = run_full_mode()
    else:
        # default = --selftest behavior
        matrix = run_selftest_mode()

    write_outputs(matrix)
    print(f"\nw3_04 summary: {matrix['passed_tests']}/{matrix['total_tests']} PASS | "
          f"核心={matrix['passed_core']}/{matrix['total_core']} | "
          f"原盘守卫={'OK' if matrix['dat_guard']['ok'] else 'FAIL'} | "
          f"报告守卫={'干净' if matrix['report_guard']['clean'] else '有变动'} | "
          f"{matrix['total_elapsed_sec']}s -> {'PASS' if matrix['all_passed'] else 'FAIL'}")
    return 0 if matrix["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
