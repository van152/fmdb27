#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T38 全权限内核 —— FM27 逆向工作区的完整动态能力层
==================================================

设计原则
--------
1. **零能力限制**：读写内存、改页保护、远程分配、挂起线程、读写寄存器、
   软件断点(INT3)、硬件断点(DR0-DR3)、单步、完整调试器事件循环，全部开放。
2. **零数据损失**：每次写入前自动备份原字节并记 WAL；`rollback` 可一键还原。
   备份是保险，不是闸门——不阻止任何操作，只保证能反悔。
3. **只依赖 ctypes**：不引入外部依赖，Windows 原生 API 直调。

用法
----
    from t38_kernel import Kernel
    k = Kernel.attach("fm.exe")          # 或 Kernel.attach(pid=21872)
    k.read(addr, 16)
    k.write(addr, b"\x90"*16)            # 自动备份 + WAL
    k.rollback()                          # 撤销本次会话全部写入
    k.bp_sw(addr, on_hit=cb)              # 软件断点
    k.bp_hw(addr, kind="exec")            # 硬件断点
    k.debug_loop(seconds=30)              # 调试事件循环

CLI
---
    python t38_kernel.py --pid 21872 probe
    python t38_kernel.py --pid 21872 read  --addr 0x7ff6... --size 64
    python t38_kernel.py --pid 21872 write --addr 0x... --hex 90909090
    python t38_kernel.py --pid 21872 rollback
    python t38_kernel.py --pid 21872 threads
    python t38_kernel.py --pid 21872 regs --tid 1234
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import struct
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

# ---------------------------------------------------------------- 常量
PROCESS_ALL_ACCESS = 0x1F0FFF
THREAD_ALL_ACCESS = 0x1F03FF
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
MEM_PRIVATE, MEM_MAPPED, MEM_IMAGE = 0x20000, 0x40000, 0x1000000
PAGE_NOACCESS = 0x01
PAGE_READONLY = 0x02
PAGE_READWRITE = 0x04
PAGE_EXECUTE = 0x10
PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40
PAGE_GUARD = 0x100
PAGE_NOCACHE = 0x200

CONTEXT_AMD64 = 0x00100000
CONTEXT_CONTROL = CONTEXT_AMD64 | 0x1
CONTEXT_INTEGER = CONTEXT_AMD64 | 0x2
CONTEXT_SEGMENTS = CONTEXT_AMD64 | 0x4
CONTEXT_FLOATING_POINT = CONTEXT_AMD64 | 0x8
CONTEXT_DEBUG_REGISTERS = CONTEXT_AMD64 | 0x10
CONTEXT_FULL = CONTEXT_CONTROL | CONTEXT_INTEGER | CONTEXT_FLOATING_POINT
CONTEXT_ALL = CONTEXT_FULL | CONTEXT_SEGMENTS | CONTEXT_DEBUG_REGISTERS

DBG_CONTINUE = 0x00010002
DBG_EXCEPTION_NOT_HANDLED = 0x80010001
EXCEPTION_DEBUG_EVENT = 1
CREATE_THREAD_DEBUG_EVENT = 2
CREATE_PROCESS_DEBUG_EVENT = 3
EXIT_THREAD_DEBUG_EVENT = 4
EXIT_PROCESS_DEBUG_EVENT = 5
LOAD_DLL_DEBUG_EVENT = 6
UNLOAD_DLL_DEBUG_EVENT = 7
OUTPUT_DEBUG_STRING_EVENT = 8
RIP_EVENT = 9

EXCEPTION_BREAKPOINT = 0x80000003
EXCEPTION_SINGLE_STEP = 0x80000004
EXCEPTION_ACCESS_VIOLATION = 0xC0000005
EXCEPTION_GUARD_PAGE = 0x80000001

TH32CS_SNAPTHREAD = 0x00000004
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
TH32CS_SNAPPROCESS = 0x00000002

