import sys, struct, json
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
data, layout = dbdat._read_archive(DB / 'server_db.dat')

FIXED = {0:77,2:43,5:48,6:40,19:46,21:181,22:79,23:14,26:69,29:75,30:34,31:21,33:79,34:44,
         35:15,37:40,38:39,39:42,42:26,43:46,46:25,49:36,50:26,51:23,56:13,58:45,60:23,61:20,
         62:42,63:20,64:21,65:31,66:24,67:31,68:31,69:31,70:40,73:23}

def get_raw(name):
    e = next(x for x in layout['entries'] if x['path'].endswith('/'+name))
    return dbdat._decompress_entry(data, layout['data_base'], e)

def u32(buf, pos):
    return struct.unpack_from('<I', buf, pos)[0]

rows_out = {}
for tid, S in sorted(FIXED.items()):
    raw = get_raw(f'table_{tid}.dat')
    cnt = u32(raw, 8)
    if cnt * S + 22 != len(raw):
        print(f'{tid}: arithmetic mismatch'); continue
    # candidate ordinal offsets: u32 == i for all rows
    ord_offsets = []
    for off in range(0, S-3):
        ok = True
        for i in (0,1,2,cnt//2,cnt-2,cnt-1):
            if u32(raw, 14+i*S+off) != i:
                ok = False; break
        if ok:
            # full check
            if all(u32(raw, 14+i*S+off) == i for i in range(cnt)):
                ord_offsets.append(off)
    # pair slots: lo==hi for all rows
    pair_slots = {}
    for off in range(0, S-7):
        if u32(raw,14+off) != u32(raw,18+off): continue
        ok = True
        for i in (1,2,cnt//2,cnt-1):
            st = 14+i*S+off
            if u32(raw,st) != u32(raw,st+4): ok=False; break
        if not ok: continue
        vals=set(); dup=0
        prev=None; mono=True; zeros=0
        for i in range(cnt):
            st = 14+i*S+off
            a = u32(raw,st)
            if a==0: zeros+=1
            if a in vals: dup+=1
            vals.add(a)
            if prev is not None and a < prev: mono=False
            prev=a
        pair_slots[off] = {'distinct':len(vals),'dups':dup,'min':min(vals),'max':max(vals),
                           'zeros':zeros,'sorted_input_order':mono}
    rows_out[tid] = {'stride':S,'count':cnt,'ord_offsets':ord_offsets,'pair_slots':pair_slots}
    print(f'=== t{tid} S={S} n={cnt}')
    print('   ord:',ord_offsets)
    for off,st in sorted(pair_slots.items()):
        print(f'   pair@{off:3d} distinct={st["distinct"]:7d} dup={st["dups"]:7d} min={st["min"]:10d} max={st["max"]:10d} zeros={st["zeros"]:6d} mono={st["sorted_input_order"]}')

json.dump({str(k):v for k,v in rows_out.items()}, open(r'<work-root>/fm24_worktree/b58/scratch/b58_server_tables/probe2.json','w'), indent=1)
