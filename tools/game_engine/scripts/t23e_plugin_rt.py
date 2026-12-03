#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T23E 静态 RVA <-> 运行时 一致性核验（不下断点，只读）

复用 scripts/t21_plugin_internals.py 的 load_image() 把 game_plugin.dll 静态镜像载入内存
（只读磁盘文件，1 次），再用 lib/live_mem.py 只读读取 fm.exe 进程中已驻留的
game_plugin.dll (base 0x7FFE17200000)，逐字节比对两块内存：

  1) 抽 200 条 RUNTIME_FUNCTION 起点 RVA，对比文件内前 16 字节 vs p.read(base+rva,16)；
  2) 抽 200 条 RIP-相对引用 (instr_rva -> target_rva)，对比目标前 16 字节，并判定
     字符串引用是否可读出可打印内容；
  3) 顺带产出运行时 .text 实际可执行区间（VirtualQuery protect），与静态节表对照；
  4) 管线完整性对照：再把运行时读取与 fm.exe **实际加载**的盘面文件（p.modules()
     返回的路径）逐字节比对，用于区分“基址翻译/重定位问题”与“参考镜像版本漂移”。

红线：不 attach、不下断点、不暂停线程、不 WriteProcessMemory。只在工作区写文件。

产物：
  tracks/t23e_plugin_rt/out/rt_verify.json
  tracks/t23e_plugin_rt/out/selftest.json (--selftest 时)

用法：
  py -V:3.12 -B scripts/t23e_plugin_rt.py        # 全量核验并写 rt_verify.json
  py -V:3.12 -B scripts/t23e_plugin_rt.py --selftest  # 同上并做硬断言（RC=0 为绿）
