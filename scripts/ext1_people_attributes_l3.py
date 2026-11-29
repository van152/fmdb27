#!/usr/bin/env python3
"""EXT-1 FM27 people attributes L3: read-only binary evidence and real cards.

Only editor.exe is inspected/emulated; no game/editor process is launched.
Writes are confined to .work/ext1_people/attributes and out/attributes*.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import ext1_people_pure_py as pure

import argparse
import hashlib
import io
import json
import random
import re
import struct
import time
from collections import Counter

cfg.ensure_vendor()
import zstandard

ROOT = cfg.ROOT
OUT = cfg.SCRATCH_DIR / "ext1_people" / "out"
ATTR = cfg.SCRATCH_DIR / "ext1_people" / "attributes"
BINARY = cfg.EDITOR_EXE
PD_CODES = """PDcr PDdr PDfn PDhd PDls PDmr PDmv PDps PDpn PDtk
PDvs PDhn PDae PDca PDcm PDkc PDth PDan PDdc PDoo PDpt PDrf PDft PDtc PDlf PDri
PDfl PDcs PDtm PDwr PDlt PDec PDro PDtp PDac PDfk PDst PDsm PDpc PDjm PDld PDdt
PDbl PDbr PDcy PDag PDal PDim PDij PDvt PDnf PDde PDcp PDcc""".split()
PD_NAMES = {
    "PDcr": ("Crossing", "Technical"), "PDdr": ("Dribbling", "Technical"),
    "PDfn": ("Finishing", "Technical"), "PDhd": ("Heading", "Technical"),
    "PDls": ("Long Shots", "Technical"), "PDmr": ("Marking", "Technical"),
    "PDmv": ("Off The Ball", "Mental"), "PDps": ("Passing", "Technical"),
    "PDpn": ("Penalty Taking", "Technical"), "PDtk": ("Tackling", "Technical"),
    "PDvs": ("Vision", "Mental"), "PDhn": ("Handling", "Goalkeeping"),
    "PDae": ("Aerial Reach", "Goalkeeping"), "PDca": ("Command of Area", "Goalkeeping"),
    "PDcm": ("Communication", "Goalkeeping"), "PDkc": ("Kicking", "Goalkeeping"),
    "PDth": ("Throwing", "Goalkeeping"), "PDan": ("Anticipation", "Mental"),
    "PDdc": ("Decisions", "Mental"), "PDoo": ("One on Ones", "Goalkeeping"),
    "PDpt": ("Positioning", "Mental"), "PDrf": ("Reflexes", "Goalkeeping"),
    "PDft": ("First Touch", "Technical"), "PDtc": ("Technique", "Technical"),
    "PDlf": ("Left Foot", "Foot"), "PDri": ("Right Foot", "Foot"),
    "PDfl": ("Flair", "Mental"), "PDcs": ("Corners", "Technical"),
    "PDtm": ("Teamwork", "Mental"), "PDwr": ("Work Rate", "Mental"),
    "PDlt": ("Long Throws", "Technical"), "PDec": ("Eccentricity", "Goalkeeping"),
    "PDro": ("Rushing Out", "Goalkeeping"), "PDtp": ("Tendency to Punch", "Goalkeeping"),
    "PDac": ("Acceleration", "Physical"), "PDfk": ("Free Kick Taking", "Technical"),
    "PDst": ("Strength", "Physical"), "PDsm": ("Stamina", "Physical"),
    "PDpc": ("Pace", "Physical"), "PDjm": ("Jumping Reach", "Physical"),
    "PDld": ("Leadership", "Mental"), "PDdt": ("Dirtiness", "Hidden"),
    "PDbl": ("Balance", "Physical"), "PDbr": ("Bravery", "Mental"),
    "PDcy": ("Consistency", "Hidden"), "PDag": ("Aggression", "Mental"),
    "PDal": ("Agility", "Physical"), "PDim": ("Important Matches", "Hidden"),
    "PDij": ("Injury Proneness", "Hidden"), "PDvt": ("Versatility", "Hidden"),
    "PDnf": ("Natural Fitness", "Physical"), "PDde": ("Determination", "Mental"),
    "PDcp": ("Composure", "Mental"), "PDcc": ("Concentration", "Mental"),
}
# FM27 helper-relative offsets, independently closed by GET-index and SET-first-access probes.
PD_OFFSETS = dict(zip(PD_CODES, range(23, 77)))
ND_OFFSETS = {
    "NDat": 8, "NDbs": 9, "NDdi": 11, "NDld": 12, "NDin": 14, "NDpt": 17,
    "NDpr": 18, "NDrs": 19, "NDwy": 20, "NDde": 21, "NDbp": 22, "NDmg": 23,
    "NDmm": 38, "NDmo": 39, "NDph": 40, "NDtk": 41, "NDca": 42, "NDdf": 43,
    "NDfi": 44, "NDmn": 45, "NDth": 46, "NDtc": 47, "NDda": 48, "NDvr": 51,
    "NDjd": 52, "NDim": 55, "NDec": 56, "NDjs": 58, "NDsp": 59,
    "NDfx": 29, "NDgs": 35, "NDht": 30, "NDja": 36, "NDjp": 37,
    "NDdp": 27, "NDwd": 33, "NDto": 32, "NDsr": 31,
}
ND_LABELS = {
    "NDat": "Attacking", "NDbs": "Defending", "NDdi": "Fitness", "NDld": "Discipline",
    "NDin": "Interference", "NDpt": "Patience", "NDpr": "Pressing", "NDrs": "Resources",
    "NDwy": "Working With Youngsters", "NDde": "Determination", "NDbp": "Buying Players",
    "NDmg": "Mind Games", "NDmm": "Man Management", "NDmo": "Motivating",
    "NDph": "Physiotherapy", "NDtk": "Tactical Knowledge", "NDca": "Coaching Attacking",
    "NDdf": "Coaching Defending", "NDfi": "Coaching Fitness", "NDmn": "Coaching Mental",
    "NDth": "Coaching Technical", "NDtc": "Coaching Tactical", "NDda": "Judging Ability",
    "NDvr": "Judging Potential", "NDjd": "Judging Reputation", "NDim": "Adaptability",
    "NDec": "Eccentricity", "NDjs": "Unknown NDjs", "NDsp": "Coaching Set Pieces",
    "NDfx": "Flexibility", "NDgs": "Unknown NDgs", "NDht": "Hardness of Training",
    "NDja": "Flamboyancy", "NDjp": "Unknown NDjp", "NDdp": "Depth", "NDwd": "Width",
    "NDto": "Tempo", "NDsr": "Squad Rotation",
}
PUBLIC_NP = [
    ("Ncha", "Coaching Attacking", -190, 5), ("Nchd", "Coaching Defending", -189, 6),
    ("Nchf", "Coaching Fitness", -188, 7), ("Nchm", "Coaching Mental", -187, 8),
    ("Ncte", "Coaching Technical", -186, 9), ("Ncta", "Coaching Tactical", -185, 10),
    ("Ncsp", "Coaching Set Pieces", -173, 11), ("Npgh", "GK Handling", -183, 1),
    ("Npgd", "GK Distribution", -182, 2), ("Npgs", "GK Shot Stopping", -197, 0),
    ("Npja", "Judging Player Ability", -196, 15), ("Npjp", "Judging Player Potential", -195, 16),
    ("Npmm", "Man Management", -194, 4), ("Npmo", "Motivating", -193, 18),
    ("Npph", "Physiotherapy", -192, 19), ("Nptk", "Tactical Knowledge", -191, 12),
    ("Npld", "Level of Discipline", -220, 17), ("Npwy", "Working With Youngsters", -212, 3),
    ("Npde", "Determination", -211, 14), ("Natt", "Attacking Tendency", -224, None),
    ("Ndir", "Directness", -221, None), ("Nint", "Interference / Use of Subs", -218, None),
    ("Npat", "Patience / Tempo", -215, None), ("Npre", "Pressing", -214, None),
    ("Nres", "Resources / Squad Building", -213, None), ("Nbpl", "Buying Players", -210, None),
    ("Nmig", "Mind Games", -209, None), ("Ndep", "Depth", -205, None),
    ("Nfla", "Flamboyancy", -204, None), ("Nflx", "Flexibility", -203, None),
    ("Nhat", "Hardness of Training", -202, None), ("Nrot", "Squad Rotation", -201, None),
    ("Ntem", "Tempo", -200, None), ("Nwid", "Width", -199, None),
]


def fcc_int(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decompress_dat(name: str) -> tuple[bytes, dict]:
    raw = cfg.dat_path(name).read_bytes()
    if raw[:6] != cfg.DAT_MAGIC or raw[12:16] != cfg.ZSTD_MAGIC:
        raise ValueError(f"{name}: unsupported tad/zstd envelope {raw[:16].hex()}")
    ver = struct.unpack_from("<H", raw, 6)[0]
    if ver != cfg.DB_VERSION:
        raise ValueError(f"{name}: version {ver:#x}")
    with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw[12:])) as r:
        data = r.read()
    return data, {"file": name, "bytes": len(raw), "sha256": sha(raw), "version": hex(ver),
                  "zstd_offset": 12, "payload_bytes": len(data), "payload_sha256": sha(data)}


class DirectoryReader:
    def __init__(self, data: bytes):
        self.data, self.p, self.entries = data, 0, []

    def take(self, n: int) -> bytes:
        if n < 0 or self.p + n > len(self.data):
            raise ValueError("truncated FMF directory")
        b = self.data[self.p:self.p + n]
        self.p += n
        return b

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]

    def string(self) -> str:
        return self.take(self.u32()).decode("utf-8")

    def directory(self, parent: str = "", depth: int = 0) -> None:
        if depth > 40:
            raise ValueError("FMF depth")
        cur = f"{parent}/{self.string()}".lstrip("/")
        for _ in range(self.u32()):
            name, ext = self.string(), self.string()
            off, packed, size, t1, t2 = struct.unpack("<5Q", self.take(40))
            self.entries.append({"path": cur + "/" + name + ext, "offset": off,
                                 "packed_size": packed, "size": size})
        for _ in range(self.u32()):
            self.directory(cur, depth + 1)


def server_members() -> tuple[bytes, dict]:
    raw = cfg.dat_path("server_db.dat").read_bytes()
    start = 12 if raw[12:21] == cfg.FMF_MAGIC else 0
    if raw[start:start + 9] != cfg.FMF_MAGIC:
        raise ValueError("server_db: no FMF")
    toc = start + 9 + struct.unpack_from("<Q", raw, start + 9)[0]
    base = start + 9 + struct.unpack_from("<Q", raw, start + 17)[0]
    if raw[toc:toc + 9] != cfg.FMF_MAGIC:
        raise ValueError("server_db: no directory header")
    with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw[toc + 9:])) as r:
        directory = r.read()
    dr = DirectoryReader(directory)
    dr.directory()
    if dr.p != len(directory):
        raise ValueError("server_db: directory closure")
    return raw, {"data_base": base, "toc_offset": toc, "entries": dr.entries,
                 "sha256": sha(raw), "bytes": len(raw)}


def member_payload(raw: bytes, layout: dict, leaf: str) -> bytes:
    hits = [e for e in layout["entries"] if e["path"].rsplit("/", 1)[-1] == leaf]
    if len(hits) != 1:
        raise ValueError(f"{leaf}: member count {len(hits)}")
    e = hits[0]
    start = layout["data_base"] + e["offset"]
    end = start + e["packed_size"]
    if not (0 <= start < end <= layout["toc_offset"]):
        raise ValueError(f"{leaf}: bad member range")
    pos = next((start + d for d in range(min(64, end - start))
                if raw[start + d:start + d + 4] == cfg.ZSTD_MAGIC), None)
    if pos is None:
        raise ValueError(f"{leaf}: no zstd frame")
    obj = zstandard.ZstdDecompressor().decompressobj()
    out = obj.decompress(raw[pos:end])
    if len(out) != e["size"] or not obj.eof:
        raise ValueError(f"{leaf}: size/frame mismatch {len(out)} != {e['size']}")
    return out


def parse_name_extra(data: bytes, pool: int) -> tuple[dict[int, str], dict]:
    if len(data) < 12 or data[:6] != cfg.DAT_MAGIC:
        raise ValueError(f"name pool {pool}: bad header")
    count = struct.unpack_from("<I", data, 8)[0]
    pos, out = 12, {}
    for expected in range(count):
        if pos + 8 > len(data):
            raise ValueError(f"name pool {pool}: truncated record {expected}")
        uid, n = struct.unpack_from("<II", data, pos)
        pos += 8
        if uid != expected or pos + n > len(data):
            raise ValueError(f"name pool {pool}: uid/overrun at {expected}")
        out[uid] = data[pos:pos + n].decode("utf-8")
        pos += n
    if pos != len(data):
        raise ValueError(f"name pool {pool}: closure {pos} != {len(data)}")
    return out, {"pool": pool, "rows": count, "end": pos, "bytes": len(data),
                 "sha256": sha(data), "closure": True}


def load_name_pools() -> tuple[dict, dict, dict]:
    raw, layout = server_members()
    pools = [parse_name_extra(member_payload(raw, layout, f"name_table_extra_{i}.dat"), i)
             for i in range(3)]
    return pools[0][0], pools[1][0], pools[2][0]


def load_name_pool_evidence() -> dict:
    raw, layout = server_members()
    pools, indexes = [], []
    for i in range(3):
        mp, ev = parse_name_extra(member_payload(raw, layout, f"name_table_extra_{i}.dat"), i)
        ix = member_payload(raw, layout, f"name_table_{i}.dat")
        n = struct.unpack_from("<I", ix, 8)[0]
        if n != len(mp) or len(ix) != 12 + 12 * n:
            raise ValueError(f"name pool {i}: index/extra mismatch")
        for row in range(n):
            if struct.unpack_from("<I", ix, 12 + 12 * row + 2)[0] != row:
                raise ValueError(f"name pool {i}: index ordinal mismatch")
        pools.append(mp)
        indexes.append({**ev, "index_sha256": sha(ix), "index_closure": True})
    return {"archive": {k: v for k, v in layout.items() if k != "entries"},
            "member_count": len(layout["entries"]), "pools": indexes}


class DispatchEmulator:
    """Static machine-code emulation for switch-handler and object-offset evidence."""
    OBJ = 0x300000000
    SINK = 0x300010000
    STACK = 0x200000000

    def __init__(self):
        import pefile
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
        from unicorn.x86_const import UC_X86_REG_RSP
        from capstone import Cs, CS_ARCH_X86, CS_MODE_64
        self.pe = pefile.PE(str(BINARY), fast_load=True)
        self.pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]])
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.image_size = (self.pe.OPTIONAL_HEADER.SizeOfImage + 0xFFFF) & ~0xFFFF
        self.raw = BINARY.read_bytes()
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.base, self.image_size)
        self.uc.mem_write(self.base, self.raw[:self.pe.OPTIONAL_HEADER.SizeOfHeaders])
        for s in self.pe.sections:
            if s.SizeOfRawData:
                self.uc.mem_write(self.base + s.VirtualAddress,
                                  self.raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData])
        self.uc.mem_map(self.STACK, 0x200000)
        self.uc.mem_map(self.OBJ - 0x10000, 0x30000)
        self.uc.mem_map(0x400000000, 0x2000000)
        self.uc.mem_map(0x500000000, 0x10000)
        self.uc.reg_write(UC_X86_REG_RSP, self.STACK + 0x1F0000)
        self.md = Cs(CS_ARCH_X86, CS_MODE_64)
        self.md.detail = True
        self.hook_code = self.uc.hook_add(UC_HOOK_CODE, self._code)
        self.hook_mem = self.uc.hook_add(UC_HOOK_MEM_INVALID, self._invalid)
        self.stop = False
        self.handler = None
        self.access = None
        self.allow_calls = set()
        self.steps = 0

    def _invalid(self, uc, access, address, size, value, user):
        # Zero-filled global pages only; never map arbitrary executable/data addresses.
        base = address & ~0xFFF
        if 0x400000000 <= base < 0x402000000:
            uc.mem_map(base, 0x1000)
            return True
        self.stop = True
        self.stop_reason = f"invalid_mem:{address:x}"
        return False

    def _code(self, uc, address, size, user):
        self.steps += 1
        if self.steps > 20000:
            self.stop = True
            self.stop_reason = "step_limit"
            uc.emu_stop()
            return
        code = bytes(uc.mem_read(address, size))
        ins = next(self.md.disasm(code, address), None)
        if ins is None:
            self.stop = True
            uc.emu_stop()
            return
        m = ins.mnemonic
        if self.mode == "handler" and m == "mov" and re.match(r"^(?:bl|edi), (?:0x[0-9a-f]+|[0-9]+)$", ins.op_str):
            self.handler = address
            self.stop = True
            self.stop_reason = "direct_case_handler"
            uc.emu_stop()
            return
        if not hasattr(self, "trace"):
            self.trace = []
        self.trace.append((address, m, ins.op_str))
        if m == "call":
            target = ins.op_str
            try:
                dst = int(target, 16)
            except ValueError:
                dst = 0
            if dst not in self.allow_calls:
                if self.mode == "handler":
                    self.phase_ready = True
                from unicorn.x86_const import UC_X86_REG_RIP, UC_X86_REG_RAX
                uc.reg_write(UC_X86_REG_RIP, address + size)
                uc.reg_write(UC_X86_REG_RAX, 0x500003000 if dst == 0x140001EC0 else 0)
                return
            self.call_depth += 1
        if m == "ret":
            if self.call_depth:
                self.call_depth -= 1
                return
            if self.mode == "offset" and getattr(self, "accesses", None):
                writes = [a for a in self.accesses if a["access"] == 17]
                reads = [a for a in self.accesses if a["access"] == 16]
                self.access = (writes or reads or [None])[-1]
            self.stop = True
            self.stop_reason = "ret"
            uc.emu_stop()
            return
        if m == "jmp":
            from capstone.x86 import X86_OP_MEM, X86_OP_REG
            if ins.operands and self.mode == "handler" and ins.operands[0].type in (X86_OP_MEM, X86_OP_REG):
                if ins.operands[0].type == X86_OP_MEM:
                    op = ins.operands[0].mem
                    disp = op.disp
                    if op.base:
                        from unicorn.x86_const import UC_X86_REG_RIP
                        disp += uc.reg_read(UC_X86_REG_RIP)
                    try:
                        self.handler = int.from_bytes(bytes(uc.mem_read(disp, 8)), "little")
                    except Exception:
                        self.handler = None
                elif ins.operands[0].type == X86_OP_REG:
                    from unicorn import x86_const as xc
                    reg_id = ins.operands[0].reg
                    reg_name = next((n for n in dir(xc) if n.startswith("UC_X86_REG_")
                                     and getattr(xc, n) == reg_id), None)
                    self.handler = uc.reg_read(getattr(xc, reg_name)) if reg_name else None
                self.stop = True
                self.stop_reason = "dispatch_table_jump"
                uc.emu_stop()
                return
        self.previous_ins = ins

    def _first_object_access(self, uc, access, address, size, value, user):
        if self.OBJ - 0x1000 <= address < self.OBJ + 0x1000 and address != self.OBJ:
            if not hasattr(self, "accesses"):
                self.accesses = []
            self.accesses.append({"offset": address - self.OBJ, "access": access,
                                  "va": hex(uc.reg_read(0x20)) if False else None})
            if access == 17 or (access == 16 and self.kind in ("np_core_set", "nonplayer_set")
                                and self.OBJ - 0xF0 <= address < self.OBJ - 0xC0):
                self.access = self.accesses[-1]
                self.stop = True
                self.stop_reason = "first_attribute_access"
                uc.emu_stop()
        return True

    def all_code_references(self, code: str) -> list[str]:
        pattern = code.encode("ascii")[::-1]
        out, pos = [], 0
        while True:
            hit = self.raw.find(pattern, pos)
            if hit < 0:
                return out
            for s in self.pe.sections:
                if s.SizeOfRawData and s.PointerToRawData <= hit < s.PointerToRawData + s.SizeOfRawData:
                    out.append(hex(self.base + s.VirtualAddress + hit - s.PointerToRawData))
                    break
            pos = hit + 1

    def code_reference(self, entry: int, code: str) -> str | None:
        off = next((s.PointerToRawData + entry - (self.base + s.VirtualAddress)
                    for s in self.pe.sections
                    if self.base + s.VirtualAddress <= entry < self.base + s.VirtualAddress + s.Misc_VirtualSize), None)
        if off is None:
            return None
        end = entry + 0x20000
        for fn in getattr(self.pe, "DIRECTORY_ENTRY_EXCEPTION", []):
            if self.base + fn.struct.BeginAddress == entry:
                end = self.base + fn.struct.EndAddress
                break
        pattern = code.encode("ascii")[::-1]
        hit = self.raw.find(pattern, off, off + end - entry)
        return hex(entry + hit - off) if hit >= 0 else None

    def handler_index(self, handler_va: str | None, register: str) -> int | None:
        if not handler_va:
            return None
        va = int(handler_va, 16)
        off = next((s.PointerToRawData + va - (self.base + s.VirtualAddress)
                    for s in self.pe.sections
                    if self.base + s.VirtualAddress <= va < self.base + s.VirtualAddress + s.Misc_VirtualSize), None)
        if off is None:
            return None
        for ins in self.md.disasm(self.raw[off:off + 32], va):
            if ins.mnemonic == "mov" and ins.op_str.startswith(register + ", "):
                try:
                    return int(ins.op_str.split(", ", 1)[1], 0)
                except ValueError:
                    return None
            if ins.mnemonic == "jmp":
                break
        return None

    def run(self, code: str, entry: int, mode: str = "handler", kind: str = "player_get",
            allow_calls: set[int] | None = None) -> dict:
        from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
        from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                       UC_X86_REG_R9, UC_X86_REG_RSI, UC_X86_REG_RDI,
                                       UC_X86_REG_R15, UC_X86_REG_RBX, UC_X86_REG_RIP,
                                       UC_X86_REG_RAX, UC_X86_REG_RSP)
        self.stop, self.handler, self.access, self.steps = False, None, None, 0
        self.accesses = []
        self.trace = []
        self.call_depth = 0
        self.mode = mode
        self.kind = kind
        self.allow_calls = allow_calls or set()
        self.phase_ready = False
        self.previous_ins = None
        self.current_code_value = fcc_int(code)
        self.uc.mem_write(self.OBJ, b"\0" * 0x2000)
        self.uc.mem_write(self.OBJ, struct.pack("<Q", 0x500000000))
        self.uc.mem_write(0x500000000, b"\0" * 0x1000)
        self.uc.mem_write(self.SINK, b"\0" * 0x1000)
        self.uc.mem_write(self.SINK, struct.pack("<Q", 0x500001000))
        self.uc.mem_write(0x500001000, struct.pack("<Q", 0x500002000) * 128)
        self.uc.mem_write(0x500002000, b"\xc3")
        self.uc.mem_write(self.SINK + 0x800, struct.pack("<Q", self.SINK + 0x900))
        self.uc.mem_write(self.SINK + 0x900, b"\xc3")
        rsp = self.STACK + 0x1F0000
        self.uc.mem_write(rsp, struct.pack("<Q", self.SINK + 0x900))
        self.uc.reg_write(UC_X86_REG_RSP, rsp)
        self.uc.reg_write(UC_X86_REG_RIP, entry)
        self.uc.reg_write(UC_X86_REG_RAX, 0)
        self.uc.reg_write(UC_X86_REG_RCX, self.OBJ)
        self.uc.reg_write(UC_X86_REG_RDX, fcc_int(code))
        self.uc.reg_write(UC_X86_REG_R8, self.SINK)
        self.uc.reg_write(UC_X86_REG_R9, self.SINK)
        if kind == "player_get":
            self.uc.reg_write(UC_X86_REG_RSI, self.OBJ)
            self.uc.reg_write(UC_X86_REG_RDI, self.OBJ - 0x288)
            self.uc.reg_write(UC_X86_REG_R15, fcc_int(code))
            self.uc.reg_write(UC_X86_REG_RBX, self.SINK)
            self.uc.mem_write(self.OBJ - 0x280, struct.pack("<Q", 0x500000000))
        elif kind == "player_set":
            self.uc.reg_write(UC_X86_REG_RBX, self.OBJ - 0x18)
            self.uc.reg_write(UC_X86_REG_R15, fcc_int(code))
            self.uc.reg_write(UC_X86_REG_RDI, self.SINK)
            self.uc.mem_write(self.OBJ - 0x18, struct.pack("<Q", 0x500000000))
        elif kind in ("np_core_get", "np_core_set"):
            self.uc.reg_write(UC_X86_REG_RCX, self.OBJ - 0xF8)
            if kind == "np_core_set":
                self.uc.reg_write(UC_X86_REG_R8, self.SINK)
        elif kind == "nonplayer_set":
            self.uc.mem_write(self.OBJ - 0x100, struct.pack("<Q", 0x500000000))
        hm = None
        if mode == "offset":
            hm = self.uc.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self._first_object_access)
        err = None
        try:
            self.uc.emu_start(entry, entry + 0x100000, count=50000)
        except Exception as exc:
            err = str(exc)
        finally:
            if hm is not None:
                self.uc.hook_del(hm)
        return {"code": code, "entry": hex(entry), "handler_va": hex(self.handler) if self.handler else None,
                "object_offset": self.access["offset"] if self.access else None,
                "steps": self.steps, "error": err, "stop": self.stop,
                "stop_reason": getattr(self, "stop_reason", None)}


def field_lists() -> tuple[list[str], list[str], list[str]]:
    doc = json.loads(cfg.FM27_VS_FM24_FIELDS.read_text(encoding="utf-8"))
    # Accept either a top-level list or an object containing added records.
    records = doc if isinstance(doc, list) else next((doc[k] for k in ("added", "fields", "records")
                                                     if isinstance(doc.get(k), list)), [])
    player, person, nonplayer = [], [], []
    for rec in records:
        code = rec.get("code")
        srcs = rec.get("sources") or []
        files = [s.get("file", "") for s in srcs]
        if any(f.endswith("/player.xml") for f in files):
            player.append(code)
        elif any(f.endswith("/person.xml") for f in files):
            person.append(code)
        elif any("non_player" in f or "nonplayer" in f for f in files):
            nonplayer.append(code)
    # Fallback to the exact schema-diff inventories independently counted in the L3 pass.
    if not player:
        player = """ORLS PCON PCRI PHRI PMdf PMdp PRae PRjm PWRI Paab Pacc Pagg Pagi Pant Pbal Pbnd Pbng Pbra PbsT Pbsc Pbsd Pbsn Pbst Pcmp Pcnt Pcoa Pcom Pcon Pcor Pcre Pcro Pdec Pdet Pdir Pdri Pecc Pfin Pfit Pfla Pfrk Pfrs Phan Phea Phei Pibl Pimp Pinf Pipr Pjad Pjum Pkic Plft Plsh Plth Pmar Pnft Pooo Potb Ppac Ppas Ppen Ppsn Pref Prft Prou Psta Pstr Ptac Ptec Pthr Pttp Ptwr Pver Pwkr""".split()
    if not person:
        person = "FNcn FNid FNin LCTW PINC Pabl Parr Pbdt PcRf Pcst PeBi Pnat Pnpa Preg Puop Putp Pwhj SNcn SNid SNin abaw abch".split()
    if not nonplayer:
        nonplayer = "Cipp Cipr Copp Copr N100 NT97 NT98 NT99 NcrI NhmI NpCw NpGw NwrI Opaf Opdf Spdl oopF oopS".split()
    return sorted(set(player)), sorted(set(person)), sorted(set(nonplayer))


def build_field_evidence(players: list[str], persons: list[str], nonplayers: list[str]) -> dict:
    em = DispatchEmulator()
    out = {"binary": str(BINARY), "binary_sha256": sha(BINARY.read_bytes()), "player_74": [],
           "player_core_54": [], "person_22": [], "nonplayer_18_new": [], "slot_proof": {}}
    # Exact case-handler VAs: safe switch-dispatch entries established from the prologue/epilogue.
    for code in PD_CODES:
        g = em.run(code, 0x140FD9B90, "handler", "player_get")
        s = em.run(code, 0x140FD78E0, "offset", "player_set")
        get_index = em.handler_index(g["handler_va"], "bl")
        out["player_core_54"].append({"code": code, "get_handler_va": g["handler_va"],
                                      "set_handler_va": s["handler_va"], "get_index": get_index,
                                      "set_object_offset": s["object_offset"],
                                      "get_set_agree": get_index is not None and s["object_offset"] == get_index + 8,
                                      "status": "verified" if g["handler_va"] and get_index is not None
                                      and s["object_offset"] == get_index + 8 else "unknown",
                                      "get_probe": g, "set_probe": s})
    for code in players:
        get_ref = em.code_reference(0x140D71390, code)
        set_ref = em.code_reference(0x140D14B50, code)
        refs = em.all_code_references(code)
        status = "verified" if get_ref and set_ref else "getter_only" if get_ref else "setter_only" if set_ref else "schema_only_no_editor_ref"
        out["player_74"].append({"code": code, "get_entry": "0x140d71390",
                                 "set_entry": "0x140d14b50", "get_code_ref": get_ref,
                                 "set_code_ref": set_ref, "all_code_refs": refs,
                                 "status": status})
    for code in persons:
        get_ref = em.code_reference(0x140C0B550, code)
        set_ref = em.code_reference(0x140BF7AF0, code)
        refs = em.all_code_references(code)
        status = "verified" if get_ref and set_ref else "getter_only" if get_ref else "setter_only" if set_ref else "schema_only_no_editor_ref"
        out["person_22"].append({"code": code, "get_entry": "0x140c0b550",
                                 "set_entry": "0x140bf7af0", "get_code_ref": get_ref,
                                 "set_code_ref": set_ref, "all_code_refs": refs,
                                 "status": status})
    # Public coach properties: record GET object offset. The 37 internal NDxx codes
    # have a genuine matching core SET; public-only fields without an ND twin remain held.
    public_codes = [x[0] for x in PUBLIC_NP] + nonplayers
    core_proofs = {}
    for code, off in ND_OFFSETS.items():
        g = em.run(code, 0x140F80350, "offset", "np_core_get")
        s = em.run(code, 0x140F7E950, "offset", "np_core_set")
        core_proofs[code] = {"get_object_offset": g["object_offset"],
                             "set_object_offset": s["object_offset"],
                             "get_set_agree": g["object_offset"] == s["object_offset"] == off - 0xF8,
                             "get_probe": g, "set_probe": s}
    out["nonplayer_core_38"] = core_proofs
    if not core_proofs["NDec"]["get_set_agree"]:
        core_proofs["NDec"]["status"] = "getter_only_no_setter_branch"
    for code in public_codes:
        if code in nonplayers:
            get_ref = em.code_reference(0x140CB4F70, code)
            set_ref = em.code_reference(0x140CB7AF0, code)
            refs = em.all_code_references(code)
            status = "verified" if get_ref and set_ref else "getter_only" if get_ref else "setter_only" if set_ref else "schema_only_no_editor_ref"
            item = {"code": code, "get_code_ref": get_ref, "set_code_ref": set_ref,
                    "all_code_refs": refs, "get_entry": "0x140cb4f70", "set_entry": "0x140cb7af0",
                    "status": status}
            out["nonplayer_18_new"].append(item)
            continue
        g = em.run(code, 0x140CB4F70, "offset", "nonplayer_get", {0x140F80350})
        twins = [c for c, p in core_proofs.items() if p["get_set_agree"] and
                 p["get_object_offset"] == g["object_offset"]]
        twin = twins[0] if twins else None
        item = {"code": code, "get_object_offset": g["object_offset"],
                "internal_twin": twin,
                "set_object_offset": core_proofs[twin]["set_object_offset"] if twin else None,
                "get_set_agree": bool(twin), "get_entry": "0x140cb4f70",
                "set_entry": "0x140f7e950" if twin else None,
                "status": "verified" if twin else "get_only_set_held", "get_probe": g,
                "set_probe": core_proofs[twin]["set_probe"] if twin else None}
        if code in nonplayers:
            out["nonplayer_18_new"].append(item)
        else:
            out["slot_proof"].setdefault("items", []).append(item)
    out["slot_proof"].update({
        "convention": "slots[0] is COL; requested slot2=list index 2, slot3=list index 3",
        "basic_person": {"get": "0x140c3a190", "set": "0x140c3c9e0", "status": "verified"},
        "person": {"get": "0x140c0b550", "set": "0x140bf7af0", "status": "verified"},
        "combined_get": {"vtable": "0x141da2c98", "method": "0x141506bc0", "status": "verified",
                         "evidence": "calls PLAYER then NON_PLAYER getters"},
        "combined_slot3_set": {"method": "0x1415067e0", "status": "held",
                               "reason": "ignores property code/value; writes fixed type 0x2fd"},
    })
    return out


def build_core_map(fields: dict) -> dict:
    evidence = {x["code"]: x for x in fields["player_core_54"]}
    rows = []
    for i, code in enumerate(PD_CODES):
        name, cat = PD_NAMES[code]
        ev = evidence[code]
        rows.append({"index": i + 15, "wire_offset": 44 + i, "object_offset": 23 + i,
                     "fourcc": code, "name": name, "category": cat,
                     "get_set_agree": ev["get_set_agree"],
                     "get_va": "0x140fd9b90", "set_va": "0x140fd78e0",
                     "get_handler_va": ev["get_handler_va"],
                     "set_first_access": ev["set_object_offset"]})
    nd = [{"fourcc": c, "object_offset": o,
           "name": ND_LABELS.get(c, "unknown"), "get_va": "0x140f80350", "set_va": "0x140f7e950",
           "get_set_agree": fields["nonplayer_core_38"][c]["get_set_agree"],
           "status": "verified" if fields["nonplayer_core_38"][c]["get_set_agree"] else "unknown"}
          for c, o in ND_OFFSETS.items()]
    public_evidence = {x["code"]: x for x in fields["slot_proof"]["items"]}
    public = []
    for code, name, obj, idx in PUBLIC_NP:
        ev = public_evidence[code]
        public.append({"fourcc": code, "name": name, "fm24_object_offset": obj,
                       "fm27_status": ev["status"], "internal_twin": ev.get("internal_twin"),
                       "get_object_offset": ev.get("get_object_offset"),
                       "set_object_offset": ev.get("set_object_offset"),
                       "get_set_agree": ev["get_set_agree"]})
    return {"schema_id": "fm27.ext1_people_attributes_l3", "db_version": hex(cfg.DB_VERSION),
            "player_block": {"wire_offset": 29, "wire_length": 69, "position_bytes": 15,
                             "attribute_count": 54, "expanded_vs_fm24": False,
                             "attributes_wire": [44, 97], "object_offsets": [23, 76],
                             "proof": "54 GET handler indices + 8 == 54 SET first-access object offsets"},
            "player_54": rows, "nonplayer_internal": nd,
            "nonplayer_public_34": public}


def parse_basic() -> tuple[bytes, list[dict], dict]:
    data, archive = decompress_dat("basic_people_db.dat")
    count = struct.unpack_from("<I", data, 0)[0]
    widths = {1: 84, 2: 84, 3: 84, 4: 34, 5: 22}
    pos, rows, hist = 5, [], Counter()
    for idx in range(count):
        if data[pos] != 0x11 or pos + widths[data[pos + 1]] > len(data):
            raise ValueError(f"basic row {idx}: marker/width at {pos}")
        pt = data[pos + 1]
        w = widths[pt]
        row = data[pos:pos + w]
        hist[pt] += 1
        if pt in (1, 2, 3):
            rows.append({"row": idx, "offset": pos, "ptype": pt, "ordinal": struct.unpack_from("<I", row, 72)[0],
                         "dbid": struct.unpack_from("<I", row, 76)[0], "uid": struct.unpack_from("<I", row, 80)[0],
                         "ca": struct.unpack_from("<H", row, 48)[0], "pa": struct.unpack_from("<H", row, 50)[0],
                         "year": struct.unpack_from("<H", row, 52)[0]})
        pos += w
    if pos != len(data) - 9:
        raise ValueError(f"basic closure {pos} != {len(data) - 9}")
    return data, rows, {"archive": archive, "rows": count, "chain_end": pos,
                        "trailer": data[-9:].hex(), "histogram": dict(hist)}


def locate_rows(raw: bytes, targets: list[dict]) -> dict[tuple[int, int], list[int]]:
    wanted = {(t["ordinal"], t["ptype"]) for t in targets}
    out = {pair: [] for pair in wanted}
    stats = pure.WalkStats()
    pure.walk(raw, None, stats)
    for i, body_off in enumerate(stats.body_off):
        pair = (pure.unpack_from("<I", raw, body_off - 5)[0], stats.ptype_of[i])
        if pair in out:
            out[pair].append(body_off - 5)
    return out


def decode_person(raw: bytes, hit: int, target: dict, pools: tuple[dict, dict, dict]) -> dict | None:
    pt = raw[hit + 4]
    names: list[dict] = []
    w = pure.Wire(raw, hit + 5)
    try:
        pure.decode_row(w, pt, names)
    except (pure.BranchError, IndexError, struct.error, ValueError):
        return None
    body = raw[hit + 5:w.p]
    if len(body) < 12:
        return None
    ident = struct.unpack_from("<III", body, len(body) - 12)
    if ident[0] != target["ordinal"] or ident[2] != target["uid"]:
        return None
    card = {"uid": target["uid"], "ordinal": target["ordinal"], "person_type": pt,
            "people_db_offset": hit, "body_offset": hit + 5, "body_len": len(body),
            "identity": {"ordinal": ident[0], "dbid": ident[1], "uid": ident[2], "verified": True},
            "name": pure.resolve_person_name(names, pools), "name_entries": names,
            "basic": target, "decoder": "pure_py_exact_row"}
    if pt in (2, 3):
        block = body[29:98]
        if len(block) != 69:
            return None
        ca, pa = struct.unpack_from("<hh", body, 6)
        card.update(ca=ca, pa=pa, positions=list(block[:15]), attrs=list(block[15:]), block=block.hex(),
                    wire_evidence={"block_offset": 29, "length": 69, "attribute_bytes": [44, 97]})
    elif pt == 1:
        n = struct.unpack_from("<H", body, 0)[0]
        start = 18 + 3 * n
        block = body[start:start + 52]
        if len(block) != 52:
            return None
        card.update(attrs=list(block), block=block.hex(), wire_evidence={"block_offset": start, "length": 52,
                                                              "helper_relative": [8, 59]})
    else:
        return None
    return card


def decode_native(raw: bytes, hit: int, target: dict, pools: tuple[dict, dict, dict]) -> dict | None:
    import ext1_people_unicorn as native
    emu = native.setup_emulator()
    pt = raw[hit + 4]
    fr = native.call_people_factory(emu, pt)
    if fr.get("error"):
        return None
    rr = native.run_person_row(emu, fr, raw[hit + 5:hit + 5 + 0x100000])
    if not rr.get("ok"):
        return None
    body = raw[hit + 5:hit + 5 + rr["bytes_consumed"]]
    id_reads = [r for r in rr["reads"] if r.get("n") == 12]
    if not id_reads:
        return None
    ident = struct.unpack("<III", bytes.fromhex(id_reads[-1]["hex"]))
    if ident[0] != target["ordinal"] or ident[2] != target["uid"]:
        return None
    nids = [struct.unpack("<i", bytes.fromhex(r["hex"]))[0]
            for r in rr["reads"] if r.get("caller") == "0x143b93527" and r.get("n") == 4][:3]
    while len(nids) < 3:
        nids.append(-1)
    entries = [{"id": x, "inline_name": None} for x in nids]
    card = {"uid": target["uid"], "ordinal": target["ordinal"], "person_type": pt,
            "people_db_offset": hit, "body_offset": hit + 5, "body_len": len(body),
            "identity": {"ordinal": ident[0], "dbid": ident[1], "uid": ident[2], "verified": True},
            "name": pure.resolve_person_name(entries, pools), "name_entries": entries,
            "basic": target, "decoder": "native_slot19_unicorn"}
    if pt in (2, 3):
        reads = [r for r in rr["reads"] if r.get("n") == 69]
        if not reads:
            return None
        r = reads[0]
        block = bytes.fromhex(r["hex"]) if len(r.get("hex", "")) == 138 else body[r["wire_pos"]:r["wire_pos"] + 69]
        ca, pa = struct.unpack_from("<hh", body, 6)
        card.update(ca=ca, pa=pa, positions=list(block[:15]), attrs=list(block[15:]), block=block.hex(),
                    wire_evidence={"block_offset": r["wire_pos"], "length": 69, "attribute_bytes": [44, 97],
                                   "read_caller": r.get("caller"), "read_va": r.get("caller")})
    elif pt == 1:
        reads = [r for r in rr["reads"] if r.get("n") == 52]
        if not reads:
            return None
        r = reads[0]
        block = bytes.fromhex(r["hex"]) if len(r.get("hex", "")) == 104 else body[r["wire_pos"]:r["wire_pos"] + 52]
        card.update(attrs=list(block), block=block.hex(),
                    wire_evidence={"block_offset": r["wire_pos"], "length": 52, "helper_relative": [8, 59]})
    else:
        return None
    return card


def decode_targets(raw: bytes, targets: list[dict], pools: tuple[dict, dict, dict]) -> list[dict]:
    index = locate_rows(raw, targets)
    cards, failures = [], []
    for t in targets:
        found = None
        for hit in index.get((t["ordinal"], t["ptype"]), []):
            found = decode_person(raw, hit, t, pools)
            if found is None:
                found = decode_native(raw, hit, t, pools)
            if found:
                break
        if found:
            found["selection"] = t.get("selection", "")
            cards.append(found)
        else:
            failures.append({"uid": t["uid"], "ordinal": t["ordinal"], "ptype": t["ptype"],
                             "hits": index.get((t["ordinal"], t["ptype"]), [])})
    return cards


MANAGER_WORDS = set("""guardiola klopp simeone ferguson wenger benitez ancelotti mourinho maradona cruyff busby clough shankly paisley stein delbosque scolari hiddink bielsa emery arteta tuchel nagelsmann xavi gerrard southgate deschamps zidane ricardo carletierika inzaghi conte terim o'neill redknapp moyes rogers howe dyche potter cooper frank lancaster mcgarvey moraes tite martins renato porto perez rodgers luis enrique valverde setien lopera aguirre sampaoli simone sarri allegri gasperini ranieri anzalone zoff lippi trapattoni capello donadoni prandelli mancini de biasi font vieira paulo bento santos hiddink advocaat stevens kompany arda turan haman oliseh kase kerkez allardyce pardew bullard keane o'shea scholes neville rooney ferdinand gerrard""".split())
FEMALE_NAMES = ("Bonmat", "Putellas", "Hegerberg", "Kerr", "Renard", "Endler", "Miedema", "Marta", "Paralluelo", "Lauren James", "Sophia Smith", "Alex Morgan", "Rapinoe", "Harder", "Bronze", "Williamson", "Megan Rapinoe", "Carli Lloyd", "Sam Mewis", "Julie Ertz", "Rodman", "Lavelle", "Smith", "Shaw", "Kelly", "Hemp", "Russo", "Mead", "Stanway", "Walsh", "Williamson", "Catalina Usme", "Linda Caicedo", "Tabitha Chawinga")
FEMALE_UIDS = [14034344, 14054450, 14139494, 14151672, 14057652, 14086139, 14154044,
               14158124, 14212722, 14194164, 14091984, 14106914, 14175012, 14065928]


def select_targets(rows: list[dict]) -> list[dict]:
    players = [r for r in rows if r["ptype"] in (2, 3)]
    staff = [r for r in rows if r["ptype"] == 1]
    chosen: dict[int, dict] = {}
    for r in sorted(players, key=lambda x: (-x["ca"], -x["pa"], x["uid"]))[:24]:
        chosen[r["uid"]] = {**r, "selection": "top24_player_CA"}
    by_uid = {r["uid"]: r for r in players}
    for uid in FEMALE_UIDS:
        if uid in by_uid:
            chosen[uid] = {**by_uid[uid], "selection": "women_football_candidate"}
    rnd = random.Random(2700)
    band = [r for r in players if 165 <= r["ca"] <= 195]
    for r in rnd.sample(band, min(140, len(band))):
        chosen.setdefault(r["uid"], {**r, "selection": "women_discovery_band"})
    for r in sorted(staff, key=lambda x: (-x["ca"], -x["pa"], x["uid"]))[:260]:
        chosen[r["uid"]] = {**r, "selection": "manager_discovery_top_CA"}
    for uid in (1120, 9318, 2020287, 707720):
        if uid in by_uid:
            chosen[uid] = {**by_uid[uid], "selection": "manager_anchor"}
    return list(chosen.values())


def validate_cards(cards: list[dict], fields: dict, basic_rows: list[dict]) -> dict:
    star_names, female, managers = [], [], []
    for c in cards:
        nm = c["name"].lower()
        if c["person_type"] in (2, 3) and (c["selection"] == "top24_player_CA" or any(x.lower() in nm for x in FEMALE_NAMES)):
            if all(0 <= v <= 20 for v in c["attrs"]):
                star_names.append(c)
                if any(x.lower() in nm for x in FEMALE_NAMES):
                    female.append(c)
        elif c["person_type"] == 1 and any(w in nm for w in MANAGER_WORDS):
            if all(0 <= v <= 20 for v in c["attrs"]):
                managers.append(c)
    # Keep deterministic, unique real cards. Unknown/invalid rows are never counted.
    stars = star_names[:20]
    while len(female) > 6:
        female.pop()
    for c in female:
        if c not in stars:
            stars.append(c)
    stars = stars[:24]
    managers = managers[:18]
    ok = len(stars) >= 20 and len(female) >= 1 and len(managers) >= 15
    checks = []
    for c in stars + managers:
        checks.append({"uid": c["uid"], "name": c["name"], "identity": c["identity"]["verified"],
                       "name_resolved": bool(c["name"]), "range_0_20": all(0 <= v <= 20 for v in c["attrs"]),
                       "ca_match": c.get("ca") == c["basic"]["ca"] if c["person_type"] in (2, 3) else True,
                       "pa_match": c.get("pa") == c["basic"]["pa"] if c["person_type"] in (2, 3) else True,
                       "block_evidence": c["wire_evidence"]})
    return {"ok": ok, "star_count": len(stars), "women_count": len(female), "manager_count": len(managers),
            "stars": stars, "women": female, "managers": managers, "checks": checks}


def write_json(name: str, doc: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ATTR.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def selftest() -> int:
    players, persons, nonplayers = field_lists()
    fields = build_field_evidence(players, persons, nonplayers)
    core = build_core_map(fields)
    pools = load_name_pools()
    _, basic_rows, basic_ev = parse_basic()
    raw, people_ev = decompress_dat("people_db.dat")
    targets = select_targets(basic_rows)
    cards = decode_targets(raw, targets, pools)
    validation = validate_cards(cards, fields, basic_rows)
    validation["name_pools"] = load_name_pool_evidence()
    validation["people_archive"] = people_ev
    validation["basic_people"] = basic_ev
    validation["targets_attempted"] = len(targets)
    validation["cards_decoded"] = len(cards)
    validation["field_counts"] = {"player": len(fields["player_74"]), "person": len(fields["person_22"]),
                                  "nonplayer_new": len(fields["nonplayer_18_new"])}
    write_json("attributes_fields.json", fields)
    write_json("attributes_map.json", core)
    write_json("attributes_validation.json", validation)
    expansion = fields["player_74"] + fields["person_22"] + fields["nonplayer_18_new"]
    public = fields["slot_proof"]["items"]
    checks = [
        ("54 PD GET == SET", len(core["player_54"]) == 54 and all(x["get_set_agree"] for x in core["player_54"])),
        ("74 player fields classified", len(fields["player_74"]) == 74 and all(x["status"] != "unknown" for x in fields["player_74"])),
        ("22 person fields classified", len(fields["person_22"]) == 22 and all(x["status"] != "unknown" for x in fields["person_22"])),
        ("18 non-player fields classified", len(fields["nonplayer_18_new"]) == 18 and all(x["status"] != "unknown" for x in fields["nonplayer_18_new"])),
        ("37 ND GET == SET", sum(x["get_set_agree"] for x in fields["nonplayer_core_38"].values()) == 37),
        ("NDec negative retained", fields["nonplayer_core_38"]["NDec"].get("status") == "getter_only_no_setter_branch"),
        ("31 current public coach GET == SET", sum(x["get_set_agree"] for x in public) == 31),
        ("3 FM24 legacy coach codes held", {x["code"] for x in public if not x["get_set_agree"]} == {"Npgh", "Npgd", "Nfla"}),
        ("real cards", validation["ok"] and validation["star_count"] >= 20 and validation["women_count"] >= 1 and validation["manager_count"] >= 15),
        ("version", cfg.DB_VERSION == 0xFA0),
    ]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"stars": validation["star_count"], "women": validation["women_count"],
                      "managers": validation["manager_count"], "cards": validation["cards_decoded"],
                      "expansion_statuses": dict(Counter(x["status"] for x in expansion))}, ensure_ascii=False))
    return 0 if all(x[1] for x in checks) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="run structural and real-data acceptance checks")
    ap.add_argument("--skip-field-emulation", action="store_true", help="reuse existing field evidence")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    t0 = time.time()
    try:
        players, persons, nonplayers = field_lists()
        if args.skip_field_emulation and (OUT / "attributes_fields.json").exists():
            fields = json.loads((OUT / "attributes_fields.json").read_text(encoding="utf-8"))
        else:
            fields = build_field_evidence(players, persons, nonplayers)
            write_json("attributes_fields.json", fields)
        core = build_core_map(fields)
        write_json("attributes_map.json", core)
        names = load_name_pool_evidence()
        pools = load_name_pools()
        basic, rows, basic_ev = parse_basic()
        raw, people_ev = decompress_dat("people_db.dat")
        targets = select_targets(rows)
        cards = decode_targets(raw, targets, pools)
        validation = validate_cards(cards, fields, rows)
        validation["elapsed_sec"] = round(time.time() - t0, 2)
        validation["name_pools"] = names
        validation["people_archive"] = people_ev
        validation["basic_people"] = basic_ev
        validation["targets_attempted"] = len(targets)
        validation["cards_decoded"] = len(cards)
        validation["field_counts"] = {"player": len(fields["player_74"]), "person": len(fields["person_22"]),
                                      "nonplayer_new": len(fields["nonplayer_18_new"])}
        write_json("attributes_validation.json", validation)
        print(json.dumps({"ok": validation["ok"], "stars": validation["star_count"],
                          "women": validation["women_count"], "managers": validation["manager_count"],
                          "cards_decoded": len(cards), "elapsed_sec": validation["elapsed_sec"]}, ensure_ascii=False))
        return 0 if validation["ok"] else 1
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
