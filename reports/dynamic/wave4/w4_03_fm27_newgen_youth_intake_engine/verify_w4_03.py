"""Offline verification. Output is always relative to this script."""
import bisect
import calendar
from collections import Counter
import json
from pathlib import Path
import random
import struct

import capstone
import numpy as np
import pefile
from scipy.stats import ks_2samp

from reimpl_newgen_engine import (ROOT, POSITIONS, TRAITS, clamp_pair, empirical_sample, game_date,
    load_json, local_tests, non_player_calendar_gate, pcg_draw, players, recruitment_step, snapshots)

OUT = Path(__file__).resolve().parent
Q = [0, .1, .25, .5, .75, .9, 1]

def stats(v):
    return {'n':len(v), 'mean': round(float(np.mean(v)),3), 'q':np.quantile(v,Q).tolist()} if len(v) else {'n':0}

def cohort(rows):
    y = [r for r in rows.values() if 15 <= r['age'] <= 18]
    return y, {'n':len(y), 'age':dict(Counter(r['age'] for r in y)), 'birth_month':dict(Counter(r['dob'][5:7] for r in y)),
        'birth_year':dict(Counter(r['dob'][:4] for r in y)), 'birth_dates':dict(sorted(Counter(r['dob'] for r in y).items())),
        'age15_17':{k:stats([r[k] for r in y if r['age']<18]) for k in ('ca','pa')},
        'marker_subgroups':{str(bit):{k:stats([r[k] for r in y if r['marker']==bit]) for k in ('ca','pa')} for bit in (False,True)},
        'marker':sum(r['marker'] for r in y), 'ca_gt_pa':sum(r['ca']>r['pa'] for r in y), 'pa_ge150':sum(r['pa']>=150 for r in y),
        **{k:stats([r[k] for r in y]) for k in ('ca','pa','height')}, 'adjacent_230':dict(Counter(r['adjacent_230'] for r in y)),
        'ca_pa_by_age':{age:{k:stats([r[k] for r in y if r['age']==age]) for k in ('ca','pa')} for age in range(15,19)},
        'ppm_popcount':dict(Counter(r['ppm'].bit_count() for r in y)), 'ppm_bit_counts':[sum((r['ppm']>>j)&1 for r in y) for j in range(64)],
        'traits':{t:stats([r['traits'][j] for r in y]) for j,t in enumerate(TRAITS)},
        'attributes54':[stats([r['attrs'][j] for r in y]) for j in range(54)],
        'by_primary_position':{pos:{'n':len(group),'means54':np.round(np.mean([r['attrs'] for r in group],axis=0),2).tolist()} for pos in POSITIONS if (group:=[r for r in y if r['pos']==pos])}}

def diff(old,new):
    def describe(keys, pool):
        return [{'ptr':ptr,**{k:pool[ptr][k] for k in ('id','dob','age','ca','pa','marker')}} for ptr in sorted(keys)]
    shared=old.keys() & new.keys()
    return {'shared':len(shared),'added':describe(new.keys()-old.keys(),new),'removed':describe(old.keys()-new.keys(),old),
            'shared_id_changes':sum(old[x]['id']!=new[x]['id'] for x in shared), 'shared_dob_changes':sum(old[x]['dob']!=new[x]['dob'] for x in shared)}

def coverage(folder,y):
    # Use the union of every indexed player, contract and club dump, including overlap.
    ranges=[]; info=[]; clubs=set()
    for t in ('clubs','players'):
        raw=(folder/(t+'_sample.bin')).read_bytes()
        for r in load_json(folder/(t+'_sample.json')):
            ptr=int(r['ptr'],16); ranges.append((ptr,ptr+r['bin_size']))
            if t=='clubs':
                clubs.add(r['ptr']); info.append(struct.unpack_from('<Q',raw,r['bin_offset']+0x100)[0])
            if 'contract_bin_offset' in r:
                a=int(r['contract_ptr'],16); ranges.append((a,a+r['contract_bin_size']))
    merged=[]
    for l,h in sorted(ranges):
        if merged and l<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],h)
        else:merged.append([l,h])
    starts=[l for l,h in merged]
    def contains(a,size):
        i=bisect.bisect_right(starts,a)-1
        return i>=0 and a+size<=merged[i][1]
    return {'club_rows':len(info),'club_info_fields_covered':sum(bool(a) and contains(a+0x12b,3) for a in info),
            'youth_with_team':sum(bool(r['team']) for r in y), 'youth_team_rep_covered':sum(contains(int(r['team'],16)+0xa8,2) for r in y if r['team']),
            'youth_team_direct_club_matches':sum(r['team'] in clubs for r in y),'youth_untyped_390_club_matches':sum(r['club_candidate'] in clubs for r in y),
            'spearman_facilities':None,'spearman_club_rep':None}

