"""Throwaway: scan editor.exe for 4CC immediate operands (not a deliverable)."""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from t05_pe import PE  # noqa: E402
import pefile  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p = PE()
p.pe.parse_data_directories(directories=[3])
RS = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in p.pe.DIRECTORY_ENTRY_EXCEPTION)
STARTS = [a for a, _ in RS]

import bisect


def extent(off):
    r = p.f2r(off)
    if r is None:
        return None
    i = bisect.bisect_right(STARTS, r) - 1
    if i >= 0 and r < RS[i][1]:
        return (p.r2f(RS[i][0]), p.r2f(RS[i][1]))
    return None


# opcode prefixes that take a 32-bit immediate
IMM32_OPS = {
    0xB8: "mov_r32", 0xB9: "mov_r32", 0xBA: "mov_r32", 0xBB: "mov_r32",
    0xBC: "mov_r32", 0xBD: "mov_r32", 0xBE: "mov_r32", 0xBF: "mov_r32",
    0x3D: "cmp_eax", 0x68: "push",
}


def scan(keys):
    out = defaultdict(list)
    targets = {k: int.from_bytes(k.encode(), "big") for k in keys}
    for k, val in targets.items():
        pat = val.to_bytes(4, "little")
        for m in re.finditer(b"(?=" + re.escape(pat) + b")", p.raw):
            q = m.start()
            kind = None
            for back in (1, 2, 3):
                if q - back < 0:
                    break
                pre = p.raw[q - back:q]
                b = pre[-1]
                if back == 1 and b in IMM32_OPS:
                    kind = IMM32_OPS[b]
                    break
                if back == 1 and b == 0x81:
                    kind = "grp1_imm32"
                    break
                if back == 1 and b == 0xC7:
                    kind = "mov_rm32"
                    break
                if back == 2 and pre[0] == 0x41 and (0xB8 <= pre[1] <= 0xBF):
                    kind = "mov_r32_ext"
                    break
                if back == 2 and pre[0] == 0x81 and (0xF8 <= pre[1] <= 0xFF):
                    kind = "grp1_imm32_reg"
                    break
            if kind:
                out[k].append(dict(off=q, va=p.f2va(q), kind=kind, pre=p.raw[q - 4:q].hex(),
                                   ext=extent(q)))
    return out


if __name__ == "__main__":
    keys = sys.argv[1:] or ["EDfx", "EDsc", "fles", "comp", "AXML", "Tchl"]
    res = scan(keys)
    for k in keys:
        hits = res[k]
        print(f"== {k}: {len(hits)}")
        for h in hits:
            e = h["ext"]
            print(f"   {h['off']:#x} va={h['va']:#x} {h['kind']:<16} pre={h['pre']} ext={[hex(x) for x in e] if e else None}")
