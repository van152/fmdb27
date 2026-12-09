#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 桌面驱动器 —— 自动推进游戏日期，补齐 T33 跨日差分
=====================================================

为什么需要它
------------
T33 三条轨道全部卡在"非交互桌面，EnumWindows 返回 0 窗口"。但推进日期不需要
CUA：只要能找到 fm.exe 主窗口、给它发空格（FM 的"继续"），再读内存里的日期
确认推进成功，就能自动化。

三种投递方式，按成功率降级
--------------------------
1. `SendInput`  —— 前台注入，最可靠，需要窗口有焦点
2. `PostMessage` —— 后台投递，不抢焦点，FM 可能忽略
3. `click`      —— 直接点"继续"按钮的屏幕坐标

用法
----
    python t38_desktop.py --pid 21872 windows
    python t38_desktop.py --pid 21872 focus
    python t38_desktop.py --pid 21872 advance --days 7 --snapshot-every 7 --snap-dir runtime/t38/diff
    python t38_desktop.py --pid 21872 key --vk 0x20
    python t38_desktop.py --pid 21872 date
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t38_kernel import Kernel, RUNTIME, user32, k32  # noqa: E402

# FM27 build 26797085 的 in-game date RVA（profile: steam-26797085.toml）
CURRENT_DATE_RVA = 0x58268E0
VK_SPACE, VK_RETURN, VK_ESCAPE = 0x20, 0x0D, 0x1B
SCAN_SPACE = 0x39

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC = 0

user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM), wt.LPARAM]
user32.SendInput.argtypes = [wt.UINT, ctypes.c_void_p, ctypes.c_int]
user32.SendInput.restype = wt.UINT


def decode_fm_date(v: int) -> str:
    return f"{(v >> 16) & 0xFFFF:04d}-d{v & 0x1FF:03d}"


def read_date(k: Kernel) -> tuple[int, str]:
    raw = k.u32(k.rva(CURRENT_DATE_RVA))
    return raw, decode_fm_date(raw)


# ---------------------------------------------------------------- 窗口
def windows(pid: int) -> list[dict]:
    out: list[dict] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 2)
            user32.GetWindowTextW(hwnd, buf, n + 2)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            r = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            out.append({
                "hwnd": hwnd, "title": buf.value, "class": cls.value,
                "visible": bool(user32.IsWindowVisible(hwnd)),
                "rect": (r.left, r.top, r.right - r.left, r.bottom - r.top),
            })
        return True

    user32.EnumWindows(cb, 0)
    out.sort(key=lambda w: -w["rect"][2] * w["rect"][3])
    return out


def main_window(pid: int) -> dict | None:
    ws = [w for w in windows(pid) if w["visible"] and w["rect"][2] > 200 and w["rect"][3] > 200]
    return ws[0] if ws else None


def focus(hwnd: int) -> bool:
    """抢焦点：AttachThreadInput 绕过前台锁定。"""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    fg = user32.GetForegroundWindow()
    if fg == hwnd:
        return True
    tid_cur = k32.GetCurrentThreadId()
    tid_fg = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    tid_t = user32.GetWindowThreadProcessId(hwnd, None)
    attached = []
    for t in {tid_fg, tid_t}:
        if t and user32.AttachThreadInput(tid_cur, t, True):
            attached.append(t)
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
    finally:
        for t in attached:
            user32.AttachThreadInput(tid_cur, t, False)
    time.sleep(0.05)
    return user32.GetForegroundWindow() == hwnd


# ---------------------------------------------------------------- 输入
def send_key(vk: int, scan: int | None = None, hold: float = 0.03) -> int:
    """SendInput 注入按键。返回注入的事件数。"""
    if scan is None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
    n = 0
    for flags in (KEYEVENTF_SCANCODE, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP):
        buf = ctypes.create_string_buffer(40)
        struct.pack_into("<I", buf, 0, INPUT_KEYBOARD)
        struct.pack_into("<H", buf, 8, 0)
        struct.pack_into("<H", buf, 10, scan)
        struct.pack_into("<I", buf, 12, flags)
        n += user32.SendInput(1, ctypes.byref(buf), 40)
        time.sleep(hold)
    return n


def post_key(hwnd: int, vk: int, scan: int | None = None) -> None:
    if scan is None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
    lp = 1 | (scan << 16)
    user32.PostMessageW(hwnd, 0x0100, vk, lp)
    time.sleep(0.03)
    user32.PostMessageW(hwnd, 0x0101, vk, lp | 0xC0000000)


def click(hwnd: int, cx: int, cy: int) -> None:
    pt = wt.POINT(cx, cy)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    user32.SetCursorPos(pt.x, pt.y)
    time.sleep(0.05)
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.05)
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP


