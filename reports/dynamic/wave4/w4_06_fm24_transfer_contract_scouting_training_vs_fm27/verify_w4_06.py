"""Offline game logic comparison. Only read the two named PE sections per build."""
from pathlib import Path
import collections
import json
import struct
import re
import sys
import hashlib
import numpy as np
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAP = ROOT / 'captures/wave4_fm24'
DIS = Cs(CS_ARCH_X86, CS_MODE_64)

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

class Game:
    def __init__(self, name, code, data):
        self.sections = {}
        with (ROOT / name).open('rb') as f:
            f.seek(60)
            f.seek(struct.unpack('<I', f.read(4))[0])
            assert f.read(4) == b'PE\0\0'
            hdr = f.read(20)
            opt = f.read(struct.unpack_from('<H', hdr, 16)[0])
            self.base = struct.unpack_from('<Q', opt, 24)[0]
            headers = [f.read(40) for _ in range(struct.unpack_from('<H', hdr, 2)[0])]
            for h in headers:
                n = h[:8].rstrip(b'\0').decode()
                if n in (code, data):
                    virtual, rva, size, raw = struct.unpack_from('<4I', h, 8)
                    f.seek(raw)
                    self.sections[n] = (rva, f.read(min(virtual, size)))
        self.start, self.code = self.sections[code]
        self.ro, self.data = self.sections[data]

    def block(self, rva, size):
        n = rva - self.start
        assert 0 <= n and n + size <= len(self.code)
        return DIS.disasm(self.code[n:n+size], rva)

    def hits(self, pattern):
        return [self.start+m.start() for m in re.finditer(re.escape(pattern), self.code)]

    def show(self, rva, size):
        for ins in self.block(rva, size):
            print(f'{ins.address:08x} {ins.bytes.hex():22} {ins.mnemonic} {ins.op_str}')

def games():
    return Game('bin/fm24/fm.exe','.sdata','.idata'), Game('bin/game_plugin.dll','.xtext','.text')

L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
OPEN = '[待进一步动态验证]'

def rip_target(ins):
    assert '[rip ' in ins.op_str
    return ins.address + ins.size + struct.unpack('<i', ins.bytes[-4:])[0]

def scalar(game, site):
    ins = next(game.block(site, 15))
    assert ins.mnemonic == 'mulss'
    return struct.unpack_from('<f', game.data, rip_target(ins)-game.ro)[0]

def band(q, baseline, potential):
    tail = (110,120,135)
    if potential and baseline >= 34000:
        tail = (105,110,120)
    elif baseline >= 33000:
        tail = (106,115,125)
    elif potential and baseline >= 32000:
        tail = (108,118,130)
    return 11 + sum(q >= t for t in (40,55,70,85,95,103,*tail))

def rating_block(game, start, end, exit_high, low, result, score_reg, base_reg):
    ops = {i.address:(i.address+i.size,i.mnemonic,i.op_str.split(', ')) for i in game.block(start,end-start)}
    def run(q, baseline):
        reg = {score_reg:q, base_reg:baseline}
        pc = start
        flags = {}
        while pc not in (end,exit_high):
            nxt, op, args = ops[pc]
            dest = args[0]
            def value(key):
                return reg[key] if key in reg else int(key,0)
            if op == 'cmp':
                left,right = map(value,args)
                flags = dict(ge=left>=right, l=left<right, le=left<=right, g=left>right, ae=left>=right, b=left<right)
            elif op == 'xor':
                assert args[1]==dest
                reg[dest]=0
            elif op in ('mov','movsx'):
                reg[dest]=value(args[1])
            elif op.startswith('cmov'):
                if flags[op[4:]]: reg[dest]=value(args[1])
            elif op.startswith('set'):
                reg[dest]=int(flags[op[3:]])
            elif op == 'add':
                reg[dest]+=value(args[1])
            elif op == 'lea':
                term=args[1]
                if term=='[rcx*4 + 0x6a]': reg[dest]=106+4*reg['cl']
                elif term=='[rbp + rbp*4 + 0x73]': reg[dest]=115+5*reg['bpl']
                elif term=='[r9 + r9*4 + 0x73]': reg[dest]=115+5*reg['r9b']
                else: raise ValueError(term)
            elif op.startswith('j'):
                if op=='jmp' or flags[op[1:]]: nxt=value(dest)
            else: raise ValueError((hex(pc),op))
            pc=nxt
        return low if pc==end and low is not None else reg[result]
    return run

