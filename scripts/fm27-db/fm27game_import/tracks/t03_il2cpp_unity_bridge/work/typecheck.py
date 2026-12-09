import struct
from pathlib import Path
D = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat').read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i+1], V[i+2]) for i in range(2, 95, 3)]
TO, TS, TC = T[19]
STRIDE = 76
N = TC
known = {381:'events', 29135:'properties', 143695:'methods', 21340:'fields',
         2906:'paramDefault', 6112:'methodRef', 137768:'genericCont', 91932:'genericParam',
         4566:'attribute', 6995:'fieldRef', 6854:'?', 259071:'vtable', 24301:'interfaceOff',
         3125:'?', 984:'?', 1011:'?', 40532:'?', 6935:'?'}
print('table counts:', [(i, T[i][2]) for i in range(31)])
print()
# for each u16 position in 40..74 find sums
for bp in range(0, 76, 2):
    s = sum(struct.unpack_from('<H', D, TO + r*STRIDE + bp)[0] for r in range(N))
    mx = max(struct.unpack_from('<H', D, TO + r*STRIDE + bp)[0] for r in range(N))
    tag = known.get(s, '')
    if s in known or (s > 100 and mx < 20000):
        print(f'byte {bp:2d}: sum={s:10d} max={mx:6d} {tag}')