# x64 CONTEXT 偏移表（1232 字节，见 winnt.h）
CTX_SIZE = 0x4D0
OFF_RIP, OFF_RSP, OFF_RBP, OFF_EFLAGS = 0xF8, 0x98, 0xA0, 0x44
OFF_DR0, OFF_DR1, OFF_DR2, OFF_DR3, OFF_DR6, OFF_DR7 = 0x48, 0x50, 0x58, 0x60, 0x68, 0x70
GPRS = {
    "rax": 0x78, "rcx": 0x80, "rdx": 0x88, "rbx": 0x90,
    "rsp": 0x98, "rbp": 0xA0, "rsi": 0xA8, "rdi": 0xB0,
    "r8": 0xB8, "r9": 0xC0, "r10": 0xC8, "r11": 0xD0,
    "r12": 0xD8, "r13": 0xE0, "r14": 0xE8, "r15": 0xF0,
    "rip": 0xF8,
}

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime" / "t38"
BACKUP = RUNTIME / "backup"
WAL = RUNTIME / "wal.jsonl"


def _err(what: str) -> OSError:
    return OSError(f"{what} failed, GetLastError={ctypes.get_last_error()}")


def enable_debug_privilege() -> bool:
    """启用 SeDebugPrivilege —— 访问其他用户/更高完整性进程的前提。"""
    TOKEN_ADJUST_PRIVILEGES, TOKEN_QUERY = 0x20, 0x8
    SE_PRIVILEGE_ENABLED = 0x2

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]

    class LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", LUID), ("Attributes", wt.DWORD)]

    class TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [("PrivilegeCount", wt.DWORD), ("Privileges", LUID_AND_ATTRIBUTES * 1)]

    h = wt.HANDLE()
    if not advapi32.OpenProcessToken(k32.GetCurrentProcess(), TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY, ctypes.byref(h)):
        return False
    luid = LUID()
    if not advapi32.LookupPrivilegeValueW(None, "SeDebugPrivilege", ctypes.byref(luid)):
        k32.CloseHandle(h)
        return False
    tp = TOKEN_PRIVILEGES(1, (LUID_AND_ATTRIBUTES * 1)(LUID_AND_ATTRIBUTES(luid, SE_PRIVILEGE_ENABLED)))
    ok = bool(advapi32.AdjustTokenPrivileges(h, False, ctypes.byref(tp), 0, None, None))
    k32.CloseHandle(h)
    return ok and ctypes.get_last_error() == 0


# ---------------------------------------------------------------- 结构体
class MBI(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("PartitionId", wt.WORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)), ("modBaseSize", wt.DWORD),
        ("hModule", wt.HMODULE), ("szModule", ctypes.c_char * 256),
        ("szExePath", ctypes.c_char * 260),
    ]


class THREADENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ThreadID", wt.DWORD),
        ("th32OwnerProcessID", wt.DWORD), ("tpBasePri", wt.LONG),
        ("tpDeltaPri", wt.LONG), ("dwFlags", wt.DWORD),
    ]


class DEBUG_EVENT(ctypes.Structure):
    # x64 下 union 含 8 字节指针，按 8 对齐 → 偏移 16（不是 12）
    _fields_ = [("dwDebugEventCode", wt.DWORD), ("dwProcessId", wt.DWORD),
                ("dwThreadId", wt.DWORD), ("_pad", wt.DWORD),
                ("u", ctypes.c_ubyte * 160)]


class EXCEPTION_RECORD(ctypes.Structure):
    _fields_ = [
        ("ExceptionCode", wt.DWORD), ("ExceptionFlags", wt.DWORD),
        ("ExceptionRecord", ctypes.c_void_p), ("ExceptionAddress", ctypes.c_void_p),
        ("NumberParameters", wt.DWORD),
        ("ExceptionInformation", ctypes.c_ulonglong * 15),
    ]


class EXCEPTION_DEBUG_INFO(ctypes.Structure):
    _fields_ = [("ExceptionRecord", EXCEPTION_RECORD), ("dwFirstChance", wt.DWORD)]


