import numpy as np, struct
p=r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin'
d=open(p,'rb').read()
# Messi pid pair at 38608106
for pos in (38608106,):
    print('ctx', d[pos-16:pos+16].hex(' '))
    print('word before', struct.unpack_from('<I',d,pos-4)[0])
W=np.load(r'D:/tmp/fm24-wtb36/tmp_b36/basic_walk.npy')
basic={int(w[3]):int(w[2]) for w in W}
print('basic ordinal for 7458500', basic[7458500])