# ---------------------------------------------------------------- 推进
def advance(k: Kernel, days: int, timeout: float = 120.0, method: str = "auto",
            snap_dir: Path | None = None, snap_every: int = 0,
            on_day=None, poll: float = 0.5) -> dict:
    w = main_window(k.pid)
    if not w:
        raise RuntimeError(
            f"PID {k.pid} 没有可见窗口。若在非交互会话（服务/后台）里运行，"
            f"请改到交互式桌面会话执行。"
        )
    hwnd = w["hwnd"]
    print(f"主窗口: {w['title']!r} {w['rect']}  hwnd={hwnd:#x}")

    raw0, d0 = read_date(k)
    print(f"起始日期 {d0} (0x{raw0:08x})")

    ok_focus = focus(hwnd)
    print(f"焦点: {'已获得' if ok_focus else '未获得（将依赖 PostMessage）'}")

    done = 0
    log = []
    if snap_dir and snap_every:
        from t38_snapshot import take
        snap_dir.mkdir(parents=True, exist_ok=True)
        take(k, snap_dir / f"T0_{d0}.fmsnap")
        print(f"快照 T0 -> {snap_dir}/T0_{d0}.fmsnap")

    while done < days:
        raw_prev, d_prev = read_date(k)
        t0 = time.time()
        sent = 0
        while time.time() - t0 < timeout:
            if method in ("auto", "send") and ok_focus:
                send_key(VK_SPACE, SCAN_SPACE)
            if method in ("auto", "post") or not ok_focus:
                post_key(hwnd, VK_SPACE, SCAN_SPACE)
            if method == "click":
                click(hwnd, w["rect"][2] // 2, w["rect"][3] - 40)
            sent += 1
            time.sleep(poll)
            raw_now, d_now = read_date(k)
            if raw_now != raw_prev:
                done += 1
                log.append({"from": d_prev, "to": d_now, "polls": sent,
                            "seconds": round(time.time() - t0, 2)})
                print(f"  [{done}/{days}] {d_prev} -> {d_now}  ({sent} 次投递, {time.time()-t0:.1f}s)")
                if on_day:
                    on_day(done, d_now, k)
                if snap_dir and snap_every and done % snap_every == 0:
                    from t38_snapshot import take
                    take(k, snap_dir / f"T{done}_{d_now}.fmsnap")
                break
        else:
            print(f"  超时：{timeout}s 内日期未推进（{sent} 次投递）。"
                  f"可能窗口无焦点，或游戏在弹窗/暂停。")
            break

    raw1, d1 = read_date(k)
    res = {"start": d0, "end": d1, "days": done, "log": log,
           "focus": ok_focus, "hwnd": hwnd}
    print(f"\n完成 {done} 天：{d0} -> {d1}")
    (RUNTIME).mkdir(parents=True, exist_ok=True)
    p = RUNTIME / f"advance_{datetime.now():%Y%m%d_%H%M%S}.json"
    import json
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"日志 -> {p}")
    return res


# ---------------------------------------------------------------- CLI
def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="FM 桌面驱动器")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("windows")
    sub.add_parser("focus")
    sub.add_parser("date")
    p = sub.add_parser("key"); p.add_argument("--vk", required=True); p.add_argument("--scan", type=int)
    p = sub.add_parser("click"); p.add_argument("--x", type=int, required=True); p.add_argument("--y", type=int, required=True)
    p = sub.add_parser("advance")
    p.add_argument("--days", type=int, default=1)
    p.add_argument("--timeout", type=float, default=120)
    p.add_argument("--method", choices=["auto", "send", "post", "click"], default="auto")
    p.add_argument("--snap-dir")
    p.add_argument("--snapshot-every", type=int, default=0)
    a = ap.parse_args(argv)

    k = Kernel.attach(a.name, a.pid)
    try:
        if a.cmd == "windows":
            ws = windows(k.pid)
            print(f"PID {k.pid} 共 {len(ws)} 个窗口")
            for w in ws:
                print(f"  {w['hwnd']:#010x} vis={int(w['visible'])} "
                      f"{w['rect'][2]:5d}x{w['rect'][3]:<5d} [{w['class']}] {w['title']!r}")
        elif a.cmd == "focus":
            w = main_window(k.pid)
            if not w:
                print("没有可见主窗口")
                return 1
            print(f"{w['title']!r} 焦点={'OK' if focus(w['hwnd']) else 'FAIL'}")
        elif a.cmd == "date":
            raw, d = read_date(k)
            print(f"{d}  (raw=0x{raw:08x})")
        elif a.cmd == "key":
            vk = int(a.vk, 0)
            w = main_window(k.pid)
            print(f"SendInput -> {send_key(vk, a.scan)} 事件")
            if w:
                post_key(w["hwnd"], vk, a.scan)
                print("PostMessage 已投递")
        elif a.cmd == "click":
            w = main_window(k.pid)
            if not w:
                print("没有可见主窗口")
                return 1
            click(w["hwnd"], a.x, a.y)
            print(f"已点击客户区 ({a.x},{a.y})")
        elif a.cmd == "advance":
            advance(k, a.days, a.timeout, a.method,
                    Path(a.snap_dir) if a.snap_dir else None, a.snapshot_every)
    finally:
        k.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
