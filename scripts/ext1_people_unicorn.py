#!/usr/bin/env python3
"""EXT-1 FM27 people_db native Unicorn oracle.

Executes the real FM27 editor.exe person factory (VA 0x140c09f10) and each
returned object's polymorphic vtable slot 17 against the 12-byte tad. archive.
No game/editor process or IDA database is opened.  All input files are read-only.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as cfg  # noqa: E402

import argparse
import hashlib
import json
import struct
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = cfg.ROOT
OUT_DIR = cfg.SCRATCH_DIR / "ext1_people" / "out"
WORK_DIR = cfg.SCRATCH_DIR / "ext1_people" / "unicorn"
PEOPLE_DAT = cfg.dat_path("people_db.dat")
VERSION = cfg.DB_VERSION
FACTORY_VA = 0x140C09F10

PTYPE_NAMES = {
    1: "ACTUAL_NON_PLAYER", 2: "ACTUAL_PLAYER", 3: "ACTUAL_PLAYER_AND_NON_PLAYER",
    4: "OFFICIAL", 5: "RETIRED_PERSON_NAME_STRINGS", 6: "JOURNALIST",
    7: "VIRTUAL_PLAYER", 8: "SUPPORT_STAFF", 9: "HUMAN_NON_PLAYER",
    16: "RETIRED_PERSON_NAME_POINTERS", 17: "BASIC_PERSON", 18: "AGENT",
    19: "RETIRED_PERSON_REMOVED_FROM_GAME",
}

STACK_BASE = 0x0000000100000000
STACK_SIZE = 0x00200000
THIS_BASE = 0x0000000200000000
THIS_SIZE = 0x00040000
STREAM_PTR_ADDR = 0x0000000210000000
STREAM_OBJ_ADDR = 0x0000000210001000
STREAM_VT_ADDR = 0x0000000210002000
STUB_CODE_BASE = 0x0000000220000000
HEAP_BASE = 0x0000000300000000
HEAP_SIZE = 0x10000000
TEB_BASE = 0x0000000400000000
TEB_SIZE = 0x000040000
GLOBAL_DUMMY_BASE = 0x0000000500000000
CLEAN_STUB = 0x0000000600000000
STOP_ADDR = STUB_CODE_BASE
STREAM_READ_STUB = STUB_CODE_BASE + 0x0100
STREAM_OTHER_BASE = STUB_CODE_BASE + 0x0200
ALLOC_STUB = STUB_CODE_BASE + 0x0800
POOL_STUB = STUB_CODE_BASE + 0x0880
STRING_CMP_STUB = STUB_CODE_BASE + 0x0900
IAT_STUB_BASE = STUB_CODE_BASE + 0x1000


def align_up(x: int, a: int = 0x1000) -> int:
    return (x + a - 1) & ~(a - 1)


class EditorEmulator:
    def __init__(self, pe_path: Path):
        import pefile
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
        from unicorn.x86_const import (
            UC_X86_REG_GS_BASE, UC_X86_REG_RAX, UC_X86_REG_RCX,
            UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9,
            UC_X86_REG_RIP, UC_X86_REG_RSP,
        )

        self.REG = {
            "GS_BASE": UC_X86_REG_GS_BASE, "RAX": UC_X86_REG_RAX,
            "RCX": UC_X86_REG_RCX, "RDX": UC_X86_REG_RDX,
            "R8": UC_X86_REG_R8, "R9": UC_X86_REG_R9,
            "RIP": UC_X86_REG_RIP, "RSP": UC_X86_REG_RSP,
        }
        self.pe_path = pe_path
        self.pe = pefile.PE(str(pe_path), fast_load=True)
        self.pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.image_size = align_up(self.pe.OPTIONAL_HEADER.SizeOfImage, 0x10000)
        self.raw = pe_path.read_bytes()
        self.mu = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mu.mem_map(self.base, self.image_size)
        hdr = self.pe.OPTIONAL_HEADER.SizeOfHeaders
        self.mu.mem_write(self.base, self.raw[:hdr])
        for s in self.pe.sections:
            if s.SizeOfRawData and s.PointerToRawData < len(self.raw):
                data = self.raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
                self.mu.mem_write(self.base + s.VirtualAddress, data)
        for addr, size in (
            (STACK_BASE, STACK_SIZE), (THIS_BASE, THIS_SIZE),
            (STREAM_PTR_ADDR, 0x10000), (STUB_CODE_BASE, 0x20000),
            (HEAP_BASE, HEAP_SIZE), (TEB_BASE, TEB_SIZE),
            (GLOBAL_DUMMY_BASE, 0x40000), (CLEAN_STUB, 0x20000),
        ):
            self.mu.mem_map(addr, size)
        self.mu.mem_write(STUB_CODE_BASE, b"\xc3" * 0x20000)
        self.mu.mem_write(CLEAN_STUB, b"\xc3" * 0x20000)

        # Windows x64 TEB/TLS with static-guard epoch already initialized.
        tls_array = TEB_BASE + 0x1000
        tls_slot0 = TEB_BASE + 0x2000
        self.mu.mem_write(TEB_BASE + 0x30, struct.pack("<Q", TEB_BASE))
        self.mu.mem_write(TEB_BASE + 0x58, struct.pack("<Q", tls_array))
        for i in range(64):
            self.mu.mem_write(tls_array + i * 8, struct.pack("<Q", tls_slot0 + i * 0x200))
            self.mu.mem_write(tls_slot0 + i * 0x200 + 4, struct.pack("<i", 0x7fffffff))
        self.mu.reg_write(self.REG["GS_BASE"], TEB_BASE)

        self.iat_map: dict[int, str] = {}
        stub = IAT_STUB_BASE
        if hasattr(self.pe, "DIRECTORY_ENTRY_IMPORT"):
            for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
                dll = entry.dll.decode("ascii", errors="ignore").lower()
                for imp in entry.imports:
                    name = imp.name.decode("ascii", errors="ignore") if imp.name else f"ord_{imp.ordinal}"
                    self.iat_map[stub] = f"{dll}!{name}"
                    if self.base <= imp.address < self.base + self.image_size:
                        self.mu.mem_write(imp.address, struct.pack("<Q", stub))
                    stub += 8

        # Stream object: read is slot +0x28, as in the FM24 tracer.
        self.mu.mem_write(STREAM_PTR_ADDR, struct.pack("<Q", STREAM_OBJ_ADDR))
        self.mu.mem_write(STREAM_OBJ_ADDR, struct.pack("<Q", STREAM_VT_ADDR))
        self.mu.mem_write(STREAM_OBJ_ADDR + 8, struct.pack("<I", 1000))
        self.mu.mem_write(STREAM_OBJ_ADDR + 0x10, struct.pack("<I", 0))
        self.mu.mem_write(STREAM_OBJ_ADDR + 0x0C, struct.pack("<I", 2))
        for i in range(64):
            dst = STREAM_READ_STUB if i * 8 == 0x28 else STREAM_OTHER_BASE + i * 8
            self.mu.mem_write(STREAM_VT_ADDR + i * 8, struct.pack("<Q", dst))

        # FM27 SI pool allocator used by the person factory.
        self._patch_trampoline(0x140817EA0, ALLOC_STUB)
        self._patch_trampoline(0x140DB3A50, POOL_STUB)
        self._patch_trampoline(0x1405F3F70, STRING_CMP_STUB)
        self.heap_ptr = HEAP_BASE
        self.payload = b""
        self.wire_pos = 0
        self.reads: list[dict] = []
        self.unhandled_calls: list[dict] = []
        self.heap_allocs: list[tuple[int, int, int]] = []
        self.mu.hook_add(UC_HOOK_CODE, self._on_stub, begin=STUB_CODE_BASE, end=STUB_CODE_BASE + 0x1ffff)
        self.mu.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)

    def _patch_trampoline(self, target: int, stub: int) -> None:
        self.mu.mem_write(target, b"\x48\xb8" + struct.pack("<Q", stub) + b"\xff\xe0")

    def _alloc(self, size: int, caller: int = 0) -> int:
        size = max(16, (size + 15) & ~15)
        if self.heap_ptr + size > HEAP_BASE + HEAP_SIZE:
            raise MemoryError("Unicorn heap exhausted")
        addr = self.heap_ptr
        self.heap_ptr += size
        self.mu.mem_write(addr, b"\x00" * size)
        self.heap_allocs.append((addr, size, caller))
        return addr

    def _classify_dst(self, dst: int, obj: int | None = None) -> tuple[str, int | None]:
        if obj is not None and obj <= dst < obj + 0x2000:
            return "obj_mem", dst - obj
        if THIS_BASE <= dst < THIS_BASE + THIS_SIZE:
            return "this", dst - THIS_BASE
        if STACK_BASE <= dst < STACK_BASE + STACK_SIZE:
            return "stack", dst - (STACK_BASE + STACK_SIZE)
        if HEAP_BASE <= dst < HEAP_BASE + HEAP_SIZE:
            return "heap", dst - HEAP_BASE
        return "other", None

    def _on_stub(self, uc, address: int, size: int, user_data) -> None:
        rsp = uc.reg_read(self.REG["RSP"])
        caller = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        if address == STOP_ADDR:
            uc.emu_stop()
            return
        if address == STREAM_READ_STUB:
            dst = uc.reg_read(self.REG["RDX"])
            n = uc.reg_read(self.REG["R8"])
            if n > 0x100000:
                self.unhandled_calls.append({"kind": "huge_read", "n": n, "caller": hex(caller)})
                self.mu.mem_write(STREAM_OBJ_ADDR + 0x10, struct.pack("<I", 1))
                uc.reg_write(self.REG["RAX"], 0)
                return
            avail = self.payload[self.wire_pos:self.wire_pos + n]
            kind, off = self._classify_dst(dst, self.current_obj)
            if len(avail) < n:
                self.reads.append({"wire_pos": self.wire_pos, "n": n, "eof": True,
                                   "obj_off": off, "caller": hex(caller)})
                self.mu.mem_write(STREAM_OBJ_ADDR + 0x10, struct.pack("<I", 1))
                uc.reg_write(self.REG["RAX"], len(avail))
                return
            uc.mem_write(dst, avail)
            u_val = None
            if n in (1, 2, 4, 8):
                u_val = int.from_bytes(avail, "little")
            self.reads.append({
                "wire_pos": self.wire_pos, "n": n, "obj_off": off,
                "dst_kind": kind, "dst": hex(dst), "caller": hex(caller),
                "hex": avail[:32].hex(), "u_val": u_val,
            })
            self.wire_pos += n
            uc.reg_write(self.REG["RAX"], n)
            return
        if address == ALLOC_STUB:
            sz = uc.reg_read(self.REG["RDX"]) & 0xffffffff
            if sz == 0 or sz > 0x800000:
                sz = 0x1000
            uc.reg_write(self.REG["RAX"], self._alloc(sz, caller))
            return
        if address == POOL_STUB:
            elem = uc.reg_read(self.REG["RDX"]) & 0xffffffff
            count = uc.reg_read(self.REG["R8"]) & 0xffffffff
            if elem < 512:
                elem = 512
            sz = elem * max(1, count)
            if sz > 0x800000:
                sz = elem
            uc.reg_write(self.REG["RAX"], self._alloc(sz, caller))
            return
        if address == STRING_CMP_STUB:
            self.unhandled_calls.append({"kind": "string_compare_stub", "caller": hex(caller)})
            uc.reg_write(self.REG["RAX"], 0)
            return
        if STREAM_OTHER_BASE <= address < IAT_STUB_BASE:
            self.unhandled_calls.append({"kind": "stream_vcall", "vt_off": hex(address - STREAM_OTHER_BASE),
                                         "caller": hex(caller)})
            uc.reg_write(self.REG["RAX"], 0)
            return
        if address in self.iat_map:
            self._handle_iat(uc, address, caller)
            return

    def _handle_iat(self, uc, address: int, caller: int) -> None:
        api = self.iat_map[address]
        low = api.lower()
        rcx = uc.reg_read(self.REG["RCX"])
        rdx = uc.reg_read(self.REG["RDX"])
        r8 = uc.reg_read(self.REG["R8"])
        if "heapalloc" in low:
            uc.reg_write(self.REG["RAX"], self._alloc(r8, caller))
        elif any(x in low for x in ("!malloc", "!_aligned_malloc", "!calloc", "??2@")):
            sz = rcx * rdx if "!calloc" in low else rcx
            uc.reg_write(self.REG["RAX"], self._alloc(sz, caller))
        elif "!realloc" in low or "heaprealloc" in low:
            new_sz = r8 if "heaprealloc" in low else rdx
            old = rdx if "heaprealloc" in low else rcx
            new = self._alloc(new_sz, caller)
            if HEAP_BASE <= old < HEAP_BASE + HEAP_SIZE:
                self.mu.mem_write(new, bytes(uc.mem_read(old, min(new_sz, 0x10000))))
            uc.reg_write(self.REG["RAX"], new)
        elif any(x in low for x in ("!free", "heapfree", "entercriticalsection", "leavecriticalsection",
                                     "initializecriticalsection")):
            uc.reg_write(self.REG["RAX"], 1)
        elif "getprocessheap" in low:
            uc.reg_write(self.REG["RAX"], 0x1000)
        elif "getcurrentthreadid" in low:
            uc.reg_write(self.REG["RAX"], 1)
        elif "tlsgetvalue" in low:
            uc.reg_write(self.REG["RAX"], TEB_BASE + 0x2000)
        elif any(x in low for x in ("acquire", "release", "srwlock", "sleepcondition",
                                     "interlockedpopentryslist", "interlockedpushentryslist", "setevent")):
            uc.reg_write(self.REG["RAX"], 0 if "popentry" in low else 1)
        elif "memcpy" in low or "memmove" in low:
            if r8 <= 0x100000:
                uc.mem_write(rcx, bytes(uc.mem_read(rdx, r8)))
            uc.reg_write(self.REG["RAX"], rcx)
        elif "memset" in low:
            if r8 <= 0x100000:
                uc.mem_write(rcx, bytes([rdx & 0xff]) * r8)
            uc.reg_write(self.REG["RAX"], rcx)
        else:
            self.unhandled_calls.append({"kind": "iat", "api": api, "caller": hex(caller)})
            uc.reg_write(self.REG["RAX"], 0)

    def _on_unmapped(self, uc, access, address, size, value, user_data) -> bool:
        rsp = uc.reg_read(self.REG["RSP"])
        try:
            caller = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        except Exception:
            caller = 0
        self.unhandled_calls.append({"kind": "unmapped_mem", "access": access,
                                     "addr": hex(address), "size": size,
                                     "rip": hex(uc.reg_read(self.REG["RIP"])),
                                     "caller": hex(caller),
                                     "rcx": hex(uc.reg_read(self.REG["RCX"]))})
        return False


def setup_emulator() -> EditorEmulator:
    emu = EditorEmulator(cfg.EDITOR_EXE)
    # Universal empty DATABASE_TABLE and empty vector used by DB-reference readers.
    tbl = GLOBAL_DUMMY_BASE + 0x10000
    empty = GLOBAL_DUMMY_BASE + 0x11000
    emu.mu.mem_write(tbl + 0x80, struct.pack("<Q", empty))
    # ACTUAL_PLAYER's constructor uses this std::map global.  Supply an empty
    # MSVC red-black sentinel instead of dereferencing the zero-initialized head.
    map_nil = GLOBAL_DUMMY_BASE + 0x12000
    emu.mu.mem_write(map_nil, struct.pack("<QQQ", map_nil, map_nil, map_nil))
    emu.mu.mem_write(map_nil + 0x18, b"\x01\x01")
    emu.mu.mem_write(0x1420D5F18, struct.pack("<Q", map_nil))
    emu.db_a3_ptr = tbl
    emu.mu.mem_write(0x1420CDC08, struct.pack("<I", 0x01000000))
    emu.mu.mem_write(0x1420CDBE0, struct.pack("<I", VERSION))
    emu.mu.mem_write(0x1420CDBD8, struct.pack("<H", VERSION))
    emu.mu.mem_write(0x1420CD28C, b"\x00")
    emu.mu.mem_write(0x142029900, struct.pack("<Q", 0x100000))
    emu.mu.mem_write(0x1420CD4F8, struct.pack("<Q", tbl))
    emu.mu.mem_write(0x1420CD4E0, struct.pack("<Q", tbl))
    emu.mu.mem_write(0x1420CD510, struct.pack("<Q", tbl))
    for off, dst in ((0x1420CD580, 0x14000), (0x1420CD588, 0x15000),
                     (0x1420CD590, 0x16000)):
        emu.mu.mem_write(off, struct.pack("<Q", GLOBAL_DUMMY_BASE + dst))
    callback = emu._alloc(0x100)
    callback_vt = emu._alloc(0x100)
    emu.mu.mem_write(callback, struct.pack("<Q", callback_vt))
    emu.mu.mem_write(callback_vt + 24, struct.pack("<Q", CLEAN_STUB))
    emu.callback_obj = callback
    emu.current_obj = None
    return emu


def call_people_factory(emu: EditorEmulator, ptype: int) -> dict:
    emu.heap_ptr = HEAP_BASE
    emu.unhandled_calls = []
    emu.current_obj = None
    # Static-local constructor guard lock.  Every oracle construction is an
    # independent fresh run, so no previous emulated call may leave it held.
    emu.mu.mem_write(0x1420D6028, b"\x00" * 16)
    rsp = STACK_BASE + STACK_SIZE - 0x2000
    emu.mu.mem_write(rsp, struct.pack("<Q", STOP_ADDR))
    emu.mu.reg_write(emu.REG["RSP"], rsp)
    emu.mu.reg_write(emu.REG["RCX"], ptype)
    err = None
    try:
        emu.mu.emu_start(FACTORY_VA, STOP_ADDR, count=1_000_000)
    except Exception as exc:
        err = f"{exc}@{hex(emu.mu.reg_read(emu.REG['RIP']))}"
    rip = emu.mu.reg_read(emu.REG["RIP"])
    obj = emu.mu.reg_read(emu.REG["RAX"])
    rec = {"ptype": ptype, "class": PTYPE_NAMES.get(ptype, f"TYPE_{ptype}"),
           "obj": hex(obj), "error": err or ("timeout" if rip != STOP_ADDR else None),
           "unhandled": emu.unhandled_calls[:5]}
    if HEAP_BASE <= obj < HEAP_BASE + HEAP_SIZE:
        try:
            vt = struct.unpack("<Q", bytes(emu.mu.mem_read(obj, 8)))[0]
            s17 = struct.unpack("<Q", bytes(emu.mu.mem_read(vt + 17 * 8, 8)))[0]
            s19 = struct.unpack("<Q", bytes(emu.mu.mem_read(vt + 19 * 8, 8)))[0]
            rec.update(obj_offset_from_base=hex(obj - HEAP_BASE), vtable_va=hex(vt),
                       slot17_va=hex(s17), slot19_va=hex(s19))
        except Exception as exc:
            rec["error"] = f"vtable:{exc}"
    return rec


def run_person_row(emu: EditorEmulator, factory_rec: dict, row_slice: bytes, reader_slot: int = 17) -> dict:
    obj = int(factory_rec["obj"], 16)
    reader_va = int(factory_rec[f"slot{reader_slot}_va"], 16)
    emu.current_obj = obj
    emu.mu.mem_write(STREAM_OBJ_ADDR + 8, struct.pack("<I", 1000))
    emu.mu.mem_write(STREAM_OBJ_ADDR + 0x10, struct.pack("<I", 0))
    emu.mu.mem_write(STREAM_OBJ_ADDR + 0x0C, struct.pack("<I", 2))
    emu.payload = row_slice
    emu.wire_pos = 0
    emu.reads = []
    emu.unhandled_calls = []
    rsp = STACK_BASE + STACK_SIZE - 0x2000
    ctx = emu._alloc(0x2000)
    callback_vt = GLOBAL_DUMMY_BASE + 0x13000
    emu.mu.mem_write(callback_vt + 24, struct.pack("<Q", CLEAN_STUB))
    emu.mu.mem_write(ctx, struct.pack("<Q", callback_vt))
    emu.mu.mem_write(ctx + 104, struct.pack("<Q", ctx))
    emu.mu.mem_write(ctx + 1824, struct.pack("<H", VERSION))
    ordinal = int(factory_rec.get("ordinal", 0))
    emu.mu.mem_write(rsp, struct.pack("<Q", STOP_ADDR))
    emu.mu.reg_write(emu.REG["RSP"], rsp)
    emu.mu.reg_write(emu.REG["RCX"], obj)
    emu.mu.reg_write(emu.REG["RDX"], STREAM_PTR_ADDR)
    emu.mu.reg_write(emu.REG["R8"], 1)
    if reader_slot == 17:
        emu.mu.mem_write(rsp + 0x28, struct.pack("<Q", 1))
        emu.mu.mem_write(rsp + 0x30, struct.pack("<Q", ordinal))
        emu.mu.mem_write(rsp + 0x38, struct.pack("<Q", 1))
        emu.mu.mem_write(rsp + 0x40, struct.pack("<Q", ctx))
        emu.mu.reg_write(emu.REG["R9"], ctx)
    else:
        emu.mu.reg_write(emu.REG["R9"], VERSION)
    err = None
    try:
        emu.mu.emu_start(reader_va, STOP_ADDR, count=5_000_000)
    except Exception as exc:
        err = str(exc)
    rip = emu.mu.reg_read(emu.REG["RIP"])
    rax = emu.mu.reg_read(emu.REG["RAX"]) & 0xff
    return {"ok": err is None and rip == STOP_ADDR and rax != 0 and emu.wire_pos > 0,
            "bytes_consumed": emu.wire_pos, "reads": emu.reads, "end_rip": hex(rip),
            "error": err or ("ret_zero" if rax == 0 else None),
            "unhandled": emu.unhandled_calls[:10]}


def decompress_prefix(prefix_bytes: int) -> tuple[bytes, dict]:
    import zstandard
    raw = PEOPLE_DAT.read_bytes()
    if raw[:6] != cfg.DAT_MAGIC:
        raise ValueError(f"bad tad header: {raw[:12].hex()}")
    ver, extra = struct.unpack_from("<HI", raw, 6)
    if ver != VERSION:
        raise ValueError(f"version {ver:#x} != {VERSION:#x}")
    dctx = zstandard.ZstdDecompressor()
    with dctx.stream_reader(raw[12:]) as rdr:
        buf = rdr.read(prefix_bytes)
    if len(buf) < 6:
        raise ValueError("short decompressed payload")
    return buf, {"archive_bytes": len(raw), "archive_sha256": hashlib.sha256(raw).hexdigest(),
                 "tad_header": raw[:12].hex(), "version": hex(ver), "extra": extra,
                 "zstd_offset": 12, "declared_rows": struct.unpack_from("<I", buf, 2)[0],
                 "prefix_bytes": len(buf), "prefix_sha256": hashlib.sha256(buf).hexdigest()}


def walk_people(limit: int = 5000, prefix_mb: int = 32, collect_reads: bool = True) -> dict:
    t0 = time.time()
    buf, archive = decompress_prefix(prefix_mb * 1024 * 1024)
    emu = setup_emulator()
    factory: dict[str, dict] = {}
    for pt in sorted(PTYPE_NAMES):
        factory[str(pt)] = call_people_factory(emu, pt)
    pos = 6
    rows: list[dict] = []
    by_type_cnt: Counter[int] = Counter()
    by_type_lens: dict[int, list[int]] = {}
    first_error = None
    for idx in range(limit):
        if pos + 5 >= len(buf):
            first_error = {"row_idx": idx, "off": pos, "error": "prefix_exhausted"}
            break
        ordinal = struct.unpack_from("<I", buf, pos)[0]
        pt = buf[pos + 4]
        fr = call_people_factory(emu, pt)
        if fr.get("error") or "slot17_va" not in fr:
            first_error = {"row_idx": idx, "off": pos, "ordinal": ordinal, "ptype": pt,
                           "error": f"factory:{fr.get('error')}", "unhandled": fr.get("unhandled")}
            break
        fr["ordinal"] = ordinal
        rr = run_person_row(emu, fr, buf[pos + 5:pos + 5 + 0x100000])
        consumed_total = rr["bytes_consumed"]
        body_len = consumed_total
        if not rr["ok"] or body_len <= 0:
            first_error = {"row_idx": idx, "off": pos, "ordinal": ordinal, "ptype": pt,
                           "vtable_va": fr["vtable_va"], "slot17_va": fr["slot17_va"],
                           "consumed": rr["bytes_consumed"], "end_rip": rr["end_rip"],
                           "error": rr["error"] or "bad_body_len", "unhandled": rr["unhandled"]}
            break
        row = {"row_idx": idx, "off": pos, "ptype": pt, "len": body_len,
               "ordinal": ordinal, "read_count": len(rr["reads"])}
        if collect_reads:
            row["reads"] = rr["reads"]
        rows.append(row)
        by_type_cnt[pt] += 1
        by_type_lens.setdefault(pt, []).append(body_len)
        pos += 5 + body_len
    stats = {str(pt): {"class": PTYPE_NAMES.get(pt, f"TYPE_{pt}"), "rows_ok": len(ls),
                       "body_len_min": min(ls), "body_len_max": max(ls),
                       "unique_lens": len(set(ls))}
             for pt, ls in sorted(by_type_lens.items())}
    return {"schema_id": "fm27.ext1_people_unicorn", "schema_version": 1,
            "binary": str(cfg.EDITOR_EXE), "binary_sha256": hashlib.sha256(cfg.EDITOR_EXE.read_bytes()).hexdigest(),
            "factory_va": hex(FACTORY_VA), "archive": archive, "elapsed_sec": round(time.time() - t0, 2),
            "rows_target": limit, "rows_ok": len(rows), "end_offset": pos, "first_error": first_error,
            "factory": factory, "type_stats": stats, "observed_ptypes": sorted(by_type_cnt), "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="execute >=5000 real rows and all observed person types")
    ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--prefix-mb", type=int, default=32)
    ap.add_argument("--no-reads", action="store_true", help="omit per-read details (debug only)")
    args = ap.parse_args()
    try:
        doc = walk_people(args.limit, args.prefix_mb, not args.no_reads)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / "people_unicorn_oracle.json"
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if args.selftest:
            ok = (doc["rows_ok"] >= 5000 and doc["first_error"] is None
                  and set(doc["observed_ptypes"]) == {int(k) for k in doc["type_stats"]}
                  and set(doc["observed_ptypes"]) == {1, 2, 3, 4, 5})
            print(f"EXT-1 Unicorn selftest {'PASS' if ok else 'FAIL'}: rows={doc['rows_ok']} "
                  f"types={doc['observed_ptypes']} err={doc['first_error']}", flush=True)
            return 0 if ok else 1
        print(f"rows_ok={doc['rows_ok']}/{doc['rows_target']} types={doc['observed_ptypes']} "
              f"err={doc['first_error']} -> {out}", flush=True)
        return 0 if doc["first_error"] is None else 1
    except Exception as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
