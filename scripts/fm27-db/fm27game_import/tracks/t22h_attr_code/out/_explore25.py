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


info = collections.defaultdict(lambda: {'imm': collections.Counter(), 'sites': collections.defaultdict(list)})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        for k in range(ins.op_count):
            kk = ins.op_kind(k)
            if kk in (OpKind.IMMEDIATE32, OpKind.IMMEDIATE8):
                v = ins.immediate32 if kk == OpKind.IMMEDIATE32 else ins.immediate8
                st['imm'][v] += 1
                st['sites'][v].append(ins.ip)
# need both 0x0F-bound and 0x44/0x45 bound
rows = []
for f, st in info.items():
    im = st['imm']
    if im[0x0F] and (im[0x44] or im[0x45] or im[0x43]):
        rows.append((f, im[0x0F], im[0x44], im[0x45], im[0x43]))
print('funcs with 0x0F and (0x43/0x44/0x45):', len(rows))
for f, a, b, c, e in sorted(rows, key=lambda r: r[0][1] - r[0][0])[:20]:
    print(f'fn={f[0]:#x} sz={f[1]-f[0]} n0F={a} n44={b} n45={c} n43={e}')
