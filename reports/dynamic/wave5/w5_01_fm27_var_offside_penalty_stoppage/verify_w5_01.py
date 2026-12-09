"""Verify FM27 image anchors, decoded tables and bounded models. Run with py -3.14."""
import hashlib
import json
import platform
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np
from analyze_rules import DLL, EXPECTED, HERE, ROOT, Image
import reimpl_match_rules as rules


ANCHORS = {
    0x12fb760:'81386c725256', 0x12fb7e0:'813852564244', 0x12fba00:'813841637356',
    0x452c523:'e898f1dcfc', 0x452c531:'48ba3000100030000000', 0x452c540:'660996c00a0000',
    0x452c55e:'e82dfddcfc', 0x452c567:'808ec00a000040', 0x452c580:'813874696555', 0x452c5ef:'808ec10a000001',
    0x14a9a2:'898638030000', 0x14a9d3:'898e34030000', 0x14a9e4:'898e3c030000',
    0x47db225:'f681d00a000010', 0x47db243:'4539973c030000', 0x47db250:'0f8cf7050000', 0x47db258:'7532',
    0x47f55d0:'6689874e030000', 0x47f55de:'f681d00a000020', 0x1b70d50:'8139724f6144',
    0x381d9b1:'410fb785d00a0000', 0x47d845d:'e81e040000', 0x47d84d3:'e8a8030000',
    0x47dac2c:'fec8', 0x47db02c:'66c7040fffff', 0x47db0d5:'0f2ec8', 0x47db0d8:'76a6',
    0x47d8914:'f686d10a000004', 0x47d8a64:'f30f104314', 0x47d8a89:'f3410f114348',
    0x47d8f07:'8b85ec540100', 0x47d8f0d:'8d7001', 0x47d8f68:'f30f104804',
    0x483e5fd:'f30f100d5bbc5900', 0x483e608:'762f', 0x483e612:'f30f580542bc5900', 0x483e628:'0f97c0',
    0x56bd5:'0fb64e68', 0x56be3:'488d151aaaf204', 0x5994e:'41fe8663010000', 0x381c408:'0fb6b763010000',
    0x126d410:'83c6fb83fe04', 0x1977ac:'410fb6866a550100', 0x19780c:'418186e0540100302a0000',
    0x197b0c:'418186e0540100100e0000', 0x197b4a:'418186e0540100100e0000',
    0x142896:'428d440101', 0x14289b:'8983e0540100', 0x47c5623:'e898ef8cfb',
    0x94f8e:'8b86ec540100', 0x94fa8:'0f4fca', 0x94fc5:'410f92c0', 0x94fe5:'898ec4520100',
    0x47c5513:'3987c4520100', 0x47c5527:'8987ec540100', 0x381af24:'f3410f2ab6ec540100',
    0x381af4e:'f6403201', 0x381b409:'0f49c8', 0x381b40c:'c1f902',
    0x454b2e5:'4588a631010000', 0x454b2fb:'49898688060000', 0x47d6fa3:'e838130000',
    0x11194a:'440180d02e0100', 0x47f5405:'8381d02e010004', 0x47c7cd3:'8386d02e010078',
    0x47cb954:'e8a77e9dfb', 0x1a390f:'f686d10a000001', 0x1a3999:'4181c6f0000000',
    0x1a3a32:'8996d02e0100', 0x1a3a41:'888ed42e0100', 0x1a3a47:'808ed72e010008',
    **{a:'ff86ec540100' for a in (0x535f3,0x7ee13,0x42d3dd4,0x47c6f91)}
}


