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


# For every function: does it contain a cmp with 0x44/0x45/0x46 AND byte indexed access?
idx = collections.defaultdict(list)
bounds = collections.defaultdict(set)
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        if ins.mnemonic == Mnemonic.CMP:
            for k in range(ins.op_count):
                if ins.op_kind(k) == OpKind.IMMEDIATE32:
                    v = ins.immediate32
                    if v in (0x44, 0x45, 0x46, 0x51, 0x33, 0x34, 0x35, 0x54, 0x55):
                        bounds[f].add((ins.ip, v))
                if ins.op_kind(k) == OpKind.IMMEDIATE8:
                    v = ins.immediate8
                    if v in (0x44, 0x45, 0x46, 0x51, 0x33, 0x34, 0x35, 0x54, 0x55):
                        bounds[f].add((ins.ip, v))
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY:
                if ins.memory_index != Register.NONE and ins.memory_size == 1:
                    idx[f].append((ins.ip, ins.memory_displacement))

rows = []
for f, b in bounds.items():
    if f in idx and len(idx[f]) >= 3:
        disps = sorted(set(x[1] for x in idx[f]))
        rows.append((len(idx[f]), f, sorted(b)[:4], disps))
rows.sort(key=lambda r: -len([x for x in r[3] if 0x10 <= x < 0x300]))
for n, f, b, disps in rows[:25]:
    print(n, hex(f[0]), hex(f[1]), [hex(x[0]) + ':' + hex(x[1]) for x in b],
          [hex(x) for x in disps if 0x10 <= x < 0x300][:12])
