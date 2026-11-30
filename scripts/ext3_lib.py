#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext3_lib - shared static-analysis toolkit for the EXT-3 deep-closure task.

Pure-static L3 helpers on top of the read-only FM27 ``editor.exe`` PE and the
already-decompiled Hex-Rays corpora of EXT-2 (``scratch/ext2_l3_semantics/out/
ida/funcs``) plus the EXT-3 gap-fill corpus (``scratch/ext3_deep_closure/out/
ida/funcs``).

Components
----------
``PEMap``            section map, va->file offset, unwind function ranges,
                     byte reads (read-only; PE never written).
``imm_sites``        find call/jump/cmp sites whose immediate operand equals a
                     given 32-bit constant (two-phase: raw byte scan, then
                     capstone confirmation in a small window).
``build_lea_xrefs``  full-capstone table of ``lea reg,[rip+disp]`` targets
                     (string xrefs), cached as JSON.
``CCorpus``          load every ``<hex>.c`` Hex-Rays file from one or more
                     corpus dirs; map instruction VA -> owning function via
                     ``PEMap`` unwind ranges; per-function helpers (case body
                     extraction, this+off write scan, callee scan).
``Verdict``          evidence-ledger record helpers (stable JSON shape used by
                     all ext3_* deliverables).

Everything here is L3 static: no process is started, no game/editor binary is
executed, and no external directory is written.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import bisect
import json
import re
import struct
from pathlib import Path

IMAGE_BASE = 0x140000000

EXT2_OUT = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
EXT2_FUNCS = EXT2_OUT / "ida" / "funcs"
EXT3_DIR = _cfg.SCRATCH_DIR / "ext3_deep_closure"
EXT3_OUT = EXT3_DIR / "out"
EXT3_FUNCS = EXT3_OUT / "ida" / "funcs"
EXT3_WORK = EXT3_DIR / "work"
REPORTS = _cfg.REPORTS_DIR

FOURCC_MAP = EXT2_OUT / "fourcc_mem_map.json"
WIRE_JOIN = EXT2_OUT / "wire_join_79of79.json"
BIG3 = EXT2_OUT / "big3_semantics.json"
BIG3_ROWS = EXT2_OUT / "big3_field_rows.json"
ENUM_DIFF = Path(str(_cfg.FM27_ENUM_DIFF))

WIRE_V2_OUT = EXT3_OUT / "wire_closure_v2.json"
BIG3_V2_OUT = EXT3_OUT / "big3_deep_closure_v2.json"
EXTRA_L3_OUT = EXT3_OUT / "extra_tables_l3.json"
ENUMS_L3_OUT = REPORTS / "ext3_hard_enums_l3.json"
LEA_XREF_CACHE = EXT3_WORK / "lea_xrefs.json"


def cc_int(code: str) -> int:
    """big-endian 4CC -> int (the convention used by editor switch cases)."""
    b = code.encode("ascii")
    if len(b) != 4:
        raise ValueError(f"bad 4CC {code!r}")
    return struct.unpack(">I", b)[0]


class capstone_x86:
    """Lazy capstone loader (import cost + detail flags in one place)."""

    _inst = None

    @classmethod
    def inst(cls):
        if cls._inst is None:
            import capstone

            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            md.detail = True
            cls._inst = (md, capstone.x86)
        return cls._inst

    @classmethod
    def cs(cls):
        return cls.inst()[0]

    @classmethod
    def x86(cls):
        return cls.inst()[1]


def int_cc(v: int) -> str:
    return struct.pack(">I", v & 0xFFFFFFFF).decode("ascii", "replace")


