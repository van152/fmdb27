import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b); cnt=84507
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
bb=np.frombuffer(b,dtype=np.uint8)
def u8(p): return int(bb[p])
def u16(p): return int(bb[p])|(int(bb[p+1])<<8)
def u32(p): return int(bb[p])|int(bb[p+1])<<8|int(bb[p+2])<<16|int(bb[p+3])<<24
def tail_blocks(p,e):
    out=[]
    while p+4<=e:
        v=u32(p)
        if 1<=v<=120 and p+4+v<=e:
            txt=bytes(bb[p+4:p+4+v])
            try: dec=txt.decode('utf-8')
            except: dec=None
            if dec and all(0x20<=c<0x7f for c in txt) and (p+4+v==e or bb[p+4+v]==0):
                out.append((p,v,dec)); p+=4+v; 
                if p<e and bb[p]==0: p+=1
                continue
        break
    return out,p
ok=0; total=0
mism=[]
for k in range(6000):
    s=int(starts[k]); e=int(chain[k]); total+=1
    blk,p=tail_blocks(s,e)
    if blk: ok+=1
print('rows(6000) w/ tail strings:',ok)
# focus: for rows with body==73+4c, where does the array sit? at +33?
# print rows body==122 (c=0 => 73+49)
sel=np.flatnonzero(body==122)
print('body==122 rows:',len(sel))
for k in sel[:4]:
    s=int(starts[k]); bd=int(body[k])
    print('row',int(k),'body',bd)
    for i in range(s,s+bd,16):
        ch=b[i:i+16]; print('   %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(x) if 32<=x<127 else '.' for x in ch)))
