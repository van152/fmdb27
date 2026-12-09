"""Inspect the 419k rows with no height/weight: are they staff (no height) or another layout?"""
import pickle, collections
rows=pickle.load(open(r'D:/tmp/fm24-wtb36/tmp_b36/rows.pkl','rb'))
d=open(r'D:/tmp/fm24/archive/people_bins/people_db_streamed_b22.bin','rb').read()
R2=b'\x01\x00\x6c\x07\x00\xff'
def find_v2(body):
    for i in range(min(len(body)-9,400)):
        if body[i+1:i+5]==b'\xff\x00\x00\x01':
            w=int.from_bytes(body[i+5:i+7],'little'); h=int.from_bytes(body[i+7:i+9],'little')
            if 40<=w<=200 and 120<=h<=250: return (w,h)
    return None
def find_v1(body):
    i=body.find(R2)
    if i>=0 and i+10<=len(body):
        w=body[i+8]; h=body[i+9]
        if 40<=w<=200 and 120<=h<=250: return (w,h)
    return None
none_lens=collections.Counter(); none_var=collections.Counter()
named_none=0
for s,e,o,pid,nm in rows:
    body=d[s:e]
    if find_v2(body) or find_v1(body): continue
    none_lens[(e-s)//100]+=1
    if len(body)>4: none_var[d[s+4]]+=1
    if nm: named_none+=1
print('none rows len bucket',none_lens.most_common(8))
print('none variants',none_var.most_common(6))
print('none named',named_none)
# Sample a few named none rows to see if they are staff
cnt=0
for s,e,o,pid,nm in rows:
    body=d[s:e]
    if find_v2(body) or find_v1(body): continue
    if nm and cnt<5:
        print('  named none:',nm,'len',e-s,'head:',body[:40].hex(' '))
        cnt+=1
