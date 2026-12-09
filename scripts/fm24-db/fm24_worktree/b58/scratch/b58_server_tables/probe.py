import sys, struct, json
sys.path.insert(0, r'<work-root>/fm24_worktree/b58/scripts')
sys.path.insert(0, r'<work-root>/tools/python')
sys.stdout.reconfigure(encoding='utf-8')
import modding_read_dbdat as dbdat
from pathlib import Path
DB = Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')

def open_arch(name):
    data, layout = dbdat._read_archive(DB / name)
    return data, layout

def get_raw(data, layout, name):
    e = next(x for x in layout['entries'] if x['path'].endswith('/' + name))
    return dbdat._decompress_entry(data, layout['data_base'], e)

checks = {26:69,49:36,37:40,30:34,31:21,33:79,62:42,29:75,42:26,22:79,64:21,65:31,66:24,67:31,68:31,69:31,70:40,73:23,19:46,5:48,6:40,0:77,35:15,46:25,50:26,51:23,58:45,60:23,61:20,63:20,34:44,38:39,39:42,43:46,56:13,23:14,2:43}
data, layout = open_arch('server_db.dat')
for tid, stride in sorted(checks.items()):
    raw = get_raw(data, layout, f'table_{tid}.dat')
    cnt = struct.unpack_from('<I', raw, 8)[0]
    body = len(raw) - 22
    if cnt * stride != body:
        print(f'{tid}: SKIP cnt={cnt} stride={stride} body={body}')
        continue
    # test pair equality at each offset and uniqueness
    out = []
    for off in range(0, stride - 3):
        same = 0
        vals = set()
        nonzero = 0
        eq_next_row = 0
        rowidx = 0
        for i in range(cnt):
            st = 14 + i * stride + off
            a = struct.unpack_from('<I', raw, st)[0]
            b = struct.unpack_from('<I', raw, st + 4)[0] if off + 4 <= stride - 4 else None
            if b is not None and a == b:
                same += 1
            vals.add(a)
            if a:
                nonzero += 1
        if same == cnt:
            out.append({'off': off, 'unique': len(vals), 'nonzero': nonzero})
    print(tid, 'stride', stride, 'cnt', cnt, 'pair_offsets', out[:6])
