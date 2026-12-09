import idapro,ida_segment,ida_bytes,idautils,ida_name,struct,re
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'
rc=idapro.open_database(str(p),False);print('open',rc,flush=True)
s=ida_segment.get_first_segment_ea()
while s!=0xffffffffffffffff:
 seg=ida_segment.getseg(s); name=ida_segment.get_segm_name(seg); b=ida_bytes.get_bytes(seg.start_ea,seg.end_ea-seg.start_ea) or b''
 hits=[]; p0=0
 while 1:
  p0=b.find(b'.?AV',p0)
  if p0<0:break
  end=b.find(b'@@',p0,p0+200)
  if end>0:hits.append((seg.start_ea+p0,b[p0:end+2]));
  p0+=1
 if hits:
  print(name,'hits',len(hits),'first',[(hex(ea),x[:80]) for ea,x in hits[:10]],flush=True)
  for ea,x in hits[:2]:
   td=ea-0x10
   print('TD',hex(td),[(hex(td+i*8),hex(ida_bytes.get_qword(td+i*8)),ida_name.get_name(ida_bytes.get_qword(td+i*8))) for i in range(4)],'xref',[(hex(r.frm),r.type) for r in idautils.XrefsTo(td)][:20],flush=True)
 s=ida_segment.get_next_segment_ea(s)
idapro.close_database(False)
