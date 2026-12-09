import sys, struct, collections, json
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
STRIDES = {0:77,2:43,3:None,5:48,6:40,7:None,9:None,18:None,19:46,21:181,23:14,25:None,35:15,47:None,56:13}
out={}
for tid,S in STRIDES.items():
    try: lraw = gl(f'8_{tid}.dat')
    except KeyError: continue
    rows = langlayer.grammar_walk(lraw, tid)
    if rows is None: print(f't{tid}: no grammar'); continue
    keys=[r['dbid'] for r in rows]
    sraw = gs(f'table_{tid}.dat'); cnt=struct.unpack_from('<I',sraw,8)[0]
    offs=[]; cursor=14; miss=0
    for k in keys:
        f = sraw.find(struct.pack('<I',k), cursor)
        if f<0:
            f = sraw.find(struct.pack('<I',k), 14)  # retry from start (ascent violated)
            if f<0 or f<cursor: miss+=1; continue
        offs.append((k,f)); cursor=f+4
    res = collections.Counter((f-14)%S for k,f in offs) if S else None
    top = res.most_common(4) if res else None
    maxc = top[0][1] if top else 0
    print(f't{tid}: keys={len(keys)} placed={len(offs)} miss={miss} S={S} residual_top={top} purity={maxc/max(1,len(offs)):.4f}')
    if top and S:
        best_off=top[0][0]
        # confirm all: every placed key sits at a stride multiple + best_off, and value at that offset equals key
        good=sum(1 for k,f in offs if (f-14)%S==best_off)
        print(f'    identity_off={best_off} matches={good}/{len(offs)}')
        out[tid]={'keys':len(keys),'placed':len(offs),'miss':miss,'stride':S,'identity_off':best_off,'purity':good/max(1,len(offs))}
json.dump(out, open(r'<work-root>/fm24_worktree/b58/scratch/b58_server_tables/lang_offset_map.json','w'), indent=1)
