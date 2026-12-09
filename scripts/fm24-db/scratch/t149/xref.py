"""Throwaway: absolute-VA and rel32-call xref scan for t149 (not a deliverable)."""
import bisect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from t05_pe import PE  # noqa: E402
import pefile  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p = PE()
p.pe.parse_data_directories(directories=[3])
RS = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in p.pe.DIRECTORY_ENTRY_EXCEPTION)
ST = [a for a, _ in RS]
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True


def ext(off):
    r = p.f2r(off)
    if r is None:
        return None
    i = bisect.bisect_right(ST, r) - 1
    if i >= 0 and r < RS[i][1]:
        return (p.r2f(RS[i][0]), p.r2f(RS[i][1]))
    return None


def absrefs(va):
    """All locations holding the absolute 8-byte VA."""
    pat = va.to_bytes(8, "little")
    return [m.start() for m in re.finditer(b"(?=" + re.escape(pat) + b")", p.raw)]


def callrefs(va):
    """All E8-relative call sites whose target is exactly va (validated by extent decode)."""
    trva = va - p.base
    hits = []
    for m in re.finditer(b"\xe8", p.raw):
        o = m.start()
        if o + 5 > len(p.raw):
            continue
        rel = int.from_bytes(p.raw[o + 1:o + 5], "little", signed=True)
        rva = p.f2r(o)
        if rva is None:
            continue
        if rva + 5 + rel != trva:
            continue
        e = ext(o)
        if not e:
            continue
        # validate: decode the extent linearly and confirm an instruction starts at o and calls va
        ok = False
        for i in md.disasm(p.raw[e[0]:e[1]], p.f2va(e[0])):
            if i.address == p.f2va(o) + p.base - p.base:
                pass
            if i.address == va - 0 and False:
                pass
        # simpler exact check: decode forward from o, must be call va
        try:
            i = next(md.disasm(p.raw[o:o + 8], p.f2va(o), count=1))
        except StopIteration:
            continue
        if i.mnemonic == "call" and i.operands[0].type == 2 and i.operands[0].imm == va:
            ok = True
        if ok:
            hits.append((o, e))
    return hits


def who(va, label=""):
    print(f"--- {label} {va:#x}")
    for o in absrefs(va):
        e = ext(o)
        print(f"    ABS {o:#x} va={p.f2va(o):#x} sec={sec(o)} fn={hex(e[0]) if e else None}")
    for o, e in callrefs(va):
        print(f"    CALL {o:#x} va={p.f2va(o):#x} in fn={e[0]:#x}")


def sec(off):
    for s in p._secs:
        if s["raw"] <= off < s["raw"] + s["rawsize"]:
            return s["name"]
    return "?"


if __name__ == "__main__":
    for a in sys.argv[1:]:
        who(int(a, 16))