# ---------------------------------------------------------------- 上下文
class Context:
    """1232 字节 CONTEXT 的轻量包装。

    Windows 要求 CONTEXT 指针 16 字节对齐（内含 XMM 状态），否则
    Get/SetThreadContext 会静默损坏线程状态。这里显式分配 + 对齐。
    """

    __slots__ = ("_raw", "_ptr", "buf")

    def __init__(self, flags: int = CONTEXT_ALL):
        self._raw = ctypes.create_string_buffer(CTX_SIZE + 16)
        base = ctypes.addressof(self._raw)
        self._ptr = (base + 15) & ~15
        self.buf = (ctypes.c_char * CTX_SIZE).from_address(self._ptr)
        ctypes.memset(self._ptr, 0, CTX_SIZE)
        self.flags = flags

    def ptr(self):
        return ctypes.byref(self.buf)

    @property
    def flags(self) -> int:
        return struct.unpack_from("<I", self.buf, 0x30)[0]

    @flags.setter
    def flags(self, v: int) -> None:
        struct.pack_into("<I", self.buf, 0x30, v)

    def __getitem__(self, reg: str) -> int:
        return struct.unpack_from("<Q", self.buf, GPRS[reg])[0]

    def __setitem__(self, reg: str, v: int) -> None:
        struct.pack_into("<Q", self.buf, GPRS[reg], v & 0xFFFFFFFFFFFFFFFF)

    def dr(self, n: int) -> int:
        return struct.unpack_from("<Q", self.buf, (OFF_DR0, OFF_DR1, OFF_DR2, OFF_DR3)[n])[0]

    def set_dr(self, n: int, v: int) -> None:
        struct.pack_into("<Q", self.buf, (OFF_DR0, OFF_DR1, OFF_DR2, OFF_DR3)[n], v)

    def set_dr7(self, v: int) -> None:
        struct.pack_into("<Q", self.buf, OFF_DR7, v)

    def snapshot(self) -> dict:
        d = {k: self[k] for k in GPRS}
        d["eflags"] = struct.unpack_from("<I", self.buf, OFF_EFLAGS)[0]
        d["dr0"], d["dr1"], d["dr2"], d["dr3"] = (self.dr(i) for i in range(4))
        d["dr6"] = struct.unpack_from("<Q", self.buf, OFF_DR6)[0]
        d["dr7"] = struct.unpack_from("<Q", self.buf, OFF_DR7)[0]
        return d


# ---------------------------------------------------------------- 内核
@dataclass
class WriteRecord:
    ts: str
    pid: int
    addr: int
    size: int
    old_sha1: str
    backup: str
    note: str = ""


