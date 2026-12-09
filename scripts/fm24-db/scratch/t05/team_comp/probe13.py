import numpy as np, collections
b=open('scratch/t05/team_comp/_t24.bin','rb').read()
n=len(b)
chain=np.load('scratch/t05/team_comp/_chain.npy')
starts = np.concatenate(([14], chain[:-1]+13))
body = chain - starts
print('rows', len(starts))
print('body: min %d max %d mean %.3f'%(body.min(), body.max(), body.mean()))
print('closure: 14 + %d(body) + %d(13*84507) + 8 = %d ; n = %d'%(body.sum(), 84507*13, 14+body.sum()+84507*13+8, n))
print('OK?' , 14+body.sum()+84507*13+8 == n)
print('body hist top', collections.Counter(body.tolist()).most_common(12))
print('body mod4', collections.Counter((body%4).tolist()))
np.save('scratch/t05/team_comp/_starts2.npy', starts); np.save('scratch/t05/team_comp/_body.npy', body)
# show a minimal row: body minimal
k=int(np.argmin(body)); s=int(starts[k])
print('\n--- minimal body row',k,'start',s,'body',int(body[k]))
for i in range(s,s+13+int(body[k])+13,16):
    ch=b[i:i+16]; print('  %+4d %-47s %s'%(i-s,ch.hex(' '),''.join(chr(c) if 32<=c<127 else '.' for c in ch)))
