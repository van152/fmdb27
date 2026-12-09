#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 全进程快照 / 回滚 / 跨快照差分
==================================

三个用途
--------
1. **保险**：改内存之前先快照，改坏了 `restore` 一键还原。
2. **跨日差分**（补 T33）：T0 / T+7 / T+15 各抓一次，`diff` 直接给出
   "哪些地址的哪些字节变了"——训练成长、CA 变化、转会状态全在这里。
3. **变量定位**：想知道"哪个字段是球员年龄"，就在两个日期之间 diff，
   变化范围会缩到几十个地址。

容器格式
--------
`<name>.fmsnap`  = 16 字节魔数 + 8 字节索引长度 + 索引JSON + 连续区域数据
索引项：{base, size, protect, type, offset, sha1}

用法
----
    python t38_snapshot.py --pid 21872 take --out T0
    python t38_snapshot.py --pid 21872 take --out T7 --max-region 64MB
    python t38_snapshot.py diff T0.fmsnap T7.fmsnap --min-delta 1 --top 40
    python t38_snapshot.py --pid 21872 restore T0.fmsnap
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t38_kernel import (  # noqa: E402
    Kernel, RUNTIME, MEM_COMMIT, MEM_IMAGE, MEM_MAPPED, MEM_PRIVATE,
    PAGE_GUARD, PAGE_NOACCESS, PAGE_EXECUTE_READWRITE,
)

MAGIC = b"FMSNAP01"
TYPES = {MEM_PRIVATE: "private", MEM_IMAGE: "image", MEM_MAPPED: "mapped"}


# ---------------------------------------------------------------- 采集
def take(k: Kernel, out: Path, min_size: int = 0x1000, max_region: int = 0x4000000,
         types=(MEM_PRIVATE, MEM_IMAGE, MEM_MAPPED), include_guard: bool = False,
         only_module: str | None = None) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    regions = k.regions(min_size=min_size, types=types)

    if only_module:
        base, size = k.modules()[only_module.lower()]
        regions = [r for r in regions if base <= r["base"] < base + size]

    if not include_guard:
        regions = [r for r in regions if not (r["protect"] & PAGE_GUARD)]
    regions = [r for r in regions if not (r["protect"] & PAGE_NOACCESS)]

    index: list[dict] = []
    data_off = 0
    skipped = 0
    tmp = out.with_suffix(out.suffix + ".part")

    with open(tmp, "wb") as f:
        f.write(MAGIC)
        f.write(struct.pack("<Q", 0))  # 占位：索引长度
        for r in regions:
            size = min(r["size"], max_region)
            try:
                data = k.read(r["base"], size)
            except OSError:
                skipped += 1
                continue
            if len(data) != size:
                skipped += 1
                continue
            f.write(data)
            index.append({
                "base": r["base"], "size": size, "protect": r["protect"],
                "type": r["type"], "offset": data_off,
                "sha1": hashlib.sha1(data).hexdigest(),
            })
            data_off += size

        idx = json.dumps({
            "pid": k.pid,
            "taken": datetime.now().isoformat(timespec="seconds"),
            "modules": {n: {"base": b, "size": s} for n, (b, s) in k.modules().items()},
            "regions": index,
            "total_bytes": data_off,
            "skipped": skipped,
        }, ensure_ascii=False).encode("utf-8")

        f.write(idx)
        f.seek(8)
        f.write(struct.pack("<Q", len(idx)))

    tmp.replace(out)
    meta = {
        "file": str(out), "regions": len(index), "bytes": data_off,
        "skipped": skipped, "elapsed": round(time.perf_counter() - t0, 2),
    }
    print(f"快照 -> {out}  {len(index)} 区域 / {data_off/2**20:.1f} MB "
          f"/ {meta['elapsed']}s / 跳过 {skipped}")
    return meta


# ---------------------------------------------------------------- 读取
def open_snap(path: Path):
    """容器布局：MAGIC(8) + ilen(8) + 区域数据 + 索引JSON（文件末尾）。"""
    f = open(path, "rb")
    if f.read(8) != MAGIC:
        raise RuntimeError("不是 fmsnap 文件")
    (ilen,) = struct.unpack("<Q", f.read(8))
    f.seek(-ilen, os.SEEK_END)
    idx = json.loads(f.read(ilen).decode("utf-8"))
    idx["_fh"] = f
    idx["_data_start"] = 16
    return idx


def snap_read(snap: dict, addr: int, size: int) -> bytes | None:
    """从快照里读任意地址（跨区域时拼接）。"""
    out = bytearray()
    cur = addr
    remain = size
    while remain > 0:
        hit = None
        for r in snap["regions"]:
            if r["base"] <= cur < r["base"] + r["size"]:
                hit = r
                break
        if hit is None:
            return None
        off = cur - hit["base"]
        n = min(remain, hit["size"] - off)
        fh = snap["_fh"]
        fh.seek(snap["_data_start"] + hit["offset"] + off)
        chunk = fh.read(n)
        if len(chunk) != n:
            return None
        out += chunk
        cur += n
        remain -= n
    return bytes(out)


