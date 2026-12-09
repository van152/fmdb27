from __future__ import annotations
import json
import struct
from pathlib import Path
import pefile

root=Path(__file__).resolve().parents[1]
pe_path=root/'input/editor.exe'
raw=pe_path.read_bytes()
pe=pefile.PE(data=raw,fast_load=True)
base=pe.OPTIONAL_HEADER.ImageBase
inv=json.loads((root/'reports/editor_gen/vtable_predicates.json').read_text(encoding='utf-8'))
run=next(r for r in inv['evidence']['untyped_code_pointer_run_candidates'] if r['start_va']==0x1417D6DD0)
lo=pe.get_offset_from_rva(0x1417D6DD0-base)
hi=pe.get_offset_from_rva(0x1417D70D0-base)
sections=[]
for sec in pe.sections:
 sections.append((sec.PointerToRawData,sec.PointerToRawData+sec.SizeOfRawData,sec.Name.rstrip(b'\0').decode('ascii','replace')))
def section_at(off):return next((name for a,b,name in sections if a<=off<b),'overlay')
for entry in run['entries']:
 target=int(entry['target_va'],16)
 needle=struct.pack('<Q',target);pos=0;hits=[]
 while (pos:=raw.find(needle,pos))>=0:
  hits.append({'file_offset':hex(pos),'section':section_at(pos),'inside_run_a':lo<=pos<hi});pos+=1
 print(hex(target),'entry_count',entry['target_occurrence_count'],'qword_hits',len(hits),'outside_run',sum(not h['inside_run_a'] for h in hits),hits[:10])