def static(a,b,check):
    evidence={}
    for name,g,blocks in [
        ('FM24',a,[(0x892a3a,0x892a57),(0x250cb9f,0x250cbb9),(0x250cd31,0x250cdbf),(0x250cde3,0x250cdf5),(0x250885c,0x2508882),(0x250cff4,0x250d017),(0x50b165a,0x50b1672),(0x26f8181,0x26f81b4),(0x26f829b,0x26f82c7),(0x26e31c0,0x26e31dc),(0x26b5813,0x26b5856),(0x26b5ab9,0x26b5afa),(0x38f1dfe,0x38f1e1c),(0x38f421f,0x38f42b9),(0x4f7c463,0x4f7c4a4),(0x487f03b,0x487f049),(0x487f0be,0x487f0ce),(0x487f13e,0x487f16e),(0x38f47c9,0x38f47e6)]),
        ('FM27',b,[(0x24137c0,0x24137e4),(0x2413882,0x241389a),(0x4186d51,0x4186d69),(0x1c672c2,0x1c672e4),(0x1c67301,0x1c6732b),(0x1c4ee19,0x1c4ee28),(0x100401a,0x1004053),(0x16de91d,0x16de99b),(0x3781b5a,0x3781b96),(0x3b97de2,0x3b97df0),(0x3b98260,0x3b982a7),(0x16ded4e,0x16ded6d)])]:
        evidence[name]={'sections_sha256':{k:hashlib.sha256(v).hexdigest() for k,(_,v) in g.sections.items()},'blocks':{hex(lo):[[hex(i.address),i.bytes.hex(),i.mnemonic+' '+i.op_str] for i in g.block(lo,hi-lo)] for lo,hi in blocks}}
    def instructions(g, specs):
        return all((i:=next(g.block(addr,15))).mnemonic+' '+i.op_str==expected for addr,expected in specs.items())
    check('contract cap and entry fields', instructions(a,{0x250cb9f:'movsxd rcx, dword ptr [r12 + 0x18]',0x250cba8:'cmp rcx, 0x1dcd6500',0x250cbb5:'cmovl r14, rcx',0x250cd60:'movabs r8, 0x3002778ef38',0x250cdf0:'call 0x2508840',0x2508866:'mov dword ptr [rbx], r14d',0x2508869:'mov word ptr [rbx + 4], r15w',0x250886e:'mov byte ptr [rbx + 6], r12b',0x2508872:'mov byte ptr [rbx + 7], 0',0x250887a:'add rax, 8',0x250cff4:'mov dword ptr [rcx + 0x18], edx'}) and instructions(b,{0x24137c8:'cmp rcx, 0x1dcd6500',0x24137d5:'cmovl r14, rcx',0x24137ec:'movabs r9, 0x3002778ef38',0x2413882:'mov dword ptr [rdx], r14d',0x2413885:'mov word ptr [rdx + 4], 0xffff',0x241388b:'mov byte ptr [rdx + 6], bl',0x241388e:'mov byte ptr [rdx + 7], 0',0x2413cc2:'mov dword ptr [rcx + 0x20], edx'}),L3)
    for name,g,site,labels in [('FM24',a,0x50b165a,(0x50b19c7,0x50b19d3)),('FM27',b,0x4186d51,(0x41870f6,0x4187141))]:
        found={}
        for n,(mask,label) in enumerate(zip((128,256),labels)):
            comp,jump=list(g.block(site+12*n,12)); lea=next(g.block(label,15)); target=rip_target(lea)-g.ro
            assert comp.op_str==f'rax, {hex(mask)}' and jump.mnemonic=='je' and int(jump.op_str,16)==label
            found[hex(mask)]=g.data[target:g.data.index(b'\0',target)].decode()
        evidence[name]['display_flags']=found
        check(name+' fee labels',list(found.values())==['agent fee','min fee release clause'],L3)
    # Snapshot vtables resolve both operand slots of the FM24 JPP blend.
    for vt in (0x5a4e958,0x5c7e798):
        slots=struct.unpack_from('<3Q',a.data,vt+8-a.ro)
        check('player slots '+hex(vt),[x-a.base for x in slots]==[0x2178430,0x219b670,0x2178440],L3)
    params=[(a,0x26e515c,0x26e51ff,0x26e5297,11,'r14b','di','edx'),(b,0x1c50ca6,0x1c50d53,0x1c50df2,11,'sil','ax','r13d'),(a,0x26f82fb,0x26f83ae,0x26f83ae,None,'r12b','ax','r14d'),(b,0x1c67376,0x1c67422,0x1c67422,None,'bl','ax','r14d')]
    mismatches=0
    cases=0
    for idx,args in enumerate(params):
        replay=rating_block(*args)
        for baseline in (1,28000,31999,32000,32999,33000,33999,34000,35000):
            for q in (-32768,*range(-1,201),32767):
                cases+=1
                mismatches+=replay(q,baseline)!=band(q,baseline,idx>=2)
    check('decoded CA PA ordinary bands',mismatches==0,L3)
    evidence['band_replay']={'cases':cases,'mismatches':mismatches,'match_rate':1-mismatches/cases}
    for name,g,table,targets,fsites in [('FM24',a,0x26e3294,(0x26e31c0,0x26e31ca),(0x26e5150,0x26f81a7,0x26f82ab,0x26b5874,0x250d003)),('FM27',b,0x4f1c42c,(0x1c4edf7,0x1c4ee04),(0x1c50c9a,0x1c672da,0x1c6730f,0x1003e13,0x2413cd1))]:
        data,base=(g.code,g.start) if name=='FM24' else (g.data,g.ro)
        dispatched=[table+struct.unpack_from('<i',data,table-base+4*(mode-0x50))[0] for mode in (0x62,0x63)]
        floats=[scalar(g,x) for x in fsites];evidence[name]['rip_floats']=dict(zip(map(hex,fsites),floats))
        check(name+' knowledge dispatch',dispatched==list(targets) and [next(i for i in g.block(x,12) if i.mnemonic=='mov').op_str for x in targets]==['ecx, 0x47','ecx, 0x64'] and instructions(g,({0x26e31d2:'mov eax, 0x15',0x26e31d7:'cmovne eax, ecx'} if g==a else {0x1c4ee20:'mov eax, 0x15',0x1c4ee25:'cmovne eax, ecx'})),L3)
        check(name+' score, age, JPA and wage constants',floats==[100,.5,.75,struct.unpack('<f',struct.pack('<f',.35))[0],struct.unpack('<f',struct.pack('<f',1.1))[0]],L3)
    for name,g,sites,reg in [('FM24',a,(0x26b5817,0x26b582c,0x26b5845,0x26b5a9a,0x26b5ab9),'bp'),('FM27',b,(0x1003c18,0x1003c2b,0x1003c51,0x1003de6,0x1004010),'r13w')]:
        check(name+' JPP caps',instructions(g,{addr:f'cmp {reg}, {hex(k) if k>=10 else k}' for addr,k in zip(sites,(7,10,12,14,17))}),L3)
    for g,start,end,first,count in [(a,0x38f421f,0x38f42b9,0x1c3,11),(b,0x16de91d,0x16de99b,0x1f4,9)]:
        stores=[int(i.op_str.split(' + ')[1].split(']')[0],16) for i in g.block(start,end-start) if i.mnemonic=='add' and i.op_str.startswith('byte ptr')];check('category stores '+hex(start),stores==list(range(first,first+count)),L3)
    check('height writer guards and capped CA stores',instructions(a,{0x487f041:'cmp al, 0x13',0x487f043:'jg 0x487f23d',0x487f169:'mov word ptr [r14 + 6], cx',0x4f7d535:'call 0x487f010',0x4f7c482:'cmovge r12d, ecx',0x4f7c495:'mov word ptr [r13 + 0x200], r12w'}) and instructions(b,{0x3b97de8:'cmp al, 0x13',0x3b97dea:'jg 0x3b983f2',0x3b982a4:'mov word ptr [rdi], ax',0x3782112:'call 0x3b97d70',0x3781b76:'cmovge esi, ecx',0x3781b87:'mov word ptr [r15 + 0x264], si'}),L3)
    evidence['fm24_500m_immediates']=[hex(x) for x in a.hits(struct.pack('<I',500_000_000))]
    return evidence

