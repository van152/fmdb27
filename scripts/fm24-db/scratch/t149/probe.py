"""Throwaway disassembly probe for t149 (not a deliverable)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from t05_pe import PE  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p = PE()
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True


def dis(off, n=60, label=""):
    print(f"=== {label} off={off:#x} va={p.f2va(off):#x} sec={sec(off)}")
    for i in md.disasm(p.raw[off:off + n * 8], p.f2va(off)):
        print(f"{i.address:#x} {i.bytes.hex():<24} {i.mnemonic} {i.op_str}")


def sec(off):
    for s in p._secs:
        if s["raw"] <= off < s["raw"] + s["rawsize"]:
            return s["name"]
    return "?"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for a in sys.argv[1:]:
            dis(int(a, 16), 40, "arg")
