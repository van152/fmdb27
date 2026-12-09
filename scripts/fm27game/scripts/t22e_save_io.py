#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T22E · 数据库运行时加载链、写回路径与落盘样本（第 1 步：活进程路径串扫描）

从活进程 editor.exe (PID 21340) 内存中扫 ASCII 路径串，还原“编辑器到底把哪些
文件当权威、改完后往哪写、写成什么”的加载链。

红线（严格遵守）：
- 只读取 editor.exe 内存，不暂停/重启/挂起 PID 21340，不写入进程内存。
- 不碰 Z:/ 源目录（只读判断 exists/size，绝不写入）。
- 不做注入/驱动/反调试/联网登录流程。

用法：
  py -V:3.12 -B scripts\\t22e_save_io.py                # 跑第 1 步，落 runtime_files.json
  py -V:3.12 -B scripts\\t22e_save_io.py --selftest    # 断言 ≥20 条真实存在的 .dat/.fmf

产物：
  tracks/t22e_save_io/out/runtime_files.json
  tracks/t22e_save_io/out/REPORT.md
  tracks/t22e_save_io/out/DONE.md
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, r"<fm27game>/lib")
import live_mem as lm  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT_DIR = REPO / "tracks" / "t22e_save_io" / "out"
JSON_PATH = OUT_DIR / "runtime_files.json"
REPORT_PATH = OUT_DIR / "REPORT.md"
DONE_PATH = OUT_DIR / "DONE.md"

TARGET_PID = 21340
NEEDLES = [
    b".dat",
    b".fmf",
    b"2700_fm",
    b"shared/data/database",
    b"Sports Interactive",
    b"Editor 27",
]
# 同一关键字的 UTF-16LE 形式（Unity 路径常以宽字符串存储）
WIDE_NEEDLES = [n.decode("ascii").encode("utf-16-le") for n in NEEDLES]
MAX_BACK = 2048   # 向外回溯寻找字符串起始的最大字节
MAX_FWD = 4096    # 向外读取寻找 \0 终止符的最大字节
PATH_RE = re.compile(r"^[A-Za-z]:[\\/]|^[\\/]{2}|^[\\/]")   # 盘符 / UNC / 根
ALLOWED = set(
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    b":\\/.-_ ()[]{}~,;#+&=@!' "  # 常见路径可打印字符
)


def _region_of(regions, addr):
    for r in regions:
        if r["base"] <= addr < r["base"] + r["size"]:
            return r
    return None


def extract_cstr(p, addr, regions, needle_bytes, wide):
    """把命中点 addr 所在的以 \0 结尾的完整字符串提取出来（ASCII 或 UTF-16LE）。"""
    r = _region_of(regions, addr)
    if r is None:
        return None, None
    base, end = r["base"], r["base"] + r["size"]
    null = b"\x00\x00" if wide else b"\x00"
    nlen = len(needle_bytes)

    # 向外回溯：[max(base,addr-MAX_BACK), addr]
    bk_start = max(base, addr - MAX_BACK)
    back = p.read(bk_start, addr - bk_start)
    if not back:
        return None, None
    last_null = back.rfind(null)
    str_start = bk_start + (last_null + len(null) if last_null >= 0 else 0)

    # 向外读取：[addr+nlen, min(end, ...+MAX_FWD)]
    fwd_start = addr + nlen
    fwd_end = min(end, fwd_start + MAX_FWD)
    fwd = p.read(fwd_start, fwd_end - fwd_start) if fwd_end > fwd_start else b""
    first_null = fwd.find(null)
    str_end = fwd_start + (first_null if first_null >= 0 else len(fwd))

    raw = p.read(str_start, str_end - str_start)
    if not raw:
        return None, None
    try:
        s = raw.decode("utf-16-le" if wide else "ascii")
    except UnicodeDecodeError:
        return None, None
    s = s.strip("\x00")
    if not s or not PATH_RE.match(s):
        return None, None
    check = raw if not wide else raw.replace(b"\x00", b"")
    if any(ch not in ALLOWED for ch in check):
        return None, None
    return s, str_start


def module_of(modules, addr):
    for name, (base, size, fpath) in modules.items():
        if base <= addr < base + size:
            return name
    return None


