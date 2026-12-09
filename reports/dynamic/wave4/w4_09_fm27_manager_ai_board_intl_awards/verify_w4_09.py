"""Offline replay for the W4-09 track. Writes results only alongside this file."""
import calendar
import datetime as dt
import hashlib
import json
import math
import random
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

sys.dont_write_bytecode = True
import reimpl_manager_board_awards as model

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures'
L3 = '[L3-静态反汇编确认]'
L4 = '[L4-真机动态实锤]'
OPEN = '[待进一步动态验证]'


def load(path):
    return json.loads(path.read_bytes())


class Checks:
    def __init__(self):
        self.results = {}

    def record(self, name, good, total):
        self.results[name] = {'passed': int(good), 'tested': int(total), 'pass_rate': good / total if total else None,
                              'ok': bool(total and good == total)}


# Pin only ranges interpreted as simulation code, and use PE section mapping for every read.
BLOCKS = (
    (0x21cbf3f,0x46,'7d0bb32f60356e1e41e310ba214e2c282ab1603f811b4ed0c1eed44ca5731c49'),
    (0x21cbfbe,0x2f,'dabb8e157c04fbbaabd9c2ba244ae4f98f88b4c9a378c3a1bb904a6b98e19f24'),
    (0x21cc1ed,0xc7,'89c1916528b64ece32937afe250cdec5bdb316b3cab93c23f2b0f5a8e9356868'),
    (0x21cc2dd,0x8f,'fc32dc3d58c303210fbc971a23b392eea9c2323606c1bbbab9fe56fe4c669ed6'),
    (0x21cc590,0x95,'31a1b9af227907ac7622545e5d90658ce4caac31b89dc0a2df783aee8cd2d60b'),
    (0x39a03cb,0x45,'dc62bceef4fce840631bf21ca2981787d6a7d2e8ef7b9484a09c3e40c2ffdf6e'),
    (0x39a061c,0x6c,'a96dae51f1958bc3592d8f52b374e196e893ecbbdbfb487ffd4039650e4693fa'),
    (0x3e32389,0x2b,'0403d3c024e5d6cabadec823cc8d386ecc51bf6484e9b047ae641002afa4872d'),
    (0x22a3810,0xa7,'b20f2e7061b257d400e0712c174a20476905f3ff942211aec1d479691689cbbb'),
    (0x156d810,0x52,'ec11cf69c10a656fff2e4343dcb464df83123442ab6c521c96ab3206807f899b'),
    (0x15869e0,0x325,'3e1100be95360d8ccff32fdb95817f67be8d05a1005230afdbbe3a433083df46'),
    (0x3dbdde0,0x205,'dc3f8a9f7bb46cdccde3c49734511476265b1bdfc21824af17c6473fa244ced6'),
    (0x3dbe374,0x35,'aa4c1c2f27c9558e62c209b76a9fd75c2149e7db245a3c55174a8043d2c9070b'),
    (0x3e140b0,0xab,'17a4cfc8ee44e50803fa7ec975d1266c6ce77620f7c0902faa844fd78e9c8b21'),
    (0x3e14170,0x1f,'2d27c36dda4afcf0cf2334db420869dff696440f278fe99b0ba4709f3117b527'))


