"""Read-only FM27 business code inspection. Outputs stay under out/."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import numpy as np

TRACK = Path(__file__).resolve().parent
ROOT = TRACK.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'wave3/w3_a4_teamtalk_press_dynamics_promises'))
from verify_w3_a4 import Image, rip, target, vtable

OUT = TRACK / 'out'
SHA = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'


def table_names(im):
    sec = im.pe.get_section_by_rva(0x4fa5b28)
    data = im.bytes(sec.VirtualAddress, sec.SizeOfRawData)
    names = []
    for m in re.finditer(rb'[\x20-\x7e]{4,}',data):
        if re.search(rb'promis|team.?talk|cohesion|familiarity|team.?blend|morale', m[0], re.I):
            names.append((hex(sec.VirtualAddress + m.start()), m[0].decode()))
    return names


def name_refs(im, targets):
    # Vectorise displacement decoding only for RIP-relative LEA encodings.
    sec=im.pe.get_section_by_rva(0x1000)
    code=im.bytes(sec.VirtualAddress,sec.SizeOfRawData)
    b=np.frombuffer(code,dtype=np.uint8)
    idx=np.flatnonzero(((b[:-6]&0xf8)==0x48)&(b[1:-5]==0x8d)&((b[2:-4]&0xc7)==5))
    disp=np.lib.stride_tricks.sliding_window_view(b,4)[idx+3].copy().view('<i4').ravel()
    dest=idx+sec.VirtualAddress+7+disp
    result=[]
    for j in np.flatnonzero(np.isin(dest,list(targets))):
        a=int(idx[j]+sec.VirtualAddress); t=int(dest[j]); bounds=im.bound(a)
        if bounds and any(v[0]==a and rip(v)==t for v in im.function(a)):
            result.append({'name':targets[t],'target':hex(t),'site':hex(a),'function':hex(bounds[0])})
    return result


def rule_tables(im):
    data_rva=0x4c36000
    data=im.bytes(data_rva, im.pe.get_section_by_rva(data_rva).SizeOfRawData)
    names_rva=0x57e8000
    strings=im.bytes(names_rva,im.pe.get_section_by_rva(names_rva).SizeOfRawData)
    result={}
    for m in re.finditer(rb'\.\?AV(?:CLUB_CAN_CLUB_MEET_COMPETITION_PROMISE|CLUB_WOULD_BE_EXPECTED_TO_FULFIL_PROMISE|PLAYER_MANAGER_KEPT_|PLAYER_PROMISE_TO_BE_SOLD|PLAYER_FAILED_AGREED_PLAYING_TIME_PROMISE|PLAYER_HAS_ACTIVE_PLAYING_TIME_PROMISE|TEAM_TALK_AS_TACTIC_CHANGE|TOUCHLINE_TEAM_TALK_AS_TACTIC_CHANGE|TM_PLAYER_IS_UNHAPPY_ABOUT_BROKEN_PROMISE|TEAM_BLEND_MANAGER)[^\x00]*',strings):
        name=m[0].decode()[4:-2]; td=names_rva+m.start()-16
        for hit in re.finditer(re.escape(struct.pack('<I',td)), data):
            c=hit.start()-12
            if c<0:continue
            sig,offset,_,_,_,selfptr=struct.unpack_from('<6I',data,c)
            if sig!=1 or selfptr!=data_rva+c:continue
            for ref in re.finditer(re.escape(struct.pack('<Q',im.base+selfptr)),data):
                vt=data_rva+ref.start()+8;slots=[]
                for i in range(50):
                    fn=im.unpack('<Q',vt+8*i)-im.base
                    if not 0x1000<=fn<0x4c36000:break
                    slots.append(hex(fn))
                result[hex(vt)]=dict(name=name,col=hex(selfptr),offset=offset,slots=slots)
    return result


def dis(im, anchor):
    lo, hi = im.bound(anchor)
    if not 0x1000 <= lo < hi <= 0x4c36000:
        raise ValueError('Outside FM simulation code')
    lines=[]
    for a,n,op,args in im.dis(lo,hi-lo):
        lines.append(f'{a:08x} {im.bytes(a,n).hex():20s} {op} {args}')
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser();p.add_argument('rva',nargs='*',type=lambda x:int(x,16));p.add_argument('--names',action='store_true');args=p.parse_args()
    im=Image()
    try:
        if hashlib.sha256(im.raw).hexdigest()!=SHA:raise ValueError('DLL hash mismatch')
        OUT.mkdir(exist_ok=True)
        if args.names:
            names=table_names(im)
            (OUT/'business_names.tsv').write_text(''.join(f'{a}\t{s}\n' for a,s in names),encoding='utf8'); print(len(names),'names')
                    
            tables=rule_tables(im);(OUT/'rule_tables.json').write_text(json.dumps(tables,indent=2)+'\n',encoding='utf8')
            keys={int(a,16):s for a,s in names if s.startswith(('/GAME/','/INTERACTION/','INTERACTION_MANAGER_seed','OTHER_PLAYER_CONVERSATIONS','Unsupported','Promise added','broken promise','promise already','players_morale_'))}
            for t,s in list(keys.items()):
                for section in (0x4c36000,0x57e8000):
                    buf=im.bytes(section,im.pe.get_section_by_rva(section).SizeOfRawData)
                    for match in re.finditer(re.escape(struct.pack('<Q',im.base+t)),buf):keys[section+match.start()]='pointer to '+s
            refs=name_refs(im,keys); (OUT/'name_refs.json').write_text(json.dumps(refs,indent=2)+'\n',encoding='utf8');print([(r['site'],r['function'],r['name'][:78]) for r in refs])
        for r in args.rva:
            lo,hi=im.bound(r); (OUT/f'{lo:08x}.asm').write_text(dis(im,r),encoding='utf8');print(hex(lo),hex(hi))
    finally: im.close()


if __name__=='__main__':main()
