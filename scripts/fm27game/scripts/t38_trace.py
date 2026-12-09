#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 函数调用追踪器 —— 断点 + 参数抓取，把"参数语义未闭合"变成数据
=================================================================

在目标函数入口下软件断点，每次命中记录：
  - 调用时刻、线程、调用者返回地址（[rsp]）
  - 前 4 个整数参数（rcx/rdx/r8/r9）
  - 前 4 个浮点参数（xmm0-xmm3，按 f32 与 f64 各解一次）
  - 可选的栈上参数（[rsp+0x28] 起）
  - 可选的内存快照（对指针参数解引用）

这直接回答静态分析答不出的问题：`0x1605D50` 到底拿哪几个字段算身价。

用法
----
    # 抓 200 次调用，记录参数
    python t38_trace.py --pid 21872 --rva 0x1605D50 --max 200

    # 同时解引用前两个指针参数（读 64 字节）
    python t38_trace.py --pid 21872 --rva 0x1605D50 --max 50 --deref 2 --deref-size 64

    # 抓调用者分布（不关心参数时更快）
    python t38_trace.py --pid 21872 --rva 0x38667C0 --max 500 --no-args

输出
----
    runtime/t38/trace_<rva>_<时间>.jsonl   逐次命中
    runtime/t38/trace_<rva>_<时间>.summary.json   调用者分布 / 参数取值分布
"""
from __future__ import annotations

import argparse
import collections
import json
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t38_kernel import Kernel, Context, RUNTIME, OFF_RIP  # noqa: E402

XMM_OFF = 0x1A0  # CONTEXT64.FltSave 内 Xmm0 起始（FltSave @0x100 + 0xA0）


def xmm(ctx: Context, i: int) -> tuple[float, float]:
    """从 FltSave 里取 Xmm[i] 的低 64 位，按 f32/f64 各解一次。"""
    off = XMM_OFF + i * 16
    lo = struct.unpack_from("<Q", ctx.buf, off)[0]
    f64 = struct.unpack("<d", struct.pack("<Q", lo))[0]
    f32 = struct.unpack("<f", struct.pack("<I", lo & 0xFFFFFFFF))[0]
    return f32, f64


def trace(k: Kernel, addr: int, max_hits: int, seconds: float,
          want_args: bool = True, deref: int = 0, deref_size: int = 64,
          out: Path | None = None) -> dict:
    hits: list[dict] = []
    callers: collections.Counter = collections.Counter()
    arg_sets: dict[str, list] = {r: [] for r in ("rcx", "rdx", "r8", "r9")}

    def cb(kern: Kernel, tid: int, ctx: Context) -> bool:
        if len(hits) >= max_hits:
            return False
        rsp = ctx["rsp"]
        ret = kern.try_read(rsp, 8)
        caller = struct.unpack("<Q", ret)[0] if ret else 0
        callers[caller] += 1

        rec = {"i": len(hits), "t": round(time.time(), 4), "tid": tid,
               "rip": ctx["rip"], "caller": caller, "rsp": rsp}
        if want_args:
            args = {r: ctx[r] for r in ("rcx", "rdx", "r8", "r9")}
            rec["args"] = {r: hex(v) for r, v in args.items()}
            for r, v in args.items():
                arg_sets[r].append(v)
            rec["xmm"] = {f"xmm{i}": [round(a, 6), round(b, 6)]
                          for i in range(4) for a, b in [xmm(ctx, i)]}
            st = kern.try_read(rsp + 0x28, 0x20)
            if st and len(st) == 0x20:
                rec["stack_args"] = [hex(v) for v in struct.unpack("<QQQQ", st)]
            for j, reg in enumerate(("rcx", "rdx")[:deref]):
                p = args[reg]
                if 0x10000 < p < 0x7FFFFFFFFFFF:
                    mem = kern.try_read(p, deref_size)
                    if mem:
                        rec[f"deref_{reg}"] = mem.hex()
        hits.append(rec)
        return len(hits) < max_hits

    k.bp_sw(addr, on_hit=cb)
    try:
        k.debug_loop(seconds=seconds, stop_on=lambda e: len(hits) >= max_hits)
    finally:
        try:
            k.bp_sw_remove(addr)
        except Exception:
            pass

    RUNTIME.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    jp = out or (RUNTIME / f"trace_{addr:x}_{stamp}.jsonl")
    with jp.open("w", encoding="utf-8") as f:
        for h in hits:
            f.write(json.dumps(h, ensure_ascii=False) + "\n")

    summary = {
        "addr": hex(addr), "hits": len(hits), "seconds": seconds,
        "callers": [{"addr": hex(a), "n": n} for a, n in callers.most_common(20)],
        "arg_variety": {r: len(set(v)) for r, v in arg_sets.items()},
        "arg_top": {r: [{"v": hex(v), "n": n} for v, n in
                        collections.Counter(vals).most_common(8)]
                    for r, vals in arg_sets.items() if vals},
        "log": str(jp),
    }
    sp = jp.with_suffix(".summary.json")
    sp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n命中 {len(hits)} 次 -> {jp}")
    print(f"调用者 Top:")
    mods = k.modules()
    for c in summary["callers"][:8]:
        a = int(c["addr"], 16)
        owner = next((n for n, (b, s) in mods.items() if b <= a < b + s), "?")
        print(f"  {c['addr']:>18s}  {c['n']:5d}  [{owner}]")
    if summary["arg_top"]:
        print("参数取值分布（前 3）：")
        for r, vals in summary["arg_top"].items():
            vs = ", ".join(f"{v['v']}×{v['n']}" for v in vals[:3])
            print(f"  {r:4s} 变化 {summary['arg_variety'][r]:5d} 种 | {vs}")
    print(f"汇总 -> {sp}")
    return summary


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="函数调用追踪器")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--rva", help="game_plugin.dll 内 RVA，如 0x1605D50")
    g.add_argument("--addr", help="绝对地址")
    ap.add_argument("--module", default="game_plugin.dll")
    ap.add_argument("--max", type=int, default=100)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--no-args", action="store_true")
    ap.add_argument("--deref", type=int, default=0, help="解引用前 N 个指针参数")
    ap.add_argument("--deref-size", type=int, default=64)
    ap.add_argument("--out")
    a = ap.parse_args(argv)

    k = Kernel.attach(a.name, a.pid)
    try:
        addr = int(a.addr, 0) if a.addr else k.rva(int(a.rva, 0), a.module)
        print(f"目标 {addr:#x}  ({a.module} + {a.rva or hex(addr - k.base(a.module))})")
        trace(k, addr, a.max, a.seconds, not a.no_args,
              a.deref, a.deref_size, Path(a.out) if a.out else None)
    finally:
        k.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
