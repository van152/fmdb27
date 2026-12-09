"""Throwaway: check whether file-API IAT addresses are ever materialised in a closure (t149)."""
import bisect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scratch" / "t149"))
from callgraph import closure, p  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p.pe.parse_data_directories(directories=[1, 3])
RS = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in p.pe.DIRECTORY_ENTRY_EXCEPTION)
ST = [a for a, _ in RS]
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

FILE_API = {
    "fopen", "_wfopen", "_wfsopen", "_wfopen_s", "freopen_s", "fread", "fwrite",
    "fclose", "fseek", "_fseeki64", "ftell", "CreateFileW", "GetFileSizeEx",
    "SetFilePointer", "FindFirstFileW", "FindFirstFileExW", "FindNextFileW",
    "CopyFileW", "MoveFileW", "DeleteFileW", "_open", "_wopen", "_close",
    "_fstat64", "_stat64", "WriteFile", "ReadFile",
}
IAT = {}
ALLIAT = {}
for e in p.pe.DIRECTORY_ENTRY_IMPORT:
    for i in e.imports:
        if not i.name:
            continue
        n = i.name.decode()
        ALLIAT[i.address] = n
        if n in FILE_API:
            IAT[i.address] = n
print(f"file-API IAT slots in image: {len(IAT)} of {len(ALLIAT)} imported slots total")
print(f"IAT VA range: {min(ALLIAT):#x} .. {max(ALLIAT):#x}")


def scan(root, label):
    seen, edges, io, why = closure(root)
    mat = []
    iatload = []
    for va in sorted(seen):
        r = va - p.base
        i = bisect.bisect_right(ST, r) - 1
        if i < 0 or r >= RS[i][1]:
            continue
        lo, hi = p.r2f(RS[i][0]), p.r2f(RS[i][1])
        for ins in md.disasm(p.raw[lo:hi], va):
            # materialise IAT slot address (lea/mov reg, [rip+x] resolving into IAT range)
            for o in ins.operands:
                if o.type == 3 and ins.reg_name(o.mem.base) == "rip":
                    t = ins.address + ins.size + o.mem.disp
                    if t in ALLIAT:
                        iatload.append((hex(ins.address), ins.mnemonic, ALLIAT[t]))
                if o.type == 2 and o.imm in IAT:
                    mat.append((hex(ins.address), ins.mnemonic, ins.op_str, IAT[o.imm]))
    print(f"[{label}] root={root:#x} nodes={len(seen)} {why}")
    print(f"   imm-materialised file-API addresses: {len(mat)}")
    for m in mat[:10]:
        print("     ", m)
    print(f"   IAT-slot references (all imports, memory operands): {len(iatload)}")
    names = sorted({n for _, _, n in iatload})
    print(f"   distinct imports referenced: {names}")
    return seen, mat, iatload


if __name__ == "__main__":
    for root, label in ((0x1400911F0, "EDfx producer"), (0x140B03380, "calendar day query"),
                        (0x140028B50, "4CC dispatcher"), (0x1410404C0, "NATION slot19 reader")):
        scan(root, label)
        print()
