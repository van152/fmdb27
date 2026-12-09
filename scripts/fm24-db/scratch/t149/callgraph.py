"""Throwaway: bounded direct call-graph closure from a root (t149 probe)."""
import bisect
import json
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from t05_pe import PE  # noqa: E402
from capstone import Cs, CS_ARCH_X86, CS_MODE_64  # noqa: E402

p = PE()
p.pe.parse_data_directories(directories=[1, 3])
RS = sorted((e.struct.BeginAddress, e.struct.EndAddress) for e in p.pe.DIRECTORY_ENTRY_EXCEPTION)
ST = [a for a, _ in RS]
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

IO = {}
for e in p.pe.DIRECTORY_ENTRY_IMPORT:
    for i in e.imports:
        if i.name and i.name.decode() in (
            "fopen", "_wfopen", "_wfsopen", "_wfopen_s", "freopen_s", "fread", "fwrite",
            "fclose", "fseek", "_fseeki64", "ftell", "CreateFileW", "GetFileSizeEx",
            "SetFilePointer", "FindFirstFileW", "FindFirstFileExW", "FindNextFileW",
            "CopyFileW", "MoveFileW", "DeleteFileW", "_open", "_wopen", "_close",
            "_fstat64", "_stat64", "WriteFile"):
            IO.setdefault(i.address, []).append(i.name.decode())
IOVAS = set(IO)


def extent_of_rva(rva):
    i = bisect.bisect_right(ST, rva) - 1
    if i >= 0 and rva < RS[i][1]:
        return RS[i][0], RS[i][1]
    return None


def funcs_calling(va, cache={}):
    """Direct-call targets inside the function containing va."""
    rva = va - p.base
    e = extent_of_rva(rva)
    if not e:
        return None, []
    if e in cache:
        return e, cache[e]
    lo, hi = p.r2f(e[0]), p.r2f(e[1])
    tgt = []
    for i in md.disasm(p.raw[lo:hi], p.f2va(lo)):
        if i.mnemonic == "call" and i.operands[0].type == 2:
            tgt.append(i.operands[0].imm)
    cache[e] = tgt
    return e, tgt


def closure(root_va, maxnodes=4000):
    seen = set()
    todo = deque([(root_va, 0)])
    edges = []
    io_hits = []
    while todo:
        va, d = todo.popleft()
        if va in seen:
            continue
        seen.add(va)
        if va in IOVAS:
            io_hits.append(va)
            continue
        if len(seen) > maxnodes:
            return seen, edges, io_hits, "capped"
        e, tgt = funcs_calling(va)
        if e is None:
            continue
        for t in tgt:
            edges.append((va, t))
            if t in IOVAS:
                io_hits.append(t)
            elif t not in seen:
                todo.append((t, d + 1))
    return seen, edges, io_hits, "complete"


if __name__ == "__main__":
    root = int(sys.argv[1], 16) + p.base if int(sys.argv[1], 16) < p.base else int(sys.argv[1], 16)
    seen, edges, io, why = closure(root)
    print(f"root={root:#x} nodes={len(seen)} edges={len(edges)} status={why}")
    print("io reachable:", [(hex(v), IO[v]) for v in sorted(set(io))])
    # which nodes call io
    for a, b in edges:
        if b in IOVAS:
            print("  ", hex(a), "->", hex(b), IO[b])