def u16(buf,offset):
    return struct.unpack_from('<H',buf,offset)[0]

def fm24_captures(check):
    pools=[]
    for idx in range(3):
        indexes=[]
        for t in (0,1):
            p=CAP/f'fm24_pool{idx}_t{t}'
            meta=load(p.with_suffix('.json')); data=p.with_suffix('.bin').read_bytes(); size=meta['obj_size']
            records={row['ptr']:data[row['bin_offset']:row['bin_offset']+size] for row in meta['records']}
            check(f'pool{idx} t{t} record bounds',len(data)==size*meta['dumped'] and len(records)==meta['dumped'] and all(len(x)==size for x in records.values()),L4)
            indexes.append(records)
        x,y=indexes; shared=x.keys()&y.keys()
        pools.append(dict(pool=idx,t0=len(x),t1=len(y),common_ptr=len(shared),same_bytes=sum(x[k]==y[k] for k in shared)))
        if idx==1:
            vtables={0x145c7e798,0x145a4e958}
            def typed(group):
                return [v for v in group.values() if struct.unpack_from('<Q',v)[0] in vtables]
            players=typed(x); check('pool1 typed player endpoints',len(players)==3000 and not typed(y) and not shared,L4)
            X=np.frombuffer(b''.join(players),dtype='u1').reshape(len(players),size)
            cats=X[:,0x1c3:0x1ce].view('i1');pos=X[:,0x208:0x217];outfield=pos[:,0]<14
            profile={'n':len(players),'CA_gt_PA':sum(u16(v,0x200)>u16(v,0x202) for v in players),'fields':{},'category_minmax':[[int(c.min()),int(c.max())] for c in cats.T],'GK_below_14':int(outfield.sum()),'active_cat2_cat3':[(cats[:,j]>-100).sum().item() for j in (2,3)],'active_cat2_cat3_outfield':[(cats[outfield,j]>-100).sum().item() for j in (2,3)]}
            for label,off in [('CA',0x200),('PA',0x202),('height',0x14e)]:
                values=[u16(v,off) for v in players];profile['fields'][label]=[min(values),float(np.median(values)),max(values)]
            profile['versatility_candidate']=[int(X[:,0x248].min()),int(X[:,0x248].max())]
            check('FM24 eleven category ranges and GK split',cats.min()==-100 and cats.max()==50 and profile['active_cat2_cat3_outfield']==[0,0] and np.all((pos>=1)&(pos<=20)),L4)
    weak=load(CAP/'fm24_native_weakfoot_205.json'); pospen=load(CAP/'fm24_native_pos_penalty_234.json'); matrix=load(CAP/'fm24_native_14x54_ca_matrix.json'); meta=load(CAP/'WAVE4_FM24_DONE.json')
    sweep={kind:dict(collections.Counter(r['rca'] for r in weak if r['kind']==kind)) for kind in sorted({r['kind'] for r in weak})}
    matrix_hist={k:dict(collections.Counter(value for row in block.values() for value in row['rcas_at_90'])) for k,block in matrix.items()}
    matrix_calls=sum(1+len(row['rcas_at_90']) for block in matrix.values() for row in block.values())
    check('native oracle capture counts',len(pospen)==meta['f1_oracles']['pos_pen_calls']==130 and len(weak)==205 and matrix_calls==1540 and all(len(row['rcas_at_90'])==54 for block in matrix.values() for row in block.values()),L4)
    check('foot sweeps',all(sweep[k]=={1:n} for k,n in [('mc_grid',100),('st_lf_sweep_r100',50),('st_rf_sweep_l100',50)]) and sweep['multipos']=={1:4,87:1},L4)
    hot=load(CAP/'fm24_rip_active_vs_idle.json'); hot_counts={k:v['in_code_hits'] for k,v in hot.items()}
    return dict(grade=L4,pools=pools,player_t0=profile,foot_rca_histograms=sweep,pos_penalty_rows=len(pospen),matrix_calls=matrix_calls,matrix_bump_histograms=matrix_hist,profile_hits=hot_counts)

