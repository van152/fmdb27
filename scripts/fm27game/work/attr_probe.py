import re,struct
d=open('runtime/db/people_db.plain','rb').read()
names={}
for nm in (b'Erling Braut Haaland',b'Jude Bellingham',b'Kylian Mbapp',b'Jakub B'):
    i=d.find(nm)
    names[nm.decode('latin-1')]=i
    print(nm, hex(i) if i>=0 else None)

def runs(lo,hi,maxlen=120):
    # find maximal runs of bytes in [1,20] within window
    out=[]
    i=lo
    while i<hi:
        if 1<=d[i]<=20:
            j=i
            while j<hi and 1<=d[j]<=20: j+=1
            out.append((i,j-i))
            i=j
        else: i+=1
    return out

for k,v in names.items():
    if v<0: continue
    print('====',k,hex(v))
    print('  preceding window runs:',[(hex(a-v),L) for a,L in runs(v-0x600,v,200) if L>=20][:20])
    print('  following window runs:',[(hex(a-v),L) for a,L in runs(v,v+0x600,200) if L>=20][:20])
