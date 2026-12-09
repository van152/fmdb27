import sys,struct,re,json,collections,math
sys.stdout.reconfigure(encoding='utf-8',errors='backslashreplace')
sys.path.insert(0,'scripts')
import modding_read_dbdat as rd
p,archive,layout=rd._entries()
def one(t):
 e=rd._resolve_table(t,layout['entries']); raw=rd._decompress_entry(archive,layout['data_base'],e)
 n=struct.unpack_from('<I',raw,8)[0]; data=raw[14:-8]
 strides=[s for s in range(1,513) if len(data)==n*s]
 print('\n===',t,'n',n,'size',len(raw),'prefix',raw[12:14].hex(),'tail8',raw[-8:].hex(),'fixed_stride',strides)
 if strides:
  s=strides[0]
  print('row0',raw[14:14+s].hex(' '),'row1',raw[14+s:14+2*s].hex(' '),'rowlast',raw[-8-s:-8].hex(' '))
  vars=[]
  for off in range(s):
   vals=[raw[14+i*s+off] for i in range(n)]
   c=collections.Counter(vals)
   if len(c)>1: vars.append((off,len(c),c.most_common(4)))
  print('varying byte slots',vars)
  for width in (2,4,8):
   for off in range(s-width+1):
    vals=[int.from_bytes(raw[14+i*s+off:14+i*s+off+width],'little') for i in range(n)]
    if vals[:5]==list(range(vals[0],vals[0]+5)) and len(set(vals))>n*.9:
     print('increasing',width,'@',off,'first',vals[:4],'last',vals[-2:])
  strings=[]
  for i in range(n):
   row=raw[14+i*s:14+(i+1)*s]
   for off in range(s-3):
    ln=struct.unpack_from('<I',row,off)[0]
    if 2<=ln<=s-off-4:
     try: st=row[off+4:off+4+ln].decode('utf8')
     except: continue
     if st and all(ch.isprintable() for ch in st): strings.append((i,off,st))
  if strings: print('embedded strings',len(strings),[ (i,o,ascii(v)) for i,o,v in strings[:12]])
 else:
  print('body/head',data[:100].hex(' '))
  ss=[]
  for m in re.finditer(rb'[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf\xc2-\xf4]{2,}',data):
   try: st=m.group().decode('utf8')
   except: continue
   if all(ch.isprintable() for ch in st): ss.append((m.start()+14,st))
  print('strings',len(ss),[(o,ascii(v)) for o,v in ss[:25]])
 return raw
for t in [0,5,6,7,8,9,10,18,19,22,23,27,35,41,47,56]: one(t)
