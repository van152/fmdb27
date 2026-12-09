"""Extract table_10 nation names (UTF-8 length-prefixed) and duni pairs in order."""
import sys, struct, numpy as np, pickle
sys.path.insert(0, r'D:/tmp/fm24/scripts')
import modding_read_dbdat as R
from pathlib import Path
db=Path(r'<steam-lib>/steamapps/common/Football Manager 2024/data/database/db/2430/2430_fm')
_, data, layout = R._entries(db, 'server_db.dat')
base=layout['data_base']
def raw_of(n):
    for e in layout['entries']:
        if e['path'].endswith(n): return R._decompress_entry(data, base, e)
raw=raw_of('table_10.dat')
# scan for length-prefixed UTF-8 (u32 len, then ascii-ish)
out=[]
i=12
n=len(raw)
while i+5<n:
    L=struct.unpack_from('<I',raw,i)[0]
    if 2<=L<=24 and i+4+L<=n:
        try:
            s=raw[i+4:i+4+L].decode('utf-8')
            if s.isprintable() and s[0].isalpha():
                out.append((i,L,s)); i+=4+L; continue
        except UnicodeDecodeError: pass
    i+=1
print('strings',len(out))
print(out[:25])
pickle.dump(out, open(r'D:/tmp/fm24-wtb36/tmp_b36/table10_names.pkl','wb'))
