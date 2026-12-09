"""Rebuild the instruction listing and verification.json from the local PE and captures."""
import datetime as dt
import json
import os
import struct
from collections import Counter
from itertools import combinations

os.environ.setdefault('OMP_NUM_THREADS', '2')
import numpy as np
import pandas as pd
from audit_sites import OUT, ROOT, SITES, audit, rtti_names
from reimpl_valuation_v3 import CAP, REP_TABLE, cap_branch, cached_max_branch, empirical_predictions, floor_cap_branch, position_mask, reputation_quote, update_slot
from audit_sites import GameCode


def load_json(path):
    return json.loads(path.read_text(encoding='utf8'))


def date(raw):
    year, day = raw >> 16, raw & 511
    if not 1901 <= year <= 2200 or not 1 <= day <= 366:
        return None
    result = dt.date(year, 1, 1) + dt.timedelta(days=day - 1)
    return result if result.year == year else None


def snapshot(path):
    meta = load_json(path / 'meta.json')
    now = date(meta['current_date_raw'])
    base = int(meta['module_base'], 16)
    data = (path / 'players_sample.bin').read_bytes()
    records = []
    for row in load_json(path / 'players_sample.json'):
        start = row['bin_offset']
        end = start + row['bin_size']
        raw = memoryview(data)[start:end]
        def field(offset, fmt):
            return struct.unpack_from('<' + fmt, raw, offset)[0]
        vt = field(0, 'Q') - base
        assert vt == int(row['vt_rva'], 16) and vt in (0x4e893d8, 0x50eaaf8)
        hybrid = vt == 0x50eaaf8
        shift = 0xf8 if hybrid else 0
        dob = date(field(0x310 + shift, 'I'))
        assert dob and 10 <= now.year - dob.year <= 90
        contract = field(0x330 + shift, 'Q')
        expiry = None
        if 'contract_bin_offset' in row and contract and int(row['contract_ptr'], 16) == contract:
            offset, size = row['contract_bin_offset'], row['contract_bin_size']
            assert end <= offset and offset + size <= len(data)
            if size >= 0x4c and struct.unpack_from('<Q', data, offset)[0] == base + 0x4c5dfb8:
                expiry = date(struct.unpack_from('<I', data, offset + 0x48)[0])
        team = field(0x130, 'Q')
        records.append(dict(uid=field(0x294 + shift, 'I'), ptr=int(row['ptr'], 16), hybrid=hybrid, dob=dob.toordinal(), age=now.year-dob.year-((now.month, now.day)<(dob.month, dob.day)), ca=field(0x264,'h'), pa=field(0x266,'h'), rep=field(0x25e,'h'), home_rep=field(0x260,'h'), world_rep=field(0x262,'h'), value=field(0x234,'i'), quote=reputation_quote(field(0x260,'h'), position_mask(struct.unpack_from('<15b',raw,0x150))), packed=field(0x1f4,'i'), team=team, contract=contract, has_team=bool(team), has_contract=bool(contract), expiry=expiry.toordinal() if expiry else np.nan, expiry_days=(expiry-now).days if expiry else np.nan))
    frame = pd.DataFrame(records).set_index('uid')
    assert frame.index.is_unique
    assert len(frame) == meta['players_sampled'] and frame.ptr.is_unique
    return now, meta, frame


def state(values):
    return np.select([values == -1, values == 0, values == CAP], ['-1','0','300M'], default='ordinary')


def stat(y, pred):
    y, pred = np.asarray(y, dtype=float), np.asarray(pred, dtype=float)
    if not len(y): return {'n': 0}
    e = np.abs(pred-y)
    ss = np.square(y-y.mean()).sum()
    return dict(n=len(y), r2=float(1-np.square(e).sum()/ss) if ss else None, mae=float(e.mean()), median_relative=float(np.median(e[y!=0]/np.abs(y[y!=0]))) if (y!=0).any() else None, relative_n=int((y!=0).sum()), exact=float((e==0).mean()))