def binary(check):
    path = ROOT/'bin/game_plugin.dll'
    cs = Cs(CS_ARCH_X86, CS_MODE_64)
    with path.open('rb') as f:
        def at(off,n):
            f.seek(off)
            return f.read(n)
        pe = struct.unpack('<I',at(60,4))[0]
        opt = pe+24
        image = struct.unpack('<Q',at(opt+24,8))[0]
        sections = {}
        n = struct.unpack('<H',at(pe+6,2))[0]
        table = opt + struct.unpack('<H',at(pe+20,2))[0]
        for k in range(n):
            row=at(table+40*k,40)
            name=row[:8].rstrip(b'\0').decode('ascii')
            if name in ('.xtext','.text','.xdata'):
                sections[name]=struct.unpack_from('<III',row,12)
        def read(rva,n):
            for start,size,raw in sections.values():
                if start <= rva and rva+n <= start+size:
                    return at(raw+rva-start,n)
            raise ValueError(f'unexpected RVA {rva:#x}')
        check.record('PE64_build',sum([at(pe,4)==b'PE\0\0',image==0x180000000,path.stat().st_size==406938072]),3)
        blocks={}
        for a,size,h in BLOCKS:
            digest=hashlib.sha256(read(a,size)).hexdigest()
            blocks[hex(a)]={'bytes':size,'sha256':digest,'match':h==digest}
        check.record('business_code_digests',sum(v['match'] for v in blocks.values()),len(blocks))
        cats=list(read(0x4f44034,7)); jumps=[0x4f45154+n for n in struct.unpack('<15i',read(0x4f45154,60))]
        expected=[0x21cbfed,0x21cc0a2,0x21cc1ed,0x21cc2b4,0x21cc2dd,0x21cc023,0x21cc13d]
        check.record('board_dispatch',int(cats==[0,1,3,4,7,11,14])+int([jumps[i] for i in cats]==expected)+int(all(v==0x21cbfbe for i,v in enumerate(jumps) if i not in cats)),3)
        vtables=[(0x4f4c7f8,'AWARD_MANAGER',0x08,0x22a3660),(0x4e59ea8,'YEAR_AWARD_DATA',0x28,0x157f290),(0x4e59ea8,'YEAR_AWARD_DATA',0x88,0x15869e0),(0x4e59ea8,'YEAR_AWARD_DATA',0x90,0x1586d10),(0x4f4cb28,'MONTH_AWARD_DATA',0x28,0x156c1a0),(0x4f4cb28,'MONTH_AWARD_DATA',0x88,0x156d810),(0x4f4cb28,'MONTH_AWARD_DATA',0x90,0x156d850),(0x4e74ae8,'JOB_INTERVIEW_MANAGER_APPLIED_FOR_JOB',8,0x3e140b0),(0x4e74b78,'JOB_INTERVIEW_CAN_NEGOTIATE_CLUB_VISION',8,0x3e14170),(0x4e746f8,'JOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_SMALL',8,0x3e133a0),(0x4e74788,'JOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_LARGE',8,0x3e13710)]
        vtables.extend([(0x5204098,'PLAYER_WILLING_TO_CONSIDER_REPRESENTING_NATION_FILTER_RULE',0x98,0x30f3810),(0x4e2bb98,'COMMIT_TO_NATION_ACTION',0x28,0x3ba97e0)])
        identities=[]
        for vt,name,slot,fn in vtables:
            col=struct.unpack('<Q',read(vt-8,8))[0]-image
            sig,thisoff,_,td,_,self_rva=struct.unpack('<6I',read(col,24))
            name_bytes=b'.?AV'+name.encode()+b'@@\0'
            target=struct.unpack('<Q',read(vt+slot,8))[0]-image
            identities.append({'name':name,'vtable':hex(vt),'this_offset':thisoff,'slot':hex(slot),'target':hex(target),'ok':bool(sig==1 and self_rva==col and read(td+16,len(name_bytes))==name_bytes and fn==target)})
        check.record('RTTI_and_slots',sum(e['ok'] for e in identities),len(identities))
        refs={0x23f0bcf:0x4f5964f,0x39a4563:0x50d231e,0x39a63a6:0x50d2485,0x21cc68e:0x4f4407f,0x1d2ce55:0x4f24174,0x1d2c74c:0x4f24143,0x156c2b7:0x3dbdde0,0x158000a:0x3dbdde0,0x1586c99:0x4e5aa6c}
        edges={0x23f0426:0x22eae30,0x39a3218:0x39a58b0,0x39a40ce:0x39a58b0,0x39a4776:0x39a58b0,0x156c2a0:0x3dbe000,0x3dbe0d1:0x3dbe300,0x158610d:0x3dbe300,0x157fff3:0x1585e60,0x156c2be:0x156d9c0,0x1580011:0x156d9c0}
        edges.update({0x30f3958:0x1c64ae0,0x30f396b:0x1677ca0,0x30f3a2a:0x232abf0})
        refs[0x30f3a42]=0x4c8d850
        sites={}; cs.detail=True
        for a,t in {**refs,**edges}.items():
            ins=next(cs.disasm(read(a,15),a)); op=ins.operands[-1]
            actual=ins.address+ins.size+op.mem.disp if a in refs else op.imm
            sites[hex(a)]={'bytes':ins.bytes.hex(),'asm':ins.mnemonic+' '+ins.op_str,'target':hex(actual),'ok':actual==t}
        check.record('named_refs_and_call_edges',sum(v['ok'] for v in sites.values()),len(sites))
        constants={0x4dfd140:.55,0x4dda248:19,0x4c5bfdc:.05,0x4cbdc80:.6,0x4dda288:.4,0x4c58a74:1,0x4e216c8:500,0x4c5d3d8:.2,0x4c5ed44:.1,0x4c609a4:.5,0x4dfa0a8:.8,0x4e51bd0:1.35,0x4c58a78:100,0x4e5aa6c:.8,0x4e5aa70:.9,0x4e5aa74:.95,0x4c8d850:8.0}
        check.record('float_constants',sum(read(a,4)==struct.pack('<f',v) for a,v in constants.items()),len(constants))
    return {'level':L3,'code_windows':blocks,'categories':cats,'jump_table':[hex(x) for x in jumps],'class_slots':identities,'references':sites}