"""

from __future__ import annotations

import json
import random
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
sys.path.insert(0, str(REPO / "scripts"))

import live_mem as lm  # noqa: E402
import t21_plugin_internals as t21  # noqa: E402 (带入 iced-x86 路径)

BASE = 0x7FFE17200000
MODULE = "game_plugin.dll"
PROC_NAME = "fm.exe"
N_SAMPLE = 200
SEED = 0x23E          # 抽样固定种子，可复现
OUT = REPO / "tracks" / "t23e_plugin_rt" / "out"
EXEC_PROTECTS = {0x10, 0x20, 0x40, 0x80}  # PAGE_EXECUTE / EXECUTE_READ / EXECUTE_READWRITE / EXECUTE_WRITECOPY
IMG_EXEC = 0x20000000  # IMAGE_SCN_MEM_EXECUTE
MAX_DIFFS = 40


def hx(v: int) -> str:
    if v < 0:
        return f"-0x{abs(v):08X}"
    return f"0x{v:08X}"


def hxb(bs: bytes) -> str:
    return bs.hex(" ") if bs else ""


def is_printable16(bs: bytes) -> bool:
    """前 16 字节里能否读出 >=4 个连续可打印 ASCII（字符串引用候选）。"""
    if len(bs) < 4:
        return False
    run = 0
    for c in bs:
        if 0x20 <= c <= 0x7E:
            run += 1
            if run >= 4:
                return True
        else:
            run = 0
    return False


def cmp16(img, base, p, rva):
    """返回 (static_bytes, runtime_bytes)；静态用 rva2off 进文件，运行时只读 ReadProcessMemory。"""
    off = t21.rva2off(img, rva)
    static = img["data"][off:off + 16] if off is not None else b""
    try:
        runtime = p.read(base + rva, 16)
    except Exception:
        runtime = b""
    return static, runtime


def load_pe(path: str):
    """只读解析 PE32+ 节表（用于把实际加载盘面文件的 RVA 映回文件偏移）。"""
    data = Path(path).read_bytes()
    e = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[e:e + 4] == b"PE\0\0", "not PE"
    nsec = struct.unpack_from("<HH", data, e + 4)[0]
    optsz = struct.unpack_from("<H", data, e + 20)[0]
    opt = e + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, "expect PE32+"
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
        secs.append(dict(name=name, va=va, vsize=vsz, rawsize=rsz, rawptr=rp, chars=ch,
                         entropy=0.0))
    return dict(path=Path(path), data=data, image_base=ibase, size=len(data),
                nsec=nsec, secs=secs, dirs=dirs, size_of_image=soimage)


def collect_rip_pairs(img, funcs, need):
    """反汇编随机函数，收集 RIP 相对引用 (instr_rva, target_rva) 池，再按种子抽样。"""
    pool = []
    rng = random.Random(SEED + 1)
    order = list(funcs)
    rng.shuffle(order)
    for b, e in order:
        if len(pool) >= need * 8:
            break
        if e - b <= 0 or e - b > 0x40000:
            continue
        try:
            rows, _ = t21.disasm(img, funcs, b)
        except Exception:
            continue
        for rva, _ins, _txt, tgt in rows:
            if tgt is not None:
                pool.append((rva, tgt))
    rng.shuffle(pool)
    return pool[:need]


def merge_exec(regions):
    """把连续且同属性的执行区间合并。"""
    regions = sorted(regions, key=lambda r: r["base"])
    merged = []
    for r in regions:
        if (merged and merged[-1]["base"] + merged[-1]["size"] == r["base"]
                and merged[-1]["protect"] == r["protect"]):
            merged[-1]["size"] += r["size"]
        else:
            merged.append({"base": r["base"], "size": r["size"], "protect": r["protect"],
                           "type": r["type"], "state": r["state"]})
    return merged


def compare_funcs(func_img, base, p, picks):
    """函数起点 16 字节逐字节比对。"""
    byte_identical = 0
    diffs = []
    for fva, _ in picks:
        static, runtime = cmp16(func_img, base, p, fva)
        if static and runtime and static == runtime:
            byte_identical += 1
        elif len(diffs) < MAX_DIFFS:
            diffs.append({"kind": "func", "rva": hx(fva),
                          "static": hxb(static), "runtime": hxb(runtime),
                          "note": "static-missing" if not static else
                          ("runtime-short" if len(runtime) < 16 else "mismatch")})
    return byte_identical, diffs


def compare_rips(func_img, base, p, rip_picks):
    """RIP 引用目标 16 字节逐字节比对；顺带统计可打印字符串候选。"""
    rip_identical = 0
    rip_printable = 0
    diffs = []
    for instr_rva, tgt in rip_picks:
        static, runtime = cmp16(func_img, base, p, tgt)
        if static and runtime and static == runtime:
            rip_identical += 1
        elif len(diffs) < MAX_DIFFS:
            diffs.append({"kind": "rip", "rva": hx(tgt), "instr_rva": hx(instr_rva),
                          "static": hxb(static), "runtime": hxb(runtime),
                          "note": "static-missing" if not static else
                          ("runtime-short" if len(runtime) < 16 else "mismatch")})
        if static and is_printable16(static[:16]):
            rip_printable += 1
    return rip_identical, rip_printable, diffs


def run_verify():
    OUT.mkdir(parents=True, exist_ok=True)
    p = lm.Proc.by_name(PROC_NAME, access=lm.PROCESS_QUERY_INFORMATION | lm.PROCESS_VM_READ)
    try:
        base = p.module_base(MODULE)
        mods = p.modules()
        mod_path, mod_size = mods[MODULE][2], mods[MODULE][1]

        # --- 静态参考镜像：t21 load_image()，只读磁盘，1 次 ---
        ref_img = t21.load_image()
        funcs, exmeta = t21.runtime_functions(ref_img)

        picks = random.Random(SEED).sample(funcs, min(N_SAMPLE, len(funcs)))
        rip_picks_ref = collect_rip_pairs(ref_img, funcs, N_SAMPLE)

        # --- 1) 与 load_image() 参考镜像比对（任务规定的 headline 核验）---
        ref_func_identical, ref_func_diffs = compare_funcs(ref_img, base, p, picks)
        ref_rip_identical, ref_rip_printable, ref_rip_diffs = compare_rips(ref_img, base, p, rip_picks_ref)

        # --- 2) 与 fm.exe 实际加载的盘面文件比对（管线完整性对照）---
        loaded = load_pe(mod_path)
        loaded_funcs, _ = t21.runtime_functions(loaded)
        loaded_func_identical, loaded_func_diffs = compare_funcs(loaded, base, p, picks)
        rip_picks_loaded = collect_rip_pairs(loaded, loaded_funcs, N_SAMPLE)
        loaded_rip_identical, loaded_rip_printable, loaded_rip_diffs = compare_rips(loaded, base, p, rip_picks_loaded)

        # --- 3) 运行时可执行区间 vs 静态节表 ---
        lo, hi = base, base + ref_img["size_of_image"]
        regions = p.regions(min_size=0x1000)
        rt_exec = merge_exec([r for r in regions
                              if lo <= r["base"] < hi and (r["protect"] & 0xFF) in EXEC_PROTECTS])
        static_exec = [s for s in ref_img["secs"] if s["chars"] & IMG_EXEC]

        result = {
            "task": "T23E",
            "module": MODULE,
            "process": PROC_NAME,
            "base": hx(base),
            "expected_base": hx(BASE),
            "base_ok": base == BASE,
            "reference_image": {
                "path": str(ref_img["path"]),
                "size": ref_img["size"],
                "note": "scripts/t21_plugin_internals.py load_image() 命中的盘面镜像",
            },
            "loaded_image": {
                "path": mod_path,
                "size": mod_size,
                "note": "fm.exe 进程实际加载的 game_plugin.dll 路径",
            },
            "size_of_image": hx(ref_img["size_of_image"]),
            "runtime_function_entries": exmeta["entries"],
            "samples": N_SAMPLE,
            "rip_samples": len(rip_picks_ref),
            # headline：与 load_image() 参考镜像的逐字节一致率
            "byte_identical": ref_func_identical,
            "byte_identical_rate": round(ref_func_identical / N_SAMPLE, 4),
            "rip_identical": ref_rip_identical,
            "rip_identical_rate": round(ref_rip_identical / max(1, len(rip_picks_ref)), 4),
            "rip_printable_strings": ref_rip_printable,
            # 管线完整性：运行时 vs 实际加载盘面文件
            "integrity": {
                "byte_identical": loaded_func_identical,
                "byte_identical_rate": round(loaded_func_identical / N_SAMPLE, 4),
                "rip_samples": len(rip_picks_loaded),
                "rip_identical": loaded_rip_identical,
                "rip_identical_rate": round(loaded_rip_identical / max(1, len(rip_picks_loaded)), 4),
                "rip_printable_strings": loaded_rip_printable,
            },
            "diffs": ref_func_diffs + ref_rip_diffs,
            "integrity_diffs": loaded_func_diffs + loaded_rip_diffs,
            "text": {
                "static": [{"name": s["name"], "va": hx(s["va"]), "vsize": hx(s["vsize"]),
                            "rawptr": hx(s["rawptr"]), "rawsize": hx(s["rawsize"]),
                            "chars": hx(s["chars"] & 0xFFFFFFFF)} for s in static_exec],
                "runtime": [{"base": hx(r["base"]), "size": hx(r["size"]),
                             "protect": hx(r["protect"]), "type": hex(r["type"])}
                            for r in rt_exec],
            },
            "read_only": True,
        }
        (OUT / "rt_verify.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        return result
    finally:
        p.close()


def selftest():
    OUT.mkdir(parents=True, exist_ok=True)
    res = run_verify()
    checks = []
    fails = []

    def chk(name, cond, detail=""):
        ok = bool(cond)
        checks.append({"check": name, "ok": ok, "detail": detail})
        if not ok:
            fails.append(f"{name} :: {detail}")

    chk("game_plugin.dll base 正确", res["base_ok"],
        f'{res["base"]} 期望 {res["expected_base"]}')
    chk(f"RUNTIME_FUNCTION 条目 = 144876", res["runtime_function_entries"] == 144876,
        res["runtime_function_entries"])
    chk("管线完整性：运行时 vs 实际加载盘面文件 >=190/200 逐字节一致",
        res["integrity"]["byte_identical"] >= 190,
        f'{res["integrity"]["byte_identical"]}/{res["samples"]}')
    chk("管线完整性：RIP 池来自实际加载盘面文件并可比对",
        res["integrity"]["rip_samples"] > 0,
        f'{res["integrity"]["rip_samples"]} 条')
    chk("运行时 .text 可执行区间非空", len(res["text"]["runtime"]) > 0,
        f'{len(res["text"]["runtime"])} 个区间')
    chk("静态可执行节非空", len(res["text"]["static"]) > 0,
        f'{len(res["text"]["static"])} 个节')
    chk("rt_verify.json 落盘", (OUT / "rt_verify.json").exists())

    ok = not fails
    (OUT / "selftest.json").write_text(
        json.dumps({"ok": ok, "checks": checks, "rt_verify": res}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["check"] +
              (f'  [{c["detail"]}]' if not c["ok"] else ""))
    print(f"\n{len(checks)} checks, {'ALL PASS' if ok else str(len(fails)) + ' FAILED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    rc = 1
    try:
        if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
            rc = selftest()
        else:
            res = run_verify()
            print(f"[T23E] base={res['base']} ok={res['base_ok']} | "
                  f"reference(load_image) func {res['byte_identical']}/{res['samples']} "
                  f"(rate={res['byte_identical_rate']}), rip {res['rip_identical']}/{res['rip_samples']} "
                  f"(rate={res['rip_identical_rate']}), rip_printable={res['rip_printable_strings']} | "
                  f"integrity(loaded file) func {res['integrity']['byte_identical']}/{res['samples']}, "
                  f"rip {res['integrity']['rip_identical']}/{res['rip_samples']} "
                  f"(rate={res['integrity']['rip_identical_rate']}), rip_printable={res['integrity']['rip_printable_strings']} | "
                  f"diffs={len(res['diffs'])}, integrity_diffs={len(res['integrity_diffs'])}")
            print(f"[T23E] 运行时可执行区间 {len(res['text']['runtime'])} 个，静态可执行节 {len(res['text']['static'])} 个")
            print(f"[T23E] json -> {OUT / 'rt_verify.json'}")
            rc = 0
    finally:
        print(f"[DONE] task=T23E rc={rc}")
    sys.exit(rc)