def cross(frame):
    counts = Counter(zip(state(frame.value), frame.has_team, frame.has_contract))
    return dict(n=len(frame), hybrid=int(frame.hybrid.sum()), expiry_known=int(frame.expiry.notna().sum()), value_range=[int(frame.value.min()),int(frame.value.max())], states_by_team_contract={'/'.join(map(str,k)):v for k,v in sorted(counts.items())}, ca_band_medians={str(k):float(v) for k,v in frame.groupby(frame.ca//20).value.median().items()})


def transition(old, new, exclude):
    when, meta, a = old
    then, endmeta, b = new
    assert meta['pid'] == endmeta['pid']
    common = a.index.intersection(b.index)
    a,b=a.loc[common],b.loc[common]
    same=(a.ptr==b.ptr)&(a.dob==b.dob)&(a.hybrid==b.hybrid)
    natural=same&~a.ptr.isin(exclude)
    a,b=a.loc[natural],b.loc[natural]
    dv=b.value-a.value
    oldstate,newstate=state(a.value),state(b.value)
    def group(mask):
        delta=dv[mask]
        return dict(n=len(delta), changed=int((delta!=0).sum()), up=int((delta>0).sum()), down=int((delta<0).sum()), median_delta=float(delta.median()) if len(delta) else None, median_abs_change=float(delta[delta!=0].abs().median()) if (delta!=0).any() else None)
    cohorts={'all':np.ones(len(a),dtype=bool),'birthday':a.age<b.age,'same_age':a.age==b.age,'ca_up':b.ca>a.ca,'ca_down':b.ca<a.ca,'ca_same':b.ca==a.ca,'rep_up':b.rep>a.rep,'rep_down':b.rep<a.rep,'rep_same':b.rep==a.rep,'team_changed':a.team!=b.team,'contract_changed':a.contract!=b.contract,'expiry_extended':b.expiry>a.expiry,'expiry_shortened':b.expiry<a.expiry,'expiry_unchanged_known':b.expiry==a.expiry,'expiry_le_365_at_start':a.expiry_days.between(0,365),'expiry_366_730':a.expiry_days.between(366,730),'expiry_gt_730':a.expiry_days>730,'baseline_fields_constant':(a.ca==b.ca)&(a.rep==b.rep)&(a.home_rep==b.home_rep)&(a.world_rep==b.world_rep)&(a.age==b.age)&(a.contract==b.contract)&(a.team==b.team)&(a.expiry==b.expiry)}
    persistence=a.value.to_numpy(); yy=b.value.to_numpy()
    lag=[update_slot(v,c) for v,c in zip(b.packed,a.value)]
    return dict(days=(then-when).days,matched_uid=len(common),identity_rejected=int((~same).sum()),perturbed_excluded=int((same&~natural).sum()),cohorts={k:group(mask) for k,mask in cohorts.items()}, transitions=dict(Counter(map('->'.join,zip(oldstate,newstate)))), persistence=stat(yy,persistence), persistence_changed=stat(yy[yy!=persistence],persistence[yy!=persistence]), endpoint_packed_slot_test=stat(yy,lag))


def main():
    sites=audit(); names=rtti_names(); directory=ROOT/'captures'; w4=directory/'wave4_fm27'; w2=directory/'wave2_dynamic'
    all_snaps={p.name:snapshot(p) for p in [*w2.glob('clean_snap_*'),*w4.glob('snap_*')] if p.is_dir()}
    excluded={int(r['ptr'],16) for r in load_json(w2/'perturbations_clean_results.json')}
    intervals={}
    for prefix in ['clean_snap_', 'snap_']:
        keys=sorted((k for k in all_snaps if k.startswith(prefix)),key=lambda k: all_snaps[k][0])
        for k,l in combinations(keys,2):
            intervals[k+'->'+l]=transition(all_snaps[k],all_snaps[l],excluded if prefix=='clean_snap_' else set())
    key=max((k for k in all_snaps if k.startswith('snap_')),key=lambda k:all_snaps[k][0]); target=all_snaps[key][2]
    train=all_snaps['clean_snap_t30'][2]; train=train.loc[~train.ptr.isin(excluded)]
    pred=empirical_predictions(train,target); y=target.value.to_numpy(); ordinary=(y>0)&(y<CAP)
    hooks=load_json(w4/'valuation_inline_hooks.json'); missing=sorted({'snap_t_jan','snap_t_feb','snap_t_apr'}-set(all_snaps))
    asm=(OUT/'functions.asm').read_text(encoding='utf8')
    checks={'requested_sites':len(sites[:23])==23 and [int(s['rva'],16) for s in sites[:23]]==list(SITES),'all_extents_decoded':all(s['linear_decoded_bytes']==s['extent_bytes'] for s in sites),'width_corrections':sites[11]['instruction'].startswith('mov word ptr') and sites[22]['instruction'].startswith('mov qword ptr'),'both_16_slot_blocks':all(f'dword ptr [rcx + {start+4*i:#x}], {reg}' in asm.split('; '+mark)[-1].split('\n;')[0] for start,reg,mark in [(0x22c,'eax','FM27 0x1407f20'),(0x1e8,'r9d','FM24 0x2625970')] for i in range(16)),'hysteresis_edges':all(update_slot(a,b)==c for a,b,c in [(1000,26000,26000),(1000,26001,1000),(300000,250000,250000),(300000,250001,300000),(2147483647,0,2147483647),(-50000,-25001,-25001)]),'core_local_branches':cap_branch(CAP+1)==CAP and floor_cap_branch(999)==0 and floor_cap_branch(1000)==1000 and cached_max_branch(3,0,-1)==0 and cached_max_branch(3,1,1)==3,'hook_records':len(hooks)==2 and all(h['total_hits']==len(h['events'])==0 for h in hooks.values()),'sample_target':len(target)>=13360,'other_writer': '00ee72e6  c78534020000ffffffff' in asm,'baseline_finite':bool(np.isfinite(pred).all())}
    binary = GameCode(ROOT/'bin/game_plugin.dll', b'.xtext')
    checks['reputation_table'] = struct.unpack('<21i', binary.pe.get_data(0x4e8a06c,84)) == REP_TABLE
    binary.pe.close()
    checks['reputation_edges'] = reputation_quote(5000, 0x800) == 300000 and reputation_quote(5001, 0x800) == 400200 and position_mask([20]*15) == 1
    report=dict(conditional_quote_test=stat(y,target.quote),conditional_quote_ordinary=stat(y[ordinary],target.quote[ordinary]),sentinel_ranges={s:{field:[int(sub[field].min()),float(sub[field].median()),int(sub[field].max())] for field in ['age','ca','rep']} for s in ['-1','0','300M','ordinary'] for sub in [target.loc[state(y)==s]]},all_pass=False,self_tests_pass=all(checks.values()),checks=checks,closure={'observed_writer_pc':False,'full_native_formula':False,'requested_milestones_missing':missing,'league_reputation_series':False},findings=['[L3-静态反汇编确认] 0x166e970 返回值沿多条路径写入 +0x234。','[L3-静态反汇编确认] 0x31546d0 属于 REGENERATION_MANAGER，调用 16 槽更新。','[L4-真机动态实锤] 两个已有入口计数均为零。','[待进一步动态验证] 逐日调度、分支选择与完整估价公式。'],sites=sites,rtti=names,hooks=hooks,snapshots={k:dict(date=m['current_date_str'],pid=m['pid'],**cross(f)) for k,(_,m,f) in all_snaps.items()},intervals=intervals,empirical_model=dict(train='clean_snap_t30',test=key,train_pool=len(train),split='UID modulo 5, same fold excluded from Wave2 training for each Wave4 player',all=stat(y,pred),ordinary=stat(y[ordinary],pred[ordinary]),by_state={s:stat(y[state(y)==s],pred[state(y)==s]) for s in np.unique(state(y))}))
    (OUT/'verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
    print(json.dumps(dict(self_tests=checks,model=report['empirical_model'],missing=missing),indent=1))
    return 0 if report['self_tests_pass'] else 1


if __name__=='__main__':
    raise SystemExit(main())