def verify():
    image=Image()
    with DLL.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    binary=dict(path='bin/game_plugin.dll', sha256=sha, size=DLL.stat().st_size,
                image_base=hex(image.pe.OPTIONAL_HEADER.ImageBase), build=26797085)
    checks={'baseline':sha==EXPECTED and binary['size']==406938072 and binary['image_base']=='0x180000000',
            'requested_interpreter':sys.version_info[:2]==(3,14)}
    checks['report_nonempty']=(HERE/'REPORT.md').is_file() and (HERE/'REPORT.md').stat().st_size>0
    anchors={hex(a):image.get(a,len(bytes.fromhex(v))).hex()==v for a,v in ANCHORS.items()}
    checks['raw_anchor_bytes']=all(anchors.values())
    def table(a,n):
        return [a+x for x in struct.unpack(f'<{n}i',image.get(a,4*n))]
    phases=table(0x4f949e8,4)
    checks['phase_table']=phases==[0x1977cc,0x197801,0x197b01,0x197b3f]
    checks['event_table']=table(0x4f81604,30)[29]==0x5994e
    checks['worker_table']=table(0x4f946dc,5)==[0x47c5628,0x47c589d,0x47c5649,0x47c5653,0x47c5620]
    checks['stat_names']=all(image.get(a,len(s)+1)==s.encode()+b'\0' for a,s in [(0x4dfe5c3,'penalties_awarded'),(0x4dfe36a,'offside_law_id'),(0x4dfe488,'stoppage_time'),(0x4dfe4c8,'out_of_play_time')])
    def constant(a): return np.frombuffer(image.get(a,4),'<f4')[0]
    checks['pitch_constants']=all(constant(a)==np.float32(v) for a,v in [(0x4dda234,25),(0x4dda23c,16.459),(0x4dda25c,-16.459),(0x4dda260,20.13),(0x507a218,-300),(0x507a21c,300)])
    errors={}
    def sample(key,actual,expected):
        errors.setdefault(key,[]).append(abs(float(actual)-float(expected)))
    for word in range(65536): sample('law_id',rules.offside_law_id(word),2-int((word & 1024)<1))
    packed_mask=int.from_bytes(image.get(0x452c533,8),'little')
    for old in (0,0x400,0xffff):
        for m in range(256):
            for fb in range(2):
                for ex in range(2):
                    mask=0 if not 1<=m<=3 else (packed_mask >> (16*(m-1))) & 65535
                    sample('builder',rules.builder_word(old,m,fb,ex), old|mask|(fb<<6)|(ex<<8))
    for word in (0,16,32,48):
        for a,b in [(-4,4),(9,9),(7,3)]:
            for t in range(-6,13): sample('window',rules.in_clock_window(word,t,a,b),bool(word&16) and b>=t and t>=a)
    rng=np.random.default_rng(26797085)
    for equal in (False,True):
        for word in (0,1024):
            for j in range(512):
                defs=rng.integers(-50,51,11).tolist(); ball=int(rng.integers(-50,51))
                if j<5: defs=[j-2]*11; ball=2-j
                # Construct records, remove one extreme, insert special record, sort and walk.
                records=[(float(y),0) for y in defs]; sign=1 if equal else -1
                drop=max(range(len(records)),key=lambda k:sign*records[k][0]);records.pop(drop)
                records.extend([(ball,255),(0,1),(-40,1),(40,1)])
                ordered=sorted(records,key=lambda row:sign*row[0],reverse=True)
                value=sign*constant(0x4dff184)+sign*int(bool(word)); y=next(y for y,tag in ordered if tag!=1)
                adjusted=np.float32(y)+sign*int(bool(word))
                if sign*adjusted>=0: value=adjusted
                sample('geometry',rules.ordinary_reference(equal,word,defs,ball),np.float32(value))
    for side in (False,True):
        for half in (45,52.5,60):
            width=constant(0x4dda260); end=np.float32(half)+constant(0x4dda25c)
            def edges(v):return [np.nextafter(v,np.float32(-np.inf)),v,np.nextafter(v,np.float32(np.inf))]
            for x in edges(width)+edges(-width)+[0]:
                for y in edges(end)+edges(-end):
                    sample('box',rules.area_coordinate_test(x,y,half,side),width>abs(x) and (-end>y if side else y>end))
    for n in range(256):sample('event_counter', rules.penalty_stat_case(29,n),(n+1)%256)
    for phase,rva in enumerate(phases,6):
        first,second=list(image.instructions(rva,rva+24))[:2]
        for prev in (0,10801,21601,25201):
            actual=rules.phase_clock(phase,prev); expected=(first.operands[-1].imm,second.operands[-1].imm+(prev if second.mnemonic=='add' else 0))
            sample('phase_pair',int(actual!=expected),0)
    for n in range(3000):
        tick=int(rng.integers(0,30002)); floor=tick+int(rng.integers(-4,31)); points=rng.uniform(-55,55,(2,2)).astype('f4'); scale=np.float32(rng.choice([0,.25,.75,1,1.5,2])); flag=n%2
        delta=points[0]-points[1]; dist=np.sqrt(np.sum(delta*delta,dtype='f4')); ticks=max(floor-tick,int(dist*constant(0x4c5d3d8)))
        want=tick+int(np.float32(ticks+flag*(20+4*(tick%3==0)))*scale)
        sample('scheduled_tick',rules.scheduled_tick(tick,floor,*points,scale,flag),want)
    for tick in [-2147483648,-9,-1,0,1,10800,21600,28800,30121,16777217,2147483647]:
        for obj in (False,True):
            for flags in range(4):
                val=np.float32(tick)*constant(0x4ca58e0)/constant(0x4c5ed00)+constant(0x4dfd150)
                if obj and flags&1: val+=constant(0x4cbdc9c)
                sample('stoppage_stat',rules.stoppage_minutes(tick,obj,flags),val)
        for other in range(-8,9):
            diff=(tick-other+2**31)%2**32-2**31
            sample('out_of_play',rules.out_of_play_minutes(tick,other),((diff+(3 if diff<0 else 0))>>2)/60)
    for phase in (1,6,7,8,9):
        for ext in (0,1):
            low,high={(False,0):(1,3),(True,0):(4,6),(False,1):(2,6),(True,1):(8,10)}[phase in (1,7),ext]
            for step in range(1 if phase in (6,8) else low+1):
                # Replay integer operations (magic multiply, high word, SAR) on branch boundaries.
                offset=step*240; first=low*240-offset; second=high*240-offset
                for raw in [-480,0,119,120,239,240,719,1201,9999]+[p+d for p in (first,second) for d in (-1,0,1)]:
                    eax=raw
                    if raw>second: eax=((raw-second)>>2)+(high*5<<5)+(low*5<<4)-offset
                    elif raw>first: eax=((2*(raw-first)*0x55555556)>>32)+first
                    eax+=120 if phase in (6,7,8,9) else 0
                    temp=rules.i32(eax+((eax*(-0x77777777))>>32)); q=(temp>>7)+(temp<0)
                    ticks=min(0x960,max(0xf0,q*0xf0)); announced=((ticks*0x889)>>19)&255
                    sample('announced_minutes',rules.announced_minutes(raw,phase,ext,step),announced)
    groups={k:{'n':len(v),'zero':v.count(0.0),'mae':float(np.mean(v)),'p95':float(np.percentile(v,95)),'max':max(v)} for k,v in errors.items()}
    checks['fragment_regressions']=all(g['max']==0 for g in groups.values())
    rip=ROOT/'captures/wave2_dynamic';active=json.loads((rip/'rip_active_vs_idle_diff.json').read_text('utf-8-sig'))['active'];gentle=json.loads((rip/'rip_gentle_active.json').read_text('utf-8-sig'))
    samples={'synthetic':groups,'synthetic_total':sum(g['n'] for g in groups.values()),'anchors':len(anchors),'paired_native_events':0,'native_error_distribution':None,'rip_profiles':[{'unique_in_profile':j['unique_rvas'],'listed':len(j['top'])} for j in (active,gentle)]}
    artifact=all(checks.values()); closed={'VAR':False,'offside':False,'penalty':False,'stoppage':False}
    return dict(all_pass=artifact and all(closed.values()),artifact_verification_pass=artifact,exact_engine_closed=all(closed.values()),samples=samples,checks=checks,scope={'closure_by_subsystem':closed,'test_oracle':'静态指令、表项及独立合成对照；无逐事件真机 oracle','python':platform.python_version()},binary=binary,anchor_checks=anchors)


if __name__=='__main__':
    result=verify(); output=HERE/'verification.json'; temp=output.with_suffix('.tmp');temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf-8');temp.replace(output)
    print({k:result[k] for k in ('artifact_verification_pass','exact_engine_closed','all_pass')},result['samples']['synthetic_total'])
    if not result['artifact_verification_pass']: print(result['checks'],[a for a,v in result['anchor_checks'].items() if not v]);sys.exit(1)
