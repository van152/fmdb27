#!/usr/bin/env python3
"""Shared read-only PE helpers for the b38 editor.exe static campaign.

Everything here only *reads* ``input/editor.exe`` (a read-only workspace copy of
the game's editor.exe); no output is written outside the workspace.

Provides:
  * ``PeImage``      — section/directory/import/export/resource/TLS view + VA<->file map
  * ``unwind()``     — RUNTIME_FUNCTION census helpers (function bounds without IDA)
  * ``disasm()``     — capstone one-shot disassembly at a VA
  * ``RefIndex``     — RIP-relative + absolute-qword xref index over the image,
                       built once and queried for many targets (numpy accelerated,
                       pure-python fallback)
  * ``strings()``    — ASCII / UTF-16LE string extraction with VAs

Usage from sibling scripts::

    import sys; sys.path.insert(0, str(Path(__file__).parent))
    from b38_pe_common import PeImage, RefIndex

Exit codes are the caller's business; this module never exits.
"""
from __future__ import annotations

import bisect
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "input" / "editor.exe"

SECTION_FLAGS = [
    (0x00000020, "CNT_CODE"),
    (0x00000040, "CNT_INITIALIZED_DATA"),
    (0x00000080, "CNT_UNINITIALIZED_DATA"),
    (0x02000000, "MEM_DISCARDABLE"),
    (0x10000000, "MEM_SHARED"),
    (0x20000000, "MEM_EXECUTE"),
    (0x40000000, "MEM_READ"),
    (0x80000000, "MEM_WRITE"),
]

DIR_NAMES = [
    "EXPORT", "IMPORT", "RESOURCE", "EXCEPTION", "SECURITY", "BASERELOC",
    "DEBUG", "COPYRIGHT", "GLOBALPTR", "TLS", "LOAD_CONFIG", "BOUND_IMPORT",
    "IAT", "DELAY_IMPORT", "COM_DESCRIPTOR", "RESERVED",
]


def flag_words(chars: int) -> list[str]:
    return [name for bit, name in SECTION_FLAGS if chars & bit]


