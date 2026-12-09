import sys,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import fm27_config as cfg
from w4_01_fmf_codec import Reader, inflate, FIXED, NAMES
FIXED.update({13:('color',4),19:('sentinel',1)}); NAMES.update({k:v[0] for k,v in FIXED.items()})
from Crypto.Cipher import AES
import zstandard as z
for p in sorted((cfg.DB_DIR.parent/'dbc').rglob('*.dbc')):
 b=p.read_bytes(); a=zlib.decompress(b[9:]) if b[6]==5 else b[8:]; d=AES.new(a[9:25],AES.MODE_CTR,nonce=b'',initial_value=a[25:41]).decrypt(a[41:]);
 if b[6]==6:
  if d.startswith(cfg.ZSTD_MAGIC): d,_=inflate(d)
  else:
   print('chunk encoded', len(d)); i=0; parts=[]
   while i<len(d):
    count=int.from_bytes(d[i:i+4],'little'); parts.append(z.ZstdDecompressor().decompress(d[i+4:i+4+count])); i+=4+count; print(count,len(parts[-1]),i)
   d=b''.join(parts)
 r=Reader(d); t=r.u32(); key=r.take(4); print(p.name,len(d),t,key, end=' ')
 try:
  r.pos=0; fields=r.fields(0); meta=r.fields(0); n=r.count(4); rows=[]
  for _ in range(n): rows.append(r.fields(0))
  print(n,'rest',len(d)-r.pos,d[r.pos:r.pos+30].hex())
  if 'transfers' in p.name: print(rows[:3])
 except ValueError as e: print(e,'pos',r.pos,d[max(r.pos-22,0):r.pos+22].hex(), 'prev', [(k,v[0],len(v[1])) for k,v in fields[-5:]] if 'fields' in locals() else None)
