"""Replay bounded PE disassembly, constant, type and arithmetic checks with Python 3.14."""
from pathlib import Path
import hashlib
import json
import struct
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'wave4/w4_05_fm24_match_engine_oi_momentum_vs_fm27'))
from verify_w4_05 import Image, DEC, rip
import reimpl_setpieces_deep as model

MAIN_HASH = {24:'ca7df32e05961ab0c30bfba932502df196fa14c46639ce51683ea243dc837c03',27:'0e3d62e40666a7a8900c17f701b646703734e8949e9edb24febb1333151b128b'}
KINDS = ('ATTACK_CORNER','DEFEND_CORNER','ATTACK_SHOOTING_CHANCE_FK')
BODY_HASH = {24:('f3c3e7b7a6c56c00c4d1d50c900733c1946965d453d54b5c12fcff84176b86e1','3b6de39b34992d9e02e50f14f8e531954842bb1e76f68eb8a334f757663ad3f6','2b016b25bd64b5612da5f31e9761cdfcc0af9eccff7d2b70121ea5f14d6a4267'),27:('4128956af0d59a5489914ce4664afca275da18cdffe7cb9999c4d6dbf684806b','11717d17f5649f3f95cc106bc8738de9b47c142ee4d76b99c6c3080a7d4c9fa2','794b4ac7beaedb5026e4a08ea78181882ad54757f7ba338189e259cea9a6fd4a')}
ATTR = {'Jumping Reach':54,'Strength':51,'Free Kicks':50,'Heading':18,'Long Shots':19,'Technique':38,'Anticipation':32,'Bravery':58,'Decisions':33,'Positioning':35}
# Each window begins at a previously decoded instruction boundary. Ends are exclusive.
WINDOWS = {
24:{'trajectory':[(0x43ed175,0x43ed18f),(0x43ed833,0x43ed857),(0x43ed8c1,0x43ed8dd),(0x43ed944,0x43ed94b)],'header_config':[(0x4521349,0x4521358),(0x45214f2,0x4521503),(0x4522e66,0x4522e70),(0x4522f52,0x4522f70),(0x4523e62,0x4523ea4)],'routine_order':[(0x1bc62ad,0x1bc62d2),(0x1bc6306,0x1bc631b),(0x1bc63ff,0x1bc642b)],'role_and_training':[(0x437eeb2,0x437eec8),(0x437eedc,0x437eef4),(0x390b55e,0x390b585)],'collection':[(0x4eb7e97,0x4eb7eae),(0x4eb7f52,0x4eb7f5c),(0x4eb7f69,0x4eb7fb0),(0x4eb8041,0x4eb804b),(0x4eb80bb,0x4eb80ca)],'consumer':[(0x4ebb022,0x4ebb03c),(0x4ebb118,0x4ebb142),(0x4ebb284,0x4ebb290),(0x4ebb3be,0x4ebb3da),(0x4ebb4dd,0x4ebb500),(0x4ebb516,0x4ebb57b),(0x4ebb599,0x4ebb5e6)],'constructor':[(0x4ebc049,0x4ebc08d),(0x4ebc222,0x4ebc233)],'caller':[(0x3938141,0x3938150),(0x393816c,0x3938186)]},
27:{'trajectory':[(0x3e79a,0x3e7d6),(0x3f586,0x3f58e),(0x3f60c,0x3f628),(0x47babbc,0x47babc3)],'routine_order':[(0x323d7bf,0x323d7f4),(0x323d825,0x323d838),(0x323d840,0x323d880)],'role_and_training':[(0x35d3aea,0x35d3b00),(0x35d3b0d,0x35d3b17),(0x16f3323,0x16f334a)],'collection':[(0x1848880,0x184889e),(0x18488ab,0x18488d5),(0x18488ed,0x1848933),(0x184898f,0x1848995),(0x1848a20,0x1848a2f),(0x16c854e,0x16c8569)],'consumer':[(0x184a9f6,0x184aa11),(0x184aacc,0x184ab18),(0x184ac50,0x184ac6a),(0x184ad88,0x184ada4),(0x184ae18,0x184ae2a),(0x184ae43,0x184aea5),(0x184aec3,0x184af10)],'constructor':[(0x184ba18,0x184ba72),(0x184bbd4,0x184bbe1)],'caller':[(0x17391bf,0x17391ce),(0x17391e5,0x17391ff)]}}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row(im, ins):
    r = [hex(ins.address), ins.bytes.hex(), (ins.mnemonic+' '+ins.op_str).strip()]
    t = rip(ins)
    if t is not None and im.datava <= t < im.datava + len(im.data)-96:
        raw = im.get(t,96)
        token = raw.split(b'\0',1)[0]
        value = token.decode('ascii') if len(token)>=3 and all(32<=x<127 for x in token) else raw[:4].hex()
        r.extend([hex(t),value])
    return r


