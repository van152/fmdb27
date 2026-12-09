import struct
from pathlib import Path
P = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat')
D = P.read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i + 1], V[i + 2]) for i in range(2, 95, 3)]
SO, SS, SC = T[2]

# collect offsets of all strings ending k__BackingField
targets = set()
pos = SO
while True:
    p = D.find(b'k__BackingField', pos, SO + SS)
    if p < 0: break
    st = p
    while st > SO and D[st - 1] != 0: st -= 1
    targets.add(st - SO)
    pos = p + 1
print('backing field name count', len(targets))

# also all strings containing '>i__Field'
t2 = set()
pos = SO
while True:
    p = D.find(b'>i__Field', pos, SO + SS)
    if p < 0: break
    st = p
    while st > SO and D[st - 1] != 0: st -= 1
    t2.add(st - SO)
    pos = p + 1
print('generic field name count', len(t2))

allt = targets | t2
print('combined', len(allt))

for ti in range(0, 31):
    off, size, cnt = T[ti]
    stride = size // cnt if cnt else 0
    if not stride: continue
    n = min(cnt, 5000)
    for fp in range(0, stride - 3, 2):
        hit = 0; ex = []
        for r in range(n):
            x = struct.unpack_from('<I', D, off + stride*r + fp)[0]
            if x in allt:
                hit += 1
                if len(ex) < 4: ex.append(x)
        if hit > 10:
            print(f'T{ti} field@{fp} stride={stride} cnt={cnt}: hits={hit}/{n} ex={ex}')
