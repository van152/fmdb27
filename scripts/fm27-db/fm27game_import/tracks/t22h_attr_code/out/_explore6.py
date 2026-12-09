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


# collect (func, base_reg) -> list of (ip, disp, size, mnemonic, is_write)
acc = collections.defaultdict(list)
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY and ins.memory_base != Register.NONE:
                acc[(f, ins.memory_base)].append(
                    (ins.ip, ins.memory_displacement, ins.memory_size, ins.mnemonic, k == 0))

runs = []
for (f, base), lst in acc.items():
    lst.sort(key=lambda x: x[1])
    # find maximal runs of consecutive disp with size 1 or 2
    i = 0
    while i < len(lst):
        j = i
        while j + 1 < len(lst) and lst[j + 1][1] == lst[j][1] + 1 and lst[j][2] == lst[j + 1][2]:
            j += 1
        if j - i + 1 >= 12:
            runs.append((j - i + 1, f, base, lst[i][1], lst[i][2], lst[i][3]))
        i = j + 1
runs.sort(reverse=True)
for r in runs[:25]:
    print(r[0], hex(r[1][0]), 'base', r[2], 'start', hex(r[3]), 'size', r[4], r[5])
