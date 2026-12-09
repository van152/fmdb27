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


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz, nm in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    return None


fmt = Formatter(FormatterSyntax.INTEL)
hits = []
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        if ins.mnemonic != Mnemonic.MOV:
            continue
        if ins.op0_kind != OpKind.REGISTER or ins.op1_kind != OpKind.IMMEDIATE32:
            continue
        if ins.immediate32 != 0x45:
            continue
        if ins.op0_register not in (Register.ECX, Register.EDX, Register.R8D, Register.EAX, Register.ESI,
                                    Register.EDI, Register.R9D):
            continue
        f = fnof(ins.ip)
        if not f:
            continue
        o = fo(ins.ip - BASE)
        dec2 = Decoder(64, d[o - 0x20:o + 0x40], ip=ins.ip - 0x20, options=DecoderOptions.NO_INVALID_CHECK)
        ctx = [f'{i.ip:012X} {fmt.format(i)}' for i in dec2]
        hits.append((ins.ip, f[0], f[1] - f[0], ctx))
print('mov reg,45h sites:', len(hits))
for ip, fn, sz, ctx in hits:
    print(f'--- {ip:#x} in fn {fn:#x} sz={sz}')
    for c in ctx:
        mark = '  <<<' if int(c[:12], 16) == ip else ''
        print('   ', c, mark)
