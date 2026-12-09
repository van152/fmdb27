import sys, struct, bisect, collections
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000, 'udata'),
        (0x1000, 0x400, 0x1b22000, 'rodata'),
        (0x2001000, 0x2000400, 0x34400, 'text1')]

pd = 0x3167600
F = []
for i in range(0xcb52c // 12):
    s, e, u = struct.unpack_from('<III', d, pd + i * 12)
    if s == 0:
        break
    F.append((BASE + s, BASE + e))
F.sort()


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz, nm in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    return None


# tiny functions: any byte memory access with displacement 8 and an index reg
res = []
for s, e in F:
    if e - s > 0x80:
        continue
    o = fo(s - BASE)
    if o is None:
        continue
    ins = list(Decoder(64, d[o:o + (e - s)], ip=s, options=DecoderOptions.NO_INVALID_CHECK))
    if not ins or ins[-1].mnemonic != Mnemonic.RET:
        continue
    for i in ins:
        if i.memory_size == 1 and i.memory_displacement == 8 and i.memory_index != Register.NONE:
            res.append((s, i.ip, i.mnemonic, i.memory_base, i.memory_index, i.op_kind(0) == OpKind.MEMORY))
            break
print('tiny funcs with [b+i+8] byte access:', len(res))
for r in res:
    print(f'fn={r[0]:#x} ip={r[1]:#x} {r[2]} base={r[3]} idx={r[4]} {"W" if r[5] else "R"}')