def stats(values):
    return {'n':len(values),'min':min(values),'median':float(np.median(values)),'max':max(values)}


def snapshot(folder):
    meta=load(folder/'meta.json'); base=int(meta['module_base'],16)
    people=load(folder/'players_sample.json'); data=(folder/'players_sample.bin').read_bytes(); hybrid={}
    for r in people:
        if r['vt_rva']!='0x50eaaf8' or r['shift']!=352:
            continue
        off=r['bin_offset']+0x280
        if r['bin_size']<0x280+0xde or struct.unpack_from('<Q',data,off)[0]!=base+0x50eaae0:
            raise ValueError('unexpected hybrid subobject')
        hybrid[int(r['ptr'],16)+0x280]=(data[off+32:off+96],struct.unpack_from('<HHHhh',data,off+0xd4))
    clubs=load(folder/'clubs_sample.json'); data=(folder/'clubs_sample.bin').read_bytes(); clubrows={}
    for r in clubs:
        off=r['bin_offset']; block=data[off:off+r['bin_size']]
        if len(block)!=r['bin_size'] or struct.unpack_from('<Q',block)[0]!=base+int(r['vt_rva'],16):
            raise ValueError('club identity mismatch')
        clubrows[r['ptr']]=block
    pools=load(folder/'pools_live.json')
    summary={'date':meta['current_date_str'],'pid':meta['pid'],'base':meta['module_base'],'staff_array_n':meta['arrays']['staff']['count'],'player_rows':len(people),'hybrid_rows':len(hybrid),'club_rows':len(clubs),'player_uid_distinct':len({r['uid'] for r in people}),'pool_header_used':{k:pools[k]['used'] for k in ('AWARD','NATIONAL_TEAM','INTERNATIONAL_PLAYER_DATA')}}
    return summary, hybrid, clubrows


