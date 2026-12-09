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


LIM = {0x33, 0x36, 0x2F, 0x45, 0x37, 0x34, 0x35}
info = collections.defaultdict(lambda: {'lim': [], 'bidx': [], 'n': 0, 'run': collections.defaultdict(list)})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        st['n'] += 1
        if ins.mnemonic == Mnemonic.CMP or ins.mnemonic == Mnemonic.MOV:
            for k in range(ins.op_count):
                kk = ins.op_kind(k)
                if kk in (OpKind.IMMEDIATE32, OpKind.IMMEDIATE8):
                    v = ins.immediate32 if kk == OpKind.IMMEDIATE32 else ins.immediate8
                    if v in LIM:
                        st['lim'].append((ins.ip, v))
        if ins.memory_size == 1 and ins.memory_base != Register.NONE and ins.memory_index != Register.NONE \
                and ins.memory_index_scale == 1:
            st['bidx'].append((ins.ip, ins.memory_displacement, ins.memory_base, ins.memory_index,
                               ins.op_kind(0) == OpKind.MEMORY))
        # sequential byte fields
        if ins.memory_size == 1 and ins.memory_base != Register.NONE and ins.memory_index == Register.NONE:
            st['run'][ins.memory_base].append((ins.memory_displacement, ins.ip))

rows = []
for f, st in info.items():
    best = 0
    brange = None
    for b, lst in st['run'].items():
        lst.sort()
        i = 0
        while i < len(lst):
            j = i
            while j + 1 < len(lst) and lst[j + 1][0] == lst[j][0] + 1:
                j += 1
            if j - i + 1 > best:
                best = j - i + 1
                brange = (lst[i][0], lst[j][0], b)
            i = j + 1
    if best >= 25 and st['lim']:
        rows.append((best, len(st['bidx']), f, brange, sorted(set(v for _, v in st['lim'])), st['n']))
rows.sort(reverse=True)
print('cands', len(rows))
for r in rows[:20]:
    print(f'run={r[0]:3d} bidx={r[1]:3d} fn={r[2][0]:#x} range={r[3][0]:#x}..{r[3][1]:#x} base={r[3][2]} lim={[hex(x) for x in r[4]]} sz={r[5]}')
