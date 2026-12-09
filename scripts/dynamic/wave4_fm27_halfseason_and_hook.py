#!/usr/bin/env python3
"""Wave 4 FM27 Live Dynamic Capture:
  Phase A: Non-blocking x64 inline-detour ring-buffer hooks on:
           - 0x1605D50 (valuation main)
           - 0x1407F20 (valuation hysteresis updater +0x1EC/+0x1F0/+0x1F4 -> +0x22C/+0x230/+0x234)
           Advances 10 days cleanly, captures up to 512 live calls per hook (RCX/RDX/R8/R9/caller/stack5/*RCX),
           cleanly unhooks both, and snapshots 128-byte object headers + vtables of unique RCX objects.
  Phase B: Full Half-Season Longitudinal Simulation (Aug 2026 -> Jan 2027 -> Feb 2027 -> Apr 2027, ~245 days)
           Capturing complete live snapshots (up to 25,000 players, 5,000 clubs, 3,000 staff) at:
             - T0       (2026-d210, start)
             - T_hook10 (+10d, after hooks unhooked)
             - T_jan    (2027-d005, winter window open)
             - T_feb    (2027-d036, post-winter transfer window)
             - T_apr    (2027-d092, post-March youth intake / newgens!)
           Computes summary diffs: transfers (club_ptr changes), newly spawned newgens, retirements,
           CA/PA/height/pos15/valuation(+0x234)/contract changes.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import pathlib
import struct
import subprocess
import sys
import time
import traceback

import psutil

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
import t25_live_broker as broker  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave4_fm27")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DONE_FILE = OUT_DIR / "WAVE4_FM27_DONE.json"
SAVE_PATH = os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "test_unemployed.fm"

k32 = ctypes.windll.kernel32
k32.VirtualAllocEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
k32.VirtualAllocEx.restype = ctypes.c_void_p
k32.VirtualFreeEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD]
k32.VirtualFreeEx.restype = wt.BOOL
k32.VirtualProtectEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, ctypes.POINTER(wt.DWORD)]
k32.VirtualProtectEx.restype = wt.BOOL
k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.restype = wt.BOOL
k32.OpenThread.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenThread.restype = wt.HANDLE
k32.SuspendThread.argtypes = [wt.HANDLE]
k32.SuspendThread.restype = wt.DWORD
k32.ResumeThread.argtypes = [wt.HANDLE]
k32.ResumeThread.restype = wt.DWORD
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.CloseHandle.restype = wt.BOOL
k32.FlushInstructionCache.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
k32.FlushInstructionCache.restype = wt.BOOL

MEM_COMMIT_RESERVE = 0x3000
MEM_RELEASE = 0x8000
PAGE_EXECUTE_READWRITE = 0x40
THREAD_SUSPEND_RESUME = 0x0002

MAX_SLOTS = 512
SLOT_SIZE = 64


def write_raw(hproc, addr: int, data: bytes):
    written = ctypes.c_size_t(0)
    ok = k32.WriteProcessMemory(hproc, ctypes.c_void_p(addr), data, len(data), ctypes.byref(written))
    if not ok or written.value != len(data):
        raise OSError(f"WriteProcessMemory failed at {hex(addr)} err={ctypes.get_last_error()}")


def build_detour_stub(count_addr: int, ring_base: int, stolen_bytes: bytes, resume_addr: int) -> bytes:
    """Build lock-free x64 inline detour logger that preserves ALL registers & flags."""
    # Prologue save: pushfq; push rax; push r10; push r11 (4 qwords = 0x20 bytes on stack)
    p1 = bytearray([
        0x9C,                    # pushfq
        0x50,                    # push rax
        0x41, 0x52,              # push r10
        0x41, 0x53,              # push r11
        0x49, 0xBA,              # mov r10, imm64 (count_addr)
    ])
    p1 += struct.pack("<Q", count_addr)
    p1 += bytes([
        0xB8, 0x01, 0x00, 0x00, 0x00,        # mov eax, 1
        0xF0, 0x41, 0x0F, 0xC1, 0x02,        # lock xadd dword ptr [r10], eax
        0x3D,                                 # cmp eax, MAX_SLOTS
    ]) + struct.pack("<I", MAX_SLOTS)

    # Body when eax < MAX_SLOTS
    body = bytearray()
    body += bytes([
        0xC1, 0xE0, 0x06,                    # shl eax, 6  (eax * 64)
        0x49, 0xBB,                          # mov r11, imm64 (ring_base)
    ]) + struct.pack("<Q", ring_base)
    body += bytes([
        0x49, 0x01, 0xC3,                    # add r11, rax
        0x49, 0x89, 0x0B,                    # mov [r11 + 0x00], rcx
        0x49, 0x89, 0x53, 0x08,              # mov [r11 + 0x08], rdx
        0x4D, 0x89, 0x43, 0x10,              # mov [r11 + 0x10], r8
        0x4D, 0x89, 0x4B, 0x18,              # mov [r11 + 0x18], r9
        0x48, 0x8B, 0x44, 0x24, 0x20,        # mov rax, [rsp + 0x20]  (caller return addr)
        0x49, 0x89, 0x43, 0x20,              # mov [r11 + 0x20], rax
        0x48, 0x8B, 0x44, 0x24, 0x48,        # mov rax, [rsp + 0x48]  (stack arg 5 = [orig_rsp+0x28])
        0x49, 0x89, 0x43, 0x28,              # mov [r11 + 0x28], rax
        0x31, 0xC0,                          # xor eax, eax
        0x48, 0x81, 0xF9, 0x00, 0x00, 0x01, 0x00,  # cmp rcx, 0x10000
        0x72, 0x03,                          # jb +3 (skip mov rax, [rcx])
        0x48, 0x8B, 0x01,                    # mov rax, [rcx]  (3 bytes!)
        0x49, 0x89, 0x43, 0x30,              # mov [r11 + 0x30], rax
        0x48, 0x8D, 0x44, 0x24, 0x20,        # lea rax, [rsp + 0x20] (orig_rsp)
        0x49, 0x89, 0x43, 0x38,              # mov [r11 + 0x38], rax
    ])

    assert len(body) < 120, f"body too large for rel8 jae: {len(body)}"
    stub = bytes(p1) + bytes([0x73, len(body)]) + bytes(body)
    # Restore registers & flags
    stub += bytes([
        0x41, 0x5B,              # pop r11
        0x41, 0x5A,              # pop r10
        0x58,                    # pop rax
        0x9D,                    # popfq
    ])
    # Execute stolen original prologue bytes verbatim (verified zero RIP-relative)
    stub += stolen_bytes
    # Absolute 14-byte jump back to resume_addr
    stub += bytes([0xFF, 0x25, 0x00, 0x00, 0x00, 0x00]) + struct.pack("<Q", resume_addr)
    return stub


class InlineHookSession:
    def __init__(self, k: Kernel, gp_base: int):
        self.k = k
        self.gp_base = gp_base
        self.hproc = k.h
        self.mem = k32.VirtualAllocEx(self.hproc, None, 0x14000, MEM_COMMIT_RESERVE, PAGE_EXECUTE_READWRITE)
        if not self.mem:
            raise OSError("VirtualAllocEx failed")
        write_raw(self.hproc, self.mem, b"\x00" * 0x14000)
        self.hooks = []

    def _suspend_all(self):
        handles = []
        for tid in self.k.threads():
            ht = k32.OpenThread(THREAD_SUSPEND_RESUME, False, tid)
            if ht:
                if k32.SuspendThread(ht) != 0xFFFFFFFF:
                    handles.append(ht)
                else:
                    k32.CloseHandle(ht)
        return handles

    def _resume_all(self, handles):
        for ht in handles:
            k32.ResumeThread(ht)
            k32.CloseHandle(ht)

    def install(self, name: str, rva: int, stolen_len: int):
        assert stolen_len >= 14
        idx = len(self.hooks)
        target = self.gp_base + rva
        orig_bytes = self.k.read(target, stolen_len)
        stub_addr = self.mem + idx * 0x200
        count_addr = self.mem + 0x1000 + idx * 16
        ring_base = self.mem + 0x2000 + idx * (MAX_SLOTS * SLOT_SIZE)
        stub = build_detour_stub(count_addr, ring_base, orig_bytes, target + stolen_len)
        write_raw(self.hproc, stub_addr, stub)

        patch = bytes([0xFF, 0x25, 0x00, 0x00, 0x00, 0x00]) + struct.pack("<Q", stub_addr) + b"\x90" * (stolen_len - 14)
        old_prot = wt.DWORD(0)
        if not k32.VirtualProtectEx(self.hproc, ctypes.c_void_p(target), stolen_len, PAGE_EXECUTE_READWRITE, ctypes.byref(old_prot)):
            raise OSError(f"VirtualProtectEx failed at {hex(target)}")

        hs = self._suspend_all()
        try:
            write_raw(self.hproc, target, patch)
            k32.FlushInstructionCache(self.hproc, ctypes.c_void_p(target), stolen_len)
        finally:
            self._resume_all(hs)

        self.hooks.append({
            "name": name, "rva": rva, "target": target,
            "stolen_len": stolen_len, "orig_bytes": orig_bytes,
            "old_prot": old_prot.value, "count_addr": count_addr, "ring_base": ring_base,
        })

    def uninstall_and_collect(self) -> dict:
        # Atomically restore original bytes
        hs = self._suspend_all()
        try:
            for h in self.hooks:
                write_raw(self.hproc, h["target"], h["orig_bytes"])
                k32.FlushInstructionCache(self.hproc, ctypes.c_void_p(h["target"]), h["stolen_len"])
        finally:
            self._resume_all(hs)

        for h in self.hooks:
            tmp = wt.DWORD(0)
            k32.VirtualProtectEx(self.hproc, ctypes.c_void_p(h["target"]), h["stolen_len"], h["old_prot"], ctypes.byref(tmp))

        time.sleep(0.1)
        out = {}
        for h in self.hooks:
            total_hits = struct.unpack("<I", self.k.read(h["count_addr"], 4))[0]
            n = min(total_hits, MAX_SLOTS)
            raw = self.k.read(h["ring_base"], n * SLOT_SIZE) if n > 0 else b""
            events = []
            unique_rcx = {}
            for i in range(n):
                rcx, rdx, r8, r9, caller, s5, deref0, rsp = struct.unpack_from("<8Q", raw, i * SLOT_SIZE)
                caller_rva = caller - self.gp_base if self.gp_base <= caller < self.gp_base + 0x20000000 else None
                deref0_rva = deref0 - self.gp_base if self.gp_base <= deref0 < self.gp_base + 0x20000000 else None
                events.append({
                    "rcx": hex(rcx), "rdx": hex(rdx), "r8": hex(r8), "r9": hex(r9),
                    "caller": hex(caller), "caller_rva": hex(caller_rva) if caller_rva is not None else None,
                    "stack_arg5": hex(s5), "rcx_q0": hex(deref0),
                    "rcx_q0_rva": hex(deref0_rva) if deref0_rva is not None else None,
                    "rsp": hex(rsp),
                })
                if rcx > 0x10000 and len(unique_rcx) < 24 and hex(rcx) not in unique_rcx:
                    try:
                        hdr = self.k.read(rcx, 0x280)
                        unique_rcx[hex(rcx)] = {
                            "head_hex": hdr[:0x80].hex(),
                            "i32_1ec": struct.unpack_from("<i", hdr, 0x1EC)[0],
                            "i32_1f0": struct.unpack_from("<i", hdr, 0x1F0)[0],
                            "i32_1f4": struct.unpack_from("<i", hdr, 0x1F4)[0],
                            "i32_22c": struct.unpack_from("<i", hdr, 0x22C)[0],
                            "i32_230": struct.unpack_from("<i", hdr, 0x230)[0],
                            "i32_234": struct.unpack_from("<i", hdr, 0x234)[0],
                            "u16_264": struct.unpack_from("<H", hdr, 0x264)[0],
                            "i16_266": struct.unpack_from("<h", hdr, 0x266)[0],
                        }
                    except Exception:
                        unique_rcx[hex(rcx)] = {"unreadable": True}
            out[h["name"]] = {
                "rva": hex(h["rva"]),
                "total_hits": total_hits,
                "captured": n,
                "events": events,
                "unique_rcx_samples": unique_rcx,
            }
        # Leave remote memory allocated or release after brief grace wait
        time.sleep(0.2)
        k32.VirtualFreeEx(self.hproc, ctypes.c_void_p(self.mem), 0, MEM_RELEASE)
        return out


def read_date(k: Kernel, gp_base: int) -> tuple[int, int, int, str]:
    dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
    yr = (dt >> 16) & 0xFFFF
    day = dt & 0x1FF
    return dt, yr, day, f"{yr:04d}-d{day:03d}"


def date_to_ord(yr: int, day: int) -> int:
    return yr * 365 + day


def ensure_fm_loaded() -> int:
    # Reuse already-loaded FM27 if sitting cleanly at 2026-d210 with >=10000 players
    for p in psutil.process_iter(["pid", "name"]):
        if p.info["name"] and p.info["name"].lower() == "fm.exe":
            try:
                k = Kernel.attach(pid=p.info["pid"])
                mods = k.modules()
                if "game_plugin.dll" in mods:
                    gp_base, _ = mods["game_plugin.dll"]
                    _, yr, day, _ = read_date(k, gp_base)
                    pbeg, pend = struct.unpack("<QQ", k.read(gp_base + 0x587B8B8, 16))
                    pcount = (pend - pbeg) // 8 if pend >= pbeg and pbeg > 0x10000 else 0
                    k.close()
                    if yr == 2026 and day == 210 and pcount >= 10000:
                        return p.info["pid"]
                else:
                    k.close()
            except Exception:
                pass
            try:
                p.kill()
            except Exception:
                pass
    time.sleep(2)
    proc = subprocess.Popen(
        [os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27" + "/" + "fm.exe", f"--load_game={SAVE_PATH}"],
        cwd=os.environ.get("FM27_GAME_DIR", ".") + "/" + "fm27",
    )
    pid = proc.pid
    t0 = time.time()
    while time.time() - t0 < 120:
        time.sleep(2)
        try:
            k = Kernel.attach(pid=pid)
            mods = k.modules()
            if "game_plugin.dll" in mods:
                gp_base, _ = mods["game_plugin.dll"]
                _, yr, _, _ = read_date(k, gp_base)
                pbeg, pend = struct.unpack("<QQ", k.read(gp_base + 0x587B8B8, 16))
                pcount = (pend - pbeg) // 8 if pend >= pbeg and pbeg > 0x10000 else 0
                k.close()
                if yr >= 2025 and pcount >= 10000:
                    time.sleep(4)
                    return pid
            else:
                k.close()
        except Exception:
            pass
    raise RuntimeError("Timed out waiting for FM27 save to load")


def advance_to_target(pid: int, gp_base: int, target_yr: int, target_day: int, max_seconds: int = 360) -> dict:
    """Advance via t38_desktop.py in 15-day chunks until reaching target date."""
    t0 = time.time()
    chunks = []
    target_ord = date_to_ord(target_yr, target_day)
    while time.time() - t0 < max_seconds:
        k = Kernel.attach(pid=pid)
        _, yr, day, dstr = read_date(k, gp_base)
        k.close()
        rem = target_ord - date_to_ord(yr, day)
        if rem <= 0:
            return {"reached": True, "date": dstr, "elapsed": round(time.time() - t0, 1), "chunks": len(chunks)}
        step = min(rem, 15)
        try:
            out = subprocess.check_output(
                [
                    sys.executable, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts" + "/" + "t38_desktop.py",
                    "--pid", str(pid), "advance", "--days", str(step), "--timeout", "95",
                ],
                text=True, stderr=subprocess.STDOUT, timeout=110,
            )
            chunks.append({"step": step, "ok": True, "tail": out[-200:]})
        except Exception as e:
            chunks.append({"step": step, "ok": False, "err": str(e)[:200]})
            if not psutil.pid_exists(pid):
                return {"reached": False, "crashed": True, "elapsed": round(time.time() - t0, 1), "chunks": chunks}
    k = Kernel.attach(pid=pid)
    _, _, _, dstr = read_date(k, gp_base)
    k.close()
    return {"reached": False, "date": dstr, "elapsed": round(time.time() - t0, 1), "chunks": len(chunks)}


def capture_milestone(name: str, pid: int, gp_base: int) -> dict:
    k = Kernel.attach(pid=pid)
    _, yr, day, dstr = read_date(k, gp_base)
    pbeg, pend = struct.unpack("<QQ", k.read(gp_base + 0x587B8B8, 16))
    pcount = (pend - pbeg) // 8 if pend >= pbeg and pbeg > 0x10000 else 0
    k.close()
    snap_dir = OUT_DIR / f"snap_{name}"
    broker.capture_snapshot(snap_dir, pid=pid, max_players=25000, max_clubs=5000)
    return {"name": name, "date": dstr, "pool_players": pcount, "dir": str(snap_dir)}


def main():
    t0 = time.time()
    report = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "milestones": []}
    try:
        pid = ensure_fm_loaded()
        report["pid"] = pid
        k = Kernel.attach(pid=pid)
        gp_base, gp_size = k.modules()["game_plugin.dll"]
        report["gp_base"] = hex(gp_base)
        k.close()

        # Milestone 0: T0
        m0 = capture_milestone("t0", pid, gp_base)
        report["milestones"].append(m0)

        # Phase A: Install inline detour hooks on 0x1605D50 (19B) and 0x1407F20 (18B), advance 10 days, unhook!
        k = Kernel.attach(pid=pid)
        hooks = InlineHookSession(k, gp_base)
        hooks.install("val_0x1605D50", 0x1605D50, 19)
        hooks.install("upd_0x1407F20", 0x1407F20, 18)
        k.close()

        adv_hook = advance_to_target(pid, gp_base, 2026, 220, max_seconds=120)
        report["adv_hook10"] = adv_hook

        k = Kernel.attach(pid=pid)
        hooks.k = k
        hooks.hproc = k.h
        hook_data = hooks.uninstall_and_collect()
        k.close()
        (OUT_DIR / "valuation_inline_hooks.json").write_text(json.dumps(hook_data, indent=2), encoding="utf-8")
        report["hook_summary"] = {
            kname: {"total_hits": v["total_hits"], "captured": v["captured"], "unique_rcx": len(v["unique_rcx_samples"])}
            for kname, v in hook_data.items()
        }

        m1 = capture_milestone("t_hook10", pid, gp_base)
        report["milestones"].append(m1)

        # Phase B: Half-Season Milestones (Jan 5 -> Feb 5 -> Apr 2)
        for mname, ty, td, budget in [
            ("t_jan", 2027, 5, 420),
            ("t_feb", 2027, 36, 240),
            ("t_apr", 2027, 92, 300),
        ]:
            adv = advance_to_target(pid, gp_base, ty, td, max_seconds=budget)
            report[f"adv_{mname}"] = adv
            if adv.get("crashed"):
                break
            m = capture_milestone(mname, pid, gp_base)
            report["milestones"].append(m)

        report["ok"] = True
    except Exception as e:
        report["ok"] = False
        report["error"] = f"{type(e).__name__}: {e}"
        report["traceback"] = traceback.format_exc()
    finally:
        report["elapsed_s"] = round(time.time() - t0, 1)
        DONE_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