class PEMap:
    """Read-only view of editor.exe: sections + exception ranges."""

    def __init__(self, pe_path: Path | None = None):
        import pefile

        self.path = Path(pe_path or _cfg.EDITOR_EXE)
        self.pe = pefile.PE(str(self.path), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.raw = self.pe.__data__
        self.sections = [(s.VirtualAddress, s.SizeOfRawData, s.PointerToRawData,
                          s.Name.decode("ascii", "replace").rstrip("\x00"))
                         for s in self.pe.sections]
        self._ranges = None

    def va2fo(self, va: int) -> int | None:
        rva = va - self.base
        for vs, sz, fo, _n in self.sections:
            if vs <= rva < vs + sz:
                off = fo + (rva - vs)
                if off < len(self.raw):
                    return off
        return None

    def section_of(self, va: int) -> str | None:
        rva = va - self.base
        for vs, sz, fo, n in self.sections:
            if vs <= rva < vs + sz:
                return n
        return None

    def read(self, va: int, n: int) -> bytes:
        fo = self.va2fo(va)
        if fo is None:
            return b""
        return self.raw[fo:fo + n]

    def unwind_ranges(self) -> list[tuple[int, int]]:
        """(start, end) function ranges from .pdata (RUNTIME_FUNCTION list)."""
        if self._ranges is not None:
            return self._ranges
        pd = None
        for d in self.pe.OPTIONAL_HEADER.DATA_DIRECTORY:
            if d.name == "IMAGE_DIRECTORY_ENTRY_EXCEPTION":
                pd = d
                break
        ranges: list[tuple[int, int]] = []
        if pd and pd.VirtualAddress:
            sec = None
            for s in self.pe.sections:
                if s.VirtualAddress <= pd.VirtualAddress < s.VirtualAddress + max(
                        s.Misc_VirtualSize, s.SizeOfRawData):
                    sec = s
                    break
            if sec is not None:
                fo = sec.PointerToRawData + (pd.VirtualAddress - sec.VirtualAddress)
                n = min(pd.Size, sec.SizeOfRawData - (fo - sec.PointerToRawData)) // 12
                raw = self.raw
                for i in range(n):
                    s0, e0, _u = struct.unpack_from("<III", raw, fo + i * 12)
                    if e0 > s0:
                        ranges.append((self.base + s0, self.base + e0))
        ranges.sort()
        self._ranges = ranges
        return ranges

    def owner_func(self, va: int) -> int | None:
        rs = self.unwind_ranges()
        i = bisect.bisect_right(rs, (va, 1 << 62)) - 1
        if i >= 0:
            s0, e0 = rs[i]
            if s0 <= va < e0:
                return s0
        return None

    # -- capstone ----------------------------------------------------------
    def _cs(self):
        return capstone_x86().cs()

    def disasm_window(self, va: int, before: int = 0x30, after: int = 0x20) -> list[dict]:
        """Disassemble around ``va`` with resync: try several start offsets so
        the decoder syncs onto the real instruction stream (a blindly chosen
        start can land mid-instruction and desync)."""
        cs = self._cs()
        best: list[dict] = []
        for back in (before, 24, 16, 12, 8, 5, 3, 2, 1):
            start = va - back
            code = self.read(start, back + after)
            if not code:
                continue
            insns = []
            clean = True
            for ins in cs.disasm(code, start):
                insns.append({"va": ins.address, "size": ins.size,
                              "mn": ins.mnemonic, "op": ins.op_str})
                if ins.address >= va + after:
                    break
            # require the stream to actually reach va
            if insns and insns[-1]["va"] >= va:
                # prefer runs without nonsense into unmapped space
                best = insns
                if any(i["va"] <= va < i["va"] + i["size"] for i in insns):
                    break
                if not best:
                    best = insns
        return best

    def imm_sites(self, values: set[int], sections: tuple[str, ...] = (".rodata", ".text", ".text1")) -> dict[int, list[int]]:
        """Sites whose *immediate* operand equals one of ``values``.

        FM27 editor.exe keeps its code in a section literally named
        ``.rodata`` (27 MB of executable code); ``.text`` does not exist.
        Phase 1: raw little-endian dword scan; phase 2: capstone confirmation
        windows so data-table dwords are not miscounted as immediates.
        """
        caps = capstone_x86()
        cs = caps.cs()
        CX = caps.x86()
        found: dict[int, list[int]] = {v: [] for v in values}
        checked: set[int] = set()
        for sec_name in sections:
            sec = next((s for s in self.sections if s[3] == sec_name), None)
            if sec is None:
                continue
            vs, sz, fo, _n = sec
            blob = self.raw[fo:fo + sz]
            for v in sorted(values):
                nd = struct.pack("<I", v)
                start = 0
                while True:
                    i = blob.find(nd, start)
                    if i < 0:
                        break
                    start = i + 1
                    site = self.base + vs + i
                    if site in checked:
                        continue
                    # confirm via disasm: try several window start offsets so
                    # the disassembler syncs onto the owning instruction
                    ok = False
                    for back in range(24, 0, -1):
                        lo = i - back
                        if lo < 0:
                            continue
                        va_lo = self.base + vs + lo
                        for ins in cs.disasm(blob[lo:i + 16], va_lo):
                            if ins.address > site:
                                break
                            if not (ins.address <= site < ins.address + ins.size):
                                continue
                            for op in ins.operands:
                                if op.type == CX.X86_OP_IMM and (op.imm & 0xFFFFFFFF) == v:
                                    ok = True
                                    break
                            if ok:
                                break
                        if ok:
                            break
                    if ok:
                        checked.add(site)
                        lst = found.setdefault(v, [])
                        if site not in lst:
                            lst.append(site)
        return {v: sorted(s) for v, s in found.items()}

    def build_lea_xrefs(self, cache: Path | None = None) -> dict[int, list[int]]:
        """rip-relative lea/mov target -> site VAs across executable sections."""
        cache = cache or LEA_XREF_CACHE
        if cache.is_file():
            try:
                d = json.loads(cache.read_text(encoding="utf-8"))
                return {int(k, 16): v for k, v in d.items()}
            except (ValueError, OSError):
                pass
        import capstone

        cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        cs.detail = True
        xref: dict[int, list[int]] = {}
        cap_x86 = capstone.x86
        for vs, sz, fo, name in self.sections:
            if name != ".rodata":  # FM27 editor.exe: all executable code here
                continue
            code = self.raw[fo:fo + sz]
            pos = 0
            n = len(code)
            while pos < n:
                got = False
                for ins in cs.disasm(code[pos:pos + (1 << 20)], self.base + vs + pos):
                    got = True
                    if ins.mnemonic in ("lea", "mov"):
                        for op in ins.operands:
                            if op.type == cap_x86.X86_OP_MEM and op.mem.base == cap_x86.X86_REG_RIP:
                                tgt = ins.address + ins.size + op.mem.disp
                                xref.setdefault(tgt, []).append(ins.address)
                                break
                    pos = ins.address - self.base - vs + ins.size
                if not got:  # invalid byte: skip and resume
                    pos += 1
        out = {hex(k): v for k, v in xref.items()}
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out), encoding="utf-8")
        return {int(k, 16): v for k, v in out.items()}