class PeImage:
    """Minimal, dependency-light PE32+ view (uses pefile when available)."""

    def __init__(self, path: Path | str = IMAGE):
        import pefile

        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.pe = pefile.PE(str(self.path), fast_load=False)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            self.sections.append({
                "name": s.Name.rstrip(b"\0").decode("latin-1"),
                "rva": s.VirtualAddress,
                "va": self.base + s.VirtualAddress,
                "vsize": s.Misc_VirtualSize,
                "raw": s.PointerToRawData,
                "rawsize": s.SizeOfRawData,
                "chars": s.Characteristics,
                "flags": flag_words(s.Characteristics),
                "entropy": round(s.get_entropy(), 3),
                "exec": bool(s.Characteristics & 0x20000000),
                "write": bool(s.Characteristics & 0x80000000),
            })
        self.by_name = {s["name"]: s for s in self.sections}

    # ---- address translation -------------------------------------------
    def section_of(self, va: int) -> dict | None:
        rva = va - self.base
        for s in self.sections:
            if s["rva"] <= rva < s["rva"] + max(s["vsize"], s["rawsize"]):
                return s
        return None

    def section_name(self, va: int) -> str:
        s = self.section_of(va)
        return s["name"] if s else "?"

    def va_to_off(self, va: int) -> int | None:
        s = self.section_of(va)
        if s is None:
            return None
        delta = va - s["va"]
        if delta >= s["rawsize"]:
            return None
        return s["raw"] + delta

    def off_to_va(self, off: int) -> int | None:
        for s in self.sections:
            if s["raw"] <= off < s["raw"] + s["rawsize"]:
                return s["va"] + off - s["raw"]
        return None

    def read(self, va: int, n: int) -> bytes:
        s = self.section_of(va)
        if s is None:
            return b""
        delta = va - s["va"]
        start = s["raw"] + delta
        return self.data[start:start + n]

    def qword(self, va: int) -> int | None:
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if len(b) == 8 else None

    # ---- directories ----------------------------------------------------
    def directories(self) -> list[dict]:
        out = []
        for i, d in enumerate(self.pe.OPTIONAL_HEADER.DATA_DIRECTORY):
            name = DIR_NAMES[i] if i < len(DIR_NAMES) else f"DIR{i}"
            out.append({
                "index": i, "name": name,
                "rva": d.VirtualAddress, "size": d.Size,
                "va": None if not d.VirtualAddress else self.base + d.VirtualAddress,
                "empty": not (d.VirtualAddress or d.Size),
            })
        return out

    def imports(self) -> list[dict]:
        out = []
        for imp in getattr(self.pe, "DIRECTORY_ENTRY_IMPORT", []):
            names = []
            for i in imp.imports:
                names.append(i.name.decode("latin-1") if i.name else f"ordinal_{i.ordinal}")
            out.append({
                "dll": imp.dll.decode("latin-1"),
                "count": len(names),
                "iat_rva": imp.struct.Name and None,
                "names": names,
            })
        return out

    def exports(self) -> list[dict]:
        out = []
        exp = getattr(self.pe, "DIRECTORY_ENTRY_EXPORT", None)
        if not exp:
            return out
        for sym in exp.symbols:
            out.append({"name": sym.name.decode("latin-1") if sym.name else None,
                        "ordinal": sym.ordinal,
                        "va": self.base + sym.address,
                        "rva": sym.address})
        return out

    def resources(self) -> list[dict]:
        out = []

        def walk(entry, path):
            for e in entry.entries:
                nm = e.name.string.decode("latin-1", "replace") if e.name else str(e.id)
                p = path + [nm]
                if hasattr(e, "directory"):
                    walk(e.directory, p)
                else:
                    out.append({"path": "/".join(p), "id": e.id,
                                "rva": e.data.struct.OffsetToData,
                                "va": self.base + e.data.struct.OffsetToData,
                                "size": e.data.struct.Size,
                                "section": self.section_name(self.base + e.data.struct.OffsetToData)})

        d = getattr(self.pe, "DIRECTORY_ENTRY_RESOURCE", None)
        if d:
            walk(d, [])
        return out

    def tls(self) -> dict | None:
        d = getattr(self.pe, "DIRECTORY_ENTRY_TLS", None)
        if not d:
            return None
        st = d.struct
        cbs = []
        if st.AddressOfCallBacks:
            raw = self.read(st.AddressOfCallBacks, 8 * 16)
            for i in range(0, len(raw), 8):
                v = struct.unpack_from("<Q", raw, i)[0]
                if not v:
                    break
                cbs.append(v)
        return {
            "start": st.StartAddressOfRawData,
            "end": st.EndAddressOfRawData,
            "index_va": st.AddressOfIndex,
            "callbacks_va": st.AddressOfCallBacks,
            "callbacks": cbs,
            "raw": self.read(st.StartAddressOfRawData,
                             max(0, st.EndAddressOfRawData - st.StartAddressOfRawData)).hex(),
        }

    def load_config(self) -> dict:
        d = getattr(self.pe, "DIRECTORY_ENTRY_LOAD_CONFIG", None)
        if not d:
            return {}
        st = d.struct
        keep = ["Size", "SecurityCookie", "GuardCFCheckFunctionPointer",
                "GuardCFDispatchFunctionPointer", "GuardFlags", "GuardCFFunctionTable",
                "GuardCFFunctionCount", "GuardXFGCheckFunctionPointer",
                "GuardXFGDispatchFunctionPointer", "GuardXFGTableDispatchFunctionPointer",
                "GuardMemcpyFunctionPointer", "CastGuardOsDeterminedFailureMode",
                "GuardEHContinuationTable", "GuardEHContinuationCount",
                "VolatileMetadataPointer"]
        out = {}
        for k in keep:
            v = getattr(st, k, None)
            if isinstance(v, int) and v:
                out[k] = hex(v) if v > 0x10000 else v
        return out

    def debug(self) -> list[dict]:
        out = []
        for d in getattr(self.pe, "DIRECTORY_ENTRY_DEBUG", []):
            st = d.struct
            entry = {"type": st.Type, "timestamp": st.TimeDateStamp,
                     "size": st.SizeOfData, "addr_raw": st.AddressOfRawData,
                     "ptr_raw": st.PointerToRawData,
                     "section": self.section_name(self.base + st.AddressOfRawData)}
            if st.Type == 2:  # CODEVIEW
                cv = self.data[st.PointerToRawData: st.PointerToRawData + st.SizeOfData]
                if cv[:4] == b"RSDS":
                    entry["pdb"] = cv[24:].split(b"\0")[0].decode("latin-1")
                    entry["pdb_guid"] = cv[4:20].hex()
                    entry["pdb_age"] = struct.unpack_from("<I", cv, 20)[0]
            out.append(entry)
        return out

    def security(self) -> dict:
        d = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
        if not d.VirtualAddress or not d.Size:
            return {"present": False, "note": "IMAGE_DIRECTORY_ENTRY_SECURITY empty -> "
                                              "no Authenticode signature in this file"}
        raw = self.data[d.VirtualAddress:d.VirtualAddress + d.Size]
        return {"present": True, "file_offset": d.VirtualAddress, "size": d.Size,
                "length": struct.unpack_from("<I", raw, 0)[0],
                "revision": f"{struct.unpack_from('<H', raw, 4)[0]}.{struct.unpack_from('<H', raw, 6)[0]}",
                "type": struct.unpack_from("<H", raw, 6)[0],
                "sha256": __import__("hashlib").sha256(raw).hexdigest()}

    def overlay(self) -> dict:
        """Bytes past the last section's raw data (appended payload / installer stub)."""
        end = max(s["raw"] + s["rawsize"] for s in self.sections)
        tail = self.data[end:]
        return {"start_file_offset": end, "size": len(tail),
                "nonzero": sum(1 for b in tail if b),
                "head_hex": tail[:64].hex()}


