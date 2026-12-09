import sys, struct, bisect, collections
sys.path.insert(0, r'<work-root>/tools/python')
from iced_x86 import Decoder, DecoderOptions, Mnemonic, OpKind, Register

EXE = r'<game-root>/FootballManager27Pre-GameEditor_0.9.58.0/editor.exe'
d = open(EXE, 'rb').read()
BASE = 0x140000000
SECS = [(0x1b23000, 0x1b22400, 0x4de000, 'udata')]


def fo(va):
    if va >= BASE:
        va -= BASE
    return 0x1b22400 + (va - 0x1b23000)


# scan region around 0x1414A0000 for the accessor template
S, E = 0x14149F000, 0x1414B0000
dec = Decoder(64, d[fo(S - BASE):fo(S - BASE) + (E - S)], ip=S, options=DecoderOptions.NO_INVALID_CHECK)
hits = []
prev = []
for ins in dec:
    if ins.ip > E:
        break
    prev.append((ins.ip, ins.instruction_string() if hasattr(ins, 'instruction_string') else ''))
    if ins.mnemonic == Mnemonic.MOVZX and ins.op_kind(1) == OpKind.MEMORY and ins.memory_size == 1 \
            and ins.memory_index != Register.NONE and ins.memory_base != Register.NONE:
        hits.append((ins.ip, ins.memory_displacement, ins.memory_base, ins.memory_index))
print('accessor hits', len(hits))
for h in hits:
    print(hex(h[0]), hex(h[1]), h[2], h[3])
