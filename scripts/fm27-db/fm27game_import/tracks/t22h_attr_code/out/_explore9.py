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
FS = [x[0] for x in F]


def fnof(a):
    i = bisect.bisect_right(FS, a) - 1
    if i < 0:
        return None
    s, e = F[i]
    return (s, e) if s <= a < e else None


# find instructions: movzx r32, byte [reg + reg + disp]  (byte getter pattern)
res = []
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        if ins.mnemonic not in (Mnemonic.MOVZX, Mnemonic.MOV, Mnemonic.MOVSX):
            continue
        k = None
        for j in range(ins.op_count):
            if ins.op_kind(j) == OpKind.MEMORY:
                k = j
        if k is None:
            continue
        if ins.memory_size != 1 or ins.memory_index == Register.NONE or ins.memory_base == Register.NONE:
            continue
        f = fnof(ins.ip)
        if not f:
            continue
        res.append((ins.memory_displacement, ins.ip, f[0], f[1] - f[0], k == 0))
print('total byte [b+i+disp] instrs', len(res))
c = collections.Counter(r[0] for r in res)
print('distinct disp', len(c))
# histogram of dense ranges in 0x10..0x400
dense = [(k, v) for k, v in c.items() if 0x10 <= k <= 0x400]
dense.sort()
print(' '.join(f'{k:#x}:{v}' for k, v in dense))
