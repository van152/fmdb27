import sys, struct, collections
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat, lang_update_layer as langlayer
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

for tid in (0,2,3,5,6,7,9,18,19,21,23,25,35,47,56):
    try:
        lraw = gl(f'8_{tid}.dat')
    except KeyError:
        print(f't{tid}: no lang'); continue
    rows = langlayer.grammar_walk(lraw, tid)
    if rows is None:
        print(f't{tid}: grammar_walk failed'); continue
    keys = [r['dbid'] for r in rows]
    sraw = gs(f'table_{tid}.dat'); cnt = struct.unpack_from('<I', sraw, 8)[0]
    # forward-cursor locate
    pos = 14; offsets=[]; miss=[]
    for k in keys:
        f = sraw.find(struct.pack('<I', k), pos)
        if f < 0: miss.append(k); continue
        offsets.append(f); pos = f+4
    deltas=[offsets[i+1]-offsets[i] for i in range(len(offsets)-1)]
    top=collections.Counter(deltas).most_common(3)
    uniq=len(set(offsets))
    print(f't{tid}: langrows={len(keys)} found={len(offsets)} miss={len(miss)} srv_cnt={cnt} deltas_top={top} uniq_offsets={uniq}')
    if len(offsets)>3:
        stride = top[0][0]
        first = offsets[0]
        off_in_row = (first - 14) % stride
        # verify
        ok=0; bad=0
        for i,k in enumerate(keys):
            if i>=cnt: break
            st = 14 + i*stride + off_in_row
            if st+4<=len(sraw) and struct.unpack_from('<I', sraw, st)[0]==k: ok+=1
            else: bad+=1
        print(f'    -> stride={stride} identity_off={off_in_row} key_at_row_ordinal_ok={ok} bad={bad}')
