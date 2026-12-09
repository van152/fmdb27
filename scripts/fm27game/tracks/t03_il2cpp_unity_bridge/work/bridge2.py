import struct
from pathlib import Path
D = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat').read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i+1], V[i+2]) for i in range(2, 95, 3)]
SO, SS, _ = T[2]
def s(x):
    if not 0 <= x < SS: return ''
    e = D.find(b'\x00', SO+x, SO+SS)
    return D[SO+x:e].decode('utf8','?') if e > 0 else ''
TO, S = T[19][0], 76
N = T[19][2]
MO, MS, MC = T[5][0], T[5][1]//T[5][2], T[5][2]
FO, FS, FC = T[11][0], T[11][1]//T[11][2], T[11][2]
keys = ['MarshallingWrappers','GamePlugin','EventToPlugin','InteropChannels','InteropDataHandler',
        'GameUISkin','GameUISkinManager','SIStylesheetParser','FileSkinAssetLoader',
        'ConfinedSkinResolver','ReloadSkinEvent']
for r in range(N):
    o = TO + r*S
    nm = s(struct.unpack_from('<i', D, o)[0]); nsp = s(struct.unpack_from('<i', D, o+4)[0])
    if not any(k.lower() in (nm+' '+nsp).lower() for k in keys): continue
    mst = struct.unpack_from('<i', D, o+24)[0]; mc = struct.unpack_from('<H', D, o+52)[0]
    fst = struct.unpack_from('<i', D, o+20)[0]; fc = struct.unpack_from('<H', D, o+56)[0]
    print(f'=== {r}: {nsp}.{nm} m={mst}+{mc} f={fst}+{fc}')
    if 0 <= mst < MC and mc <= 200:
        end = min(mst+mc, MC)
        print('   M:', [s(struct.unpack_from('<i', D, MO+MS*i)[0]) for i in range(mst, end)])
    if 0 <= fst < FC and fc <= 60:
        end = min(fst+fc, FC)
        print('   F:', [s(struct.unpack_from('<i', D, FO+FS*i)[0]) for i in range(fst, end)])
