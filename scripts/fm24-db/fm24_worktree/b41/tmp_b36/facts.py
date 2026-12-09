import numpy as np, json, collections
p=r'D:/tmp/fm24/archive/people_bins/basic_people_db.uncompressed.bin'
raw=open(p,'rb').read()
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
by_pid={int(w[3]):(int(w[0]),int(w[1])) for w in W}

FACTS = {
 'Lionel Andrés Messi Cuccittini': (7458500, 170, 72),
 'Kylian Mbappé Lottin': (None, 178, 73),
 'Sergio Busquets Burgos': (1510566, 189, 76),
 'David de Gea Quintana': (None, 192, 76),
 'Erling Braut Haaland': (None, 195, 88),
 'Jude Victor William Bellingham': (None, 186, 75),
 'Thibaut Nicolas Marc Courtois': (None, 199, 96),
 'Manuel Peter Neuer': (None, 193, 92),
 'Joshua Walter Kimmich': (None, 177, 75),
 'Mohamed Salah Ghaly': (None, 175, 71),
 'Andrés Iniesta Luján': (None, 171, 68),
 'Gerard Piqué Bernabéu': (None, 194, 85),
 'Sergio Ramos García': (None, 184, 82),
 'Zinedine Yazid Zidane': (None, 185, 80),
 'David Robert Joseph Beckham': (None, 180, 75),
 'Paolo Cesare Maldini': (None, 186, 85),
 'Wayne Mark Rooney': (None, 176, 83),
 'Frank James Lampard Jr.': (None, 184, 88),
 'Steven George Gerrard': (None, 185, 83),
 'Carles Puyol Saforcada': (None, 178, 80),
 'Sir Alexander Chapman Ferguson': (None, 180, 79),
 'Didier Yves Drogba Tébily': (None, 188, 91),
}
# resolve pids from people_db anchor slices
rows=[]
with open(r'D:/tmp/fm24/archive/people_bins/people_candidate_rows.jsonl',encoding='utf-8') as f:
    for line in f:
        rows.append(json.loads(line))
byname={r['name']:r for r in rows}
p1=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d1=open(p1,'rb').read()

def find_pid_near(sl_start, sl_end, window_start=0):
    seg=d1[sl_start:sl_end]
    for sh in range(4):
        n=(len(seg)-sh)//4
        v=np.frombuffer(seg[sh:sh+n*4],dtype='<u4')
        m=n-1
        idx=np.nonzero(v[:m]==v[1:m+1])[0]
        for i in idx:
            val=int(v[i])
            if 0<val<2_100_000_000:
                return val, int(i*4+sh)
    return None, None

res={}
for name,(pid,ht,wt) in FACTS.items():
    if pid is None:
        r=byname.get(name)
        if not r: 
            print('missing name',name); continue
        pid,rel=find_pid_near(r['start_offset'], r['end_offset'])
        if pid is None:
            print('no pid for',name); continue
    rec=by_pid.get(pid)
    res[name]=(pid,ht,wt,rec)
    print(f'{name[:34]:36s} pid={pid:10d} h={ht} w={wt} rec={rec}')
import pickle
pickle.dump(res, open(r'D:/tmp/fm24-wtb36/tmp_b36/facts.pkl','wb'))
