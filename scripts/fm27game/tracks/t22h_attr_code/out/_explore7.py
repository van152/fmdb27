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


hits = collections.defaultdict(list)
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        for k in range(ins.op_count):
            if ins.op_kind(k) != OpKind.MEMORY:
                continue
            if ins.memory_base == Register.NONE or ins.memory_index == Register.NONE:
                continue
            if ins.memory_index_scale != 1:
                continue
            if ins.memory_size not in (1, 2):
                continue
            disp = ins.memory_displacement
            if 0x10 <= disp <= 0x800:
                hits[f].append((ins.ip, disp, ins.memory_size, ins.mnemonic, k == 0,
                                ins.memory_base, ins.memory_index))
rows = sorted(hits.items(), key=lambda kv: -len(kv[1]))
print('funcs', len(rows))
for f, v in rows[:30]:
    print(hex(f[0]), len(v), [(hex(x[1]), x[2], str(x[3]), 'W' if x[4] else 'R') for x in v[:8]])
