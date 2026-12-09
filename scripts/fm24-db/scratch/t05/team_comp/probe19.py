import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain2.npy')
starts=np.concatenate(([14], chain[:-1]+13))
body=(chain-starts).astype(np.int64)
rows=[np.frombuffer(b[int(starts[k]):int(chain[k])],dtype=np.uint8) for k in range(5000)]
m=min(len(r) for r in rows)
print('min body',m,'hist',collections.Counter(len(r) for r in rows).most_common(8))
L=0
while L<m and all(int(r[len(r)-1-L])==int(rows[0][len(rows[0])-1-L]) for r in rows): L+=1
print('common body suffix len',L)
print('suffix bytes:',bytes(rows[0][len(rows[0])-L:]).hex(' '))
P=0
while P<m and all(int(r[P])==int(rows[0][P]) for r in rows): P+=1
print('common body prefix len',P,'bytes',bytes(rows[0][:P]).hex(' '))
