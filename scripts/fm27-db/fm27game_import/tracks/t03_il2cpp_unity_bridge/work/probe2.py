import struct, re
from collections import Counter
from pathlib import Path
D = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat').read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i+1], V[i+2]) for i in range(2, 95, 3)]
SO, SS, _ = T[2]

def s(off):
    if not 0 <= off < SS: return ''
    e = D.find(b'\x00', SO + off, SO + SS)
    if e < 0: e = SO + SS
    return D[SO+off:e].decode('utf8', '?')

# namespaces top
TO, TS, TC = T[19]; S = 76
ns = Counter(); names = []
for r in range(TC):
    o = TO + r*S
    name = s(struct.unpack_from('<i', D, o)[0])
    nsp = s(struct.unpack_from('<i', D, o+4)[0])
    ns[nsp] += 1
    names.append((nsp, name))
print('=== namespace TOP 40 ===')
for k, v in ns.most_common(40): print(f'{v:6d} {k}')
print()
print('=== interesting type names ===')
for pat in ['Plugin','Marshal','Native','Interop','Skin','Theme','Uxml','Uss','Style','Addressable','Localiz','Match','Bridge','Extern','Invoke']:
    hits = [f'{n}.{nm}' for n,nm in names if pat.lower() in nm.lower() or pat.lower() in n.lower()]
    print(f'--- {pat}: {len(hits)} ---')
    for h in hits[:18]: print('   ', h)
print()
print('=== images ===')
IO=T[20][0]
for r in range(T[20][2]):
    print(f'  {r:3d} {s(struct.unpack_from("<i",D,IO+r*36)[0])}')
print()
print('=== method names containing keywords ===')
MO=T[5][0]; MS=30
for r in range(T[5][2]):
    nm=s(struct.unpack_from('<i',D,MO+r*MS)[0])
    if any(k in nm.lower() for k in ['game_plugin','marshalling_init','marshalling_shutdown','plugin_build','invoke','dllimport']):
        print('  ',r,nm)
