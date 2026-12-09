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
targets = [118263, 118264, 118265]
for bp in range(32, 52, 4):
    found = []
    for r in range(TC):
        o = TO + r*S
        st = struct.unpack_from('<i', D, o+bp)[0]
        mc = struct.unpack_from('<H', D, o+52)[0]
        if st >= 0:
            for t in targets:
                if st <= t < st + mc:
                    found.append((r, s(struct.unpack_from('<i',D,o)[0]), s(struct.unpack_from('<i',D,o+4)[0]), st, mc, t))
    print(f'byte {bp}: matches={len(found)}')
    for f in found[:8]: print('   ', f)

# brute force: for target method, check all int32 positions as start with count@52
print()
print('=== all-byte-position scan for methodStart ===')
for bp in range(0, 52, 2):
    matches = 0; ex = None
    for r in range(TC):
        o = TO + r*S
        st = struct.unpack_from('<i', D, o+bp)[0]
        mc = struct.unpack_from('<H', D, o+52)[0]
        if 0 <= st <= 118263 < st + mc:
            matches += 1
            ex = (s(struct.unpack_from('<i',D,o)[0]), st, mc)
    if matches: print(f'byte {bp}: {matches} matches ex={ex}')
