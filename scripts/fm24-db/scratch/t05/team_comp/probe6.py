import numpy as np
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
A=np.frombuffer(b[:n-3],dtype=np.uint8).astype(np.uint32)
u=(A|(np.frombuffer(b[1:n-2],dtype=np.uint8).astype(np.uint32)<<8)
   |(np.frombuffer(b[2:n-1],dtype=np.uint8).astype(np.uint32)<<16)
   |(np.frombuffer(b[3:],dtype=np.uint8).astype(np.uint32)<<24))
starts=np.load('scratch/t05/team_comp/_starts.npy')
print('starts[:6]',starts[:6])
for k in range(6):
    s=int(starts[k])
    print('row',k,'start',s,'u@+17..',[int(u[s+17+4*j]) for j in range(6)])
