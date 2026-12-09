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


# tiny getter template: len<=0x60, ends with ret, contains exactly one
# movzx e?x, byte ptr [r?x + r?x + disp]
res = []
for s, e in F:
    if e - s > 0x60:
        continue
    o = fo(s - BASE)
    if o is None:
        continue
    dec = Decoder(64, d[o:o + (e - s)], ip=s, options=DecoderOptions.NO_INVALID_CHECK)
    ins = list(dec)
    if not ins:
        continue
    last = ins[-1]
    if last.mnemonic != Mnemonic.RET:
        continue
    got = None
    for i in ins:
        if i.mnemonic == Mnemonic.MOVZX and i.op_kind(1) == OpKind.MEMORY and i.memory_size == 1 \
                and i.memory_index != Register.NONE and i.memory_base != Register.NONE:
            got = (i.ip, i.memory_displacement, i.memory_base, i.memory_index)
    if got:
        res.append((got[1], s, got[0], got[2], got[3]))
res.sort()
print('getters', len(res))
c = collections.Counter(r[0] for r in res)
print('disp range', hex(res[0][0]), hex(res[-1][0]))
for r in res:
    if 0x40 <= r[0] <= 0xa0:
        print(f'disp={r[0]:#04x} fn={r[1]:#x} ip={r[2]:#x}')
