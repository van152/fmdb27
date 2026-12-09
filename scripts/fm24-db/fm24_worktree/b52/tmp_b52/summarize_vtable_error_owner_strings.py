import json,collections
from pathlib import Path
import pefile
ROOT=Path(__file__).resolve().parents[1];pe=pefile.PE(str(ROOT/'input/editor.exe'),fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase
idata=json.loads((ROOT/'tmp_b52'/'vtable_error_helper_functions_decomp.json').read_text(encoding='utf8'))
counts=collections.Counter(s.lower() for row in idata['records'] for s in row['error_string_va_candidates'])
rows=[]
for s,n in sorted(counts.items(),key=lambda x:int(x[0],16)):
 va=int(s,16)
 try:
  off=pe.get_offset_from_rva(va-base);raw=pe.__data__[off:off+512];term=raw.find(b'\0');raw=raw[:term] if term>=0 else raw
  text=raw.decode('latin1','replace')
 except Exception as e:text=f'<decode error {e}>'
 rows.append((s,n,text))
out=ROOT/'tmp_b52'/'vtable_error_owner_strings.txt'
out.write_text('\n'.join(f'{va} x{n} {text!r}' for va,n,text in rows)+'\n',encoding='utf8')
keywords=('error','invalid','should','must','cannot','greater','less','match','wrong','missing','not set','not found','no stage','duplicate','failed','unable','expected')
for va,n,text in rows:
 if any(k in text.lower() for k in keywords):print(f'{va} x{n} {text!r}')
print('total strings',len(rows),'saved',out)