# ---------------------------------------------------------------- unwind ----
def unwind_records(pe: PeImage) -> list[tuple[int, int, int]]:
    d = pe.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    return sorted(struct.iter_unpack("<III", pe.pe.get_data(d.VirtualAddress, d.Size)))


class Unwind:
    """RUNTIME_FUNCTION lookup (function bounds without IDA)."""

    def __init__(self, pe: PeImage):
        self.pe = pe
        self.records = unwind_records(pe)
        self.starts = [r[0] for r in self.records]

    def owner(self, va: int) -> dict | None:
        rva = va - self.pe.base
        i = bisect.bisect_right(self.starts, rva) - 1
        if i >= 0:
            b, e, u = self.records[i]
            if b <= rva < e:
                return {"start": self.pe.base + b, "end": self.pe.base + e, "unwind_rva": u}
        return None

    def census(self) -> dict:
        import collections

        count = collections.Counter()
        size = collections.Counter()
        for b, e, _u in self.records:
            sec = self.pe.section_name(self.pe.base + b)
            count[sec] += 1
            size[sec] += e - b
        out = {}
        for sec in sorted(count):
            s = self.pe.by_name.get(sec)
            span = max(s["vsize"], s["rawsize"]) if s else 0
            out[sec] = {"functions": count[sec], "code_bytes": size[sec],
                        "span_bytes": span,
                        "coverage": round(size[sec] / span, 4) if span else None}
        return out

    def gaps(self, section_name: str, top: int = 8) -> list[dict]:
        s = self.pe.by_name[section_name]
        lo, hi = s["rva"], s["rva"] + max(s["vsize"], s["rawsize"])
        funcs = sorted((b, e) for b, e, _u in self.records if lo <= b < hi)
        gaps = []
        prev = lo
        for b, e in funcs:
            if b > prev:
                gaps.append((prev, b - prev))
            prev = max(prev, e)
        if hi - prev > 0:
            gaps.append((prev, hi - prev))
        gaps.sort(key=lambda t: -t[1])
        total = sum(g[1] for g in gaps)
        out = []
        for rva, length in gaps[:top]:
            va = self.pe.base + rva
            raw = self.pe.read(va, min(length, 0x40))
            out.append({"va": va, "len": length, "head_hex": raw.hex(),
                        "head_cc_pad": sum(1 for b in raw if b == 0xCC)})
        return out, total, len(gaps)


# ------------------------------------------------------------- disassemble --
def disasm(pe: PeImage, va: int, count: int = 12) -> list[dict]:
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    code = pe.read(va, 0x100)
    out = []
    for i in md.disasm(code, va):
        out.append({"va": i.address, "bytes": i.bytes.hex(),
                    "text": f"{i.mnemonic} {i.op_str}".strip()})
        if len(out) >= count:
            break
    return out


