#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 端到端自检 —— 不需要 FM 在跑，用合成靶子验证全链路
======================================================

靶子是一个子进程：分配一块 RWX 内存写 `mov eax,1; ret`，循环调用；
另有一块可写缓冲区放着已知魔数。自检逐项验证：

  [1] 附加 + 模块枚举
  [2] 读内存（魔数正确）
  [3] 写内存 + 回读 + 自动备份 + WAL
  [4] rollback 还原（字节回到原值）
  [5] AOB 特征码扫描
  [6] 线程枚举 + RIP 读取
  [7] 快照 take → 改 → diff → restore → 校验
  [8] 软件断点 + 调试器事件循环（真实命中）

运行：python t38_selftest.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TARGET_SRC = textwrap.dedent(r'''
    import ctypes, json, os, sys
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.VirtualAlloc.restype = ctypes.c_void_p
    k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]

    addr = k32.VirtualAlloc(None, 0x1000, 0x3000, 0x40)
    code = b"\xB8\x01\x00\x00\x00\xC3"
    ctypes.memmove(addr, code, len(code))

    proto = ctypes.CFUNCTYPE(ctypes.c_int)
    f = proto(addr)

    buf = ctypes.create_string_buffer(256)
    payload = b"FM38MAGIC" + bytes(range(16)) + b"\xAA" * 16
    ctypes.memmove(buf, payload, len(payload))

    print(json.dumps({"pid": os.getpid(), "code": addr,
                      "buf": ctypes.addressof(buf)}), flush=True)

    Sleep = k32.Sleep
    while True:
        f()
        Sleep(5)
''')


def _ok(tag: str, cond: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if cond else 'FAIL'}] {tag}" + (f"  {detail}" if detail else ""))
    return cond


def main() -> int:
    from t38_kernel import Kernel, BACKUP
    from t38_snapshot import take, diff, restore, open_snap, snap_read

    print("启动合成靶子 ...")
    tmp = Path(tempfile.mkdtemp(prefix="t38_"))
    tsrc = tmp / "target.py"
    tsrc.write_text(TARGET_SRC, encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-u", str(tsrc)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline()
        if not line:
            print("靶子启动失败:", proc.stderr.read())
            return 1
        info = json.loads(line)
        pid, code_addr, buf_addr = info["pid"], info["code"], info["buf"]
        print(f"靶子 PID={pid}  code={code_addr:#x}  buf={buf_addr:#x}\n")

        results: list[bool] = []
        k = Kernel.attach(pid=pid)
        try:
            # [1]
            mods = k.modules()
            results.append(_ok("附加 + 模块枚举", len(mods) > 3, f"{len(mods)} 个模块"))

            # [2]
            magic = k.read(buf_addr, 9)
            results.append(_ok("读内存", magic == b"FM38MAGIC", magic[:9].decode("latin1")))

            # [3]
            orig = k.read(buf_addr, 16)
            n_writes_before = len(k._writes)
            k.write(buf_addr, b"T38WRITE" + orig[8:16], note="selftest")
            after = k.read(buf_addr, 16)
            wal_ok = len(k._writes) == n_writes_before + 1
            bak_ok = Path(k._writes[-1].backup).exists()
            results.append(_ok("写内存 + 回读", after[:8] == b"T38WRITE",
                               f"WAL={wal_ok} 备份={bak_ok}"))

            # [4]
            k.rollback()
            back = k.read(buf_addr, 16)
            results.append(_ok("rollback 还原", back == orig,
                               f"{back[:8]!r} == {orig[:8]!r}"))

            # [5]
            hits = k.pattern_scan("46 4D 33 38 4D 41 47 49 43", limit=4)  # "FM38MAGIC"
            results.append(_ok("AOB 扫描", any(abs(h - buf_addr) < 0x1000 for h in hits),
                               f"{len(hits)} 命中"))

            # [6]
            tids = k.threads()
            rip_ok = False
            for t in tids[:8]:
                try:
                    rip_ok = k.rip(t) > 0x10000
                    if rip_ok:
                        break
                except OSError:
                    continue
            results.append(_ok("线程枚举 + RIP", len(tids) >= 1 and rip_ok,
                               f"{len(tids)} 线程"))

            # [7] 快照 -> 改 -> 差分 -> 还原
            snapA = tmp / "A.fmsnap"
            snapB = tmp / "B.fmsnap"
            take(k, snapA, max_region=0x2000000)
            k.write(buf_addr, b"SNAPDIFF" + orig[8:16], note="selftest-diff")
            take(k, snapB, max_region=0x2000000)
            d = diff(snapA, snapB, min_delta=8, top=5)
            hit = any(c["addr"] <= buf_addr < c["addr"] + c["len"] for c in d["changes"])
            results.append(_ok("快照差分命中目标地址", hit, f"{d['blocks']} 变化块"))
            restore(k, snapA, verify=True)
            restored = k.read(buf_addr, 16)
            results.append(_ok("快照还原", restored == orig))

            # [8] 软件断点 + 调试器
            hits_bp = {"n": 0}

            def on_hit(kern, tid, ctx):
                hits_bp["n"] += 1
                return False  # 命中后不重复触发（避免刷屏）

            k.bp_sw(code_addr, on_hit=on_hit)
            ev = k.debug_loop(seconds=4.0, stop_on=lambda e: hits_bp["n"] >= 3)
            results.append(_ok("软件断点命中", hits_bp["n"] >= 1,
                               f"{hits_bp['n']} 次，事件 {len(ev)} 条"))
            try:
                k.bp_sw_remove(code_addr)
            except Exception:
                pass
        finally:
            k.close()

        print(f"\n{sum(results)}/{len(results)} 项通过")
        return 0 if all(results) else 2
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
