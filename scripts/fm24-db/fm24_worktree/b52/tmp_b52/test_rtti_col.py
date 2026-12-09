import idapro,ida_segment,ida_bytes,ida_funcs,struct
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'; rc=idapro.open_database(str(p),False);print('open',rc,flush=True)
base=0x140000000; td=0x141a7e030; val=td-base; needle=struct.pack('<I',val)
segs=[];s=ida_segment.get_first_segment_ea()
while s!=0xffffffffffffffff:
 seg=ida_segment.getseg(s); data=ida_bytes.get_bytes(seg.start_ea,seg.end_ea-seg.start_ea) or b'';segs.append((seg.start_ea,seg.end_ea,ida_segment.get_segm_name(seg),data));s=ida_segment.get_next_segment_ea(s)
for a,b,n,d in segs:
 pos=0; hits=[]
 while True:
  pos=d.find(needle,pos)
  if pos<0:break
  hits.append(a+pos);pos+=1
 if hits:
  print(n,'dword refs',[(hex(x),hex(x-12),[hex(struct.unpack_from('<I',ida_bytes.get_bytes(x-12,24),j)[0]) for j in (0,4,8,12,16,20)]) for x in hits[:30]],flush=True)
idapro.close_database(False)