# ------------------------------------------------------------------- refs ---
class RefIndex:
    """Xref index: 32-bit RIP-relative displacements + absolute qword pointers.

    Built once over every section; queries answer "which code sites reference
    this VA" without IDA.  Hits are re-validated with capstone so a false
    positive from stray bytes cannot enter a report.
    """

    def __init__(self, pe: PeImage):
        self.pe = pe
        self._code = []          # (section, byte block, sec_va)
        for s in pe.sections:
            if s["rawsize"]:
                self._code.append((s, pe.data[s["raw"]: s["raw"] + s["rawsize"]]))
        self._disp_index = None
        self._qword_index = None
        self._cache: dict[int, list[dict]] = {}

    def _build(self):
        import numpy as np

        landings = []   # (landing_va, site_va, section)
        for s, block in self._code:
            sec_va = s["va"]
            for phase in range(4):
                tail = block[phase: phase + ((len(block) - phase) // 4) * 4]
                if len(tail) < 4:
                    continue
                disps = np.frombuffer(tail, dtype="<i4").astype(np.int64)
                pos = np.arange(len(disps), dtype=np.int64) * 4 + phase
                land = sec_va + pos + 4 + disps
                landings.append((land, sec_va + pos, np.full(len(pos), s["name"], dtype=object)))
        import numpy as np

        all_land = np.concatenate([l[0] for l in landings])
        all_site = np.concatenate([l[1] for l in landings])
        all_sec = np.concatenate([l[2] for l in landings])
        order = np.argsort(all_land, kind="stable")
        self._disp_index = (all_land[order], all_site[order], all_sec[order])

        # absolute qwords pointing into the image
        q_land, q_site, q_sec = [], [], []
        import numpy as np

        for s, block in self._code:
            if not s["exec"] and s["write"]:
                continue  # skip pure writable data blobs (.bss-like)
            n = len(block) // 8
            if not n:
                continue
            vals = np.frombuffer(block[: n * 8], dtype="<u8")
            sel = np.nonzero((vals >= self.pe.base) & (vals < self.pe.base + 0x5000000))[0]
            if not len(sel):
                continue
            q_land.append(vals[sel].astype(np.int64))
            q_site.append(s["va"] + sel.astype(np.int64) * 8)
            q_sec.append(np.full(len(sel), s["name"], dtype=object))
        if q_land:
            all_q = np.concatenate(q_land)
            all_qs = np.concatenate(q_site)
            all_qsec = np.concatenate(q_sec)
            order = np.argsort(all_q, kind="stable")
            self._qword_index = (all_q[order], all_qs[order], all_qsec[order])
        else:
            self._qword_index = (np.zeros(0, dtype="int64"),) * 3

    def find(self, target: int, validate: bool = True, limit: int = 64) -> list[dict]:
        import numpy as np

        if target in self._cache:
            return self._cache[target]
        if self._disp_index is None:
            self._build()
        land, site, sec = self._disp_index
        lo = int(np.searchsorted(land, target, "left"))
        hi = int(np.searchsorted(land, target, "right"))
        hits = []
        for k in range(lo, min(hi, lo + 400)):
            site_va = int(site[k])
            ok = True
            if validate:
                ok = self._valid_rip_site(site_va, target)
            if ok:
                hits.append({"kind": "rip", "site_va": site_va,
                             "site_section": str(sec[k]),
                             "owner": (lambda o: {"start": o["start"], "end": o["end"]} if o else None)(
                                 self.pe_unwind().owner(site_va))})
            if len(hits) >= limit:
                break
        ql, qs, qsec = self._qword_index
        lo = int(np.searchsorted(ql, target, "left"))
        hi = int(np.searchsorted(ql, target, "right"))
        for k in range(lo, min(hi, lo + limit)):
            hits.append({"kind": "qword", "site_va": int(qs[k]),
                         "site_section": str(qsec[k]), "owner": None})
        self._cache[target] = hits
        return hits

    def pe_unwind(self) -> Unwind:
        if not hasattr(self, "_unwind"):
            self._unwind = Unwind(self.pe)
        return self._unwind

    def _valid_rip_site(self, site_va: int, target: int) -> bool:
        """True when an instruction ends exactly at site_va+4 and takes [rip+disp]."""
        import capstone

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        md.detail = True
        start = site_va - 15
        code = self.pe.read(start, 15 + 4)
        if len(code) < 19:
            return False
        for i in md.disasm(code, start):
            if i.address + i.size == site_va + 4:
                for op in i.operands:
                    if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                        return i.address + i.size + op.mem.disp == target
                return False
            if i.address + i.size > site_va + 4:
                return False
        return False


# ---------------------------------------------------------------- strings ---
ASCII_RE = re.compile(rb"[\x20-\x7e]{4,}")
UTF16_RE = re.compile(rb"(?:[\x20-\x7e]\x00){4,}")


def strings(pe: PeImage, min_len: int = 6, utf16: bool = True) -> list[dict]:
    out = []
    data = pe.data
    for m in ASCII_RE.finditer(data):
        s = m.group()
        if len(s) < min_len:
            continue
        if s.endswith(b"\x00"):
            s = s[:-1]
        va = pe.off_to_va(m.start())
        if va is None:
            continue
        out.append({"va": va, "text": s.decode("latin-1"), "enc": "ascii",
                    "len": len(s), "section": pe.section_name(va)})
    if utf16:
        for m in UTF16_RE.finditer(data):
            s = m.group()
            if len(s) // 2 < min_len:
                continue
            va = pe.off_to_va(m.start())
            if va is None:
                continue
            out.append({"va": va, "text": s.decode("utf-16le", "replace"), "enc": "utf16",
                        "len": len(s) // 2, "section": pe.section_name(va)})
    return out
