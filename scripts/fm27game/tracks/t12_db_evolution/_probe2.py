import sys, struct
sys.path.insert(0, 'lib')
import db_evolution as db
from pathlib import Path

root = Path(r'<steam-lib>/steamapps/common/Football Manager 27/shared/data/database/db/')
MARK = bytes.fromhex('0005000000')
out = []
for v in ['2300', '2400', '2600', '2700']:
    raw = (root / v / f'{v}_fm/people_db.dat').read_bytes()
    head = db.inflate_head(raw, db.find_zstd(raw), 4_000_000)
    out.append(f'== {v} head={len(head)}')
    # walk: after each name_end, scan forward to find the next record marker
    pos = 0
    n = 0
    while pos + 17 <= len(head) and n < 6:
        pid, sid = struct.unpack_from('<II', head, pos)
        marker = head[pos + 8:pos + 13]
        nlen, = struct.unpack_from('<I', head, pos + 13)
        ne = pos + 17 + nlen
        if ne + 8 > len(head):
            break
        term = head[ne:ne + 8]
        # find next marker after ne
        nxt = head.find(MARK, ne + 1, ne + 64)
        out.append(f'  pos={pos} pid={pid} sid={sid} mark={marker.hex()} nlen={nlen} ne={ne} '
                   f'term8zero={term == b"\x00" * 8} zeros_after_name={len(term) - len(term.lstrip(b"\x00"))} '
                   f'nextmark_at={nxt} gap={nxt - ne if nxt > 0 else None} stride={nxt - pos if nxt > 0 else None} expect33={33 + nlen}')
        if nxt < 0:
            break
        pos = nxt - 2  # marker starts with 00 05; record begins 2 bytes before '05'? no: marker IS at rec+8
        # marker occupies rec+8..rec+13, so record start = nxt - 8
        pos = nxt - 8
        n += 1
Path('tracks/t12_db_evolution/out/_probe.txt').write_text('\n'.join(out))
print('\n'.join(out))
