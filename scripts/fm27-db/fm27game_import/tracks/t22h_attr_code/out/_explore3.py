import sys, struct, bisect, collections
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register, Formatter, FormatterSyntax

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000, 'udata'),
        (0x1000, 0x400, 0x1b22000, 'rodata'),
        (0x2001000, 0x2000400, 0x34400, 'text1')]


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz, nm in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    raise ValueError(hex(va))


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


stats = collections.defaultdict(lambda: {'bidx': [], 'c45': 0, 'c200': 0, 'n': 0, 'imms': collections.Counter()})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = stats[f]
        st['n'] += 1
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY:
                if ins.memory_index != Register.NONE and ins.memory_size == 1:
                    st['bidx'].append((ins.ip, ins.memory_displacement, ins.memory_index,
                                       ins.memory_base, ins.mnemonic == Mnemonic.MOV and
                                       ins.op0_kind == OpKind.MEMORY))
                if ins.memory_displacement in (0x2C, 0x2D, 0x33, 0x34, 0x35, 0x36) and ins.memory_size == 1:
                    st['imms'][('byte@', ins.memory_displacement)] += 1
            if ins.op_kind(k) == OpKind.IMMEDIATE8:
                v = ins.immediate8
                if v in (0x44, 0x45, 0x46, 0xC8):
                    st['c45'] += 1
                    st['imms'][v] += 1

# candidates: byte-indexed ops with disp >= 0x40 grouped
rows = []
for f, st in stats.items():
    if len(st['bidx']) < 6:
        continue
    disps = sorted(set(x[1] for x in st['bidx']))
    # look for dense consecutive disp sequences
    if len(disps) >= 8:
        rows.append((len(disps), f, st['n'], disps[:24], dict(st['imms'])))
rows.sort(reverse=True)
for r in rows[:30]:
    print(r[0], hex(r[1][0]), 'ins', r[2], [hex(x) for x in r[3]], r[4])
