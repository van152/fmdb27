from pathlib import Path
codes=['Ccre','ccrt','Clmf','Cuf1','TCln','Tlps','Tolp','Tlpn','Tlpo','CHst']
p=Path(__file__).resolve().parent
for f in p.glob('hexrays_*.c'):
 s=f.read_text(encoding='utf8')
 hits=[c for c in codes if c[::-1] in s or c in s or str(int.from_bytes(c.encode(),'little')) in s or hex(int.from_bytes(c.encode(),'little')) in s]
 if hits:
  print(f.name,hits)
  for c in hits:
   pos=s.find(c[::-1]) if c[::-1] in s else s.find(c)
   print(' ',c, s[max(0,pos-120):pos+160].replace('\n',' '))
