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


info = collections.defaultdict(lambda: {'imm': collections.Counter(), 'rd8': [], 'wr8': []})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        if ins.mnemonic in (Mnemonic.CMP, Mnemonic.ADD, Mnemonic.SUB, Mnemonic.MOV):
            for k in range(ins.op_count):
                kk = ins.op_kind(k)
                if kk in (OpKind.IMMEDIATE32, OpKind.IMMEDIATE8):
                    st['imm'][ins.immediate32 if kk == OpKind.IMMEDIATE32 else ins.immediate8] += 1
        if ins.memory_size == 1 and ins.memory_base != Register.NONE and ins.memory_index != Register.NONE \
                and ins.memory_displacement == 8:
            (st['wr8'] if ins.op_kind(0) == OpKind.MEMORY else st['rd8']).append(ins.ip)

want = [f for f, st in info.items() if (st['imm'][0x44] or st['imm'][0x45]) and (st['rd8'] or st['wr8'])]
print('candidates', len(want))
for f in sorted(want, key=lambda x: -(len(info[x]['rd8']) + len(info[x]['wr8'])))[:20]:
    st = info[f]
    print(hex(f[0]), f[1] - f[0], 'rd8', len(st['rd8']), 'wr8', len(st['wr8']),
          'imm0F', st['imm'][0x0F], 'imm44', st['imm'][0x44], 'imm45', st['imm'][0x45],
          [hex(x) for x in (st['rd8'] + st['wr8'])[:5]])
