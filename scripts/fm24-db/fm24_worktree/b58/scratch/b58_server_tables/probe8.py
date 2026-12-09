import sys, struct
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db')
def load(p):
    data, layout = dbdat._read_archive(p)
    def get(name):
        e = next(x for x in layout['entries'] if x['path'].endswith('/'+name))
        return dbdat._decompress_entry(data, layout['data_base'], e)
    return get
gs = load(DB/'2430/2430_fm/server_db.dat')
gl = load(DB/'2400/2400_fm/lang_db.dat')

# language table parser (generic): u32 count, rows: u32 dbid, then strings
def parse_lang_rows(raw):
    ver, cnt = struct.unpack_from('<HI', raw, 6)
    pos = 12
    end = len(raw)
    rows = []
    def take_str(p):
        n = struct.unpack_from('<I', raw, p)[0]
        if n == 0xFFFFFFFF: return p+4, None
        if n > 65535 or p+4+n > end: raise ValueError(f'len {n} at {p}')
        return p+4+n, raw[p+4:p+4+n].decode('utf-8', 'replace')
    for i in range(cnt):
        dbid = struct.unpack_from('<I', raw, pos)[0]; pos += 4
        slots = []
        # try reading strings until we hit next plausible dbid: heuristic - read 1..6 strings separated by 0xFF
        # use the known grammar: str, u8, repeated (str,u8) pairs? Instead read until parser would consume
        # simplest: read all length-prefixed strings sequentially while next u32 looks like a string length
        while pos + 4 <= end:
            n = struct.unpack_from('<I', raw, pos)[0]
            if n == 0xFFFFFFFF:
                pos += 4; slots.append(None); break
            if n > 4096 or pos+4+n > end:
                break
            try:
                s = raw[pos+4:pos+4+n].decode('utf-8')
            except UnicodeDecodeError:
                break
            pos, _ = take_str(pos); slots.append(s)
            if pos < end and raw[pos] in (0, 1):
                pos += 1
            if pos + 4 > end: break
            nxt = struct.unpack_from('<I', raw, pos)[0]
            if nxt > 4096 and nxt != 0xFFFFFFFF:
                break
        rows.append((dbid, slots))
    return ver, cnt, rows, pos, end

for tid in (0,5,6,19,23,35,56,2,3,21,25):
    name = f'8_{tid}.dat'
    try:
        raw = gl(name)
    except KeyError:
        print(f't{tid}: no English lang file'); continue
    ver, cnt, rows, pos, end = parse_lang_rows(raw)
    keys = [r[0] for r in rows]
    print(f'lang 8_{tid}: ver={ver} cnt={cnt} keys={keys[:8]}... consumed={pos}/{end} sample={rows[0][1] if rows else None}')
