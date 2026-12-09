"""v2 rows without '53' prefix: pattern at +127 `ff <f> 00 <u16 w> <u16 h>`?"""
import sys, pickle
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
for s in (75120,94386,98399,115867,117991,124882):
    r=[x for x in rows if x[0]==s]
    body=d[s:s+160]
    print(f'row {s} pid={r[0][3] if r else "?"} name={r[0][4] if r else None}')
    print('  +120..160:', ' '.join(f'{b:02x}' for b in body[120:160]))
    # try u16 w/h at 131/133 and 130/132 etc
    for base in (129,130,131,132,133):
        w=int.from_bytes(body[base:base+2],'little'); h=int.from_bytes(body[base+2:base+4],'little')
        print(f'   u16@{base} w={w} h={h}')
