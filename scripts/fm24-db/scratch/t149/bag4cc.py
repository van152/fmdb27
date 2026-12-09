"""Throwaway: classify 4CC bag get/set sites in big-endian 4CC convention (t149)."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from t05_pe import PE  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p = PE()
raw = p.raw
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

BAG = {
    0x834E50: "bag_get_prop",
    0x835380: "bag_set_prop",
    0x834DE0: "bag_has_prop",
    0x835E00: "bag_has_child",
    0x835850: "bag_get_prop",
    0x835230: "bag_insert",
    0x835040: "bag_set_into",
    0x835240: "bag_insert2",
}


def sites(key):
    """All `mov r32, imm32` sites whose imm equals the big-endian 4CC, plus the next call."""
    val = int.from_bytes(key.encode(), "big")
    pat = val.to_bytes(4, "little")
    out = []
    start = 0
    while True:
        i = raw.find(pat, start)
        if i < 0:
            break
        start = i + 1
        st = i - 1
        if st < 0:
            continue
        try:
            ins = next(md.disasm(raw[st:st + 10], p.f2va(st), count=1))
        except StopIteration:
            continue
        if not (ins.mnemonic == "mov" and len(ins.operands) == 2
                and ins.operands[1].type == 2 and ins.operands[1].imm == val):
            continue
        nxt_off = st + ins.size
        try:
            nxt = next(md.disasm(raw[nxt_off:nxt_off + 12], p.f2va(nxt_off), count=1))
        except StopIteration:
            continue
        tgt = p.va2f(nxt.operands[0].imm) if (nxt.mnemonic == "call" and nxt.operands[0].type == 2) else None
        out.append(dict(off=i, va=p.f2va(i), site=p.f2va(st), asm=f"{ins.mnemonic} {ins.op_str}",
                        next_asm=f"{nxt.mnemonic} {nxt.op_str}", callee=tgt,
                        role=BAG.get(tgt, "other") if tgt else "no-call"))
    return out


if __name__ == "__main__":
    for key in sys.argv[1:] or ["fles", "comp", "self", "colr", "dyow"]:
        res = sites(key)
        print(f"== {key} (imm {int.from_bytes(key.encode(),'big'):#x}) sites={len(res)}")
        print("   roles:", Counter(r["role"] for r in res).most_common())
        for r in res:
            if r["role"].startswith("bag"):
                print(f"   {r['va']:#x} {r['asm']:<22} -> {r['role']}")
