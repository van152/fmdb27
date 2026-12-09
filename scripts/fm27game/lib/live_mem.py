"""Windows x64 进程内存读写 / 扫描 / 转储基座（纯 ctypes，无第三方依赖）。

设计目标：多个子代理共用同一套原语，避免重复实现 attach / 扫描 / 转储。
所有函数都是"进程句柄 + 地址"风格，句柄可复用。

    import sys; sys.path.insert(0, r"<fm27game>/lib")
    import live_mem as lm
    p = lm.Proc.by_name("fm.exe")          # 或 lm.Proc(pid)
    p.modules()                            # {"fm.exe": (base,size), ...}
    p.read(addr, 64)                       # bytes
    p.scan(b"\x48\x8B", mod="game_plugin.dll")
    p.regions()                            # [(base,size,prot,type,state,path)]
    p.dump_to("<fm27game>/runtime/dump")
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import struct
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_SUSPEND_RESUME = 0x0800
PROCESS_ALL_ACCESS = 0x1F0FFF

MEM_COMMIT = 0x1000
MEM_PRIVATE = 0x20000
MEM_MAPPED = 0x40000
MEM_IMAGE = 0x1000000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
PAGE_EXECUTE_READWRITE = 0x40
PAGE_READWRITE = 0x04
PAGE_EXECUTE_READ = 0x20
PAGE_READONLY = 0x02

READABLE = (PAGE_READONLY, PAGE_READWRITE, PAGE_EXECUTE_READ,
            PAGE_EXECUTE_READWRITE, 0x08, 0x80)  # 0x08=WRITECOPY 0x80=EXECUTE_WRITECOPY

LIST_MODULES_ALL = 0x03


class MEMORY_BASIC_INFORMATION64(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_ulonglong),
        ("AllocationBase", ctypes.c_ulonglong),
        ("AllocationProtect", wt.DWORD),
        ("__alignment1", wt.DWORD),
        ("RegionSize", ctypes.c_ulonglong),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
        ("__alignment2", wt.DWORD),
    ]


class MODULEINFO(ctypes.Structure):
    _fields_ = [("lpBaseOfDll", ctypes.c_void_p),
                ("SizeOfImage", wt.DWORD),
                ("EntryPoint", ctypes.c_void_p)]


k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p,
                               ctypes.POINTER(MEMORY_BASIC_INFORMATION64),
                               ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p),
                                       wt.DWORD, ctypes.POINTER(wt.DWORD), wt.DWORD]


def _err(msg):
    return ctypes.WinError(ctypes.get_last_error())


def pids_by_name(name: str):
    """不依赖 psutil：用 CreateToolhelp32Snapshot 枚举进程名。"""
    TH32CS_SNAPPROCESS = 0x02

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                    ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", wt.WCHAR * 260)]

    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap in (None, -1, 0xFFFFFFFFFFFFFFFF):
        raise _err("CreateToolhelp32Snapshot")
    out = []
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == name.lower():
                out.append(e.th32ProcessID)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


class Proc:
    def __init__(self, pid: int, access: int = PROCESS_ALL_ACCESS):
        self.pid = int(pid)
        self.h = k32.OpenProcess(access, False, self.pid)
        if not self.h:
            raise _err(f"OpenProcess({pid})")
        self._mods = None

    @classmethod
    def by_name(cls, name: str, access: int = PROCESS_ALL_ACCESS):
        ps = pids_by_name(name)
        if not ps:
            raise LookupError(f"process not found: {name}")
        return cls(ps[0], access)

    def close(self):
        if getattr(self, "h", None):
            k32.CloseHandle(self.h)
            self.h = None

    # ---------- 内存 ----------
    def read(self, addr: int, size: int) -> bytes:
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
            return buf.raw[: got.value]
        return buf.raw[: got.value]

    def write(self, addr: int, data: bytes) -> int:
        buf = ctypes.create_string_buffer(data, len(data))
        put = ctypes.c_size_t(0)
        if not k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), buf, len(data), ctypes.byref(put)):
            raise _err(f"WriteProcessMemory({addr:#x})")
        return put.value

    def u8(self, a):  return struct.unpack("<B", self.read(a, 1))[0]
    def u16(self, a): return struct.unpack("<H", self.read(a, 2))[0]
    def u32(self, a): return struct.unpack("<I", self.read(a, 4))[0]
    def u64(self, a): return struct.unpack("<Q", self.read(a, 8))[0]
    def i32(self, a): return struct.unpack("<i", self.read(a, 4))[0]
    def f32(self, a): return struct.unpack("<f", self.read(a, 4))[0]
    def ptr(self, a): return self.u64(a)

    # ---------- 区域 ----------
    def regions(self, min_size: int = 0, types=(MEM_PRIVATE, MEM_IMAGE, MEM_MAPPED),
                readable_only: bool = True, max_addr: int = 0x7FFFFFFFFFFF):
        """枚举虚拟内存区域。返回 dict 列表（大区域不展开，扫描时自行分块）。"""
        out = []
        addr = 0x10000
        mbi = MEMORY_BASIC_INFORMATION64()
        while addr < max_addr:
            r = k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                   ctypes.sizeof(mbi))
            if not r:
                break
            base, size = mbi.BaseAddress, mbi.RegionSize
            if size == 0:
                break
            if (mbi.State == MEM_COMMIT and size >= min_size
                    and (not types or mbi.Type in types)
                    and (not readable_only or (mbi.Protect & 0xFF) in READABLE)
                    and not (mbi.Protect & PAGE_GUARD)):
                out.append({"base": base, "size": size, "protect": mbi.Protect,
                            "type": mbi.Type, "state": mbi.State})
            addr = base + size
        return out

    def region_stats(self):
        agg = {}
        for r in self.regions(min_size=1):
            key = {MEM_PRIVATE: "private", MEM_IMAGE: "image", MEM_MAPPED: "mapped"}[r["type"]]
            agg[key] = agg.get(key, 0) + r["size"]
        return agg

    # ---------- 模块 ----------
    def modules(self, refresh=False):
        if self._mods is not None and not refresh:
            return self._mods
        need = wt.DWORD(0)
        psapi.EnumProcessModulesEx(self.h, None, 0, ctypes.byref(need), LIST_MODULES_ALL)
        cnt = need.value // ctypes.sizeof(ctypes.c_void_p)
        arr = (ctypes.c_void_p * max(cnt, 1))()
        if not psapi.EnumProcessModulesEx(self.h, arr, ctypes.sizeof(arr), ctypes.byref(need), LIST_MODULES_ALL):
            raise _err("EnumProcessModulesEx")
        out = {}
        for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
            hmod = arr[i]
            mi = MODULEINFO()
            if not psapi.GetModuleInformation(self.h, ctypes.c_void_p(hmod), ctypes.byref(mi), ctypes.sizeof(mi)):
                continue
            name = ctypes.create_unicode_buffer(520)
            psapi.GetModuleFileNameExW(self.h, ctypes.c_void_p(hmod), name, 520)
            out[os.path.basename(name.value)] = (int(mi.lpBaseOfDll), int(mi.SizeOfImage), name.value)
        self._mods = out
        return out

    def module_base(self, name: str):
        m = self.modules()
        for k, v in m.items():
            if k.lower() == name.lower():
                return v[0]
        raise KeyError(f"module not loaded: {name}")

    def rva(self, module: str, rva: int) -> int:
        return self.module_base(module) + rva

    # ---------- 扫描 ----------
    def _iter_chunks(self, regions, chunk=0x1000000):
        for r in regions:
            off = 0
            while off < r["size"]:
                n = min(chunk, r["size"] - off)
                yield r["base"] + off, n
                off += n

    def scan(self, needle: bytes, regions=None, limit=1000, mod=None, aligned=None):
        """子串扫描。mod 指定模块名时只扫该模块映射区间。aligned=8 时只返回 8 字节对齐命中。"""
        if regions is None:
            if mod:
                base, size, _ = self.modules()[mod]
                regions = [{"base": base, "size": size, "protect": 0, "type": MEM_IMAGE, "state": MEM_COMMIT}]
            else:
                regions = self.regions(min_size=len(needle))
        hits = []
        n = len(needle)
        for addr, size in self._iter_chunks(regions):
            data = self.read(addr, size)
            if not data:
                continue
            start = 0
            while True:
                i = data.find(needle, start)
                if i < 0:
                    break
                a = addr + i
                if aligned and (a % aligned):
                    start = i + 1
                    continue
                hits.append(a)
                if len(hits) >= limit:
                    return hits
                start = i + 1
        return hits

    def scan_int(self, value: int, width=4, **kw):
        fmt = {1: "<B", 2: "<H", 4: "<I", 8: "<Q"}[width]
        return self.scan(struct.pack(fmt, value & ((1 << (8 * width)) - 1)), **kw)

    def scan_float(self, value: float, tol=0.0, **kw):
        pat = struct.pack("<f", value)
        if tol:
            raise NotImplementedError("tol 扫描请用 scan_float_range")
        return self.scan(pat, **kw)

    def scan_float_range(self, lo: float, hi: float, regions=None, limit=200):
        """在区域内找落在 [lo,hi] 的 f32（按 4 字节对齐逐块解析）。"""
        import array
        if regions is None:
            regions = self.regions(min_size=4, types=(MEM_PRIVATE,))
        hits = []
        for addr, size in self._iter_chunks(regions):
            data = self.read(addr, size)
            if len(data) < 4:
                continue
            a = array.array("f")
            a.frombytes(data[: len(data) // 4 * 4])
            for i, v in enumerate(a):
                if lo <= v <= hi:
                    hits.append(addr + i * 4)
                    if len(hits) >= limit:
                        return hits
        return hits

    def scan_utf16(self, text: str, **kw):
        return self.scan(text.encode("utf-16-le"), **kw)

    def scan_ascii(self, text: str, **kw):
        return self.scan(text.encode("ascii"), **kw)

    # ---------- 指针 ----------
    def find_pointers(self, target: int, regions=None, limit=200):
        return self.scan(struct.pack("<Q", target), regions=regions, limit=limit, aligned=8)

    # ---------- 转储 ----------
    def dump_to(self, outdir: str, min_size: int = 0x1000, max_region: int = 0x40000000,
                types=(MEM_PRIVATE, MEM_IMAGE, MEM_MAPPED), log=print):
        """把可读已提交区域原样落盘，并写 index.json。返回索引路径。"""
        os.makedirs(outdir, exist_ok=True)
        index = {"pid": self.pid, "ts": time.time(), "regions": []}
        regs = self.regions(min_size=min_size, types=types)
        total = 0
        for i, r in enumerate(regs):
            if r["size"] > max_region:
                log(f"[skip] too large {r['base']:#x} {r['size']:#x}")
                continue
            data = self.read(r["base"], r["size"])
            if not data:
                continue
            fn = f"{i:05d}_{r['base']:012X}_{len(data):X}.bin"
            with open(os.path.join(outdir, fn), "wb") as f:
                f.write(data)
            total += len(data)
            index["regions"].append({"file": fn, "base": r["base"], "size": len(data),
                                     "protect": r["protect"], "type": r["type"]})
        index["total_bytes"] = total
        index["modules"] = {k: v[:2] for k, v in self.modules().items()}
        p = os.path.join(outdir, "index.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1)
        log(f"[dump] {len(index['regions'])} regions / {total/1e6:.1f} MB -> {p}")
        return p

    # ---------- 便捷 ----------
    def read_cstr(self, addr, maxlen=256, wide=False):
        b = self.read(addr, maxlen * (2 if wide else 1))
        if wide:
            s = b.decode("utf-16-le", "ignore")
            return s.split("\x00")[0]
        return b.split(b"\x00")[0].decode("latin-1", "ignore")

    def wait_module(self, name, timeout=600, interval=0.5):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                return self.module_base(name)
            except KeyError:
                time.sleep(interval)
        raise TimeoutError(name)


def _selftest():
    """自检：对自身进程做 OpenProcess + 读模块 + 扫描已知串。"""
    me = os.getpid()
    p = Proc(me)
    mods = p.modules()
    assert mods, "no modules"
    needle = b"LIVE_MEM_SELFTEST_MAGIC_9f3a"
    hits = p.scan(needle, limit=4)
    assert hits, "self scan failed"
    assert p.read(hits[0], len(needle)) == needle
    assert p.u32(hits[0]) == struct.unpack("<I", needle[:4])[0]
    rs = p.regions(min_size=1)
    assert rs and p.region_stats().get("image", 0) > 0
    print(f"[selftest] pid={me} modules={len(mods)} regions={len(rs)} hits={len(hits)} "
          f"stats={p.region_stats()}")
    print("[DONE] live_mem selftest rc=0")


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        # 自检魔数必须存在于本进程内存里
        _MAGIC = b"LIVE_MEM_SELFTEST_MAGIC_9f3a"
        globals()["_KEEP"] = _MAGIC
        _selftest()
    else:
        print(__doc__)
