"""
me_lib.py -- FM27 game_plugin.dll static analysis toolkit (W4-08)

Pure read-only static analysis. No process attach, no writes to any game memory.

Provides:
  * PE section map / RVA <-> file offset
  * .pdata RUNTIME_FUNCTION table (function boundaries) with binary search
  * fast RIP-relative xref scanner (numpy, chunked, no 4GB temporaries)
  * capstone disassembly helpers
  * RIP-relative constant resolution (f32 / f64 / f32x4)
"""
import json
import math
import struct
from dataclasses import dataclass
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

import numpy as np
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CS_OP_MEM, CS_OP_IMM
from capstone.x86 import X86_REG_RIP

IMAGEBASE = 0x180000000


@dataclass
class Func:
    begin: int
    end: int
    unwind: int

    @property
    def size(self) -> int:
        return self.end - self.begin


class PEImage:
    def __init__(self, path: str):
        self.path = path
        self.pe = pefile.PE(path, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.decode(errors="replace").strip("\x00")
            self.sections.append(
                dict(
                    name=name,
                    va=s.VirtualAddress,
                    vsize=s.Misc_VirtualSize,
                    raw=s.SizeOfRawData,
                    ptr=s.PointerToRawData,
                    chars=s.Characteristics,
                )
            )
        self._fh = open(path, "rb")
        self._ptab = None
        self._pbeg = None

    # ---------------- section / RVA ----------------
    def section_of(self, rva: int) -> Optional[dict]:
        for s in self.sections:
            if s["va"] <= rva < s["va"] + max(s["vsize"], s["raw"]):
                return s
        return None

    def is_code(self, rva: int) -> bool:
        s = self.section_of(rva)
        return bool(s) and bool(s["chars"] & 0x20000000)

    def rva_to_off(self, rva: int) -> int:
        s = self.section_of(rva)
        if s is None:
            raise ValueError(f"RVA {rva:#x} not in any section")
        delta = rva - s["va"]
        if delta >= s["raw"]:
            raise ValueError(f"RVA {rva:#x} beyond raw data of {s['name']}")
        return s["ptr"] + delta

    def read(self, rva: int, n: int) -> bytes:
        off = self.rva_to_off(rva)
        self._fh.seek(off)
        return self._fh.read(n)

    def u32(self, rva: int) -> int:
        return struct.unpack("<I", self.read(rva, 4))[0]

    def u64(self, rva: int) -> int:
        return struct.unpack("<Q", self.read(rva, 8))[0]

    def f32(self, rva: int) -> float:
        return struct.unpack("<f", self.read(rva, 4))[0]

    def f64(self, rva: int) -> float:
        return struct.unpack("<d", self.read(rva, 8))[0]

    def code_bytes(self, rva: int, n: int) -> bytes:
        return self.read(rva, n)

    # ---------------- .pdata ----------------
    def _load_pdata(self):
        if self._ptab is not None:
            return
        dd = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        raw = self.read(dd.VirtualAddress, dd.Size)
        arr = np.frombuffer(raw, dtype=np.uint32).reshape(-1, 3)
        arr = arr[arr[:, 0] != 0]
        order = np.argsort(arr[:, 0], kind="stable")
        self._ptab = arr[order]
        self._pbeg = self._ptab[:, 0]

    def func_at(self, rva: int) -> Optional[Func]:
        self._load_pdata()
        i = int(np.searchsorted(self._pbeg, rva, side="right")) - 1
        if i < 0:
            return None
        b, e, u = self._ptab[i]
        if b <= rva < e:
            return Func(int(b), int(e), int(u))
        return None

    def func_count(self) -> int:
        self._load_pdata()
        return len(self._ptab)

    # ---------------- xref scan ----------------
    def scan_refs(self, targets: Iterable[int], sections=(".xtext", ".text", ".text1"),
                  chunk: int = 1 << 23) -> Dict[int, List[int]]:
        """Find all `lea/mov reg,[rip+disp32]` style references to each target RVA.

        A RIP-relative operand at instruction address A with instruction length L
        encodes disp = target - (A + L).  x86-64 RIP-relative memory operands only
        occur in instructions of length 6..10; we test L in {6,7} plus a longer
        set for completeness (L in 6..10) which covers mov/lea/movss/movsd/etc.
        """
        targets = list(targets)
        out: Dict[int, List[int]] = {t: [] for t in targets}
        for s in self.sections:
            if s["name"] not in sections:
                continue
            raw = self.read(s["va"], s["raw"])
            buf = np.frombuffer(raw, dtype=np.uint8)
            n = len(buf)
            for start in range(0, n, chunk):
                end = min(n, start + chunk)
                # need +4 slack; include it then trim by address
                seg = buf[start:min(n, end + 4)]
                b0 = np.frombuffer(seg, dtype=np.uint8)
                u32 = (b0[:-3].astype(np.uint32)
                       | (b0[1:-2].astype(np.uint32) << 8)
                       | (b0[2:-1].astype(np.uint32) << 16)
                       | (b0[3:].astype(np.uint32) << 24))
                addrs = np.arange(start, start + len(u32), dtype=np.int64) + s["va"]
                u32i = u32.view(np.int32)
                # disp32 field starts at `addr`; instruction ends at addr+4, so
                # target = (addr + 4) + disp   (independent of total insn length)
                for t in targets:
                    disp = (np.int64(t) - (addrs + 4)).astype(np.int32)
                    idx = np.nonzero(u32i == disp)[0]
                    for i in idx:
                        a = int(addrs[i])
                        if a not in out[t]:
                            out[t].append(a)
        for t in out:
            out[t].sort()
        return out

    def scan_refs_fast(self, target: int, sections=(".xtext", ".text", ".text1"),
                       chunk: int = 1 << 23) -> List[int]:
        return self.scan_refs([target], sections, chunk)[target]


def confirm_ref(pe: PEImage, target: int, disp_pos: int) -> Optional[int]:
    """Given the position of a disp32 field, return the containing instruction
    start RVA if that instruction really is RIP-relative to `target`."""
    lo = max(0, disp_pos - 16)
    code = pe.read(lo, min(32, 64))
    for insn in DISASM.disasm(code, lo + IMAGEBASE, count=0):
        s = insn.address - IMAGEBASE
        if s > disp_pos:
            break
        if s + insn.size == disp_pos + 4 and rip_target(insn) == target:
            return s
    return None


def xrefs(pe: PEImage, targets: Iterable[int], sections=(".xtext", ".text", ".text1")):
    """Validated code xrefs: {target: [insn_rva,...]}"""
    raw = pe.scan_refs(targets, sections)
    out = {}
    for t, positions in raw.items():
        got = []
        for p in positions:
            s = confirm_ref(pe, t, p)
            if s is not None:
                got.append(s)
        out[t] = sorted(set(got))
    return out


def xrefs_strict(pe: PEImage, targets: Iterable[int],
                 sections=(".xtext", ".text", ".text1")):
    """Fully validated xrefs: the referencing instruction must sit on a real
    instruction boundary produced by linear disassembly *from its .pdata
    function entry*.  This removes the false positives that a raw disp32 scan
    can produce inside tables or mis-aligned code."""
    targets = list(targets)
    raw = pe.scan_refs(targets, sections)
    by_func = {}
    out = {t: [] for t in targets}
    for t, positions in raw.items():
        for p in positions:
            f = pe.func_at(p)
            if f is None:
                continue
            by_func.setdefault(f.begin, []).append((p, t))
    for begin, items in by_func.items():
        f = pe.func_at(begin)
        insns = disasm_range(pe, f.begin, f.end)
        end_map = {}
        for ins in insns:
            tgt = rip_target(ins)
            if tgt is not None:
                end_map[ins.address - IMAGEBASE + ins.size] = (
                    ins.address - IMAGEBASE, tgt)
        for p, t in items:
            e = end_map.get(p + 4)
            if e and e[1] == t:
                out[t].append(e[0])
    for t in out:
        out[t] = sorted(set(out[t]))
    return out


DISASM = Cs(CS_ARCH_X86, CS_MODE_64)
DISASM.detail = True
DISASM.skipdata = True


def disasm(pe: PEImage, rva: int, count: int = 200) -> List:
    code = pe.read(rva, min(count * 15, 0x100000))
    return list(DISASM.disasm(code, rva + IMAGEBASE, count=count))


def disasm_range(pe: PEImage, begin: int, end: int) -> List:
    code = pe.read(begin, end - begin)
    return list(DISASM.disasm(code, begin + IMAGEBASE, count=0))


def rip_target(insn) -> Optional[int]:
    """Return RVA of RIP-relative memory operand, if any."""
    try:
        for op in insn.operands:
            if op.type == CS_OP_MEM and op.mem.base == X86_REG_RIP:
                return insn.address + insn.size + op.mem.disp - IMAGEBASE
    except Exception:
        return None
    return None


def fmt_insn(insn) -> str:
    t = rip_target(insn)
    try:
        s = f"{insn.address - IMAGEBASE:#010x}: {insn.mnemonic:<8} {insn.op_str}"
    except Exception:
        s = f"{insn.address - IMAGEBASE:#010x}: <data>"
    if t is not None:
        s += f"      ; -> {t:#x}"
    return s


F32_MNEM = {
    "movss", "addss", "subss", "mulss", "divss", "minss", "maxss", "sqrtss",
    "comiss", "ucomiss", "cvtsi2ss", "cvtss2sd", "rcpss", "rsqrtss", "andps",
    "andnps", "orps", "xorps", "unpcklps", "unpckhps", "shufps", "insertps",
}
F64_MNEM = {
    "movsd", "addsd", "subsd", "mulsd", "divsd", "minsd", "maxsd", "sqrtsd",
    "comisd", "ucomisd", "cvtsi2sd", "cvtsd2ss", "cvttsd2si", "cvttss2si",
}


@dataclass
class ConstRef:
    insn_addr: int
    target: int
    kind: str          # 'f32' | 'f64' | 'f32x4' | 'ptr' | 'bytes'
    value: object
    mnemonic: str


def collect_constants(pe: PEImage, begin: int, end: int, max_insns: int = 200000) -> Tuple[List[ConstRef], List]:
    insns = disasm_range(pe, begin, end)[:max_insns]
    out: List[ConstRef] = []
    seen = set()
    for insn in insns:
        t = rip_target(insn)
        if t is None:
            continue
        if not (insn.mnemonic in F32_MNEM or insn.mnemonic in F64_MNEM
                or insn.mnemonic.startswith("mov") or insn.mnemonic.startswith("lea")
                or insn.mnemonic.startswith("cmp") or insn.mnemonic.startswith("add")
                or insn.mnemonic.startswith("sub")):
            continue
        sec = pe.section_of(t)
        if sec is None or (sec["chars"] & 0x20000000):
            continue
        key = (insn.address, t)
        if key in seen:
            continue
        seen.add(key)
        m = insn.mnemonic
        try:
            if m in ("movss", "addss", "subss", "mulss", "divss", "minss", "maxss",
                     "comiss", "ucomiss", "sqrtss"):
                out.append(ConstRef(insn.address - IMAGEBASE, t, "f32", pe.f32(t), m))
            elif m in ("movsd", "addsd", "subsd", "mulsd", "divsd", "minsd",
                       "maxsd", "comisd", "ucomisd"):
                out.append(ConstRef(insn.address - IMAGEBASE, t, "f64", pe.f64(t), m))
            elif m in ("movaps", "movups", "movdqa", "movdqu", "andps", "xorps", "orps"):
                vals = struct.unpack("<4f", pe.read(t, 16))
                out.append(ConstRef(insn.address - IMAGEBASE, t, "f32x4", vals, m))
            elif m.startswith("lea"):
                out.append(ConstRef(insn.address - IMAGEBASE, t, "ptr", t, m))
            else:
                out.append(ConstRef(insn.address - IMAGEBASE, t, "bytes", pe.read(t, 16).hex(), m))
        except Exception:
            continue
    return out, insns


DT_CANDIDATES = [1 / 60, 1 / 120, 1 / 30, 0.02, 0.025, 0.04, 1 / 24, 0.05,
                 0.1, 1 / 1000, 1 / 100, 1 / 200, 1 / 50, 1 / 90, 1 / 240]


def f32_round(v: float, bits: int = 32):
    try:
        if bits == 32:
            return struct.unpack("<f", struct.pack("<f", v))[0]
    except Exception:
        return None
    return v


def human(v):
    """Compact numeric label used in reports."""
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(human(x) for x in v) + "]"
    if isinstance(v, float):
        if v != v:
            return "nan"
        if v in (float("inf"), float("-inf")):
            return "inf"
        if v == 0:
            return "0"
        a = abs(v)
        if 1e-4 <= a < 1e6:
            return f"{v:.6g}"
        return f"{v:.3e}"
    return str(v)


def dump_json(path: str, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)
