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


FLOAT = {Mnemonic.CVTSI2SS, Mnemonic.CVTSI2SD, Mnemonic.MULSS, Mnemonic.ADDSS,
         Mnemonic.FILD, Mnemonic.FMUL, Mnemonic.FADD, Mnemonic.MULSD, Mnemonic.ADDSD}
info = collections.defaultdict(lambda: {'flt': [], 'bidx': [], 'n': 0})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        st['n'] += 1
        if ins.mnemonic in FLOAT:
            st['flt'].append(ins.ip)
        if ins.memory_size == 1 and ins.memory_base != Register.NONE and ins.memory_index != Register.NONE \
                and ins.memory_index_scale == 1:
            st['bidx'].append((ins.ip, ins.memory_displacement))

rows = [(len(st['flt']), len(st['bidx']), f, st) for f, st in info.items()
        if st['flt'] and len(st['bidx']) >= 3 and st['n'] < 6000]
rows.sort(key=lambda r: -(r[0] + r[1]))
print('cands', len(rows))
for nf, nb, f, st in rows[:20]:
    print(f'flt={nf:3d} bidx={nb:3d} fn={f[0]:#x} sz={f[1]-f[0]} first_flt={st["flt"][0]:#x} bidx={[hex(x[0]) for x in st["bidx"][:4]]}')
