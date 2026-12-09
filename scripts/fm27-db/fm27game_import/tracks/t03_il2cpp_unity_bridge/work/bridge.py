import struct
from pathlib import Path
D = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat').read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i+1], V[i+2]) for i in range(2, 95, 3)]
SO, SS, _ = T[2]
def s(x):
    if not 0 <= x < SS: return ''
    e = D.find(b'\x00', SO+x, SO+SS)
    return D[SO+x:e].decode('utf8','?') if e>0 else ''
TO, TS, TC = T[19]; S = 76
MO, MS, MC = T[5]
FO, FS, FC = T[11]
# types of interest
keys = ['MarshallingWrappers','GamePlugin','EventToPlugin','InteropChannels','InteropDataHandler','GameUISkin','GameUISkinManager','SIStylesheetParser','FileSkinAssetLoader','ConfinedSkinResolver','ReloadSkinEvent']
for r in range(TC):
    o = TO + r*S
    nm = s(struct.unpack_from('<i',D,o)[0]); nsp = s(struct.unpack_from('<i',D,o+4)[0])
    if not any(k.lower() in (nm+' '+nsp).lower() for k in keys): continue
    mst = struct.unpack_from('<i',D,o+24)[0]; mc = struct.unpack_from('<H',D,o+52)[0]
    fst = struct.unpack_from('<i',D,o+32)[0]; fc = struct.unpack_from('<H',D,o+56)[0]
    pst = struct.unpack_from('<i',D,o+44)[0]; pc = struct.unpack_from('<H',D,o+54)[0]
    print(f'=== TYPE {r}: {nsp}.{nm}  methods={mst}..{mst+mc-1}({mc}) fields={fst}..{fst+fc-1}({fc}) propStart={pst}({pc})')
    if 0 <= mst < MC and mc < 200:
        ms = [s(struct.unpack_from('<i',D,MO+MS*i)[0]) for i in range(mst, min(mst+mc, MC))]
        print('   methods:', ms)
    if 0 <= fst < FC and fc < 60:
        fs = [s(struct.unpack_from('<i',D,FO+FS*i)[0]) for i in range(fst, min(fst+fc, FC))]
        print('   fields:', fs)
