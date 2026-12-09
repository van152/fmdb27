import sys, struct
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
def load(arch):
    data, layout = dbdat._read_archive(DB / arch)
    def get(name):
        e = next(x for x in layout['entries'] if x['path'].endswith('/'+name))
        return dbdat._decompress_entry(data, layout['data_base'], e)
    return get
gs = load('server_db.dat'); gc = load('client_db.dat')

FIXED_S = {0:77,2:43,5:48,6:40,19:46,21:181,22:79,23:14,25:None,35:15,56:13}
def pair_offsets(raw, cnt, S):
    out=[]
    for off in range(0,S-7):
        ok=True
        for i in range(min(cnt,50)):
            st=14+i*S+off
            if struct.unpack_from('<I',raw,st)[0]!=struct.unpack_from('<I',raw,st+4)[0]:
                ok=False;break
        if ok:
            # uniqueness over all
            vals=[struct.unpack_from('<I',raw,14+i*S+off)[0] for i in range(cnt)]
            out.append((off,len(set(vals)),min(vals),max(vals)))
    return out

for tid,S in FIXED_S.items():
    if S is None: continue
    s=gs(f'table_{tid}.dat'); c=gc(f'table_{tid}.dat')
    cs=struct.unpack_from('<I',s,8)[0]; cc=struct.unpack_from('<I',c,8)[0]
    ps=pair_offsets(s,cs,S)
    # client identity offset
    pc=pair_offsets(c,cc,{0:77,2:43,5:34,6:16,19:45,21:38,22:13,23:14,35:15,56:13}[tid]) if tid in (0,2,5,6,19,21,22,23,35,56) else []
    print(f't{tid}: srv cnt={cs} pairs={ps[:4]} | cli cnt={cc} pairs={pc[:4]}')
    if ps and pc:
        soff=ps[0][0]; coff=pc[0][0]
        sv={struct.unpack_from('<I',s,14+i*S+soff)[0] for i in range(cs)}
        cv={struct.unpack_from('<I',c,14+i*{0:77,2:43,5:34,6:16,19:45,21:38,22:13,23:14,35:15,56:13}[tid]+coff)[0] for i in range(cc)}
        inter=sv&cv
        print(f'   srv identity @{soff} cli @{coff}: |srv|={len(sv)} |cli|={len(cv)} inter={len(inter)} ({100*len(inter)/max(1,len(cv)):.2f}% of cli) sample={sorted(inter)[:6]}')
