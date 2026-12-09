"""Replay six local manifests and inspect FM27 rule bytes. Run with py -3.14 -B."""
import csv
import json
import struct
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median

sys.dont_write_bytecode = True
import reimpl_transfer_ffp as rule
import reimpl_transfer_ai as transfer
import verify_w3_a6 as finance
from inspect_rules import inspect, OUT

ROOT = OUT.parents[1]
CHECKS = {}

def check(name, value):
    CHECKS[name] = bool(value)

def save(path, data):
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    tmp.replace(path)

def distribution(values):
    values = sorted(values)
    if not values: return None
    def quantile(p):
        x = (len(values)-1)*p
        i = int(x)
        return values[i]+(x-i)*(values[min(i+1,len(values)-1)]-values[i])
    return dict(n=len(values), minimum=values[0],p10=quantile(.1),median=median(values),p90=quantile(.9),maximum=values[-1],mean=sum(values)/len(values))

def snapshot_series(folder, prefix, names):
    clubs, players, metadata = {}, {}, {}
    for name in names:
        suffix = 't_'+name if folder=='wave4_fm27' and name!='t0' else name
        path=ROOT/'captures'/folder/(prefix+suffix)
        m, people, stats = transfer.load_snap(path)
        club, spans = {}, []
        for kind in ('clubs','players'):
            data = finance.source(path/(kind+'_sample.bin'))
            for row in finance.js(path/(kind+'_sample.json')):
                ptr = int(row['ptr'],16)
                off, size = row['bin_offset'], row['bin_size']
                spans.append((ptr,ptr+size))
                if 'contract_bin_offset' in row:
                    cp = int(row['contract_ptr'],16)
                    spans.append((cp,cp+row['contract_bin_size']))
                if kind=='clubs':
                    key=(ptr,struct.unpack_from('<I',data,off+12)[0])
                    if int(row['vt_rva'],16)!=0x4e3c1c8: continue
                    if key in club or size<0x170: raise ValueError('invalid primary club')
                    club[key]=(ptr,data[off:off+size])
        for label, singleton in m['singletons'].items():
            ptr = int(singleton['ptr'],16)
            spans.append((ptr,ptr+len(finance.source(path/f'singleton_{label}.bin'))))
        from bisect import bisect_right
        merged=[]
        for start,end in sorted(spans):
            if merged and start<=merged[-1][1]: merged[-1][1]=max(end,merged[-1][1])
            else: merged.append([start,end])
        starts=[a for a,b in merged]
        coverage={}
        for label,offset in [('finance',0x150),('sponsor_container',0x130)]:
            pointers=[struct.unpack_from('<Q',buf,offset)[0] for _,buf in club.values()]
            hits=0
            for ptr in pointers:
                i=bisect_right(starts,ptr)-1
                hits+=int(i>=0 and ptr<merged[i][1])
            coverage[label]=dict(nonnull=sum(bool(p) for p in pointers),target_first_byte_captured=hits)
        info={'pointer_coverage':coverage}
        clubs[name]=club
        players[name]=people
        metadata[name]=dict(date=transfer.dt(m['current_date_raw']).isoformat(),pid=m['pid'],module=m['module_base'],raw_date=m['current_date_raw'],players=stats,finance=info['pointer_coverage']['finance'],sponsorship=info['pointer_coverage']['sponsor_container'])
    check(folder+'_same_process', len({(r['pid'],r['module']) for r in metadata.values()})==1)
    results={}
    records=[]
    for left,right in combinations(names,2):
        a,b=players[left],players[right]
        ids=a.keys()&b.keys()
        check(folder+left+right+'_identities',all(all(a[k][f]==b[k][f] for f in ('vt','dob','mirror')) for k in ids))
        counts=Counter()
        for uid in sorted(ids):
            lo,hi=a[uid],b[uid]
            kind=transfer.classify(lo,hi)
            if kind not in ('permanent_transfer_candidate','same_team_extension_candidate'): continue
            counts[kind]+=1
            records.append(dict(series=folder,first=left,last=right,uid=uid,kind=kind,old_value=lo['value'],new_value=hi['value'],old_wage=lo['wage'],new_wage=hi['wage'],old_days_left=(transfer.dt(lo['expiry'])-transfer.dt(metadata[left]['raw_date'])).days if transfer.dt(lo['expiry']) else None))
        diff=finance.club_diff(clubs[left],clubs[right],False)
        results[left+'_'+right]=dict(days=(transfer.dt(metadata[right]['raw_date'])-transfer.dt(metadata[left]['raw_date'])).days,matched=len(ids),clubs=diff['matched'],clubs_changed=diff['changed_objects'],club_rows_changed=diff['changed_rows'],candidates=dict(counts))
    return dict(snapshots=metadata,intervals=results), records

