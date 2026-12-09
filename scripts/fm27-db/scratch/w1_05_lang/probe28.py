exec(open('scratch/w1_05_lang/probe17.py',encoding='utf-8').read().split("d,base,E=load")[0])
d,base,E=load('<game-root>/Football Manager 27 v27.0.1/shared/data/database/db/2700/2700_fm/client_db.dat')
e=E['client_db/table_8.dat']; s=base+e['offset']
raw=zstd.ZstdDecompressor().decompressobj().decompress(d[s:s+e['packed_size']])
n=U32.unpack_from(raw,8)[0]; p=13; m={}
for i in range(n):
    p+=1; ln=U32.unpack_from(raw,p)[0]; p+=4
    name=raw[p:p+ln].decode(); p+=ln+3+6+8
    ident=struct.unpack_from('<3I',raw,p); p+=12
    m[ident[1]]=name
import json
open('scratch/w1_05_lang/lang_map.json','w',encoding='utf-8').write(json.dumps(m,ensure_ascii=False,indent=1))
for lid in [2,6,7,8,10,11,12,15,16,17,18,19,21,22,24,25,30,32,58,78,1000000,1000001,1000002,1000003,1000004]:
    print(lid, m.get(lid))