def capture(check):
    sdoc=load(CAP/'wave1/staff_live_3000.json'); staff=sdoc['staff']; clubs=load(CAP/'wave1/clubs_corpus_5000.json')['clubs']
    s,h,c=snapshot(CAP/'wave1/live_snapshot'); fields={'jpa_2c':0x2c,'jpp_2d':0x2d,'people_mgmt_2e':0x2e,'physio_30':0x30,'sports_sci_31':0x31}
    check.record('staff_coverage',sum([len(staff)==3000,len({r['ptr'] for r in staff})==3000,sdoc['sampled']==3000,sdoc['total']==s['staff_array_n']]),4)
    check.record('staff_raw_fields',sum(bytes.fromhex(r['raw_20_60'])[off-0x20]==r[key] for key,off in fields.items() for r in staff),len(staff)*len(fields))
    check.record('staff_ca_pa_order',sum(1<=r['ca_da']<=r['pa_dc']<=200 for r in staff),len(staff))
    joined=[(r,h[int(r['ptr'],16)]) for r in staff if int(r['ptr'],16) in h]; matches=sum(x[0].hex()==r['raw_20_60'] and x[1][3:]==(r['ca_da'],r['pa_dc']) and r['vt_rva']=='0x50eaae0' for r,x in joined)
    check.record('hybrid_verified_join',int(len(joined)==18 and matches==len(joined)),1)
    check.record('hybrid_raw_and_reputation_range',sum(x[0].hex()==r['raw_20_60'] and all(0<=n<=10000 for n in x[1][:3]) for r,x in joined),18)
    # Replay the numeric threshold at observed +DA values. Helper and delta are controlled inputs.
    thresholds=[8*(250-r['ca_da']) for r in staff]
    boundary_hits=sum(model.representation_filter_tail(0,0,t,r['ca_da']) and not model.representation_filter_tail(0,0,t+1,r['ca_da']) for r,t in zip(staff,thresholds))
    check.record('filter_counterfactual_at_observed_staff_da',boundary_hits,len(staff))
    words=[struct.unpack_from('<Q',c[r['ptr']],0xa8)[0] for r in clubs]; check.record('club_low16_matches_corpus',sum((w&65535)==r['rep_0xa8'] for w,r in zip(words,clubs)),5000)
    check.record('club_coverage',int(len(c)==len(clubs)==5000)+int(len({r['ptr'] for r in clubs})==5000),2)
    report={'level':L4,'wave1':s,'staff_array_total':sdoc['total'],'staff_n':len(staff),'staff_vtables':dict(Counter(r['vt_rva'] for r in staff)),'staff_fields':{k:stats([r[k] for r in staff]) for k in [*fields,'ca_da','pa_dc']},'joined_rep':{name:stats([x[1][i] for _,x in joined]) for i,name in enumerate(['home','current','world'])},'clubs':{'n':len(clubs),'missing_uid':sum(r['uid'] is None for r in clubs),'zero_qword':words.count(0),'nonzero_aligned_qwords':sum(w!=0 and w%16==0 for w in words),'above_10000_low16':sum((w&65535)>10000 for w in words),'u32_matches':sum((w&0xffffffff)==r['rep_0xa8'] for w,r in zip(words,clubs)),'example_nonzero':hex(next(w for w in words if w)),'vtables':dict(Counter(r['vt_rva'] for r in clubs))}}
    report['counterfactual_filter_adjustment']={'input':'observed staff ca_da, substituted into resolved +DA for sensitivity only','adjustment':stats(thresholds),'labeled_decisions':0}
    def series(folders):
        snapshots=[]; differences=[]; baseline=None
        for folder in folders:
            now,hy,cl=snapshot(folder); now['folder']=folder.name; snapshots.append(now)
            if baseline:
                prev,oldh,oldc=baseline
                if prev['pid']!=now['pid'] or prev['base']!=now['base']:
                    differences.append({'to':folder.name,'paired':False}); continue
                keys=hy.keys()&oldh.keys(); clubkeys=cl.keys()&oldc.keys()
                differences.append({'to':folder.name,'hybrid_matched_address':len(keys),'hybrid_field_changes':[sum(hy[k][1][i]!=oldh[k][1][i] for k in keys) for i in range(5)],'club_matched_address':len(clubkeys),'club_changed_bytes_any':sum(cl[k]!=oldc[k] for k in clubkeys)})
            else:
                baseline=(now,hy,cl)
        return {'snapshots':snapshots,'from_first':differences}
    report['wave2']=series([CAP/'wave2_dynamic'/d for d in ('clean_snap_t0','clean_snap_t1','clean_snap_t30')]); check.record('wave2_dates',[r['date'] for r in report['wave2']['snapshots']]==['2026-d210','2026-d218','2026-d256'],1)
    folders=sorted((CAP/'wave4_fm27').glob('snap_*/meta.json'),key=lambda p:(load(p)['current_date_raw']>>16,load(p)['current_date_raw']&511)); report['wave4']=series([p.parent for p in folders]);report['wave4_missing_named_milestones']=[d for d in ('snap_t_jan','snap_t_feb','snap_t_apr') if not (CAP/'wave4_fm27'/d/'meta.json').exists()]
    report['wave4_hook_sites']={k:v['rva'] for k,v in load(CAP/'wave4_fm27/valuation_inline_hooks.json').items() if isinstance(v,dict) and 'rva' in v}
    return report