def main():
    check('python_3_14',sys.version_info[:2]==(3,14))
    static=inspect()
    save(OUT/'out/rules.json',static)
    check('binary_baseline',static['binary']['size']==406938072 and static['binary']['image_base']=='0x180000000')
    check('unique_primary_tables',all(len(v)==1 for v in static['types'].values()))
    evidence={row[0]:row for rows in [*static['methods'].values(),*static['windows'].values()] for row in rows}
    for address,code in {'0x15f7950':'b004','0x3e092d6':'80b98800000001','0x3e092e3':'4028c6','0x3e2a42d':'3c03','0x3e2a446':'410fb67e18','0x3e2a467':'fec3','0x3e0eb01':'f6400c10','0x3e0eb12':'81e1a9330300','0x3e0eb1d':'25b7310300','0x3e10edf':'80783301','0x2542143':'80d1ff','0x25721ec':'3c07','0x143d057':'f7f9'}.items():
        check('instruction_'+address,evidence.get(address,[None,None])[1]==code)
    check('offer_257_cases',[rule.negotiability(x) for x in [None,*range(256)]]==[0,2,1]+[2]*254)
    check('walk_flags_256',all(rule.ai_walked_away([(3,1,x)],1)==1+((x>>2)&1) for x in range(256)))
    check('walk_reverse_and_identity',rule.ai_walked_away([(3,1,4),(3,1,0),(3,2,4),(2,1,4)],1)==1 and rule.ai_walked_away([],1)==0)
    check('ffp_gates',[rule.player_sales_ffp(a,b,c) for a,b,c in [(False,True,[]),(True,False,[(16,0,0)]),(True,True,[]),(True,True,[(16,-128,0)]),(True,True,[(0,-1,1)]),(True,True,[(0,1,1)]),(True,True,[(0,1,0x27)]),(True,True,[(0,1,0x21)])]]==[0,1,1,2,1,2,2,1])
    check('budget_tail_256',[rule.transfer_budget_tail(x) for x in range(256)]==[2]+[1]*255)
    check('clause_minimum_and_gate',[rule.asking_price_rule(x,[(80,57,0),(100,0,0),(5,16,1),(7,15,0)]) for x in (79,80,81)]==[2,2,1])
    check('squad_demand',[rule.squad_mask_requirement([1]*h+[0]*(11-h),1) for h in range(12)]==[0,2,4,5,7,9,11,13,15,17,19,21])
    check('budget_sponsor_boundaries',rule.budget_conversion_ratio(254,7251)==85 and rule.sponsorship_share(-91,31,0)==-3)
    s4,r4=snapshot_series('wave4_fm27','snap_',('t0','hook10','d243'))
    s2,r2=snapshot_series('wave2_dynamic','clean_snap_',('t0','t1','t30'))
    save(OUT/'out/candidates.json',r4+r2)
    targets=[r for r in r4 if r['first']=='t0' and r['last']=='d243']
    expected={}
    with (transfer.OUT/'player_changes.csv').open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            if r['from']=='snap_t0' and r['to']=='snap_t_d243' and r['candidate'] in {'permanent_transfer_candidate','same_team_extension_candidate'}:
                expected[int(r['uid'])]=(r['candidate'],int(r['wage_before']),int(r['wage_after']))
    actual={r['uid']:(r['kind'],r['old_wage'],r['new_wage']) for r in targets}
    check('W4_reference_UID_class_wages',actual==expected and len(actual)==197)
    ext=[r for r in targets if r['kind']=='same_team_extension_candidate']
    check('W4_endpoint_counts',len(targets)-len(ext)==37 and len(ext)==160)
    errors=[abs(rule.clause_wage_threshold(r['old_wage'],1)-r['new_wage']) for r in ext]
    pct=[100*(r['new_wage']-r['old_wage'])/r['old_wage'] for r in ext]
    check('W4_false_uniform_raise',min(errors)>0 and sum(errors)==1116748)
    check('W2_club_reference',[s2['intervals'][p]['clubs_changed'] for p in ('t0_t1','t1_t30','t0_t30')]==[34,53,64])
    check('duration',s2['intervals']['t0_t30']['days']==46 and s4['intervals']['t0_d243']['days']==33)
    check('raw_finance_coverage',all(r['finance']['target_first_byte_captured']==0 for s in (s2,s4) for r in s['snapshots'].values()))
    check('asking_coverage',all(r['players']['ask_set']==0 for r in s4['snapshots'].values()))
    samples=dict(wave4=s4,wave2=s2,w4_extensions=dict(wage_change_percent=distribution(pct),old_days_left=distribution([r['old_days_left'] for r in ext]),fixed_raise_absolute_error=distribution(errors),down=sum(x<0 for x in pct),flat=pct.count(0),up=sum(x>0 for x in pct)),labelled_bid_rounds=0,labelled_sanctions=0,bid_prediction_error=None,sanction_prediction_error=None)
    check('report_nonempty',(OUT/'REPORT.md').is_file() and (OUT/'REPORT.md').stat().st_size>0)
    result=dict(all_pass=all(CHECKS.values()),artifact_verification_pass=all(CHECKS.values()),exact_engine_closed=False,samples=samples,checks=CHECKS,scope='Offline FM27 rule consumers, arithmetic and endpoint candidates. No observed offer rounds, ledger entries or sanctions.',binary=static['binary'],capture_sha256=finance.sources)
    save(OUT/'verification.json',result)
    print('checks',len(CHECKS),'failed',[k for k,v in CHECKS.items() if not v]);print('intervals',s4['intervals'],s2['intervals']);print('extensions',samples['w4_extensions']); print('xref',[(r['label'],r['entry'],r['site']) for r in static['label_xrefs']]);return 0 if result['all_pass'] else 1

if __name__=='__main__':
    raise SystemExit(main())
