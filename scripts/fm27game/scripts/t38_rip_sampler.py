#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 RIP 采样剖析器 —— 不做断点、不挂调试器，也能看到"哪段代码真的在跑"
=====================================================================

原理
----
`GetThreadContext` 只需要 THREAD_GET_CONTEXT 权限（不是调试权限）。
以 1–20ms 间隔采样每个线程的 RIP，把地址映射到 PE `.pdata` 的函数边界，
累积成"函数热度直方图 + 时间序列"。

这能回答静态分析永远回答不了的问题：
  - 比赛第 70 分钟，哪些函数在热跑（动量？换人？体能？）
  - 空闲时哪个函数在轮询（每日 Tick 调度器）
  - 转会窗口打开瞬间，哪段逻辑被点亮

零风险：纯读，不写、不断点、不暂停。

用法
----
    python t38_rip_sampler.py --pid 21872 --seconds 60 --interval 0.005
    python t38_rip_sampler.py --pid 21872 --seconds 30 --module game_plugin.dll --top 40
    python t38_rip_sampler.py --pid 21872 --seconds 30 --csv out.csv --json out.json
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import struct
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t38_kernel import Kernel, RUNTIME, _err  # noqa: E402


# ---------------------------------------------------------------- .pdata
def load_pdata(k: Kernel, module: str) -> list[tuple[int, int]]:
    """从目标进程内存读 PE 异常目录，返回 [(rva_start, rva_end), ...] 已排序。"""
    base = k.base(module)
    dos = k.read(base, 0x40)
    if dos[:2] != b"MZ":
        raise RuntimeError(f"{module} 不是 PE 镜像")
    e_lfanew = struct.unpack_from("<I", dos, 0x3C)[0]
    pe = k.read(base + e_lfanew, 0x18 + 0xF0)
    if pe[:4] != b"PE\0\0":
        raise RuntimeError("PE 签名错误")
    opt = 0x18
    magic = struct.unpack_from("<H", pe, opt)[0]
    if magic != 0x20B:
        raise RuntimeError(f"非 PE32+ (magic={magic:#x})")
    # DataDirectory 起点：OptionalHeader + 0x70（PE32+）
    dd_off = opt + 0x70
    exc_rva, exc_size = struct.unpack_from("<II", pe, dd_off + 3 * 8)
    if not exc_rva or not exc_size:
        return []
    raw = k.read(base + exc_rva, exc_size)
    out = []
    for i in range(0, len(raw) - 11, 12):
        beg, end, _unwind = struct.unpack_from("<III", raw, i)
        if beg == 0 and end == 0:
            continue
        out.append((beg, end))
    out.sort()
    return out


def resolve(funcs: list[tuple[int, int]], starts: list[int], rva: int) -> int | None:
    """二分定位 rva 落在哪个函数区间。"""
    i = bisect.bisect_right(starts, rva) - 1
    if i < 0:
        return None
    beg, end = funcs[i]
    return beg if beg <= rva < end else None