def snapshot(path):
    meta=load(path/'meta.json'); rows=load(path/'players_sample.json'); blob=(path/'players_sample.bin').read_bytes(); base=int(meta['module_base'],16); players={}
    for r in rows:
        if r['shift']!=0: continue
        off=r['bin_offset']; obj=memoryview(blob)[off:off+r['bin_size']]; assert len(obj)==r['bin_size'] and struct.unpack_from('<Q',obj)[0]-base==int(r['vt_rva'],16)
        ptr=r['ptr']; assert ptr not in players
        players[ptr]=obj
    return meta,players

def growth(path0,path1,exclude=()):
    m0,s0=snapshot(path0);m1,s1=snapshot(path1); assert (m0['pid'],m0['module_base'])==(m1['pid'],m1['module_base'])
    common=(s0.keys() & s1.keys()) - set(exclude); stable={p for p in common if bytes(s0[p][0x294:0x298])==bytes(s1[p][0x294:0x298]) and bytes(s0[p][0x310:0x314])==bytes(s1[p][0x310:0x314])}
    def age(obj,m):
        date=m['current_date_raw']; return (date>>16)-u16(obj,0x312)-((date&511)<(u16(obj,0x310)&511))
    changes=collections.Counter(); delta=collections.Counter(); ages=collections.Counter(); older=0
    for p in stable:
        u,v=s0[p],s1[p];d=u16(v,0x22e)-u16(u,0x22e); age1=age(v,m1); older+=age1>=19
        if d:delta[d]+=1;ages[age1]+=1
        for field,off,n in [('pos',0x150,15),('cats',0x1f4,9),('ca',0x264,2),('pa',0x266,2)]:changes[field]+=u[off:off+n]!=v[off:off+n]
    return dict(dates=[m0['current_date_str'],m1['current_date_str']],same_ptr=len(common),matched=len(stable),height_delta=dict(sorted(delta.items())),changed_height_by_end_age=dict(sorted(ages.items())),age19plus_n=older,changed=changes)