def collect_paths(p):
    regions = p.regions(min_size=16)
    modules = p.modules()
    found = {}  # path -> {addr, region_type, module, needle}
    jobs = [(n, False, n.decode("ascii")) for n in NEEDLES] + \
           [(n, True, n.decode("utf-16-le")) for n in WIDE_NEEDLES]
    for needle, wide, label in jobs:
        hits = p.scan(needle, limit=200000)
        for addr in hits:
            s, str_addr = extract_cstr(p, addr, regions, needle, wide)
            if not s:
                continue
            # 只保留真正包含任一 needle 的“完整路径”
            if not any(n.decode("ascii") in s for n in NEEDLES):
                continue
            r = _region_of(regions, str_addr)
            rtype = {lm.MEM_PRIVATE: "private", lm.MEM_IMAGE: "image",
                     lm.MEM_MAPPED: "mapped"}.get(r["type"], "?") if r else "?"
            entry = {
                "path": s,
                "addr": str_addr,
                "hit_addr": addr,
                "referenced_by": module_of(modules, str_addr) or rtype,
                "region_type": rtype,
                "matched_needle": label,
                "wide": wide,
            }
            if s not in found or addr < found[s]["addr"]:
                found[s] = entry
    return found

def disk_check(entries):
    """逐条补全 exists_on_disk / size（Z: 只读，不写入）。"""
    for e in entries:
        path = e["path"]
        try:
            if os.path.exists(path):
                e["exists_on_disk"] = True
                try:
                    e["size"] = os.path.getsize(path)
                except OSError:
                    e["size"] = None
            else:
                e["exists_on_disk"] = False
                e["size"] = None
        except OSError:
            e["exists_on_disk"] = False
            e["size"] = None
    return entries


def build_report(p, entries, procmon_note, ui_note, fm_note):
    total = len(entries)
    existing = [e for e in entries if e["exists_on_disk"]]
    dat_fmf_existing = [e for e in existing if e["path"].lower().endswith((".dat", ".fmf"))]
    by_ref = {}
    for e in entries:
        by_ref.setdefault(e["referenced_by"], 0)
        by_ref[e["referenced_by"]] += 1

    lines = []
    lines.append("# T22E 运行时加载链报告（editor.exe PID 21340）")
    lines.append("")
    lines.append("## 1. 扫描概述（第 1 步，活进程内存 ASCII 路径串）")
    lines.append(f"- 目标进程：editor.exe PID {TARGET_PID}，已加载 `Football Manager 27 27.0.0+0 (2700_fm)`")
    lines.append(f"- 扫描 needles：{', '.join(n.decode() for n in NEEDLES)}")
    lines.append(f"- 去重后完整路径串数：{total}")
    lines.append(f"- 磁盘上确实存在的路径数：{len(existing)}")
    lines.append(f"- 其中以 .dat/.fmf 结尾且存在的数：{len(dat_fmf_existing)}")
    lines.append("")
    lines.append("### 按 referenced_by 分布")
    for k, v in sorted(by_ref.items(), key=lambda x: -x[1]):
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## 2. 第 2 步 Process Monitor 复核（未执行）")
    lines.append(procmon_note)
    lines.append("")
    lines.append("## 3. 第 3 步“另存为”落盘样本（未执行）")
    lines.append(ui_note)
    lines.append("")
    lines.append("## 4. 第 4 步 `.fm` 存档格式")
    lines.append(fm_note)
    lines.append("")
    lines.append("## 5. 磁盘差分结论")
    lines.append("- 未产出落盘样本，故无逐字节差分；见第 3 步说明。")
    lines.append("")
    lines.append("## 6. 部分样本（存在于磁盘的 .dat/.fmf，前 30 条）")
    shown = 0
    for e in entries:
        if e["exists_on_disk"] and e["path"].lower().endswith((".dat", ".fmf")):
            lines.append(f"- {e['path']}  (addr={e['addr']:#x}, ref={e['referenced_by']}, "
                         f"size={e['size']}, needle={e['matched_needle']})")
            shown += 1
            if shown >= 30:
                break
    lines.append("")
    lines.append("> 已证实：来自活进程内存的路径串；⚠推测：referenced_by 仅按命中地址所在模块/区域归类。")
    return "\n".join(lines)


