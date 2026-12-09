import sys, struct
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Formatter, FormatterSyntax

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000), (0x1000, 0x400, 0x1b22000),
        (0x2001000, 0x2000400, 0x34400)]


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    raise ValueError(hex(va))


f = Formatter(FormatterSyntax.INTEL)
for S, E in [(0x140CAEDC0, 0x140CAEEA0)]:
    dec = Decoder(64, d[fo(S - BASE):fo(S - BASE) + (E - S)], ip=S, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        b = d[fo(ins.ip - BASE):fo(ins.ip - BASE) + ins.len]
        print(f'{ins.ip:012X}  {b.hex():24s} {f.format(ins)}')
