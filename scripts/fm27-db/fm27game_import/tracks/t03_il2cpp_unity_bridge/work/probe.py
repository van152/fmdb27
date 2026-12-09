import struct, re
from pathlib import Path
P = Path(r'<steam-lib>/steamapps/common/Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat')
D = P.read_bytes()
V = struct.unpack_from('<95i', D, 0)
T = [(V[i], V[i + 1], V[i + 2]) for i in range(2, 95, 3)]
SO, SS, SC = T[2]

def sidx(off):
    if off < 0 or off >= SS: return None
    e = D.find(b'\x00', SO + off, SO + SS)
    if e < 0: e = SO + SS
    raw = D[SO + off:e]
    try:
        s = raw.decode('utf-8')
        return s if s and all((c.isalnum() or c in '_.<>`+-' or ord(c)>127) for c in s[:40]) else None
    except UnicodeDecodeError:
        return None

# 1) T0 -> which blob?
print('=== T0 literal indices probe ===')
lo, ls, lc = T[0]
for blob_i in [1, 8, 24]:
    bo, bs, bc = T[blob_i]
    hits = 0; samples = []
    for i in range(min(200, lc)):
        x = struct.unpack_from('<I', D, lo + 4*i)[0]
        if x < bs:
            e = D.find(b'\x00', bo + x, bo + bs)
            if e < 0: continue
            raw = D[bo+x:e]
            if raw and all(32 <= c < 127 for c in raw):
                hits += 1
                if len(samples) < 5: samples.append((i,x,raw[:40]))
    print(f'blob T{blob_i}: valid={hits}/200 samples={samples}')

# 2) For each table, find 4-byte aligned field positions that look like string offsets
print()
print('=== string-offset field scan ===')
for ti in range(0, 31):
    off, size, cnt = T[ti]
    stride = size // cnt if cnt else 0
    if not stride: continue
    n = min(cnt, 400)
    results = []
    for fp in range(0, stride - 3, 2):
        good = 0; tot = 0; ex = []
        for r in range(n):
            x = struct.unpack_from('<I', D, off + stride*r + fp)[0]
            s = sidx(x)
            tot += 1
            if s:
                good += 1
                if len(ex) < 3: ex.append(s[:30])
        if good > n * 0.5:
            results.append((fp, good, tot, ex))
    if results:
        print(f'T{ti} stride={stride} cnt={cnt}: {results}')

# 3) field name candidates: look for k__BackingField offsets
print()
print('=== backing fields in T2 ===')
bo = 0
pat = b'k__BackingField'
pos = SO
cnt = 0
offs = []
while True:
    p = D.find(pat, pos, SO+SS)
    if p < 0: break
    st = p
    while st > SO and D[st-1] != 0: st -= 1
    offs.append(st - SO)
    cnt += 1
    pos = p + 1
print('count', cnt, 'first offsets', offs[:10], 'names', [D[SO+x:D.find(b"\0",SO+x,SO+SS)].decode('utf8','?') for x in offs[:6]])
