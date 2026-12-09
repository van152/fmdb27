import sys, struct, pickle, collections
import numpy as np
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
raw = (ROOT/"archive/people_bins/people_db_streamed_b22.bin").read_bytes()
basic = (ROOT/"archive/people_bins/basic_people_db.uncompressed.bin").read_bytes()
starts,ends,rows,pid_to_row = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/rowindex.pkl","rb"))
starts=np.array(starts);ends=np.array(ends)
variants=np.array([r[1] for r in rows],dtype=np.uint8)
# basic: ordinal -> (club, birthyear, ability tuple, nation, age)
# re-walk quickly using stored ord_pid + record offsets
ord_pid = pickle.load(open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/ord_pid.pkl","rb"))
count=len(ord_pid)
pos=5; recs={}
for o in range(count):
    found=None
    for cand in range(pos+8, min(pos+260, len(basic)-16)):
        if struct.unpack_from("<I", basic, cand)[0]!=o: continue
        if struct.unpack_from("<I", basic,cand+4)[0]!=struct.unpack_from("<I",basic,cand+8)[0]: continue
        nxt=cand+12
        if nxt>len(basic)-16 or (basic[nxt]==0x11 and 1<=basic[nxt+1]<=5):
            found=cand; break
    recs[o]=(pos,found+12-pos)
    pos=found+12
print("basic recs",len(recs))
import pickle as pk
pk.dump(recs, open(r"<work-root>/fm24_worktree/b57/scratch/b57_people_fields/basic_recs.pkl","wb"))

def basic_get(o):
    off,ln = recs[o]
    k=basic[off+1]
    if ln>=83:
        return dict(cls=k, club=struct.unpack_from("<I",basic,off+14)[0],
                    by=struct.unpack_from("<H",basic,off+52)[0],
                    abil=[struct.unpack_from("<H",basic,off+x)[0] for x in (42,44,46,48,50)],
                    nation=struct.unpack_from("<I",basic,off+2)[0],
                    age=basic[off+62])
    return dict(cls=k)

# For v2 rows: find offset of club duni u32
idx=np.flatnonzero(variants==2)
hits=collections.Counter(); nomatch=0; multi=0
for i in idx[:5000]:
    o=int(rows[i][0]); bi=basic_get(o)
    if 'club' not in bi or bi['club'] in (0,0xffffffff): continue
    s=int(starts[i]);e=int(ends[i]); body=raw[s:e]
    needle=struct.pack("<I", bi['club'])
    found=[]
    k=body.find(needle)
    while k>=0:
        found.append(k); k=body.find(needle,k+1)
    if not found: nomatch+=1; continue
    if len(found)>1: multi+=1
    hits[found[0]]+=1
print("club u32 first-occurrence offsets:", hits.most_common(15))
print("nomatch",nomatch,"multi",multi)
