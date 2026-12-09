"""Coverage of R1/R2 across all 662k rows: how many people get height+weight?"""
import pickle, collections, numpy as np
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
R1=b'\x53\xff\x00\x00\x01'; R2=b'\x01\x00\x6c\x07\x00\xff'
stat=collections.Counter()
hvals=collections.Counter(); wvals=collections.Counter()
n=len(rows)
for s,e,o,pid,nm in rows:
    body=d[s:e]
    if len(body)<20: stat['tooshort']+=1; continue
    hw=None
    i=body.find(R1)
    if i>=0 and i+9<=len(body):
        w=int.from_bytes(body[i+5:i+7],'little'); h=int.from_bytes(body[i+7:i+9],'little')
        if 40<=w<=200 and 120<=h<=250: hw=(w,h,'R1')
    if hw is None:
        i=body.find(R2)
        if i>=0 and i+10<=len(body):
            w=body[i+8]; h=body[i+9]
            if 40<=w<=200 and 120<=h<=250: hw=(w,h,'R2')
    if hw:
        stat[hw[2]]+=1; hvals[hw[1]]+=1; wvals[hw[0]]+=1
    else: stat['none']+=1
print('rows',n, stat.most_common())
print('height median', sorted(hvals.elements())[len(hvals.elements())//2] if hvals else None)
print('height range', min(hvals) if hvals else None, max(hvals) if hvals else None)
print('weight range', min(wvals) if wvals else None, max(wvals) if wvals else None)
print('most common heights', hvals.most_common(8))