# ---------------------------------------------------------------- 采样
def sample(k: Kernel, seconds: float, interval: float, module: str | None,
           bucket: float, verbose: bool = True) -> dict:
    threads = k.threads()
    if not threads:
        raise RuntimeError("目标没有可枚举线程")

    mods = k.modules()
    # 每个模块的 .pdata（只为关心的模块建表）
    targets: dict[str, dict] = {}
    want = [module.lower()] if module else list(mods)
    for name in want:
        if name not in mods:
            continue
        base, size = mods[name]
        try:
            funcs = load_pdata(k, name)
        except Exception:
            funcs = []
        targets[name] = {
            "base": base, "size": size, "funcs": funcs,
            "starts": [f[0] for f in funcs],
        }
    if not targets:
        raise RuntimeError("没有可解析 .pdata 的模块")

    # 预排序区间，便于快速判定地址归属
    ranges = sorted((base, base + size, name) for name, (base, size) in mods.items())

    hist: dict[tuple[str, int], int] = defaultdict(int)
    total = 0
    unknown = 0
    series: dict[float, int] = defaultdict(int)
    per_thread: dict[int, int] = defaultdict(int)

    t0 = time.perf_counter()
    next_tick = t0
    last_report = t0
    while True:
        now = time.perf_counter()
        if now - t0 >= seconds:
            break
        if now < next_tick:
            time.sleep(max(0.0, min(next_tick - now, interval)))
            continue
        next_tick += interval

        for tid in threads:
            try:
                rip = k.rip(tid)
            except OSError:
                continue
            total += 1
            per_thread[tid] += 1
            series[round((now - t0) / bucket) * bucket] += 1

            owner = None
            for lo, hi, name in ranges:
                if lo <= rip < hi:
                    owner = name
                    break
            if owner is None or owner not in targets:
                unknown += 1
                continue
            t = targets[owner]
            rva = rip - t["base"]
            f = resolve(t["funcs"], t["starts"], rva)
            hist[(owner, f if f is not None else -1)] += 1

        if verbose and now - last_report >= 5.0:
            last_report = now
            print(f"  [{now - t0:5.1f}s] 采样 {total} 次，函数 {len(hist)} 个", flush=True)

    elapsed = time.perf_counter() - t0
    return {
        "pid": k.pid,
        "started": datetime.now().isoformat(timespec="seconds"),
        "seconds": round(elapsed, 2),
        "interval_ms": round(interval * 1000, 2),
        "samples": total,
        "unknown": unknown,
        "threads": len(threads),
        "per_thread": dict(sorted(per_thread.items(), key=lambda x: -x[1])),
        "hist": hist,
        "series": dict(sorted(series.items())),
        "targets": {n: {"base": t["base"], "funcs": len(t["funcs"])} for n, t in targets.items()},
    }


def report(res: dict, top: int = 30, module: str | None = None) -> None:
    hist = res["hist"]
    items = [(n, f, c) for (n, f), c in hist.items() if not module or n == module.lower()]
    items.sort(key=lambda x: -x[2])
    tot = res["samples"] or 1
    print(f"\n采样 {res['samples']} 次 / {res['seconds']}s / {res['threads']} 线程 "
          f"/ 未归属 {res['unknown']} ({res['unknown']/tot*100:.1f}%)")
    print(f"{'模块':22s} {'函数RVA':>12s} {'命中':>8s} {'占比':>7s}  {'累计':>7s}")
    print("-" * 70)
    cum = 0
    for name, f, c in items[:top]:
        cum += c
        print(f"{name:22s} {f:#012x} {c:8d} {c/tot*100:6.2f}%  {cum/tot*100:6.1f}%")
    if len(items) > top:
        rest = sum(c for _, _, c in items[top:])
        print(f"{'...其余 %d 个' % (len(items)-top):22s} {'':12s} {rest:8d} {rest/tot*100:6.2f}%")
    print(f"\n去重函数数 {len(items)}；前 {top} 覆盖 {cum/tot*100:.1f}% 采样")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="RIP 采样剖析器（纯只读）")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--interval", type=float, default=0.005, help="采样间隔秒，默认 5ms")
    ap.add_argument("--module", help="只统计该模块")
    ap.add_argument("--bucket", type=float, default=1.0, help="时间序列分桶秒")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--csv")
    ap.add_argument("--json")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    k = Kernel.attach(a.name, a.pid)
    try:
        res = sample(k, a.seconds, a.interval, a.module, a.bucket, verbose=not a.quiet)
    finally:
        k.close()

    report(res, a.top, a.module)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    jp = Path(a.json) if a.json else RUNTIME / f"rip_{stamp}.json"
    data = dict(res)
    data["hist"] = [{"module": n, "rva": f, "hits": c} for (n, f), c in res["hist"].items()]
    jp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nJSON -> {jp}")

    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["module", "func_rva", "hits"])
            for name, fn, c in sorted(res["hist"].items(), key=lambda x: -x[1]):
                w.writerow([name, f"{fn:#x}", c])
        print(f"CSV  -> {a.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
