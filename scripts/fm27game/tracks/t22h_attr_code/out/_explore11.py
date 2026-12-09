import sys, struct, bisect, collections
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register, Formatter, FormatterSyntax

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


# per function: record cmp imm 200 and presence of byte array index access
info = collections.defaultdict(lambda: {'c200': [], 'bidx': [], 'n': 0})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        st['n'] += 1
        if ins.mnemonic in (Mnemonic.CMP, Mnemonic.MOV, Mnemonic.ADD, Mnemonic.SUB, Mnemonic.IMUL, Mnemonic.LEA):
            for k in range(ins.op_count):
                if ins.op_kind(k) in (OpKind.IMMEDIATE32, OpKind.IMMEDIATE8):
                    v = ins.immediate32 if ins.op_kind(k) == OpKind.IMMEDIATE32 else ins.immediate8
                    if v == 200:
                        st['c200'].append(ins.ip)
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY and ins.memory_size == 1 \
                    and ins.memory_index != Register.NONE and ins.memory_base != Register.NONE:
                st['bidx'].append((ins.ip, ins.memory_displacement))

both = [(f, st) for f, st in info.items() if st['c200'] and len(st['bidx']) >= 4]
print('funcs with cmp200 AND >=4 byte-indexed accesses:', len(both))
for f, st in sorted(both, key=lambda x: -len(x[1]['bidx']))[:20]:
    print(hex(f[0]), 'size', f[1] - f[0], 'c200', [hex(x) for x in st['c200']][:4],
          'bidx', len(st['bidx']))
print()
only200 = [(f, st) for f, st in info.items() if st['c200']]
print('funcs with imm 200:', len(only200))
