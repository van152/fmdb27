import sys, struct
sys.path.insert(0, 'lib')
import db_evolution as db
from pathlib import Path

root = Path(r'<steam-lib>/steamapps/common/Football Manager 27/shared/data/database/db/')
MARK = bytes.fromhex('0005000000')
out = []
for v in ['2300', '2700']:
    raw = (root / v / f'{v}_fm/people_db.dat').read_bytes()
    p = db.inflate_head(raw, db.find_zstd(raw), 4_000_000)
    out.append(f'== {v}')
    pos = 0
    for i in range(4):
        pid, sid = struct.unpack_from('<II', p, pos)
        marker = p[pos + 8:pos + 13]
        nlen, = struct.unpack_from('<I', p, pos + 13)
        ne = pos + 17 + nlen
        out.append(f' rec{i} pos={pos} pid={pid} sid={sid} mark={marker.hex()} nlen={nlen} ne={ne}')
        out.append(f'   bytes ne..ne+24: {p[ne:ne+24].hex(" ")}')
        out.append(f'   term[ne:ne+8] allzero={p[ne:ne+8]==b"\x00"*8}  tail[ne+20:ne+23]={p[ne+20:ne+23].hex()}')
        nxt = p.find(MARK, ne, ne + 64)
        out.append(f'   next marker at {nxt} -> next rec start {nxt-8}, stride {nxt-8-pos}, 36+nlen={36+nlen}')
        pos = nxt - 8
Path('tracks/t12_db_evolution/out/_probe.txt').write_text('\n'.join(out))
print('\n'.join(out))
