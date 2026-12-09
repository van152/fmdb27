"""Run with py -3.14 -B verify_w5_31.py. Only the local output directory is written."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import struct
from collections import Counter
from inspect_pe import Image, HERE, ROOT
import reimpl_mentoring_dynamics as model

NAMES = ('Adaptability','Ambition','Loyalty','Pressure','Professionalism','Sportsmanship','Temperament','Controversy')
FIELDS = dict(zip(NAMES, range(0x2f8,0x300))) | {'Determination':0x192}
EXPECTED = {'27':('4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee',406938072,0x180000000),'24':('e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48',491339776,0x140000000)}
CODE_HASH={'24':'ca7df32e05961ab0c30bfba932502df196fa14c46639ce51683ea243dc837c03','27':'0e3d62e40666a7a8900c17f701b646703734e8949e9edb24febb1333151b128b'}
RANGES={
 '27':[(0x3e253d2,0x3e25481),(0x3bbbf56,0x3bbc031),(0x3bc5317,0x3bc53ce),(0x3bc6a5b,0x3bc6a9a),(0x3bc6b48,0x3bc6bb8),(0x3bc61fd,0x3bc6217),(0x1548061,0x1548116),(0x1548860,0x1548920),(0x1548b77,0x1548bd5),(0x3e0cba0,0x3e0cba7),(0x3e0cbb0,0x3e0cbb7),(0x3008ebd,0x3008eff),(0x30090b5,0x30090cc),(0x30090e3,0x30090fb),(0x3005313,0x300536b),(0x3008918,0x3008949),(0x171cdb0,0x171ce4c),(0x171ce73,0x171cebc),(0x16609d0,0x1660b1f),(0x16ce277,0x16ce294),(0x16cf26f,0x16cf288)],
 '24':[(0x510ddcf,0x510ddf5),(0x3911517,0x391158c),(0x4d1db39,0x4d1dc0f),(0x4d1dd87,0x4d1ddc4),(0x4d1de32,0x4d1de63),(0x4d1df59,0x4d1dfd1),(0x501ecf,0x501f16),(0x3935897,0x39358f4),(0xbbbbe4,0xbbbc29),(0x2ffbe0a,0x2ffbe76),(0x2ffc710,0x2ffc7ba),(0x2ffca66,0x2ffcac4),(0x50f4252,0x50f4260),(0x50f4492,0x50f44a2),(0x3020b61,0x3020ba1),(0x3020d37,0x3020d4b),(0x3020d60,0x3020d72),(0x302044b,0x302047d),(0x38ca377,0x38ca390),(0x38cad2d,0x38cad40)]}

def digest(raw): return hashlib.sha256(raw).hexdigest()

def put(name, value):
    payload=json.dumps(value,ensure_ascii=False,indent=2)+'\n'
    path=HERE/name
    tmp=path.with_suffix('.tmp'); tmp.write_text(payload,encoding='utf-8'); tmp.replace(path)


def captures():
    cap=ROOT/'captures/wave2_dynamic'
    def load(path): return json.loads(path.read_bytes())
    omit={r['ptr'] for filename in ('perturbations_clean_results.json','perturbations_t30_results.json') for r in load(cap/filename)}
    snaps=[]; manifest=[]
    for tag in ('t0','t1','t30'):
        path=cap/('clean_snap_'+tag); meta=load(path/'meta.json'); data=(path/'players_sample.bin').read_bytes(); rows=load(path/'players_sample.json'); selected={}
        for r in rows:
            if r['shift'] or r['ptr'] in omit: continue
            i=r['bin_offset']; obj=data[i:i+0x3c8]; base=int(meta['module_base'],16)
            if struct.unpack_from('<QQ',obj)!=(base+0x4e893d8,base+0x4e893bc): raise ValueError('snapshot type mismatch')
            key=(r['ptr'],obj[0x294:0x29c]);
            if key in selected: raise ValueError('duplicate identity')
            selected[key]=([obj[o] for o in FIELDS.values()],int.from_bytes(obj[0x348:0x350],'little'))
        snaps.append(selected);manifest.append({'date':meta['current_date_str'],'pid':meta['pid'],'base':meta['module_base'],'selected':len(selected),'bin_sha256':digest(data)})
    if len({(r['pid'],r['base']) for r in manifest})!=1: raise ValueError('different sessions')
    results={}
    for i,j in ((0,1),(0,2),(1,2)):
        a,b=snaps[i],snaps[j]; keys=a.keys() & b.keys(); hist={}
        for col,name in enumerate(FIELDS):
            counts=Counter(b[k][0][col]-a[k][0][col] for k in keys)
            hist[name]=dict(sorted(counts.items()))
        results[manifest[i]['date']+'_'+manifest[j]['date']]={'n':len(keys),'delta_raw':hist,'ppm_changed':sum(a[k][1]!=b[k][1] for k in keys),'ppm_bits_gained':sum((b[k][1]&~a[k][1]).bit_count() for k in keys),'ppm_bits_lost':sum((a[k][1]&~b[k][1]).bit_count() for k in keys)}
    return {'manifest':manifest,'offsets':{k:hex(v) for k,v in FIELDS.items()},'intervals':results,'mentoring_event_labeled':0}


def replay_grade(pe, start, stop, score):
    ins={a:(n,m,o) for a,n,m,o in pe.dis(start,stop-start)}; pc=start; cl=0; al=score
    while pc<stop:
        n,m,o=ins[pc];pc+=n
        if m=='mov' and o.startswith('cl,'): cl=int(o.split(', ')[1],0)
        elif m=='cmp':
            imm=int(o.split(', ')[1],0);difference=al-(imm-256 if imm>=128 else imm)
        elif m in ('jg','jl'):
            if (difference>0 if m=='jg' else difference<0): pc=int(o,16)
        elif m=='setl': al=int(difference<0)
        elif m=='sub' and o=='cl, al': cl-=al
        else: raise ValueError((m,o))
    return cl


def verify():
    checks={'python314':sys.version_info[:2]==(3,14)};binary={};evidence={};tables={}
    truth=(ROOT/'docs/TRUTH_TABLE.md').read_text(encoding='utf-8')
    for g in ('24','27'):
        p=Image(g); expected,size,base=EXPECTED[g]; sections={k:digest(v[1]) for k,v in p.parts.items()}
        actual=None
        if g=='27':
            with p.path.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
        checks[g+'_baseline']=expected in truth and p.base==base and p.path.stat().st_size==size and sections[p.code]==CODE_HASH[g] and (g=='24' or actual==expected)
        binary[g]={'path':str(p.path.relative_to(ROOT)),'size':p.path.stat().st_size,'image_base':hex(p.base),'truth_table_sha256':expected,'measured_full_sha256':actual,'measured_sections_sha256':sections}
        blocks={hex(lo):[[hex(a),p.get(a,n).hex(),m+' '+o] for a,n,m,o in p.dis(lo,hi-lo)] for lo,hi in RANGES[g]}
        vtables={name:[[hex(v),[hex(x) for x in sl]] for v,sl in p.vtables(name)] for name in ('PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE','CLUB_HAS_GOOD_MANAGER_SUPPORT','CLUB_HAS_POOR_MANAGER_SUPPORT','PLAYER_WOULD_BE_TEAM_LEADER_IF_HE_JOINED','MENTORING_ROUNDUP_NEWS')}
        checks[g+'_rtti']=all(vtables.values()) and vtables['PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE'][0][1][1]==('0x510dd60' if g=='24' else '0x3e25350')
        head=0x5a71940 if g=='24' else 0x4f1bd48; table=p.get(head,664);tables[g]=table
        pairs=list(struct.iter_unpack('<QQ',table[:-8]));checks[g+'_pairs']=pairs==[(1<<a,1<<b) for a,b in model.PPM_PAIRS] and not any(table[-8:])
        grade=(0x2ffca9b,0x2ffcac2) if g=='24' else (0x1548bac,0x1548bd3)
        checks[g+'_grade_i8_replay']=all(replay_grade(p,*grade,s)==model.support_grade(s) for s in range(-128,128))
        sites=(0x2ffbe0a,0x2ffbe1b,0x2ffbe12,0x2ffbe24) if g=='24' else (0x154806d,0x154807d,0x1548075,0x1548086)
        def rip_target(a):
            n=p.dis(a,16)[0][1];return a+n+struct.unpack('<i',p.get(a+n-4,4))[0]
        weights=[struct.unpack('<f',p.get(rip_target(a),4))[0] for a in sites];checks[g+'_weights']=weights==list(map(model.f32,model.WEIGHTS))
        correction_sites=(0x4d1df9c,0x4d1dfaf) if g=='24' else (0x3bc6b7e,0x3bc6b8d)
        checks[g+'_group_constants']=[struct.unpack('<f',p.get(rip_target(a),4))[0] for a in correction_sites]==[0.5,50.0]
        if g=='24':
            base_table=rip_target(0x39358ad);labels=[]
            for rel, in struct.iter_unpack('<i',p.get(base_table,16)):
                labels.append(int(p.dis(base_table+rel,12)[1][3].split(', ')[1],16))
            checks['label_dispatch']=labels==[0x722bf,0x722be,0x722bd,0x722bc]
        evidence[g]={'code':blocks,'vtables':vtables,'support_weights':weights,'pair_table_rva':hex(head),'pair_table_sha256':digest(table)}
    checks['same_ppm_table']=tables['24']==tables['27'];checks['all_bit_pairs']=all(model.conflicts(1<<a,1<<b)==((a,b) in model.PPM_PAIRS or (b,a) in model.PPM_PAIRS) for a in range(64) for b in range(64))
    checks['restricted_bits']=[i for i in range(64) if model.training_ppm_add(0,i,15)]==[16,17,30,32,34,36,41,45,48,49,55] and all(model.training_ppm_add(0,i,14)==1<<i for i in range(64))
    checks['group_boundaries']=[model.group_rule_score(1,10,10,0,mode,6000,slots) for mode,slots in [(0,[None,7500]),(0,[None,6000]),(0x165,[None])]]==[(25,96),(50,96),(-50,103)]
    checks['membership_cases']=[model.membership(g,True,7,[(1,[7])]) for g in ('24','27')]==[1,2] and model.membership('24',True,7,[None,(4,[7])])==2 and model.membership('27',False,7,[])==0
    checks['leader_boundaries']=[model.would_be_team_leader(s,v) for s,v in [(8999,[]),(9000,[9000]*2),(9000,[9000]*3),(9001,[9000]*3)]]==[(False,None),(True,False),(False,False),(True,True)]
    checks['support_aggregation']=model.support_score(([100],[-40],[],[None,20]),2,3)==18 and model.support_score(([],[],[],[]),300)==100
    samples=captures();checks['snapshot_cohort']=all(v['n']>0 and all(sum(h.values())==v['n'] for h in v['delta_raw'].values()) for v in samples['intervals'].values())
    put('evidence.json',evidence); checks['files']=all((HERE/name).stat().st_size>0 for name in ('reimpl_mentoring_dynamics.py','verify_w5_31.py','inspect_pe.py','REPORT.md','evidence.json'))
    exact=False; artifacts=all(checks.values());result={'all_pass':artifacts and exact,'artifact_verification_pass':artifacts,'exact_engine_closed':exact,'binary':binary,'samples':samples|{'grade_instruction_replays':512,'ordered_ppm_bit_tests':4096},'checks':checks,'scope':{'reimplemented':['membership','group-conditioned scoring block','prospective leader comparison','manager support aggregation and grades','FM27 training PPM gate'],'open':['influence UI thresholds and weights','mentor-triggered personality update schedule and probabilities','mentor-specific PPM donor selection, position/attribute gates and success rate','incumbent hierarchy promotion and upstream component weights'],'format':'All instruction addresses are relative to the preferred PE base.'}}
    put('verification.json',result); print(json.dumps({'artifact_verification_pass':artifacts,'exact_engine_closed':exact,'failed':[k for k,v in checks.items() if not v],'intervals':[(k,v['n'],v['ppm_changed']) for k,v in samples['intervals'].items()]}));return artifacts

if __name__=='__main__':
    sys.exit(0 if verify() else 1)
