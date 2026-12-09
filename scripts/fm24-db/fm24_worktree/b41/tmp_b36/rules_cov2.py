"""Final coverage: unified R1 (<b> ff 00 00 01 u16w u16h) + R2 (01 00 6c 07 00 ff f 00 u8w u8h)."""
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
stat=collections.Counter(); heights=collections.Counter()
for s,e,o,pid,nm in rows:
    body=d[s:e]
    hw=find_v2(body) or find_v1(body)
    if hw: stat['ok']+=1; heights[hw[1]]+=1
    else: stat['none']+=1; stat['len_'+str(min(e-s//100,20))]+=0
print(stat.most_common())
n=sum(heights.values()); print('decoded',n,'median height',sorted(heights.elements())[n//2])
print('height common',heights.most_common(10))