def binary(check):
    p=pefile.PE(str(ROOT/'bin/game_plugin.dll'),fast_load=True);base=p.OPTIONAL_HEADER.ImageBase
    c=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
    # Only named simulation instructions, RTTI, and game property data are fetched.
    sites={0x1164890:'cmp byte ptr [r14 + 0x87d], 1',0x116495a:'cmp byte ptr [r14 + 0x87d], 2',0x3176a2e:'call 0x316fef0',0x3176a4b:'call 0x316b700',0x3174774:'call 0x3697020',0x317479a:'mov word ptr [rsi + 0xfe], ax',0x31747b7:'mov word ptr [rsi + 0x100], cx',
    0x316b78f:'mov edx, 0x3c8',0x316b7a4:'call 0x1644730',0x316b805:'or qword ptr [rsi + rax + 0x20], 8',0x316bb70:'mov word ptr [rsi + 0x264], cx',0x316bb9f:'mov word ptr [rsi + 0x266], ax',0x316bc3f:'inc dword ptr [rbx + rcx*4 + 0x14c]',
    0x3697122:'call 0x1164510',0x13f3908:'lea rdx, [rip + 0x3a5a8b9]',0x13f393a:'mov word ptr [rdi + 0x86c], ax',0x1166c6e:'movzx ecx, word ptr [r14 + 0x86c]',0x1166cb2:'imul rcx, rsi, 0x32',0x1166cc0:'jle 0x1167116',
    0x1165fc3:'movsx r8, byte ptr [rcx + 0x12d]',0x116602f:'movsx r9, byte ptr [rcx + 0x12c]',0x1166052:'add r9, r8',0x1166064:'imul r10, r9',0x1166068:'shr r10, 0x1f',0x1166073:'mov eax, 0x50',
    0x3698682:'movsx esi, byte ptr [rax + 0x12c]',0x36986fe:'imul rax, r9, 0x96',0x369870e:'jge 0x3698ead',0x3699bfc:'shr rsi, 0x20',0x3699c10:'call 0x112c500',0x3699c1a:'jae 0x3699d05',0x112c567:'movzx ecx, byte ptr [rcx + 0x12b]',
    0x31747ca:'call 0x316b150',0x316b437:'call 0x3644570',0x316b491:'call 0x1762ee0',0x176315d:'call 0x17590d0',0x316b4be:'movups xmmword ptr [rsi + 8], xmm0',0x36912d0:'movdqu xmmword ptr [rax + 0x150], xmm0',0x369129d:'mov qword ptr [rax + 0x18d], rcx',0x369136a:'mov dword ptr [rax + 0x22e], ecx',
    0x31547d9:'ja 0x3154a60',0x31547e2:'cmp eax, 7',0x3154986:'call 0x3156e40',0x3156f3d:'mov edx, 0x240',0x3156fa5:'lea rcx, [rip + 0x1d95f7c]',0x1407f4b:'mov dword ptr [rcx + 0x22c], eax'}
    output={}
    for a,expected in sites.items():
        assert p.get_section_by_rva(a).Name.rstrip(b'\0')==b'.xtext'
        i=next(c.disasm(p.get_data(a,15),a,count=1)); actual=i.mnemonic+' '+i.op_str
        output[hex(a)]=[i.bytes.hex(),actual];check('insn_'+hex(a),actual==expected)
    def rtti(v):
        col=struct.unpack('<Q',p.get_data(v-8,8))[0]-base
        td=struct.unpack('<I',p.get_data(col+12,4))[0];return p.get_data(td+16,80).split(b'\0')[0].decode()
    types={hex(v):rtti(v) for v in (0x4eecf28,0x4e893d8,0x504b6f8)}
    check('typed_objects',list(types.values())==['.?AVACTUAL_NON_PLAYER@db@@','.?AVACTUAL_PLAYER@db@@','.?AVREGENERATION_MANAGER@@'])
    check('vbtable_offsets',[struct.unpack('<iii',p.get_data(a,12)) for a in (0x4e893bc,0x50eaad4)]==[(-8,640,680),(-8,888,928)])
    check('rating_key',p.get_data(0x4e4e1c8,13)==b'youth_rating\0');p.close()
    return {'image_base':hex(base),'sites':output,'rtti':types}

