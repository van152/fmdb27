import sys, struct, bisect
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register, Formatter, FormatterSyntax

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000), (0x1000, 0x400, 0x1b22000),
        (0x2001000, 0x2000400, 0x34400)]

pd = 0x3167600
F = []
for i in range(0xcb52c // 12):
    s, e, u = struct.unpack_from('<III', d, pd + i * 12)
    if s == 0:
        break
    F.append((BASE + s, BASE + e))
F.sort()


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    return None


f = Formatter(FormatterSyntax.INTEL)
for s, e in F:
    if not (0x1414A1000 <= s <= 0x1414B0000):
        continue
    if e - s > 0x90:
        continue
    o = fo(s - BASE)
    ins = list(Decoder(64, d[o:o + (e - s)], ip=s, options=DecoderOptions.NO_INVALID_CHECK))
    disp = None
    tail = ''
    for i in ins:
        if i.mnemonic in (Mnemonic.JMP,) and i.op_count and i.op_kind(0) == OpKind.MEMORY:
            tail = f.format(i)
        if i.memory_size == 1 and i.memory_index == Register.NONE and i.memory_displacement > 0x20:
            disp = (i.memory_displacement, i.ip)
    if disp:
        print(f'fn={s:#x} sz={e-s:#04x} disp={disp[0]:#06x} ip={disp[1]:#x} tail={tail}')