def extended(im, a):
    with im.path.open('rb') as f:
        h=f.read(4096)
        pe=struct.unpack_from('<I',h,60)[0]
        start=pe+24+struct.unpack_from('<H',h,pe+20)[0]
        for o in range(start,start+40*struct.unpack_from('<H',h,pe+6)[0],40):
            if h[o:o+8].rstrip(b'\0')==b'.tls$':
                size,va,raw,pos=struct.unpack_from('<4I',h,o+8)
                if va<=a and a+600<=va+min(raw,size):
                    f.seek(pos+a-va)
                    return f.read(600)
    raise ValueError(hex(a))


def named_attributes(im):
    a=0x4380020 if im.version==24 else 0x35e12c0
    ins=list(im.dis(a,im.functions[a]))
    found={}
    for j,i in enumerate(ins):
        t=rip(i)
        if t is None or not im.datava<=t<im.datava+len(im.data)-50:
            continue
        name=im.get(t,50).split(b'\0')[0].decode('ascii','replace')
        if name in ATTR:
            load=next(k for k in ins[j+1:j+15] if k.mnemonic=='mov' and k.op_str.startswith(('bl,','bpl,')))
            found[name]={'id':load.operands[1].imm,'name':row(im,i),'id_instruction':row(im,load)}
    return found


def labels(im):
    out={}
    for kind,site,n in [('corners',0xaa4f0c,6),('free kicks',0xaa4f69,7),('wide',0xaa4fba,7),('deep',0xaa500b,7)]:
        t=rip(next(im.dis(site,site+7)))
        data=im.get(t,4*n)
        names=[]
        for d, in struct.iter_unpack('<i',data):
            ins=next(im.dis(t+d,t+d+10))
            name_rva=0x576202c if ins.address==0xaa509b else rip(ins)
            names.append(im.get(name_rva,32).split(b'\0')[0].decode())
        out[kind]={'table':hex(t),'bytes':data.hex(),'labels':names}
    return out


def analyze(version,checks):
    im=Image(version)
    code_hash=sha(im.code)
    checks[f'FM{version} main code']=code_hash==MAIN_HASH[version]
    evidence={'path':str(im.path.relative_to(ROOT)),'image_base':hex(im.base),'main_code_sha256':code_hash,'sections_read':list(im.sections)+['.xcode exception directory']+(['.tls$ bounded bodies'] if version==27 else []),'representations':{}}
    for kind,expected in zip(KINDS,BODY_HASH[version]):
        td,col,vt,_=im.rtti('SET_PIECE_EFFECTIVENESS_'+kind+'_REPRESENTATION')[0]
        slot=struct.unpack('<Q',im.get(vt+16,8))[0]-im.base
        a=slot
        if version==27:
            jump=next(im.dis(a,a+5))
            if jump.mnemonic!='jmp': raise ValueError('Expected direct thunk')
            a=jump.operands[0].imm
        buf=extended(im,a) if version==27 else im.get(a,600)
        ins=[]
        for i in DEC.disasm(buf,a):
            ins.append(i)
            if i.mnemonic=='ret':break
        digest=sha(b''.join(i.bytes for i in ins))
        checks[f'FM{version} {kind} body']=digest==expected and ins[-1].mnemonic=='ret'
        evidence['representations'][kind]={'type_descriptor':hex(td),'locator':hex(col),'vtable':hex(vt),'slot2':hex(slot),'body':hex(a),'body_sha256':digest,'instructions':[row(im,i) for i in ins]}
    evidence['windows']={k:[row(im,i) for a,b in ranges for i in im.dis(a,b)] for k,ranges in WINDOWS[version].items()}
    attr=named_attributes(im)
    evidence['attributes']=attr
    checks[f'FM{version} attribute IDs']={k:v['id'] for k,v in attr.items()}==ATTR
    evidence['baseline']={}
    for key in ('setpieces','candidate_weight'):
        from verify_w4_05 import WINDOWS as prior_windows
        ranges=prior_windows[key][int(version==27)]
        evidence['baseline'][key]=[row(im,i) for a,b in ranges for i in im.dis(a,b) if i.mnemonic in ('imul','lea','mulss','addss','divss','sar','movsx')]
    for k,required in [('consumer',{'00004842','00003743','0000c842','0000803e'}),('collection',{'0000f0c1','0000803e'})]:
        checks[f'FM{version} {k} constants']=required.issubset({r[-1] for r in evidence['windows'][k] if len(r)==5})
    if version==24:
        evidence['strategy_labels']=labels(im)
        checks['FM24 decoded strategy tables']=[d['labels'] for d in evidence['strategy_labels'].values()]==[['mixed','short','near post','far post','penalty spot','six yard']]+[['mixed','short','long','near post','cross centre','far post','best header']]*3
    capture='captures/wave4_fm24/fm24_rip_active_vs_idle.json' if version==24 else 'captures/wave2_dynamic/rip_active_vs_idle_diff.json'
    raw=(ROOT/capture).read_bytes()
    data=json.loads(raw)
    evidence['capture']={'file':capture,'sha256':sha(raw),'phase_hits':{k:v.get('in_code_hits',v.get('in_gp_hits')) for k,v in data.items() if isinstance(v,dict)},'format':'RIP frequency, no paired shot, header or training observations'}
    return evidence


