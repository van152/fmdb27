"""Resolve named FM27 business rules via x64 MSVC RTTI and inspect their methods."""
from pathlib import Path
import bisect
import re
import hashlib
import json
import mmap
import struct
import capstone
import pefile

OUT = Path(__file__).resolve().parent
DLL = OUT.parents[1] / 'bin/game_plugin.dll'
SHA = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
TYPES = ('IS_TRANSFER_OFFER_NEGOTIABLE', 'PLAYER_FAILED_CONTRACT_NEGOTIATIONS_FAILED_AI_WALKED_AWAY_RULE', 'CLUB_PLAYER_SALES_COUNT_TOWARDS_FFP_REGULATIONS_RULE', 'CLUB_CLOSE_TO_ADMINISTRATION', 'CLUB_FFP_SANCTION_INFO@db', 'FINANCIAL_FAIR_PLAY_MANAGER', 'CLUB_SQUAD_NEEDS_STRENGTHENING_RULE', 'CLUB_ALLOW_TRANSFER_BUDGET_RULE', 'PLAYER_HAS_SET_ASKING_PRICE_WHICH_REFLECTS_RELEASE_CLAUSE_RULE', 'TRANSFER_OFFER_ACCEPTED_RESPONSE', 'TRANSFER_OFFER_REJECTED_RESPONSE')
TYPES += ('LEAGUE_FATE_ACTION_TEAM_POINTS_DEDUCTED@sicomps','TRANSFER_EMBARGO_NEWS','FFP_END_OF_COMPETITION_BAN_NEWS','RECRUITMENT_FOCUS_LOW_DEPTH_BASIC_SUGGESTION','RECRUITMENT_FOCUS_LOW_ABILITY_BASIC_SUGGESTION','RECRUITMENT_FOCUS_YOUNG_PLAYERS_BASIC_SUGGESTION')
WINDOWS = [(0x15f7950,0x15f7953),(0x119b4b0,0x119b5b0),(0x2572180,0x2572210),(0x3e2aa9e,0x3e2aaea),(0x3e10e12,0x3e10e2e),(0x2542138,0x25421a7),(0x3e0e5d9,0x3e0e5e2),(0x14758cb,0x14758f2),(0x143d025,0x143d059),(0x166e970,0x166e988),(0xdbb7d0,0xdbb7e1),(0x25422d6,0x25422e2)]

def inspect():
    with DLL.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as raw:
        digest = hashlib.sha256(raw).hexdigest()
        if digest != SHA: raise ValueError('FM27 build hash mismatch')
        pe = pefile.PE(data=raw,fast_load=True)
        base = pe.OPTIONAL_HEADER.ImageBase
        sections = {s.Name.rstrip(b'\0').decode(): s for s in pe.sections}
        rdata, data = sections['.text'], sections['.xdata']
        def hits(sec, needle):
            start = sec.PointerToRawData
            end = start + sec.SizeOfRawData
            pos = raw.find(needle,start,end)
            while pos >= 0:
                yield sec.VirtualAddress + pos - start
                pos = raw.find(needle,pos+1,end)
        dec = capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
        def decode(a,b):
            return [[hex(i.address),i.bytes.hex(),i.mnemonic+' '+i.op_str] for i in dec.disasm(pe.get_data(a,b-a),a)]
        pd = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        bounds = {a:b for a,b,_ in struct.iter_unpack('<III',pe.get_data(pd.VirtualAddress,pd.Size))}
        starts = sorted(bounds)
        labels = {0x5092258:'PROCESSING_SANCTIONS',0x5092287:'PROCESSING_FFP_PERIODS',0x4ef6758:'CALCULATING_ROUGH_STATS_AND_FFP_PROJECTIONS',0x4ef65a5:'RECALCULATE_FFP_RUNNING_TOTAL_STATUS',0x4ef6660:'finance_regulation loan',0x4df22bc:'breach_allowance_percentage'}
        xrefs = []
        for left,right in [(0x1000,0x4990000)]:
            block=pe.get_data(left,right-left)
            for m in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',block):
                a=left+m.start()
                target=a+7+struct.unpack_from('<i',block,m.end())[0]
                if target not in labels: continue
                entry=starts[bisect.bisect_right(starts,a)-1]
                if a>=bounds[entry]: continue
                instructions=decode(entry,bounds[entry])
                positions=[i for i,row in enumerate(instructions) if int(row[0],16)==a]
                if positions:
                    i=positions[0]
                    xrefs.append(dict(label=labels[target],target=hex(target),entry=hex(entry),site=hex(a),context=instructions[max(0,i-4):i+35]))
        types, methods = {}, {}
        for name in TYPES:
            rows=[]
            for label in hits(data,('.?AV'+name+'@@\0').encode()):
                td=label-16
                for ref in hits(rdata,struct.pack('<I',td)):
                    col=ref-12
                    sig,off,_,_,_,self_rva=struct.unpack('<6I',pe.get_data(col,24))
                    if sig!=1 or off or self_rva!=col: continue
                    for ptr in hits(rdata,struct.pack('<Q',base+col)):
                        vt=ptr+8
                        slots=[]
                        for j in range(64):
                            fn=struct.unpack('<Q',pe.get_data(vt+8*j,8))[0]-base
                            if fn<0 or fn>=0x4b00000: break
                            slots.append(hex(fn))
                            if fn in bounds and j<12:
                                methods[hex(fn)] = decode(fn,min(bounds[fn],fn+2200))
                        rows.append(dict(type_descriptor=hex(td),locator=hex(col),vtable=hex(vt),slots=slots))
            types[name]=rows
        return dict(binary=dict(sha256=digest,size=len(raw),image_base=hex(base)),types=types,label_xrefs=xrefs,methods=methods,windows={hex(a):decode(a,b) for a,b in WINDOWS})

if __name__=='__main__':
    result=inspect()
    dest=OUT/'out/rules.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(result,indent=1),encoding='utf-8')
    print({k:[r['slots'][:7] for r in v] for k,v in result['types'].items()})