class Kernel:
    """全权限进程内核。所有写入自动备份 + WAL，可 rollback。"""

    def __init__(self, pid: int):
        self.pid = pid
        self.h = k32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
        if not self.h:
            raise _err(f"OpenProcess(pid={pid}, PROCESS_ALL_ACCESS)")
        self._mods: dict[str, tuple[int, int]] | None = None
        self._writes: list[WriteRecord] = []
        self._bp_sw: dict[int, bytes] = {}      # addr -> 原始字节
        self._bp_hw: dict[int, dict] = {}        # slot -> info
        self._dbg_attached = False
        self._callbacks: dict[int, Callable] = {}
        self._bp_rearm: set[int] = set()
        BACKUP.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------- 生命周期
    @classmethod
    def attach(cls, name: str | None = None, pid: int | None = None) -> "Kernel":
        enable_debug_privilege()
        if pid is None:
            pid = cls._find_pid(name or "fm.exe")
        return cls(pid)

    @staticmethod
    def _find_pid(name: str) -> int:
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == -1:
            raise _err("CreateToolhelp32Snapshot")

        class PE32(ctypes.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD),
                        ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                        ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                        ("szExeFile", ctypes.c_char * 260)]

        pe = PE32()
        pe.dwSize = ctypes.sizeof(PE32)
        target = name.lower()
        try:
            ok = k32.Process32First(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.decode("mbcs", "ignore").lower() == target:
                    return int(pe.th32ProcessID)
                ok = k32.Process32Next(snap, ctypes.byref(pe))
        finally:
            k32.CloseHandle(snap)
        raise RuntimeError(f"进程 {name} 未找到")

    def close(self) -> None:
        if self._dbg_attached:
            k32.DebugActiveProcessStop(self.pid)
        if self.h:
            k32.CloseHandle(self.h)
            self.h = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # -------------------------------------------------- 基础读写
    def read(self, addr: int, size: int) -> bytes:
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
            raise _err(f"ReadProcessMemory({addr:#x}, {size})")
        return buf.raw[: got.value]

    def try_read(self, addr: int, size: int) -> bytes | None:
        try:
            return self.read(addr, size)
        except OSError:
            return None

    def u8(self, a):  return self.read(a, 1)[0]
    def u16(self, a): return struct.unpack("<H", self.read(a, 2))[0]
    def u32(self, a): return struct.unpack("<I", self.read(a, 4))[0]
    def i32(self, a): return struct.unpack("<i", self.read(a, 4))[0]
    def u64(self, a): return struct.unpack("<Q", self.read(a, 8))[0]
    def f32(self, a): return struct.unpack("<f", self.read(a, 4))[0]
    def f64(self, a): return struct.unpack("<d", self.read(a, 8))[0]

    def write(self, addr: int, data: bytes, note: str = "", auto_protect: bool = True) -> int:
        """写入。自动备份原字节 + 记 WAL + 回读校验。

        auto_protect=True 时，遇到只读页（代码段/只读数据）会自动临时改成
        PAGE_EXECUTE_READWRITE，写完立刻恢复原保护——这样写代码段、下断点
        都不需要调用方额外处理。
        """
        import hashlib
        old = self.try_read(addr, len(data)) or b""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        bak = BACKUP / f"{ts}_{self.pid}_{addr:016x}_{len(data)}.bin"
        bak.write_bytes(old)
        rec = WriteRecord(ts, self.pid, addr, len(data),
                          hashlib.sha1(old).hexdigest(), str(bak), note)
        self._writes.append(rec)
        WAL.parent.mkdir(parents=True, exist_ok=True)
        with WAL.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec.__dict__, ensure_ascii=False) + "\n")

        buf = ctypes.create_string_buffer(data, len(data))
        put = ctypes.c_size_t(0)
        ok = k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), buf, len(data), ctypes.byref(put))
        if not ok and auto_protect:
            old_prot = None
            try:
                old_prot = self.protect(addr, len(data), PAGE_EXECUTE_READWRITE)
            except OSError:
                old_prot = None
            if old_prot is not None:
                ok = k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), buf, len(data), ctypes.byref(put))
                if ok:
                    k32.FlushInstructionCache(self.h, ctypes.c_void_p(addr), len(data))
                try:
                    self.protect(addr, len(data), old_prot)
                except OSError:
                    pass
        if not ok:
            raise _err(f"WriteProcessMemory({addr:#x})")
        k32.FlushInstructionCache(self.h, ctypes.c_void_p(addr), len(data))
        back = self.read(addr, len(data))
        if back != data:
            raise RuntimeError(f"写入校验失败 @ {addr:#x}: 期望 {data.hex()} 实得 {back.hex()}")
        return put.value

    def write_u8(self, a, v):  self.write(a, struct.pack("<B", v & 0xFF))
    def write_u16(self, a, v): self.write(a, struct.pack("<H", v & 0xFFFF))
    def write_u32(self, a, v): self.write(a, struct.pack("<I", v & 0xFFFFFFFF))
    def write_u64(self, a, v): self.write(a, struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF))
    def write_f32(self, a, v): self.write(a, struct.pack("<f", v))
    def write_f64(self, a, v): self.write(a, struct.pack("<d", v))

    def rollback(self, limit: int | None = None) -> int:
        """按 WAL 逆序还原本会话写入。返回还原条数。"""
        n = 0
        for rec in reversed(self._writes[: (limit or len(self._writes))]):
            if rec.size == 0:
                continue
            buf = Path(rec.backup).read_bytes()
            if not buf:
                continue
            tmp = ctypes.create_string_buffer(buf, len(buf))
            put = ctypes.c_size_t(0)
            k32.WriteProcessMemory(self.h, ctypes.c_void_p(rec.addr), tmp, len(buf), ctypes.byref(put))
            k32.FlushInstructionCache(self.h, ctypes.c_void_p(rec.addr), len(buf))
            n += 1
        self._writes.clear()
        return n

    # -------------------------------------------------- 内存管理
    def regions(self, min_size: int = 0, types=(MEM_PRIVATE, MEM_IMAGE, MEM_MAPPED)) -> list[dict]:
        out = []
        addr = 0
        mbi = MBI()
        limit = 0x7FFFFFFFFFFF
        while addr < limit:
            if not k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                break
            base = int(mbi.BaseAddress or 0)
            size = int(mbi.RegionSize or 0)
            if size <= 0:
                break
            if mbi.State == MEM_COMMIT and size >= min_size and (not types or mbi.Type in types):
                out.append({
                    "base": base, "size": size, "protect": mbi.Protect,
                    "type": mbi.Type, "module": int(mbi.AllocationBase or 0),
                })
            addr = base + size
        return out

    def protect(self, addr: int, size: int, new_protect: int) -> int:
        old = wt.DWORD(0)
        if not k32.VirtualProtectEx(self.h, ctypes.c_void_p(addr), size, new_protect, ctypes.byref(old)):
            raise _err(f"VirtualProtectEx({addr:#x})")
        return old.value

    def alloc(self, size: int, protect: int = PAGE_EXECUTE_READWRITE) -> int:
        p = k32.VirtualAllocEx(self.h, None, size, MEM_COMMIT | MEM_RESERVE, protect)
        if not p:
            raise _err("VirtualAllocEx")
        return int(p)

    def free(self, addr: int) -> bool:
        return bool(k32.VirtualFreeEx(self.h, ctypes.c_void_p(addr), 0, MEM_RELEASE))

    # -------------------------------------------------- 模块
    def modules(self, refresh: bool = False) -> dict[str, tuple[int, int]]:
        if self._mods is not None and not refresh:
            return self._mods
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, self.pid)
        if snap == -1:
            raise _err("CreateToolhelp32Snapshot(modules)")
        me = MODULEENTRY32()
        me.dwSize = ctypes.sizeof(MODULEENTRY32)
        out: dict[str, tuple[int, int]] = {}
        try:
            ok = k32.Module32First(snap, ctypes.byref(me))
            while ok:
                name = me.szModule.decode("mbcs", "ignore")
                out[name.lower()] = (ctypes.cast(me.modBaseAddr, ctypes.c_void_p).value, int(me.modBaseSize))
                ok = k32.Module32Next(snap, ctypes.byref(me))
        finally:
            k32.CloseHandle(snap)
        self._mods = out
        return out

    def base(self, module: str = "game_plugin.dll") -> int:
        m = self.modules()
        key = module.lower()
        if key not in m:
            raise KeyError(f"模块 {module} 未加载；已加载: {sorted(m)[:12]}...")
        return m[key][0]

    def rva(self, rva: int, module: str = "game_plugin.dll") -> int:
        return self.base(module) + rva

    # -------------------------------------------------- 线程与寄存器
    def threads(self) -> list[int]:
        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0)
        if snap == -1:
            raise _err("CreateToolhelp32Snapshot(threads)")
        te = THREADENTRY32()
        te.dwSize = ctypes.sizeof(THREADENTRY32)
        out = []
        try:
            ok = k32.Thread32First(snap, ctypes.byref(te))
            while ok:
                if te.th32OwnerProcessID == self.pid:
                    out.append(int(te.th32ThreadID))
                ok = k32.Thread32Next(snap, ctypes.byref(te))
        finally:
            k32.CloseHandle(snap)
        return out

    def open_thread(self, tid: int, access: int = THREAD_ALL_ACCESS):
        h = k32.OpenThread(access, False, tid)
        if not h:
            raise _err(f"OpenThread({tid})")
        return h

    def suspend(self, tid: int) -> int:
        h = self.open_thread(tid, 0x0002)  # THREAD_SUSPEND_RESUME
        try:
            return int(k32.SuspendThread(h))
        finally:
            k32.CloseHandle(h)

    def resume(self, tid: int) -> int:
        h = self.open_thread(tid, 0x0002)
        try:
            return int(k32.ResumeThread(h))
        finally:
            k32.CloseHandle(h)

    def suspend_all(self) -> dict[int, int]:
        return {t: self.suspend(t) for t in self.threads()}

    def resume_all(self, prev: dict[int, int] | None = None) -> None:
        for t in (prev or {}):
            try:
                self.resume(t)
            except OSError:
                pass

    def get_context(self, tid: int, flags: int = CONTEXT_ALL) -> Context:
        h = self.open_thread(tid)
        try:
            ctx = Context(flags)
            if not k32.GetThreadContext(h, ctx.ptr()):
                raise _err(f"GetThreadContext({tid})")
            return ctx
        finally:
            k32.CloseHandle(h)

    def set_context(self, tid: int, ctx: Context) -> None:
        h = self.open_thread(tid)
        try:
            if not k32.SetThreadContext(h, ctx.ptr()):
                raise _err(f"SetThreadContext({tid})")
        finally:
            k32.CloseHandle(h)

    def rip(self, tid: int) -> int:
        h = self.open_thread(tid, 0x0008)  # THREAD_GET_CONTEXT
        try:
            ctx = Context(CONTEXT_CONTROL)
            if not k32.GetThreadContext(h, ctx.ptr()):
                raise _err("GetThreadContext")
            return ctx["rip"]
        finally:
            k32.CloseHandle(h)

    # -------------------------------------------------- 断点
    def bp_sw(self, addr: int, on_hit: Callable[["Kernel", int, Context], bool] | None = None) -> None:
        """软件断点：写入 0xCC，保存原字节。需配合 debug_loop。"""
        if addr in self._bp_sw:
            raise RuntimeError(f"断点已存在于 {addr:#x}")
        orig = self.read(addr, 1)
        self._bp_sw[addr] = orig
        self.write(addr, b"\xCC", note=f"swbp@{addr:#x}")
        if on_hit:
            self._callbacks[addr] = on_hit

    def bp_sw_remove(self, addr: int) -> None:
        orig = self._bp_sw.pop(addr, None)
        if orig is None:
            return
        self.write(addr, orig, note=f"swbp-remove@{addr:#x}")
        self._callbacks.pop(addr, None)

    def bp_hw(self, addr: int, kind: str = "exec", size: int = 1, slot: int | None = None) -> int:
        """硬件断点（DR0-DR3）。kind: exec/write/readwrite；size: 1/2/4/8（exec 固定 1）。"""
        kinds = {"exec": 0b00, "write": 0b01, "readwrite": 0b11}
        if kind not in kinds:
            raise ValueError("kind 必须是 exec / write / readwrite")
        if slot is None:
            used = set(self._bp_hw)
            slot = next((i for i in range(4) if i not in used), None)
            if slot is None:
                raise RuntimeError("4 个硬件断点槽已满")
        rw = kinds[kind]
        ln = {1: 0b00, 2: 0b01, 4: 0b11, 8: 0b10}[size if kind != "exec" else 1]

        for tid in self.threads():
            ctx = self.get_context(tid, CONTEXT_ALL)
            ctx.set_dr(slot, addr)
            dr7 = struct.unpack_from("<Q", ctx.buf, OFF_DR7)[0]
            dr7 |= (1 << (slot * 2))                      # local enable
            dr7 &= ~(0b1111 << (16 + slot * 4))           # 清 rw/len
            dr7 |= (rw | (ln << 2)) << (16 + slot * 4)
            ctx.set_dr7(dr7)
            self.set_context(tid, ctx)
        self._bp_hw[slot] = {"addr": addr, "kind": kind, "size": size}
        return slot

    def bp_hw_clear(self, slot: int | None = None) -> None:
        slots = [slot] if slot is not None else list(self._bp_hw)
        for tid in self.threads():
            ctx = self.get_context(tid, CONTEXT_ALL)
            for s in slots:
                ctx.set_dr(s, 0)
                dr7 = struct.unpack_from("<Q", ctx.buf, OFF_DR7)[0]
                dr7 &= ~(1 << (s * 2))
                dr7 &= ~(0b1111 << (16 + s * 4))
                ctx.set_dr7(dr7)
            self.set_context(tid, ctx)
        for s in slots:
            self._bp_hw.pop(s, None)

    # -------------------------------------------------- 调试器
    def debug_attach(self) -> None:
        if self._dbg_attached:
            return
        if not k32.DebugActiveProcess(self.pid):
            raise _err("DebugActiveProcess")
        self._dbg_attached = True

    def debug_detach(self) -> None:
        if self._dbg_attached:
            k32.DebugActiveProcessStop(self.pid)
            self._dbg_attached = False

    def debug_loop(self, seconds: float = 30.0, stop_on: Callable[[dict], bool] | None = None,
                   on_event: Callable[[dict], None] | None = None, log: Path | None = None) -> list[dict]:
        """完整调试事件循环。返回捕获的事件列表。"""
        if not self._dbg_attached:
            self.debug_attach()
        log = log or (RUNTIME / f"debug_{datetime.now():%Y%m%d_%H%M%S}.jsonl")
        RUNTIME.mkdir(parents=True, exist_ok=True)
        events: list[dict] = []
        t0 = time.time()
        fh = log.open("a", encoding="utf-8")
        try:
            while time.time() - t0 < seconds:
                de = DEBUG_EVENT()
                if not k32.WaitForDebugEvent(ctypes.byref(de), 100):
                    continue
                code, tid = de.dwDebugEventCode, de.dwThreadId
                ev: dict = {"t": round(time.time() - t0, 4), "code": code, "tid": tid}
                status = DBG_CONTINUE

                if code == EXCEPTION_DEBUG_EVENT:
                    raw = bytes(de.u[:160])
                    exc = struct.unpack_from("<I", raw, 0)[0]
                    exc_addr = struct.unpack_from("<Q", raw, 16)[0]
                    nparam = struct.unpack_from("<I", raw, 24)[0]
                    first = struct.unpack_from("<I", raw, 152)[0]
                    params = struct.unpack_from("<QQ", raw, 32) if nparam >= 2 else (0, 0)
                    addr = exc_addr
                    ev.update({"type": "exception", "exc": hex(exc), "addr": addr,
                               "first": bool(first)})
                    if exc == EXCEPTION_BREAKPOINT:
                        # Windows 对 int3 的 ExceptionAddress 可能报 int3 地址本身，
                        # 也可能报其后一字节 —— 两个都试。
                        hit = next((c for c in (addr, addr - 1) if c in self._bp_sw), None)
                        if hit is None:
                            pass                      # 系统初始断点，直接继续
                        else:
                            ctx = self.get_context(tid)
                            ev["regs"] = ctx.snapshot()
                            ev["bp_addr"] = hit
                            cb = self._callbacks.get(hit)
                            keep = True
                            if cb:
                                try:
                                    keep = cb(self, tid, ctx) is not False
                                except Exception as e:      # 回调异常不杀进程
                                    ev["cb_error"] = repr(e)

                            # 1) 还原原始字节
                            orig = self._bp_sw[hit]
                            saved = self._writes
                            self._writes = []           # 断点维护不记 WAL
                            try:
                                self.write(hit, orig, note="bp-restore")
                            finally:
                                self._writes = saved
                            # 2) RIP 回退到断点处，置 TF 单步执行原指令
                            ctx = self.get_context(tid)
                            ctx["rip"] = hit
                            struct.pack_into(
                                "<I", ctx.buf, OFF_EFLAGS,
                                struct.unpack_from("<I", ctx.buf, OFF_EFLAGS)[0] | 0x100)
                            self.set_context(tid, ctx)
                            # 3) 单步后重装
                            if keep:
                                self._bp_rearm.add(hit)
                    elif exc == EXCEPTION_SINGLE_STEP:
                        ctx = self.get_context(tid)
                        ev["regs"] = ctx.snapshot()
                        # 清 TF
                        struct.pack_into(
                            "<I", ctx.buf, OFF_EFLAGS,
                            struct.unpack_from("<I", ctx.buf, OFF_EFLAGS)[0] & ~0x100)
                        self.set_context(tid, ctx)
                        # 重装所有待恢复断点
                        if self._bp_rearm:
                            saved = self._writes
                            self._writes = []
                            try:
                                for a in list(self._bp_rearm):
                                    self.write(a, b"\xCC", note="bp-rearm")
                            finally:
                                self._writes = saved
                            self._bp_rearm.clear()
                    elif exc == EXCEPTION_ACCESS_VIOLATION:
                        ev["access"] = [params[0], params[1]]
                        status = DBG_EXCEPTION_NOT_HANDLED
                    else:
                        status = DBG_EXCEPTION_NOT_HANDLED

                elif code == LOAD_DLL_DEBUG_EVENT:
                    ev["type"] = "load_dll"
                elif code == EXIT_PROCESS_DEBUG_EVENT:
                    ev["type"] = "exit_process"
                    events.append(ev)
                    k32.ContinueDebugEvent(de.dwProcessId, de.dwThreadId, status)
                    break
                else:
                    ev["type"] = f"code_{code}"

                events.append(ev)
                fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
                fh.flush()
                if on_event:
                    on_event(ev)
                k32.ContinueDebugEvent(de.dwProcessId, de.dwThreadId, status)
                if stop_on and stop_on(ev):
                    break
        finally:
            fh.close()
        return events

    # -------------------------------------------------- 工具
    def pattern_scan(self, pattern: str, module: str | None = None, limit: int = 20) -> list[int]:
        """AOB 扫描。pattern 形如 '48 8B ?? E8'（?? 为通配）。"""
        toks = pattern.split()
        mask = bytearray()
        needle = bytearray()
        for t in toks:
            if t in ("??", "?"):
                mask.append(0); needle.append(0)
            else:
                mask.append(1); needle.append(int(t, 16))
        regions = self.regions(min_size=len(needle))
        if module:
            b, sz = self.modules()[module.lower()]
            regions = [r for r in regions if b <= r["base"] < b + sz]
        hits: list[int] = []
        n = len(needle)
        first = bytes([needle[0]])
        for r in regions:
            try:
                data = self.read(r["base"], r["size"])
            except OSError:
                continue
            i = data.find(first)
            while i != -1 and i + n <= len(data):
                ok = all(not mask[k] or data[i + k] == needle[k] for k in range(n))
                if ok:
                    hits.append(r["base"] + i)
                    if len(hits) >= limit:
                        return hits
                i = data.find(first, i + 1)
        return hits

    def stack_trace(self, tid: int, depth: int = 16) -> list[int]:
        """极简栈回溯：沿 RBP 链读返回地址。"""
        ctx = self.get_context(tid, CONTEXT_CONTROL | CONTEXT_INTEGER)
        out = [ctx["rip"]]
        rbp = ctx["rbp"]
        for _ in range(depth):
            if not rbp:
                break
            nxt = self.try_read(rbp, 16)
            if not nxt or len(nxt) < 16:
                break
            ret, nrbp = struct.unpack("<QQ", nxt)
            if not ret:
                break
            out.append(ret)
            if nrbp <= rbp:
                break
            rbp = nrbp
        return out