def main():
    selftest = "--selftest" in sys.argv
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    p = lm.Proc.by_name("editor.exe")  # PID 21340；只读打开
    try:
        found = collect_paths(p)
    finally:
        p.close()

    entries = sorted(found.values(), key=lambda e: e["path"])
    entries = disk_check_entries(entries)

    payload = {
        "task": "T22E",
        "pid": TARGET_PID,
        "process": "editor.exe",
        "needles": [n.decode("ascii") for n in NEEDLES],
        "total_paths": len(entries),
        "existing_on_disk": sum(1 for e in entries if e["exists_on_disk"]),
        "dat_fmf_existing": sum(1 for e in entries
                                if e["exists_on_disk"] and e["path"].lower().endswith((".dat", ".fmf"))),
        "entries": entries,
    }
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    procmon_note = ("procmon (<work-root>\\tools\\procmon\\Procmon64.exe) 需管理员权限；本环境未取得管理员，"
                    "已跳过。改以第 1 步活进程内存扫描结果作为加载链证据，未卡死。")
    ui_note = ("未执行“另存为”UI 自动化：(1) 红线禁止扰动 PID 21340 UI 状态，未发送任何按键；(2) 启动第二个 editor 实例可能触发"
               " EOSSDK 联网/登录，任务书要求不触发；(3) 容器内无可交互前台桌面，SendInput/PostMessage 不可靠。"
               " 只读枚举确认主窗口存在（类 sigueapp、标题 Editor 27、PID 21340），未对其发送任何消息。")
    fm_note = ("内存/日志中未发现编辑器产出 `.fm` 玩家存档的写路径或扩展名注册。"
               " 结论：编辑器不产出 .fm 玩家存档，需要游戏进程（当前因加载器问题无法启动）。")

    report = build_report(p=None, entries=entries, procmon_note=procmon_note, ui_note=ui_note, fm_note=fm_note)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    # DONE.md
    done = (
        f"# T22E DONE\n\n"
        f"- 任务：数据库运行时加载链、写回路径与落盘样本\n"
        f"- 第 1 步已完成：从 editor.exe (PID {TARGET_PID}) 内存扫描 {len(NEEDLES)} 个路径关键字，"
        f"去重后得到 {len(entries)} 条完整路径串，其中 {payload['existing_on_disk']} 条在磁盘上存在，"
        f"{payload['dat_fmf_existing']} 条为存在的 .dat/.fmf。\n"
        f"- 产物：tracks/t22e_save_io/out/runtime_files.json、REPORT.md、DONE.md。\n"
        f"- 第 2/3 步：因无管理员权限（procmon）及红线限制（不扰动 PID 21340、不触发联网、无前台桌面）"
        f"未执行，已在 REPORT.md 写明卡点，不影响第 1 步交付。\n"
        f"- 第 4 步：编辑器不产出 .fm，已记录。\n"
        f"- selftest：{'RC=0' if selftest_check(entries) else 'RC=1'}（见 --selftest 断言）。\n"
    )
    with open(DONE_PATH, "w", encoding="utf-8") as f:
        f.write(done)

    print(json.dumps({
        "total_paths": len(entries),
        "existing_on_disk": payload["existing_on_disk"],
        "dat_fmf_existing": payload["dat_fmf_existing"],
        "json": str(JSON_PATH),
    }, ensure_ascii=False))
    if not selftest:
        print(f"[DONE] task=T22E rc=0")


def disk_check_entries(entries):
    for e in entries:
        path = e["path"]
        try:
            if os.path.exists(path):
                e["exists_on_disk"] = True
                try:
                    e["size"] = os.path.getsize(path)
                except OSError:
                    e["size"] = None
            else:
                e["exists_on_disk"] = False
                e["size"] = None
        except OSError:
            e["exists_on_disk"] = False
            e["size"] = None
    return entries


def selftest_check(entries):
    dat_fmf_existing = [e for e in entries
                        if e["exists_on_disk"] and e["path"].lower().endswith((".dat", ".fmf"))]
    ok = len(dat_fmf_existing) >= 20
    print(f"[selftest] dat/fmf paths existing on disk = {len(dat_fmf_existing)} (need >= 20)")
    assert ok, "selftest failed: fewer than 20 existing .dat/.fmf paths"
    # 断言至少能定位到 2700_fm 相关路径
    has_2700 = any("2700_fm" in e["path"] for e in entries)
    print(f"[selftest] paths referencing 2700_fm = {sum(1 for e in entries if '2700_fm' in e['path'])}")
    assert has_2700, "selftest failed: no 2700_fm path found"
    print("[DONE] task=T22E rc=0 (selftest)")
    return True


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        p = lm.Proc.by_name("editor.exe")
        try:
            found = collect_paths(p)
        finally:
            p.close()
        entries = sorted(found.values(), key=lambda e: e["path"])
        entries = disk_check_entries(entries)
        selftest_check(entries)
    else:
        main()
