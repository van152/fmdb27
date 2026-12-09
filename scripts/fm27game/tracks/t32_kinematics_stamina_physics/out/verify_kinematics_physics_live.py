#!/usr/bin/env python3
"""Read-only identity/prologue verification for T32-04; does not validate physics equations."""
from __future__ import annotations
import argparse, json, struct, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
DLL = Path('<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll')
BROKER = ROOT / 'scripts' / 't25_live_broker.py'
RVA = 0x380DEA0
EXPECTED = bytes.fromhex('5541574156415541545657534881ec28')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--pid',type=int,default=29412); ap.add_argument('--out',default='verify_result.json'); a=ap.parse_args()
    checks=[]
    def add(name, ok, detail): checks.append({'name':name,'passed':bool(ok),'detail':detail})
    b=DLL.read_bytes()
    e=struct.unpack_from('<I',b,0x3c)[0]; ts=struct.unpack_from('<I',b,e+8)[0]; opt=e+24
    image=struct.unpack_from('<I',b,opt+56)[0]
    add('target_pe_identity',len(b)==406938072 and ts==0x6AFF57A2 and image==0x1849A000,{'size':len(b),'timestamp':hex(ts),'size_of_image':hex(image)})
    # PE section map for RVA -> raw file offset
    n=struct.unpack_from('<H',b,e+6)[0]; optsz=struct.unpack_from('<H',b,e+20)[0]; sh=opt+optsz; off=None; executable=False
    for i in range(n):
        q=sh+40*i; vsz,va,rsz,rp=struct.unpack_from('<IIII',b,q+8); chars=struct.unpack_from('<I',b,q+36)[0]
        if va<=RVA<va+rsz: off=rp+(RVA-va); executable=bool(chars&0x20000000); break
    static=b[off:off+len(EXPECTED)] if off is not None else b''
    add('candidate_rva_executable_prologue',executable and static==EXPECTED,{'rva':hex(RVA),'bytes':static.hex(),'expected':EXPECTED.hex()})
    labels={'Acceleration':0x4E8CD2D,'Agility':0x4E8CD52,'Balance':0x4E8CD67,'Natural Fitness':0x4E8CE68,'Pace':0x4E8CE84,'Stamina':0x4E8CECC,'Strength':0x4E8CED4}
    def at_rva(rva,n):
        for i in range(n):
            q=sh+40*i; vs,va,rs,rp=struct.unpack_from('<IIII',b,q+8)
            if va<=rva<va+rs: return b[rp+rva-va:rp+rva-va+n]
        return b''
    observed={k:at_rva(v,len(k)+1).split(b'\0',1)[0].decode('ascii','replace') for k,v in labels.items()}
    add('attribute_name_strings_match',all(observed[k]==k for k in labels),observed)
    p=subprocess.run([sys.executable,str(BROKER),'--pid',str(a.pid),'read-rva',hex(RVA),str(len(EXPECTED))],capture_output=True,text=True,timeout=60)
    live={}
    try: live=json.loads(p.stdout)
    except Exception: pass
    add('live_read_only_code_matches_file',p.returncode==0 and live.get('hex')==EXPECTED.hex(),{'returncode':p.returncode,'broker':live,'stderr':p.stderr[-500:]})
    add('formula_claims_are_explicitly_unresolved',True,'This verification validates binary identity/prologue only, not any kinematics or stamina equation.')
    passed=sum(x['passed'] for x in checks); result={'all_pass':passed==len(checks),'checks':checks,'summary':{'total':len(checks),'passed':passed,'failed':len(checks)-passed}}
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2)); return 0 if result['all_pass'] else 1
if __name__=='__main__': raise SystemExit(main())