def arithmetic(check):
    day_ok=days=matches=0
    for year in range(1800,2200):
        jan=dt.date(year,1,1)
        for i in range(365+calendar.isleap(year)):
            actual=model.award_type2_calendar(year,(i+1)|0x1a00); expected=(jan+dt.timedelta(days=i)).day==1
            day_ok+=actual==expected; matches+=actual; days+=1
    check.record('calendar_vs_datetime_1800_2199',day_ok,days)
    check.record('callup_mask_all_bytes',sum(model.callup_enum_branch(n)==('0x3e323ce' if n in (2,10,24) else '0x3e323b4' if n in (3,11,25) else '0x3e3249d') for n in range(256)),256)
    rng=random.Random(409); max_error={}
    def compare(name,pairs):
        errors=[abs(a-b) for a,b in pairs]; max_error[name]=max(errors); check.record(name,sum(e==0 for e in errors),len(errors))
    def board_pairs():
        for case in (4,7,11):
            for mode in (0,1,2,3,4,255):
                for rating in range(1,21):
                    for a,b in ((1,1),(999,999),(1000,1000),(0,1200),(229,781),(-80,1720)):
                        fp=np.float32; w=fp(case==11) if mode in (1,2,3) else fp(rating-1)*fp(.55)/fp(19)+fp(.05)
                        exp=max(1,min(1000,int(fp(a)*w)+int(fp(b)*(fp(1)-w))))
                        yield model.board_mix(case,rating,mode,a,b),exp
    compare('board_mix_numpy',board_pairs())
    filter_cases = [(value, offset) for value in (-32768,0,1,100,200,32767) for offset in (-1,0,1)]
    check.record('representation_filter_boundary',sum(model.representation_filter_tail(100,45,55+8*(250-value)+offset,value)==(offset<=0) for value,offset in filter_cases),len(filter_cases))
    examples=[([],500),([None]*5,500),([(2,100)]*5,50),([(0,0)]*5,1),([(2,200),(0,800),None,None,None],500),([(2,201),(2,201),(0,401),(0,401),None],280),([(0,1000)]*4,500)]
    compare('board_case3_edges',[(model.board_case3(rows),want) for rows,want in examples])
    compare('interview_comparisons',[(model.interview_size_match(large,h,t),expected) for large,h,t,expected in [(False,None,1125,True),(False,2000,1499,False),(True,2000,2500,True),(True,2000,2501,False),(True,None,None,True)]])
    def squad_pairs():
        for score in (-3,0,1,17,100,333,999):
            for mode in (0,1,2,3):
                for flag in (0,1):
                    for alt in (0,3):
                        for present,member in ((False,False),(True,False),(True,True)):
                            factor=([.2,.1] if alt==3 else {0:[1,1],1:[.8,.4],2:[.5,.2],3:[1,1]}[mode])[flag]
                            expected=int(np.float32(score)*np.float32(factor)) if score>0 and present and member else score
                            yield model.squad_adjust(score,present,member,flag,alt,mode),expected
    compare('squad_branch_numpy',squad_pairs())
    def months():
        for d in range(256):
            for b in range(256):
                x,y=model.month_terms(2,37,d,b,-137)
                expected=int((np.float32(b)/np.float32(d))*np.float32(100)) if d else 0
                yield x,expected
                yield y,-(137//d) if d else 0
        yield model.month_terms(1,37,0,24,10)[0],37
    compare('month_unsigned_byte_grid',months())
    def years():
        fp=np.float32
        for _ in range(2500):
            r=model.YearRecord(rng.randrange(9000),rng.randrange(9000),rng.choice([None,rng.randrange(9000)]),rng.randrange(9000),rng.randrange(256),rng.randrange(256),rng.choice([0,499,649,650,949,950,1000]),bool(rng.randrange(2)),rng.randint(-150000,150000),rng.randrange(4),rng.randrange(6),rng.randrange(256),rng.randrange(256))
            v=np.clip(r.linked_a8-r.prior_1c,-300,300)
            if r.resolved_d6 is not None: v=int(fp(v)+fp(np.clip(r.resolved_d6-r.prior_1e,-300,300))*fp(.1))
            v+=r.byte25-r.byte26//2+200*(r.resolved_20 >= (650 if r.special_context else 950))
            v+=int(fp(r.resolved_20-500)*fp(1.35))+math.trunc(r.field10/1000)
            factors={1:[1,0,0,0,0,0],2:[1,.8,.9,.95,1,1]}
            w=factors.get(r.mode8c,[1]*6)[r.reverse_rank] if r.resolved_d6 is not None else 1
            v=int(fp(v)*fp(w))
            if r.byte22: v=int(fp(v)+(fp(r.byte23)/fp(r.byte22)-fp(.5))*fp(2)*fp(100))
            yield model.year_primary(r),v
    compare('year_resolved_inputs_numpy',years())
    keys=[(10,7,[1,2],(3,3)),(-10,-7,[1,2],(-3,-3)),(49,19,[],(0,0)),(50,8,[-1,1],(0,4)),(10,5,[1,-2],(0,2))];check.record('award_sort_keys',sum(model.award_sort_key(a,b,w)==v for a,b,w,v in keys),len(keys))
    return {'level':L3,'test_kind':'synthetic primitive/reference comparisons, no game decision oracle','calendar_days':days,'calendar_true':matches,'max_absolute_error_vs_reference':max_error}


def main():
    check=Checks(); result={'track':'w4_09_fm27_manager_ai_board_intl_awards','all_pass':False}
    try:
        result['binary']=binary(check); result['capture']=capture(check); result['arithmetic']=arithmetic(check)
        result['decision_models']={name:{'level':OPEN,'labeled_candidate_sets':0,'accuracy':None,'mae':None} for name in ('board_dismissal','appointment','national_callup','national_switch','award_winner')}
        result['findings']=[L3+' 董事会分派七个类别，case 3/7/11 有条件聚合。',L3+' 国家队日程与通用选人器分别定位，通用候选乘数接受虚调用结果。',L3+' 月度与年度数据各有 +0x88/+0x90 方法，特定分支共享两级排序比较器。',L4+' 同址和原始字节交叉核对兼职职员的五个连续 16 位字段。',OPEN+' 缺少可对齐的候选、各阶段输入和最终决策标签。']
        result['all_pass']=all(x['ok'] for x in check.results.values())
    except Exception as exc:
        result['error']=f'{type(exc).__name__}: {exc}'
        raise
    finally:
        result['checks']=check.results
        target=OUT/'verification.json'; temp=target.with_suffix('.tmp');temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');temp.replace(target)
        print(json.dumps({'all_pass':result['all_pass'],'failed':[k for k,v in check.results.items() if not v['ok']],'file':str(target)}))
    return 0 if result['all_pass'] else 1


if __name__=='__main__':
    sys.exit(main())