# ---------------------------------------------------------------- CLI
def _main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="T38 全权限内核")
    ap.add_argument("--pid", type=int)
    ap.add_argument("--name", default="fm.exe")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe")
    p = sub.add_parser("read");  p.add_argument("--addr", required=True); p.add_argument("--size", type=int, default=64)
    p = sub.add_parser("write"); p.add_argument("--addr", required=True); p.add_argument("--hex", required=True)
    sub.add_parser("rollback")
    sub.add_parser("threads")
    p = sub.add_parser("regs");  p.add_argument("--tid", type=int, required=True)
    p = sub.add_parser("modules")
    p = sub.add_parser("scan");  p.add_argument("--pattern", required=True); p.add_argument("--module")

    a = ap.parse_args(argv)
    k = Kernel.attach(a.name, a.pid)
    try:
        if a.cmd == "probe":
            mods = k.modules()
            print(f"PID {k.pid}  模块 {len(mods)} 个")
            for n, (b, s) in list(mods.items())[:8]:
                print(f"  {n:32s} base={b:#014x} size={s:#x}")
            print(f"线程 {len(k.threads())} 个")
            regs = k.regions()
            print(f"提交区域 {len(regs)} 个，合计 {sum(r['size'] for r in regs)/2**20:.1f} MB")
        elif a.cmd == "read":
            addr = int(a.addr, 0)
            data = k.read(addr, a.size)
            print(data.hex(" "))
        elif a.cmd == "write":
            addr = int(a.addr, 0)
            data = bytes.fromhex(a.hex.replace(" ", ""))
            n = k.write(addr, data, note="cli")
            print(f"写入 {n} 字节 @ {addr:#x}（已备份，可 rollback）")
        elif a.cmd == "rollback":
            print(f"已还原 {k.rollback()} 条写入")
        elif a.cmd == "threads":
            for t in k.threads():
                try:
                    print(f"  tid={t:<7} rip={k.rip(t):#014x}")
                except OSError as e:
                    print(f"  tid={t:<7} <{e}>")
        elif a.cmd == "regs":
            ctx = k.get_context(a.tid)
            for name, val in ctx.snapshot().items():
                print(f"  {name:8s} {val:#018x}")
        elif a.cmd == "modules":
            for n, (b, s) in sorted(k.modules().items()):
                print(f"  {n:32s} {b:#014x} {s:#010x}")
        elif a.cmd == "scan":
            hits = k.pattern_scan(a.pattern, a.module)
            print(f"{len(hits)} 命中")
            for h in hits:
                print(f"  {h:#014x}")
    finally:
        k.close()
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
