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
FE = {x[0]: x[1] for x in F}


def fnof(a):
    i = bisect.bisect_right(FS, a) - 1
    if i < 0:
        return None
    s, e = F[i]
    return (s, e) if s <= a < e else None


# find "attribute getter"-like: movzx r32, byte [base+index+disp]
cands = collections.defaultdict(list)
size = collections.Counter()
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        size[f] += 1
        if ins.mnemonic != Mnemonic.MOVZX:
            continue
        if ins.op_kind(1) != OpKind.MEMORY:
            continue
        if ins.memory_size != 1:
            continue
        if ins.memory_base == Register.NONE or ins.memory_index == Register.NONE:
            continue
        if ins.memory_index_scale != 1:
            continue
        cands[f].append((ins.ip, ins.memory_displacement, ins.memory_base, ins.memory_index))

rows = []
for f, v in cands.items():
    if len(v) > 3 or size[f] > 90:
        continue
    for ip, disp, b, i in v:
        if 0x08 <= disp <= 0x800:
            rows.append((size[f], f, ip, disp, b, i))
rows.sort()
print(len(rows))
for r in rows[:60]:
    print(f'nsz={r[0]:3d} fn={r[1][0]:#x} ip={r[2]:#x} disp={r[3]:#x} base={r[4]} idx={r[5]}')