def main():
    checks={}
    def check(name,value):checks[name]=bool(value)
    out={'static':binary(check),'quantiles':Q,'snapshots':{},'intervals':{}}
    folders=[ROOT/'captures/wave1/live_snapshot',*snapshots()]; assert len(folders)>=3
    previous=None
    for index,folder in enumerate(folders):
        meta,pool=players(folder); y,summary=cohort(pool);key=folder.name
        n=meta['arrays']['players']['count'];check(key+'_complete',len(pool)==len({r['id'] for r in pool.values()})==n==meta['players_sampled'])
        check(key+'_youth_range',len(y)>0 and all(1<=r['ca']<=r['pa']<=200 and all(1<=t<=20 for t in r['traits']) for r in y))
        out['snapshots'][key]={'date':game_date(meta['current_date_raw']).isoformat(),'pid':meta['pid'],'timestamp':meta['timestamp'],'pool':n,'youth':summary,'join':coverage(folder,y)}
        if index==0:
            corpus=load_json(ROOT/'captures/wave1/players_corpus_all.json')['players'];mismatches=sum(any(pool[r['ptr']][k]!=r[v] for k,v in [('ca','ca'),('pa','pa'),('attrs','attrs54'),('pos15','pos15')]) for r in corpus)
            out['wave1_crosscheck']={'players':len(corpus),'mismatches':mismatches};check('wave1_raw_vs_corpus',len(corpus)==n and mismatches==0)
        elif index==1:first=pool;firstmeta=meta
        else:
            check(key+'_session',(meta['pid'],meta['module_base'])==(firstmeta['pid'],firstmeta['module_base']))
            out['intervals'][prevname+' -> '+key]=diff(previous,pool)
        previous=pool;prevname=key
    out['endpoints']={'first':folders[1].name,'last':folders[-1].name,**diff(first,pool)}
    check('pool_accounting',len(first)+len(out['endpoints']['added'])-len(out['endpoints']['removed'])==len(pool))
    # Split once by unique identity within the final capture. Sampling uses only training rows.
    split=sorted(y,key=lambda r:r['id']);random.Random(403).shuffle(split);cut=len(split)*2//3
    train,hold=split[:cut],split[cut:];sim=empirical_sample(train,len(hold),404)
    check('split_disjoint',not {r['id'] for r in train}.intersection(r['id'] for r in hold))
    comparison={}
    for k in ('ca','pa'):
        a=[r[k] for r in hold];b=[r[k] for r in sim];test=ks_2samp(a,b);errors=np.abs(np.quantile(a,Q)-np.quantile(b,Q));limit=1.63*(2/len(a))**.5
        comparison[k]={'D':float(test.statistic),'p_descriptive':float(test.pvalue),'D_reference':limit,'observed_q':stats(a)['q'],'sim_q':stats(b)['q'],'abs_error':errors.tolist(),'interior_max_abs_error':float(max(errors[1:-1]))}
        check('empirical_'+k,test.statistic<=limit and max(errors[1:-1])<=15)
    out['empirical_holdout']={'train':cut,'holdout':len(hold),'sim':len(sim),'tests':comparison,'scope':'row bootstrap only; discrete repeated draws, descriptive p; no native goodness-of-fit claim'}
    mat=load_json(next((ROOT/'wave2').rglob('fm27_14x54_attr_weights_verified.json')));native=load_json(ROOT/'captures/wave2_dynamic/native_14x54_ca_matrix.json');weights={}
    for pos,item in mat['positions'].items():
        free=set(range(54));ok=True
        for level in (50,70):
            probe=native[f'base_{level}_bump_90'][pos]; d=probe['deltas_to_90'];free &= {j for j,v in enumerate(d) if v==0};ok &= d==item['probes'][str(level)]['delta_to_90'] and len(d)==54
        check('matrix_'+pos,ok and sorted(free)==item['free']);weights[pos]={'raw':item['raw_int8'],'zero_both':sorted(free),'foot_fallback':item['foot_fallback']}
    out['position_cost']={'weights':weights,'names':[v['alias'] for v in mat['attributes']],'universal_zero':sorted(set.intersection(*(set(v['zero_both']) for v in weights.values())))}
    check('pcg_reference',pcg_draw(42,55)==(0,(42*6364136223846793005+55)%(2**64)) and pcg_draw(0xffffffffffffffff,1)[0]==0xfff00001)
    check('branch_edges',local_tests(0,50,11,1)==dict.fromkeys(('rating_branch','coaching_branch','facilities_branch'),True) and not any(local_tests(0xffffffff,98,20,14).values()) and recruitment_step(79,20,20,0xffffffff)==80 and recruitment_step(0,20,20,0xffffffff)==79)
    check('clamps',clamp_pair(-3,257)==(1,200) and clamp_pair(-3,257,parameter_stage=False)==(0,200) and clamp_pair(20,2)==(20,2))
    check('calendar_days',all([d for d in range(1,366+calendar.isleap(year)) if non_player_calendar_gate(year,d)]==[209+calendar.isleap(year)] for year in range(1900,2200)))
    out.update(checks=checks,all_pass=all(checks.values()),checks_passed=sum(checks.values()),checks_total=len(checks),pass_rate=sum(checks.values())/len(checks),native_engine_fully_verified=False,
               findings=['ACTUAL_NON_PLAYER RTTI at old anchor','paired player CA/PA path and conditional youth_rating/club-info branches','15-18 age alone does not label intake','HOYD inheritance probability unresolved'])
    path=OUT/'verification.json';temp=path.with_suffix('.tmp');temp.write_text(json.dumps(out,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8');temp.replace(path)
    print(out['checks_passed'], '/',len(checks),'failed:',[k for k,v in checks.items() if not v]);return not out['all_pass']

if __name__=='__main__':raise SystemExit(main())