def arithmetic(checks):
    m=model
    fixtures=[('attack corner match',m.attack_corner((1,2,4),1,2,4),1),('corner half-count mismatch',m.attack_corner((1,2,4),0,0,5),0.1),('defend corner full',m.defend_corner((3,3,2),[3,4,7,8,12,13],2),1),('defend partial mask',m.defend_corner((0,1,0),[3,4],0),0.9),('FK count and presence',m.attacking_shooting_chance_fk(24,(2,3,1),2,[10,13,14,15]),1),('FM24 noncanonical flag',m.attacking_shooting_chance_fk(24,(0,0,2),0,[13]),1),('FM27 noncanonical flag',m.attacking_shooting_chance_fk(27,(0,0,2),0,[13]),0.9),('xy only',m.trajectory_xy_distance((2,2,999),(5,6,-777)),5),('header config',m.header_speed_setting(25,4),6.25),('geometric',m.geometric_sum_in_consumer_order([1,.5,.25]),1.3125),('rank up',m.shifted_rank(1,2,1,4,1,2),3),('rank down',m.shifted_rank(1,3,1,1,1,3),2),('rank change category',m.shifted_rank(1,3,1,1,2,4),2),('weight lower',m.weighted_representation(1,25),.5),('weight upper',m.weighted_representation(1,51),1),('collection floor',m.representation_collection_weight(80,40),0),('collection ceiling',m.representation_collection_weight(80,1),20),('frequency wrap',m.similarity(0,128),65)]
    for v,inp in ((24,10000),(27,100)):
        fixtures.append((f'FM{v} final normalization',m.effectiveness_tail(v,25,25,100,10,6,58,inp),100))
    checks['numeric fixtures']=all(abs(x-y)<1e-6 for _,x,y in fixtures)
    return [{'name':k,'actual':x,'expected':y} for k,x,y in fixtures]


def main():
    checks={'Python 3.14':sys.version_info[:2]==(3,14)}
    result={'all_pass':False,'artifact_verification_pass':False,'exact_engine_closed':False,'scope':{'closed':['routine representation comparison and selected downstream arithmetic','FM24 named delivery strategies','two-lane trajectory distance','FM24 basic_header_speed conversion'],'open':['duel winner and marking weights','zone landing distribution and first contact','direct free kick curl, wall interception, keeper and goal','named coach attribute and rehearsal to match outcome'],'level':'L3 static and offline fixtures'},'binary':{},'samples':{'paired_match_events':0,'native_outcome_error':None},'checks':checks}
    try:
        for v in (24,27):result['binary'][f'FM{v}']=analyze(v,checks)
        result['samples']['software']=arithmetic(checks)
        report=(OUT/'REPORT.md').read_text(encoding='utf8')
        checks['report and source files present']=all((OUT/name).stat().st_size>0 for name in ('REPORT.md','reimpl_setpieces_deep.py','verify_w5_24.py')) and all(s in report for s in ('[L3-静态反汇编确认]','[待进一步动态验证]','183','0x22E'))
        result['artifacts_sha256']={n:sha((OUT/n).read_bytes()) for n in ('REPORT.md','reimpl_setpieces_deep.py','verify_w5_24.py')}
    except Exception as exc:
        checks['replay finished']=False
        result['error']=repr(exc)
    result['artifact_verification_pass']=result['all_pass']=all(checks.values())
    encoded=json.dumps(result,ensure_ascii=False,separators=(',',':')).encode('utf8')
    if len(encoded)>200000: raise ValueError('Output too large')
    dest=OUT/'verification.json'
    temp=dest.with_suffix('.tmp')
    temp.write_bytes(encoded)
    temp.replace(dest)
    assert json.loads(dest.read_bytes())==result
    print('all_pass',result['all_pass'],'exact_engine_closed',result['exact_engine_closed'],'bytes',len(encoded),'failed',[k for k,v in checks.items() if not v],result.get('error',''))
    return int(not result['all_pass'])


if __name__=='__main__':
    raise SystemExit(main())