# ---------------------------------------------------------------- 还原
def restore(k: Kernel, path: Path, dry_run: bool = False, verify: bool = True) -> dict:
    snap = open_snap(path)
    done = changed = failed = 0
    t0 = time.perf_counter()
    for r in snap["regions"]:
        cur = k.try_read(r["base"], r["size"])
        if cur is not None and hashlib.sha1(cur).hexdigest() == r["sha1"]:
            done += 1
            continue
        if dry_run:
            changed += 1
            continue
        data = snap_read(snap, r["base"], r["size"])
        if data is None:
            failed += 1
            continue
        old_prot = None
        try:
            old_prot = k.protect(r["base"], r["size"], PAGE_EXECUTE_READWRITE)
        except OSError:
            old_prot = None          # KUSER_SHARED_DATA 等特殊页无法改保护
        try:
            k.write(r["base"], data, note=f"restore:{path.name}")
            changed += 1
        except Exception:
            failed += 1
        finally:
            if old_prot is not None:
                try:
                    k.protect(r["base"], r["size"], old_prot)
                except OSError:
                    pass
        done += 1
        if verify:
            back = k.try_read(r["base"], r["size"])
            if back is None or hashlib.sha1(back).hexdigest() != r["sha1"]:
                failed += 1
    snap["_fh"].close()
    res = {"regions": done, "changed": changed, "failed": failed,
           "elapsed": round(time.perf_counter() - t0, 2), "dry_run": dry_run}
    print(f"还原 {path.name}: 扫描 {done} 区域，改写 {changed}，失败 {failed} "
          f"/ {res['elapsed']}s" + ("  [dry-run]" if dry_run else ""))
    return res


# ---------------------------------------------------------------- 差分
def diff(a: Path, b: Path, min_delta: int = 1, top: int = 40,
         module_filter: str | None = None, out_json: Path | None = None) -> dict:
    sa, sb = open_snap(a), open_snap(b)
    ia = {r["base"]: r for r in sa["regions"]}
    ib = {r["base"]: r for r in sb["regions"]}
    common = sorted(set(ia) & set(ib))

    mods = {n: (m["base"], m["size"]) for n, m in sb.get("modules", {}).items()}

    def owner(addr: int) -> str:
        for n, (base, size) in mods.items():
            if base <= addr < base + size:
                return n
        return "?"

    changes = []
    total_bytes = 0
    for base in common:
        ra, rb = ia[base], ib[base]
        if ra["sha1"] == rb["sha1"]:
            continue
        size = min(ra["size"], rb["size"])
        da = snap_read(sa, base, size)
        db = snap_read(sb, base, size)
        if da is None or db is None:
            continue
        if module_filter and owner(base) != module_filter.lower():
            continue
        i = 0
        n = len(da)
        while i < n:
            if da[i] != db[i]:
                j = i
                run = 0
                while j < n and da[j] != db[j]:
                    j += 1
                    run += 1
                if run >= min_delta:
                    changes.append({
                        "addr": base + i, "len": run, "module": owner(base + i),
                        "old": da[i:j].hex(), "new": db[i:j].hex(),
                    })
                    total_bytes += run
                i = j
            else:
                i += 1

    changes.sort(key=lambda c: -c["len"])
    print(f"\n差分 {a.name} -> {b.name}")
    print(f"共同区域 {len(common)}，变化块 {len(changes)}，变化字节 {total_bytes}")
    print(f"{'地址':>18s} {'模块':22s} {'长度':>6s}  旧 -> 新")
    print("-" * 78)
    for c in changes[:top]:
        print(f"{c['addr']:#018x} {c['module']:22s} {c['len']:6d}  "
              f"{c['old'][:24]} -> {c['new'][:24]}")
    if len(changes) > top:
        print(f"... 其余 {len(changes)-top} 块")

    res = {"a": str(a), "b": str(b), "regions": len(common),
           "blocks": len(changes), "bytes": total_bytes, "changes": changes}
    if out_json:
        out_json.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"JSON -> {out_json}")
    sa["_fh"].close()
    sb["_fh"].close()
    return res


# ---------------------------------------------------------------- CLI
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="全进程快照 / 还原 / 差分")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("take");    p.add_argument("--out", required=True)
    p.add_argument("--max-region", type=int, default=0x4000000)
    p.add_argument("--only-module")
    p.add_argument("--with-guard", action="store_true")

    p = sub.add_parser("restore"); p.add_argument("file"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("diff")
    p.add_argument("a"); p.add_argument("b")
    p.add_argument("--min-delta", type=int, default=1)
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--module")
    p.add_argument("--json")
    p = sub.add_parser("info");    p.add_argument("file")

    a = ap.parse_args(argv)

    if a.cmd == "info":
        s = open_snap(Path(a.file))
        print(f"PID {s['pid']}  采集于 {s['taken']}")
        print(f"区域 {len(s['regions'])}  {s['total_bytes']/2**20:.1f} MB  跳过 {s['skipped']}")
        for n, m in list(s.get("modules", {}).items())[:10]:
            print(f"  {n:28s} {m['base']:#014x} {m['size']:#x}")
        s["_fh"].close()
        return 0

    if a.cmd == "diff":
        diff(Path(a.a), Path(a.b), a.min_delta, a.top, a.module,
             Path(a.json) if a.json else None)
        return 0

    k = Kernel.attach(a.name, a.pid)
    try:
        if a.cmd == "take":
            take(k, Path(a.out), max_region=a.max_region,
                 include_guard=a.with_guard, only_module=a.only_module)
        elif a.cmd == "restore":
            restore(k, Path(a.file), dry_run=a.dry_run)
    finally:
        k.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
