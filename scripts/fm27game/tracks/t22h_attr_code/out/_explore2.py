import sys, struct, bisect, collections
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000, 'udata'),
        (0x1000, 0x400, 0x1b22000, 'rodata')]


def fo(va):
    if va >= BASE:
        va -= BASE
    for sva, soff, ssz, nm in SECS:
        if sva <= va < sva + ssz:
            return soff + va - sva
    raise ValueError(hex(va))


def cstr(va, n=64):
    o = fo(va)
    return d[o:o + n].split(b'\x00')[0].decode('latin1')


S, E = 0x14103DCF0, 0x141052001
R8S = {Register.AL, Register.CL, Register.DL, Register.BL, Register.AH, Register.CH,
       Register.DH, Register.BH, Register.SPL, Register.BPL, Register.SIL, Register.DIL,
       Register.R8L, Register.R9L, Register.R10L, Register.R11L, Register.R12L, Register.R13L,
       Register.R14L, Register.R15L}
dec = Decoder(64, d[fo(S - BASE):fo(S - BASE) + (E - S)], ip=S, options=DecoderOptions.NO_INVALID_CHECK)
cur = None
pairs = []
recs = []
for ins in dec:
    if ins.is_ip_rel_memory_operand:
        t = ins.ip_rel_memory_address
        if 0x141d00000 <= t < 0x141d80000:
            cur = (ins.ip, t, cstr(t))
            continue
    if ins.mnemonic in (Mnemonic.MOV,) and ins.op1_kind == OpKind.IMMEDIATE8 and \
            ins.op0_kind == OpKind.REGISTER and ins.op0_register in R8S:
        if cur:
            pairs.append((cur[2], ins.immediate8, cur[0], ins.ip, cur[1]))
            cur = None
print('pairs', len(pairs))
seen = {}
for nm, v, a, b, t in pairs:
    seen.setdefault(nm, []).append((v, b))
for nm in sorted(seen):
    print(f'{nm!r:55s} {seen[nm]}')
