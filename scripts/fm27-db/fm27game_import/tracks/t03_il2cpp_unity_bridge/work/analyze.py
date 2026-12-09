import struct, sys
from pathlib import Path
P = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat')
D = P.read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i + 1], V[i + 2]) for i in range(2, 95, 3)]

def sidx(off):
    """Resolve string byte-offset in table T2."""
    so, ss, sc = T[2]
    if off < 0 or off >= ss:
        return None
    e = D.find(b'\x00', so + off, so + ss)
    if e < 0:
        e = so + ss
    raw = D[so + off:e]
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return repr(raw)

def dump_table(ti, n=3):
    off, size, cnt = T[ti]
    stride = size // cnt if cnt else 0
    print(f'--- T{ti} off={off} size={size} cnt={cnt} stride={stride} ---')
    for r in range(n):
        b = D[off + stride * r: off + stride * (r + 1)]
        ints = struct.unpack_from(f'<{stride // 4}i', b, 0) if stride % 4 == 0 else ()
        shorts = struct.unpack_from(f'<{stride // 2}H', b, 0) if stride % 2 == 0 else ()
        s_ints = [sidx(x) for x in ints]
        print(f' rec{r} hex={b.hex()}')
        print(f'   ints={ints}')
        print(f'   str ={s_ints}')
        print(f'   shorts={shorts}')

for ti in [19, 20, 21, 5, 7, 3, 4, 6, 9, 10, 11, 14, 22, 23, 25, 27, 30]:
    dump_table(ti)
    print()
