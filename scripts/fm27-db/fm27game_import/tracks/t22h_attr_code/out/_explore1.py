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


# functions from .pdata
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


# pass: collect per-function info
attrstr = set()
# build string table of the attr region
def cstr(va, n=64):
    o = fo(va)
    return d[o:o + n].split(b'\x00')[0].decode('latin1')

# 1. functions referencing attribute strings (region 0x1D4125C..0x1D415A2)
strhits = collections.defaultdict(set)
byteidx = collections.defaultdict(list)   # movzx byte [base+index]
consts = collections.defaultdict(set)
for sva, soff, ssz, nm in SECS:
    dec = Decoder(64, d[soff:soff + ssz], ip=BASE + sva, options=DecoderOptions.NO_INVALID_CHECK)
    for ins in dec:
        if ins.is_ip_rel_memory_operand:
            t = ins.ip_rel_memory_address - BASE
            if 0x1D4125C <= t <= 0x1D415A2:
                f = fnof(ins.ip)
                if f:
                    strhits[f].add(cstr(t))
        f = fnof(ins.ip)
        if f is None:
            continue
        # byte indexed memory operand  [base + index*1 + disp]
        for k in range(ins.op_count):
            if ins.op_kind(k) == OpKind.MEMORY:
                if ins.memory_index != Register.NONE and ins.memory_index_scale == 1:
                    if ins.memory_size == 1:
                        byteidx[f].append((ins.ip, ins.memory_base, ins.memory_index,
                                           ins.memory_displacement))
        if ins.mnemonic in (Mnemonic.CMP, Mnemonic.MOV, Mnemonic.ADD, Mnemonic.SUB, Mnemonic.LEA):
            for k in range(ins.op_count):
                if ins.op_kind(k) == OpKind.IMMEDIATE32:
                    v = ins.immediate32
                    if v in (0x36, 0x37, 0x45, 0x44, 0x35, 0xC8, 0x64, 0x33, 0x34):
                        consts[f].add(v)

print('funcs w/ attr strings', len(strhits))
cand = []
for f, ss in strhits.items():
    if len(ss) >= 3:
        cand.append((len(ss), f, sorted(ss)))
cand.sort(reverse=True)
for n, f, ss in cand[:20]:
    print(n, hex(f[0]), hex(f[1]), len(byteidx.get(f, [])), sorted(consts.get(f, set())), ss[:6])

print('--- functions with many byte-indexed reads')
top = sorted(byteidx.items(), key=lambda kv: -len(kv[1]))[:25]
for f, v in top:
    print(hex(f[0]), hex(f[1]), len(v), len(strhits.get(f, ())), sorted(consts.get(f, set()))[:6])
