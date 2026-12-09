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


info = collections.defaultdict(lambda: {'i45': [], 'i0f': [], 'zero': [], 'n': 0})
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        f = fnof(ins.ip)
        if f is None:
            continue
        st = info[f]
        st['n'] += 1
        if ins.mnemonic in (Mnemonic.CMP, Mnemonic.MOV, Mnemonic.ADD, Mnemonic.SUB, Mnemonic.LEA):
            for k in range(ins.op_count):
                kk = ins.op_kind(k)
                if kk in (OpKind.IMMEDIATE32, OpKind.IMMEDIATE8):
                    v = ins.immediate32 if kk == OpKind.IMMEDIATE32 else ins.immediate8
                    if v == 0x45:
                        st['i45'].append(ins.ip)
                    if v == 0x0F:
                        st['i0f'].append(ins.ip)
        if ins.memory_size == 1 and ins.memory_base != Register.NONE and ins.memory_index != Register.NONE \
                and ins.memory_index_scale == 1 and ins.memory_displacement == 0:
            st['zero'].append(ins.ip)

rows = [(f, st) for f, st in info.items() if st['i45'] and st['zero']]
print('cmp/mov 0x45 + byte[b+i] funcs:', len(rows))
for f, st in sorted(rows, key=lambda r: -len(r[1]['zero']))[:15]:
    print(f'fn={f[0]:#x} sz={f[1]-f[0]} zero={len(st["zero"])} i45={[hex(x) for x in st["i45"]][:3]} i0f={[hex(x) for x in st["i0f"]][:2]} first_zero={hex(st["zero"][0])}')