def fm27_captures(check):
    path=ROOT/'captures/wave1/live_snapshot';meta=load(path/'meta.json'); rows=load(path/'players_sample.json');buf=(path/'players_sample.bin').read_bytes(); wages=[];counts=[]
    for r in rows:
        if not r.get('contract_bin_size'):continue
        off=r['contract_bin_offset']; assert r['contract_bin_size']==200 and off+200<=len(buf)
        assert struct.unpack_from('<Q',buf,off)[0]-int(meta['module_base'],16)==0x4c5dfb8
        begin,end,cap=struct.unpack_from('<3Q',buf,off+0x68);assert begin<=end<=cap and (end-begin)%8==0
        wages.append(struct.unpack_from('<i',buf,off+0x20)[0]);counts.append((end-begin)//8)
    check('FM27 actual contracts',len(wages)==9889 and sum(n>0 for n in counts)==9776 and max(wages)==3413698,L4)
    w2=ROOT/'captures/wave2_dynamic';perturb=load(w2/'perturbations_clean_results.json'); paths=[w2/('clean_snap_'+t) for t in ('t0','t1','t30')]; wave2=growth(paths[0],paths[2],[r['ptr'] for r in perturb]); snapshots=[snapshot(p)[1] for p in paths]; cases=[]
    for r in perturb:
        objects=[s[r['ptr']] for s in snapshots]; a,b,c=objects
        cases.append(dict(group=r['group'],ptr=r['ptr'],CA=[u16(o,0x264) for o in objects],PA=[u16(o,0x266) for o in objects],feet=[list(o[0x177:0x179]) for o in objects],other_attr_delta8=sum(b[0x15f+j]-a[0x15f+j] for j in range(54) if j not in (24,25)),wave2_49_attr_delta8=sum(b[0x15f+j]-a[0x15f+j] for j in range(54) if j not in (24,25,44,47,49)),positions_changed=a[0x150:0x15f]!=c[0x150:0x15f]))
    feet=[r for r in cases if r['group']=='FOOT_POS_BOOST'];ca=[r for r in cases if r['group']=='CA_REP_BOOST']
    check('FM27 intervention trajectories',len(ca)==2 and all(r['CA'][1]>r['PA'][1] and r['CA'][2]==r['PA'][2]==115 for r in ca) and sorted(r['other_attr_delta8'] for r in feet)==[-119,-87] and sorted(r['wave2_49_attr_delta8'] for r in feet)==[-120,-89] and all(r['feet'][1]==[100,100] and len(set(r['CA']))==1 for r in feet),L4)
    w4=ROOT/'captures/wave4_fm27'; blocks={}
    for p in sorted(w4.glob('snap_*')):
        if p.name=='snap_t0' or not all((p/f).is_file() for f in ('meta.json','players_sample.json','players_sample.bin')):continue
        blocks[p.name]=growth(w4/'snap_t0',p)
    check('FM27 independent longitudinal inputs',wave2['matched']>=13000 and sum(wave2['height_delta'].values())>0 and len(blocks)>=2 and all(v['matched']>0 for v in blocks.values()),L4)
    return dict(grade=L4,contracts=dict(n=len(wages),nonempty=sum(n>0 for n in counts),wage_range=[min(wages),max(wages)],wage_at_cap=wages.count(500000000)),growth_wave2=wave2,interventions=cases,growth_wave4=blocks)

def main():
    a,b=games();checks=[]
    def check(name,condition,grade): checks.append(dict(name=name,passed=bool(condition),grade=grade))
    out={'all_pass':False,'scope':'evidence checks; open outcomes are not passes'}
    try:
        out['static']=static(a,b,check);out['fm24']=fm24_captures(check);out['fm27']=fm27_captures(check)
        out['findings']={'contract':{'grade':L3,'entry_bytes':8,'fm24_wage_offset':24,'fm27_wage_offset':32,'product_cap':500000000},'stars':{'grade':L3,'shared_ordinary_thresholds':[40,55,70,85,95,103],'knowledge_CA':[21,71],'knowledge_PA':[21,100],'JPP_caps':[7,10,12,14,17]},'training':{'grade':L3,'accumulators_FM24_FM27':[11,9],'height_outer_age_max':[19,19]},'open':{'grade':OPEN,'topics':['agent fee / release amount formula','FM24 longitudinal weak-foot and retraining rates','effective height eligibility at age 19','displayed stars / uncertainty by observer'],'paired_display_labels':0,'display_mae':None,'display_hit_rate':None,'fm24_growth_pairs':0}}
    except Exception as exc:
        out['error']=repr(exc)
        raise
    finally:
        out['checks']=checks;out['passed']=sum(c['passed'] for c in checks);out['total']=len(checks);out['all_pass']='findings' in out and bool(checks) and all(c['passed'] for c in checks); out['check_pass_rate']=out['passed']/len(checks) if checks else None
        target=HERE/'verification.json';temp=target.with_suffix('.json.tmp');temp.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');temp.replace(target)
        print(f"{out['passed']}/{out['total']} checks; all_pass={out['all_pass']}")
    return 0 if out['all_pass'] else 1

if __name__=='__main__':
    sys.exit(main())