_RE_SUBCALL = re.compile(r"\b(?:sub|TaskRemove_|nullsub)_([0-9A-Fa-f]{8,9})\b")
_RE_THIS_OFF = re.compile(
    r"(?:\*?\s*\(*\s*(?:\w+\s*\*\s*)?\(?\s*\*?\s*\(?\s*[a-zA-Z_]\w*\s*\+"
    r"\s*(0x[0-9A-Fa-f]+|\d{2,})\s*\)?)")
_RE_OFF_PLAIN = re.compile(r"[+]\s*(0x[0-9A-Fa-f]{1,6}|\d{2,6})\b")
_RE_CASE = re.compile(r"case\s+(0x[0-9A-Fa-f]{8}|\d{9,10})\s*:")


class CCorpus:
    """All decompiled functions from several funcs/ directories."""

    def __init__(self, dirs: list[Path], pem: PEMap | None = None):
        self.dirs = [Path(d) for d in dirs]
        self.pem = pem or PEMap()
        self.text: dict[int, str] = {}
        for d in self.dirs:
            if not d.is_dir():
                continue
            for p in d.glob("*.c"):
                try:
                    va = int(p.stem, 16)
                except ValueError:
                    continue
                if va not in self.text:
                    try:
                        self.text[va] = p.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        pass
        self.starts = sorted(self.text)
        self._missing: set[int] = set()

    def has(self, start_va: int) -> bool:
        return start_va in self.text

    def get(self, start_va: int) -> str | None:
        return self.text.get(start_va)

    def owner_text(self, va: int) -> tuple[int, str] | None:
        start = self.pem.owner_func(va)
        if start is None:
            return None
        t = self.text.get(start)
        if t is None:
            self._missing.add(start)
            return None
        return start, t

    def missing_owners(self) -> list[int]:
        return sorted(self._missing)

    # -- static queries ----------------------------------------------------
    @staticmethod
    def line_of_offset(text: str, line_no: int) -> str:
        lines = text.split("\n")
        if 1 <= line_no <= len(lines):
            return lines[line_no - 1]
        return ""

    @staticmethod
    def body_window(text: str, line_no: int, span: int = 40) -> list[str]:
        lines = text.split("\n")
        lo = max(0, line_no - 1 - span // 2)
        hi = min(len(lines), line_no - 1 + span // 2 + 1)
        return lines[lo:hi]

    @staticmethod
    def case_const_lines(text: str, const: int, span: int = 14) -> list[str]:
        """Body lines of ``case <const>:`` (or ``== const`` guard) blocks."""
        lines = text.split("\n")
        out: list[str] = []
        for i, ln in enumerate(lines):
            m = re.search(r"case\s+(0x[0-9A-Fa-f]+|\d+)\s*:", ln)
            v = None
            if m:
                tok = m.group(1)
                v = int(tok, 16) if tok.lower().startswith("0x") else int(tok)
            if v is None and re.search(r"==\s*(0x[0-9A-Fa-f]+|\d{9,10})\b", ln):
                m2 = re.search(r"==\s*(0x[0-9A-Fa-f]+|\d{9,10})\b", ln)
                tok = m2.group(1)
                v = int(tok, 16) if tok.lower().startswith("0x") else int(tok)
            if v == const:
                out.extend(lines[i:min(len(lines), i + span)])
                out.append(f"/* ...@line {i + 1} */")
        return out

    @staticmethod
    def this_writes(text: str) -> list[dict]:
        """Candidate ``this + <off>`` accesses (store or call-argument lines)."""
        out = []
        for i, ln in enumerate(text.split("\n"), 1):
            if ("=" in ln or "(" in ln) and re.search(
                    r"\+\s*(0x[0-9A-Fa-f]{1,5}|\d{2,5})\s*[,)\]]", ln):
                for m in re.finditer(r"\+\s*(0x[0-9A-Fa-f]{1,5}|\d{2,5})\s*[,)\]]", ln):
                    tok = m.group(1)
                    off = int(tok, 16) if tok.lower().startswith("0x") else int(tok)
                    out.append({"line": i, "off": off, "text": ln.strip()[:160]})
        return out

    @staticmethod
    def callees(text: str) -> list[int]:
        vas, seen = [], set()
        for m in _RE_SUBCALL.finditer(text):
            va = int(m.group(1), 16)
            if IMAGE_BASE <= va < IMAGE_BASE + 0x4000000 and va not in seen:
                seen.add(va)
                vas.append(va)
        return vas

    @staticmethod
    def const4cc_sites(text: str) -> dict[int, int]:
        """first line where each ascii-4CC-looking 32-bit constant appears."""
        out: dict[int, int] = {}
        for i, ln in enumerate(text.split("\n"), 1):
            for m in re.finditer(r"\b(0x[0-9A-Fa-f]{8}|\d{9,10})\b", ln):
                tok = m.group(1)
                v = int(tok, 16) if tok.lower().startswith("0x") else int(tok)
                if 0x20202020 <= v <= 0x7E7E7E7E:
                    b = struct.pack(">I", v)
                    if all(32 <= c <= 126 for c in b):
                        out.setdefault(v, i)
        return out


# --------------------------------------------------------------------------- #
# verdict ledger helpers
# --------------------------------------------------------------------------- #
FINAL_BUCKETS = {
    "closed_mem_off",           # promoted: real persistent slot bound to 4CC
    "closed_child_table",       # promoted: child-table row binding
    "closed_subobj",            # promoted: sub-object path binding
    "confirmed_computed_or_ui", # chain stops at pure computation / UI write
    "delegated_empty",          # chain stops at empty/delegate-only handler
    "editor_ui_only",           # EDxx-family UI projection
    "internal_persisted_field", # wire-persisted, no editor 4CC (game-side)
    "negative_evidence",        # absence proven at listed VAs (enums)
}


def verdict(code: str, entity: str, bucket: str, evidence: dict) -> dict:
    assert bucket in FINAL_BUCKETS, bucket
    return {"code": code, "entity": entity, "final_bucket": bucket,
            "evidence": evidence}


def load_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p: Path, doc) -> Path:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    return p


def selftest_boilerplate(inputs: list[Path]) -> int:
    ok = True
    for p in inputs:
        if not Path(p).is_file():
            print(f"FAIL missing {p}")
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1
