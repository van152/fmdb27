import idapro, ida_segment, ida_funcs, ida_bytes, ida_name, ida_idaapi
import struct, json, sys
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'
rc=idapro.open_database(str(p),False)
print('open',rc,'funcs',ida_funcs.get_func_qty(),flush=True)
segs=[]
s=ida_segment.get_first_segment_ea()
while s != ida_idaapi.BADADDR:
    seg=ida_segment.getseg(s)
    if seg:
        segs.append((seg.start_ea,seg.end_ea,ida_segment.get_segm_name(seg),seg.perm))
    s=ida_segment.get_next_segment_ea(s)
execs=[(a,b) for a,b,n,perm in segs if perm&1]
print('execs',[(hex(a),hex(b)) for a,b in execs],flush=True)
runs=[]
for a,b,n,perm in segs:
    buf=ida_bytes.get_bytes(a,b-a)
    if not buf: continue
    # aligned qwords, identify pointers into executable segments that are function start/owner
    inrun=[]
    for off in range(0,len(buf)-7,8):
        v=struct.unpack_from('<Q',buf,off)[0]
        f=ida_funcs.get_func(v) if any(x<=v<y for x,y in execs) else None
        if f and f.start_ea == v:
            inrun.append((a+off,v,True))
        else:
            if len(inrun)>=3:
                runs.append((n,inrun))
            inrun=[]
    if len(inrun)>=3:runs.append((n,inrun))
print('runs',len(runs),'len>=80',sum(len(r)>=80 for _,r in runs),flush=True)
for n,r in sorted(runs,key=lambda z:-len(z[1]))[:100]:
    print(n,hex(r[0][0]),len(r),'funcstarts',sum(x[2] for x in r),'first',hex(r[0][1]),'at80',hex(r[80][1]) if len(r)>80 else '',flush=True)
idapro.close_database(False)
