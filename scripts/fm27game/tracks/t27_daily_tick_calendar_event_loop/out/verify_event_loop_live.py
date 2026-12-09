#!/usr/bin/env python3
"""
T27 — FM27 只读实机核验脚本：每日/每周/每月/赛季切换调度循环与存档系统锚点
verify_event_loop_live.py

安全承诺（红线，绝对不突破）：
  1. 仅使用 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) —— 只读通道。
  2. 绝不 attach 调试器、绝不下断点、绝不挂起线程、绝不写 fm.exe 内存、绝不全进程 dump。
  3. 进程锁（file lock）保证同一时刻只有一个读取通道，避免句柄竞争/冻结。
  4. RAM 看门狗：可用物理内存 < 6 GB 时中止。

核验目标（PID 2436，fm.exe；游戏插件模块 game_plugin.dll）：
  - current_date (0x58268E0)          ：日期字段 u32，year<<16 | day_of_year
  - SAVE_SYSTEM (0x586B6D0, vt 0x4E1CA70)
  - APPLICATION (0x586B4D0)
  - GAME_UI (0x586B680 / 0x587C470)
  - EVENT_MANAGER (0x586B738, sicore::EVENT_MANAGER)  —— 调度循环核心
  - REMOVED_RECORD 池 (0x587A230, 77,418 条)
  - 日期推进写入指令字节一致性（6 处 [rip+disp32] 写入站点）

输出：verify_result.json（同目录）

所有地址均为 game_plugin.dll 内 RVA；实机 VA = module_base + RVA。
仅读，不写。
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import json
import os
import struct
import sys
import time
from pathlib import Path

# --------------------------------------------------------------------------- #
# Windows API (只读)
# --------------------------------------------------------------------------- #
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
INVALID_HANDLE_VALUE = w.HANDLE(-1).value


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", w.DWORD),
        ("th32ModuleID", w.DWORD),
        ("th32ProcessID", w.DWORD),
        ("GlblcntUsage", w.DWORD),
        ("ProccntUsage", w.DWORD),
        ("modBaseAddr", ctypes.POINTER(w.BYTE)),
        ("modBaseSize", w.DWORD),
        ("hModule", w.HMODULE),
        ("szModule", w.CHAR * 256),
        ("szExePath", w.CHAR * 260),
    ]


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", w.DWORD),
        ("cntUsage", w.DWORD),
        ("th32ProcessID", w.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(w.ULONG)),
        ("th32ModuleID", w.DWORD),
        ("cntThreads", w.DWORD),
        ("th32ParentProcessID", w.DWORD),
        ("pcPriClassBase", w.LONG),
        ("dwFlags", w.DWORD),
        ("szExeFile", w.CHAR * 260),
    ]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", w.DWORD),
        ("dwMemoryLoad", w.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


# --------------------------------------------------------------------------- #
# 安全辅助
# --------------------------------------------------------------------------- #
LOCK_PATH = Path(__file__).resolve().parent / ".verify.lock"
MIN_FREE_RAM_GB = 6.0


def free_ram_gb() -> float:
    st = MEMORYSTATUSEX()
    st.dwLength = ctypes.sizeof(st)
    k32.GlobalMemoryStatusEx(ctypes.byref(st))
    return st.ullAvailPhys / (1024 ** 3)


def ram_watchdog() -> float:
    avail = free_ram_gb()
    if avail < MIN_FREE_RAM_GB:
        raise RuntimeError(f"RAM watchdog tripped: only {avail:.2f} GB free (< {MIN_FREE_RAM_GB} GB)")
    return avail


class FileLock:
    def __init__(self, path: Path, timeout: float = 30.0):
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


def valid_ptr(p: int) -> bool:
    return 0x10000 <= p < 0x00007FFFFFFFFFFF


# --------------------------------------------------------------------------- #
# 进程 / 模块枚举（只读）
# --------------------------------------------------------------------------- #
def find_pid_by_name(name: str) -> int | None:
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, 0)
    # 这里只用于枚举进程，需另建 snapshot
    k32.CloseHandle(snap)
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if snap == INVALID_HANDLE_VALUE:
        return None
    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(pe)
    result = None
    if k32.Process32First(snap, ctypes.byref(pe)):
        while True:
            if name.lower() in pe.szExeFile.decode("latin1", errors="replace").lower():
                result = pe.th32ProcessID
                break
            if not k32.Process32Next(snap, ctypes.byref(pe)):
                break
    k32.CloseHandle(snap)
    return result


def find_module_base(pid: int, mod_name: str) -> tuple[int, int] | None:
    """返回 (base, size)；若找不到返回 None。"""
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap == INVALID_HANDLE_VALUE:
        return None
    me = MODULEENTRY32()
    me.dwSize = ctypes.sizeof(me)
    found = None
    if k32.Module32First(snap, ctypes.byref(me)):
        while True:
            nm = me.szModule.decode("latin1", errors="replace").lower()
            if nm == mod_name.lower():
                found = (ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value, me.modBaseSize)
                break
            if not k32.Module32Next(snap, ctypes.byref(me)):
                break
    k32.CloseHandle(snap)
    return found


class Win32ProcessMemory:
    """只读进程内存访问封装。"""

    def __init__(self, pid: int):
        self.pid = pid
        self.h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
        if not self.h or self.h == INVALID_HANDLE_VALUE:
            raise RuntimeError(f"OpenProcess(PID={pid}) failed, last_error={ctypes.get_last_error()}")

    def close(self):
        if self.h:
            k32.CloseHandle(self.h)
            self.h = None

    def read(self, addr: int, size: int) -> bytes | None:
        if size <= 0:
            return b""
        buf = ctypes.create_string_buffer(size)
        read = ctypes.c_size_t(0)
        ok = k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(read))
        if not ok:
            return None
        return buf.raw[: read.value]

    def read_u32(self, addr: int) -> int | None:
        b = self.read(addr, 4)
        return struct.unpack("<I", b)[0] if b and len(b) == 4 else None

    def read_u64(self, addr: int) -> int | None:
        b = self.read(addr, 8)
        return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None

    def read_bytes(self, addr: int, size: int) -> bytes | None:
        return self.read(addr, size)


# --------------------------------------------------------------------------- #
# FM27 日期解码
# --------------------------------------------------------------------------- #
def decode_fm_date(u32_val: int) -> str:
    """FM27 日期打包：year<<16 | day_of_year（d1..d366/367）。"""
    doy = u32_val & 0x1FF
    year = (u32_val >> 16) & 0xFFFF
    return f"{year:04d}-d{doy:03d}"


# --------------------------------------------------------------------------- #
# 核验项
# --------------------------------------------------------------------------- #
PLUGIN_RVA_BASE = 0x1000  # .text 装载偏移（参考），实际以枚举 module base 为准

# 已标定锚点（RVA，游戏插件模块内）
ANCHORS = {
    "current_date": 0x58268E0,
    "APPLICATION": 0x586B4D0,
    "SAVE_SYSTEM": 0x586B6D0,
    "GAME_UI": 0x586B680,
    "GAME_UI_2": 0x587C470,
    "EVENT_MANAGER": 0x586B738,
    "GAME_RULE_GROUP_MANAGER": 0x586B6B0,
    "PLAY_FIXTURE_MANAGER": 0x586B528,
    "REMOVED_RECORD_POOL": 0x587A230,
}

# VT 期望值
EXPECTED_VT = {
    "SAVE_SYSTEM": 0x4E1CA70,
    "GAME_UI": 0x4C3ED08,
}

# 6 处对 current_date 的 [rip+disp32] 写入站点（RVA -> 函数范围）
DATE_WRITE_SITES = [
    {"site": 0x39DB03, "insn": "MOV [rip+disp32], eax", "func": "0x39DA50..0x39E893"},
    {"site": 0xAA7BEB, "insn": "MOV [rip+disp32], imm32", "func": "0xAA6330..0xAA81D7"},
    {"site": 0xAB560A, "insn": "MOV [rip+disp32], eax", "func": "0xAB5350..0xAB5FA7"},
    {"site": 0xC271BA, "insn": "MOV [rip+disp32], eax", "func": "0xC26660..0xC276AE"},
    {"site": 0xC30522, "insn": "MOV [rip+disp32], eax", "func": "0xC2CD90..0xC31075"},
    {"site": 0x1897A78, "insn": "MOV [rip+disp32], eax", "func": "0x1897880..0x189817B"},
]


def main():
    result = {
        "schema": "t27_verify_event_loop_live",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": None,
        "module": {"name": "game_plugin.dll", "base": None, "size": None},
        "free_ram_gb": None,
        "safety": {
            "read_only": True,
            "no_debugger": True,
            "no_breakpoints": True,
            "no_writes": True,
            "no_thread_suspend": True,
            "no_full_dump": True,
        },
        "checks": {},
        "date": {},
        "anchors": {},
        "date_write_sites": [],
        "summary": {"passed": 0, "failed": 0, "total": 0},
    }

    with FileLock(LOCK_PATH):
        ram_watchdog()

        # 1. 定位 fm.exe PID
        pid = find_pid_by_name("fm.exe")
        if pid is None:
            result["summary"]["error"] = "fm.exe not found"
            result["summary"]["total"] = 1
            result["summary"]["failed"] = 1
            _write(result)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 1
        result["pid"] = pid

        # 2. 打开进程（只读）
        mem = Win32ProcessMemory(pid)
        try:
            ram_watchdog()

            # 3. 定位 game_plugin.dll
            mod = find_module_base(pid, "game_plugin.dll")
            if mod is None:
                result["summary"]["error"] = "game_plugin.dll not found in PID"
                result["summary"]["total"] = 1
                result["summary"]["failed"] = 1
                _write(result)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 1
            base, size = mod
            result["module"]["base"] = hex(base)
            result["module"]["size"] = hex(size)
            result["free_ram_gb"] = round(free_ram_gb(), 2)

            def va(rva: int) -> int:
                return base + rva

            # 4. 逐个核验锚点
            checks = result["checks"]
            anchors_out = result["anchors"]

            for name, rva in ANCHORS.items():
                addr = va(rva)
                entry = {"rva": hex(rva), "va": hex(addr), "readable": False, "value": None}
                try:
                    if name == "current_date":
                        v = mem.read_u32(addr)
                        entry["readable"] = v is not None
                        entry["value"] = v
                        entry["value_hex"] = hex(v) if v is not None else None
                        entry["decoded"] = decode_fm_date(v) if v is not None else None
                        result["date"] = {
                            "raw": v,
                            "raw_hex": hex(v),
                            "decoded": decode_fm_date(v),
                            "year": (v >> 16) & 0xFFFF if v is not None else None,
                            "day_of_year": v & 0x1FF if v is not None else None,
                        }
                    else:
                        # 对带 vtable 的单件：读首指针（对象实例），再读 vtable
                        ptr = mem.read_u64(addr)
                        entry["ptr"] = hex(ptr) if ptr else None
                        entry["ptr_valid"] = valid_ptr(ptr) if ptr else False
                        entry["readable"] = ptr is not None
                        vt = None
                        vt_rva = None
                        if ptr and valid_ptr(ptr):
                            vt = mem.read_u64(ptr)
                            entry["vtable_va"] = hex(vt) if vt else None
                            if vt and base <= vt < base + size:
                                vt_rva = vt - base
                                entry["vtable_rva"] = hex(vt_rva)
                        entry["value"] = ptr
                        entry["vtable"] = vt
                        entry["vtable_rva"] = vt_rva
                        # 期望 vtable 校验
                        exp = EXPECTED_VT.get(name)
                        if exp is not None:
                            entry["expected_vt_rva"] = hex(exp)
                            entry["vtable_match"] = (vt_rva == exp)
                except Exception as e:  # noqa: BLE001
                    entry["error"] = str(e)
                anchors_out[name] = entry
                ok = entry["readable"] and (entry.get("vtable_match") is not False or name in ("current_date",))
                checks[name] = {"ok": bool(ok), "detail": entry}

            # 5. 日期推进写入站点字节一致性（只读读取指令字节，验证引用 current_date）
            ws_out = []
            for ws in DATE_WRITE_SITES:
                site = ws["site"]
                addr = va(site)
                raw = mem.read_bytes(addr, 8)
                entry = {
                    "site_rva": hex(site),
                    "site_va": hex(addr),
                    "insn": ws["insn"],
                    "func": ws["func"],
                    "readable": raw is not None,
                    "bytes": raw.hex() if raw else None,
                }
                # 反汇编级验证：检查是否为对 0x58268E0 的 [rip+disp32] 引用
                # 8字节窗口里应包含完整指令（6或10字节），解析 disp32 并反推目标
                ref_ok = False
                target = None
                if raw and len(raw) >= 6:
                    op = raw[0]
                    modrm = raw[1]
                    # 常见写入 opcode：89 05 / C7 05 / 83 05 / 01 05 等，且 modrm&0xC7==0x05
                    if (modrm & 0xC7) == 0x05:
                        L = 6 if op in (0x89, 0x01, 0x83, 0xFF, 0xFE) else 10
                        disp = struct.unpack_from("<i", raw, 2)[0]
                        computed = (addr + L) + disp
                        target = computed - base  # 回到 RVA
                        ref_ok = (target == ANCHORS["current_date"])
                entry["ref_target_rva"] = hex(target) if target is not None else None
                entry["refers_current_date"] = ref_ok
                ws_out.append(entry)
            result["date_write_sites"] = ws_out

            # 6. 一致性综合
            date_ok = result["date"].get("raw") is not None
            save_ok = anchors_out["SAVE_SYSTEM"].get("readable", False)
            app_ok = anchors_out["APPLICATION"].get("readable", False)
            evt_ok = anchors_out["EVENT_MANAGER"].get("readable", False)
            writes_ok = all(w["refers_current_date"] for w in ws_out) and all(w["readable"] for w in ws_out)

            checks["current_date_readable"] = {"ok": date_ok, "detail": result["date"]}
            checks["save_system_vtable"] = {"ok": save_ok and anchors_out["SAVE_SYSTEM"].get("vtable_match", False), "detail": anchors_out["SAVE_SYSTEM"]}
            checks["application_readable"] = {"ok": app_ok, "detail": anchors_out["APPLICATION"]}
            checks["event_manager_readable"] = {"ok": evt_ok, "detail": anchors_out["EVENT_MANAGER"]}
            checks["date_write_sites_consistent"] = {"ok": writes_ok, "detail": ws_out}

            passed = sum(1 for c in checks.values() if c.get("ok"))
            failed = len(checks) - passed
            result["summary"]["passed"] = passed
            result["summary"]["failed"] = failed
            result["summary"]["total"] = len(checks)
            result["summary"]["overall"] = "PASS" if failed == 0 else "FAIL"

        finally:
            mem.close()

    _write(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["summary"]["overall"] == "PASS" else 1


def _write(result: dict):
    out_path = Path(__file__).resolve().parent / "verify_result.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
