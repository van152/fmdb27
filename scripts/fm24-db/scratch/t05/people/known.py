import numpy as np
c1=np.load('cls1.npy'); c2=np.load('cls2.npy'); c3=np.load('cls3.npy')
a=np.concatenate([c1,c2,c3])
duni=a[:,75:79].copy().view('<u4').ravel()
KNOW={7458500:'Messi',85139014:'Mbappe',29179241:'Haaland',29232937:'Bellingham',
      28049320:'Kane',1510566:'Busquets',92039023:'Kimmich',83111483:'Leao',
      78074594:'Valverde',735216:'C_Ronaldo_guess'}
for d,n in KNOW.items():
    idx=np.flatnonzero(duni==d)
    print(f'{n:16s} duni={d:10d} hits={len(idx)}')
    for i in idx[:2]:
        print('   ', ' '.join(f'{b:02x}' for b in a[i]))
        print('    u32@2',int.from_bytes(a[i,2:6],'little'),'@6',int.from_bytes(a[i,6:10],'little'),
              '| @10',int.from_bytes(a[i,10:14],'little'),'@14',int.from_bytes(a[i,14:18],'little'),
              '| @26',int.from_bytes(a[i,26:30],'little'),'@30',int.from_bytes(a[i,30:34],'little'),
              '| @34',int.from_bytes(a[i,34:38],'little'),'@38',int.from_bytes(a[i,38:42],'little'))
        print('    u16@42..50',[int.from_bytes(a[i,j:j+2],'little') for j in (42,44,46,48,50)],
              'yr',int.from_bytes(a[i,52:54],'little'),'u16 54,56,58',[int.from_bytes(a[i,j:j+2],'little') for j in (54,56,58)],
              'u8 60,61,62',a[i,60],a[i,61],a[i,62])
