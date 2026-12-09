"""Offline audit of build 26797085. Run with Python from any directory."""
import bisect
import hashlib
import json
import mmap
import struct
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
import capstone
import numpy as np
import pefile
from scipy.stats import spearmanr
import reimpl_finance_rep_v2 as model

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT/'captures'/'wave2_dynamic'
NAMES = ('t0', 't1', 't30')
TRIADS = ('home_25e','current_260','world_262')
checks = {}
sources = {}


def check(name, condition):
    checks[name] = bool(condition)
    if not checks[name]:
        raise ValueError(name)


def source(p):
    data = p.read_bytes()
    sources[p.relative_to(ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
    return data


def js(p):
    return json.loads(source(p))


def save(name, obj):
    dest = OUT/name
    tmp = dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':')), encoding='utf-8')
    tmp.replace(dest)


def audit_static():
    path = ROOT/'bin'/'game_plugin.dll'
    with path.open('rb') as handle, mmap.mmap(handle.fileno(),0,access=mmap.ACCESS_READ) as raw:
        pe = pefile.PE(data=raw, fast_load=True)
        sha = hashlib.sha256(raw).hexdigest()
        check('dll_sha256', sha == '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee')
        check('image', (pe.OPTIONAL_HEADER.ImageBase,pe.OPTIONAL_HEADER.SizeOfImage)==(0x180000000,0x1849a000))
        entry = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        boundaries = list(struct.iter_unpack('<III', pe.get_data(entry.VirtualAddress,entry.Size)))
        starts = [r[0] for r in boundaries]
        decoder = capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
        decoder.detail = True
        groups = {
            0x1475350:[(0x1475378,0x1475457),(0x1475457,0x1475494),(0x14754c7,0x14754cd),(0x1475504,0x147552b),(0x147558c,0x1475622),(0x1475674,0x1475694),(0x14756b9,0x14756cf),(0x14756ef,0x1475700),(0x14757d8,0x14758ad),(0x14758c7,0x14758f2),(0x1475944,0x147595b)],
            0x143caa0:[(0x143cad0,0x143caf5),(0x143cb3f,0x143cb6b),(0x143cb78,0x143cb86),(0x143cbc3,0x143cc04),(0x143cdb0,0x143cdf1),(0x143cf82,0x143cfb5),(0x143cfcc,0x143d059)],
            0x16c0960:[(0x16c09b6,0x16c09fd),(0x16c0b78,0x16c0bbb),(0x16c0cc1,0x16c0cc7),(0x16c0ecc,0x16c0ed0)],
            0x21cbdd0:[(0x21cbf3f,0x21cbf7c),(0x21cc2dd,0x21cc36c),(0x21cc5a2,0x21cc5f6),(0x21cc76b,0x21cc773)],
            0x1966f70:[(0x19692c7,0x19692cc),(0x196a316,0x196a31d),(0x196a53c,0x196a543)],
            0x197cf50:[(0x197d011,0x197d024)],0x3808230:[(0x380832c,0x3808364),(0x3808455,0x380847a)],
            0x1130540:[(0x11305ad,0x11305bc)],0x112c500:[(0x112c560,0x112c56e)],
            0x1684360:[(0x168437a,0x1684485),(0x168473b,0x1684752),(0x1684839,0x168485f)],
            0x2f96560:[(0x2f9670d,0x2f96748),(0x2f968f3,0x2f96901),(0x2f96a73,0x2f96a7a)],
            0x2521fb0:[(0x25227dd,0x2522819),(0x2522a9d,0x2522aa5),(0x2522bc9,0x2522bd2)],
            0xc27d50:[(0xc288f4,0xc288fb)],0x1170190:[(0x1170718,0x1170744),(0x1173b83,0x1173b8a)],
            0x143c760:[(0x143c7a3,0x143c7aa),(0x143c7ed,0x143c7f4),(0x143c80e,0x143c815),(0x143c858,0x143c85f),(0x143c8c5,0x143c8cc),(0x143c917,0x143c91e)],
        }
        functions = {}
        for start, windows in groups.items():
            a,b,_ = boundaries[bisect.bisect_left(starts,start)]
            check(f'entry_{start:x}',a==start)
            data = pe.get_data(a,b-a)
            lines = []
            for left,right in windows:
                # Decode each evidence block from a known instruction boundary.
                decoded = list(decoder.disasm(pe.get_data(left,right-left+14),left))
                check(f'block_{left:x}',bool(decoded) and decoded[0].address==left and b>=right)
                for i in decoded:
                    if i.address>=right:
                        break
                    row = [hex(i.address),bytes(i.bytes).hex(),(i.mnemonic+' '+i.op_str).strip()]
                    for op in i.operands:
                        if op.type==capstone.x86.X86_OP_MEM and op.mem.base==capstone.x86.X86_REG_RIP:
                            target = i.address+i.size+op.mem.disp
                            row.append(hex(target))
                            if i.mnemonic in ('movsd','mulsd','movss','mulss'):
                                fmt = '<d' if i.mnemonic.endswith('sd') else '<f'
                                row.append(struct.unpack(fmt,pe.get_data(target,struct.calcsize(fmt)))[0])
                    lines.append(row)
            functions[hex(start)] = {'end_exclusive':hex(b),'sha256':hashlib.sha256(data).hexdigest(),'instructions':lines}
        vslot = struct.unpack('<Q',pe.get_data(0x4e52c40,8))[0]-pe.OPTIONAL_HEADER.ImageBase
        check('finance_vfunc_1',vslot==0x143caa0)
        tokens = {}
        for rva,expected in [(0x4ef65a5,'FINANCE_MANAGER_RECALCULATE_FFP_RUNNING_TOTAL_STATUS_patch_fm27'),(0x4deb44b,'gate_receipts'),(0x4ca3a49,'reputation'),(0x4df2170,'income_percentage'),(0x4df22bc,'breach_allowance_percentage'),(0x4dfac7f,'league_reputation'),(0x4e3c38c,'world_reputation'),(0x4f44095,'combined_confidence_score'),(0x4ef6660,'FINANCE_MANAGER::finance_regulation() - Unable to setup loan')]:
            val = pe.get_data(rva,len(expected)+1)
            check(f'token_{rva:x}',val==expected.encode()+b'\0')
            tokens[hex(rva)] = expected
        table = pe.get_data(0x4ef5c55,850).split(b'\0\0')[0].split(b'\0')
        tokens['0x4ef5c55_ascending'] = [s.decode() for s in table]
        flat = {r[0]:r for g in functions.values() for r in g['instructions']}
        for rva,expected in {0x1475397:'movabs rcx, 0x2202600001',0x147583f:'sub ebx, eax',0x1475866:'jg 0x1475876',0x143cb84:'jle 0x143cbc3',0x143d025:'call 0x16c0960',0x143d035:'add ax, word ptr [rbp]',0x143d057:'idiv ecx',0x21cc313:'subss xmm15, xmm14',0x19692c7:'call 0x1475350',0x168447e:'mov word ptr [rsi + 0x260], ax'}.items():
            check(f'instruction_{rva:x}',flat[hex(rva)][2]==expected)
        for rva,expected in {0x147541a:.025,0x1475409:.375,0x147544a:.225,0x14755b8:.175,0x14755ca:.275,0x147560d:.075,0x14756ef:32.,0x14758cb:.275,0x14758a1:.333,0x14758e0:.75,0x21cbf3f:model.f32(.55),0x21cbf47:19.,0x21cbf4f:model.f32(.05),0x21cbf61:model.f32(.6),0x21cbf6a:model.f32(.4),0x21cbf73:1.,0x380832c:1.25,0x1684388:model.f32(.9),0x1684398:model.f32(1.1),0x16843da:.25,0x168442d:.25}.items():
            check(f'constant_{rva:x}',flat[hex(rva)][-1]==expected)
        rate_table = list(struct.unpack('<dd',pe.get_data(0x4e526b0,16)))
        check('budget_indexed_table',rate_table==[.025,.075])
        return {'dll_sha256':sha,'image_base':hex(pe.OPTIONAL_HEADER.ImageBase),'functions':functions,'ffp_and_field_tokens':tokens,'finance_vtable_slot1':hex(vslot),'rate_table_4e526b0':rate_table}


def age(dob, day):
    year, birthday = dob>>16, dob&511
    if not (1900<=year<=2026 and 1<=birthday<=366):
        raise ValueError(f'invalid DOB {dob:x}')
    return 2026-year-int(day<birthday)


def collect(name):
    d = CAP/('clean_snap_'+name)
    meta = js(d/'meta.json')
    base = int(meta['module_base'],16)
    spans = []
    players, clubs, extended = {}, {}, {}
    catalog_uids = Counter()
    coverage = {}
    for kind in ('clubs','players'):
        records = js(d/(kind+'_sample.json'))
        data = source(d/(kind+'_sample.bin'))
        cursor = 0
        for r in records:
            o,n,p = r['bin_offset'],r['bin_size'],int(r['ptr'],16)
            vt = int(r['vt_rva'],16)
            if o!=cursor or o+n>len(data) or struct.unpack_from('<Q',data,o)[0]!=vt+base:
                raise ValueError(f'bad manifest {name}/{kind}/{o}')
            cursor += n
            spans.append((p,p+n))
            if kind=='clubs':
                if n!=0x600 or vt!=0x4e3c1c8:
                    raise ValueError('unexpected CLUB layout')
                for k in range(4):
                    s = o+k*0x170
                    vt2,_,uid = struct.unpack_from('<QII',data,s)
                    if vt2!=vt+base or uid in extended:
                        raise ValueError('bad adjacent CLUB identity')
                    extended[uid]=(p+k*0x170,data[s:s+0x170])
                    if k==0:
                        clubs[uid]=(p,data[o:o+n])
                if struct.unpack_from('<Q',data,o+4*0x170)[0]!=vt+base:
                    raise ValueError('unexpected partial fifth slot')
                continue
            if n!=0x4c0 or vt not in (0x4e893d8,0x50eaaf8):
                raise ValueError('unexpected player class')
            shift = 0 if vt==0x4e893d8 else 0xf8
            uid = struct.unpack_from('<I',data,o+0x294+shift)[0]
            dob = struct.unpack_from('<I',data,o+0x310+shift)[0]
            age(dob,meta['current_date_raw']&511)
            catalog_uids[r['uid']] += 1
            vals=struct.unpack_from('<HHHHh',data,o+0x25e)
            if uid in players or max(vals[:3])>10000 or not (1<=vals[3]<=200 and 1<=vals[4]<=200):
                raise ValueError(f'invalid player {uid}')
            players[uid]=(p,vt,dob,*vals)
            if 'contract_bin_offset' in r:
                size=r['contract_bin_size']
                if r['contract_bin_offset']!=cursor or cursor+size>len(data):
                    raise ValueError('contract manifest')
                cursor+=size
                ptr=int(r['contract_ptr'],16)
                spans.append((ptr,ptr+size))
        check(name+'_'+kind+'_manifest', cursor==len(data) and len(records)==meta[kind+'_sampled'])
    for ident,info in meta['singletons'].items():
        ptr=int(info['ptr'],16)
        size=len(source(d/('singleton_'+ident+'.bin')))
        spans.append((ptr,ptr+size))
    # Union of all recorded virtual-address ranges, including oversized reads.
    merged=[]
    for a,b in sorted(spans):
        if merged and a<=merged[-1][1]:
            merged[-1][1]=max(b,merged[-1][1])
        else:
            merged.append([a,b])
    starts=[a for a,b in merged]
    for label,off in {'team_array':0x18,'club_info':0x100,'sponsor_container':0x130,'finance':0x150,'raw_A8':0xa8}.items():
        pointers=[struct.unpack_from('<Q',buf,off)[0] for p,buf in clubs.values()]
        hits=0
        for ptr in pointers:
            ix=bisect.bisect_right(starts,ptr)-1
            hits+=int(ix>=0 and ptr<merged[ix][1])
        coverage[label]={'nonnull':sum(bool(p) for p in pointers),'target_first_byte_captured':hits}
    summary={'date':meta['current_date_str'],'pid':meta['pid'],'module_base':meta['module_base'],'players':len(players),'player_classes':dict(Counter(hex(v[1]) for v in players.values())),'manifest_player_uids':dict(catalog_uids),'sampled_clubs':len(clubs),'complete_club_slots':len(extended),'club_array_count':meta['arrays']['clubs']['count'],'pointer_coverage':coverage}
    return players,clubs,extended,summary


def club_diff(left,right,full):
    ids=sorted(left.keys() & right.keys())
    if len(ids)!=len(left) or len(ids)!=len(right) or any(left[u][0]!=right[u][0] for u in ids):
        raise ValueError('club identity mismatch')
    a=np.asarray([np.frombuffer(left[u][1],np.uint8) for u in ids]); b=np.asarray([np.frombuffer(right[u][1],np.uint8) for u in ids]); changed=a!=b
    core=changed[:,:0x170]; hist=changed.sum(axis=0).tolist()
    out={'matched':len(ids),'changed_rows':int(changed.any(axis=1).sum()),'changed_objects':int(core.any(axis=1).sum()),'byte_histogram_index_is_offset':hist,'nonzero_byte_positions':int(np.count_nonzero(hist))}
    if full:
        out['object_changes']=[{'uid':u,'ptr':hex(left[u][0]),'bytes':[[int(i),int(a[k,i]),int(b[k,i])] for i in np.flatnonzero(core[k])]} for k,u in enumerate(ids) if core[k].any()]
        fields=[(o,8) for o in (0x18,0x20,0x28,0x48,0x50,0x58,0xa8,0x100,0x108,0x130,0x150,0x158)]+[(0x166,1),(0x167,1),(0x16b,1)]
        out['field_changed_objects']={hex(o):int(core[:,o:o+n].any(axis=1).sum()) for o,n in fields}
    return out


def associations(arr):
    # columns: baseline CA, PA, age, delta CA, then three reputation deltas
    changed=(arr[:,4:]!=0).any(axis=1)
    result={}
    for i,label in enumerate(('ca','pa','age','delta_ca')):
        x=arr[:,i]; breaks=([50,100,150] if i<2 else [19,24,30,35] if i==2 else [0,1]); bands=[]
        for lo,hi in zip([None]+breaks,breaks+[None]):
            mask=np.ones(len(arr),bool)
            if lo is not None: mask &= x>=lo
            if hi is not None: mask &= x<hi
            bands.append([lo,hi,int(mask.sum()),int(changed[mask].sum())])
        rho={}
        for y,field in zip([changed]+list(arr[:,4:].T),('any_change',)+TRIADS):
            rho[field]=round(float(spearmanr(x,y).statistic),8) if np.ptp(x) and np.unique(y).size>1 else None
        result[label]={'bands_lo_inclusive_hi_exclusive_n_changed':bands,'spearman_rho_all':rho}
    return result


def player_diff(left,right,day,perturbed):
    ids=sorted(left.keys() & right.keys())
    rows=[]; vals=[]; clean=[]; plain=[]; by_field={}; controls=[]
    for u in ids:
        a,b=left[u],right[u]
        if a[:3]!=b[:3]: raise ValueError(f'identity changed {u}')
        delta=[b[i]-a[i] for i in (3,4,5)]
        vals.append([a[6],a[7],age(a[2],day),b[6]-a[6],*delta]); clean.append(a[0] not in perturbed); plain.append(a[1]==0x4e893d8)
        if any(delta) or not clean[-1]:
            rec={'uid':u,'ptr':hex(a[0]),'class_rva':hex(a[1]),'control':perturbed.get(a[0]),'age0':vals[-1][2],'ca':[a[6],b[6]],'pa':[a[7],b[7]],'rep0':a[3:6],'rep1':b[3:6],'delta':delta}
            if any(delta): rows.append(rec)
            if not clean[-1]: controls.append(rec)
    arr=np.array(vals); clean=np.asarray(clean); plain=np.asarray(plain)
    scopes={}
    for name,mask in {'all':np.ones(len(ids),bool),'natural':clean,'natural_shift0':clean&plain,'controls':~clean,'shift0_all':plain,'dual_natural':~plain&clean}.items():
        current=arr[mask]; delta=current[:,4:]; count=(delta!=0).sum(axis=1); field={}
        for i,k in enumerate(TRIADS):
            col=delta[:,i]; field[k]={'changed':int((col!=0).sum()),'up':int((col>0).sum()),'down':int((col<0).sum()),'min':int(col.min()),'max':int(col.max()),'sum_delta':int(col.sum())}
        scopes[name]={'n':len(current),'any':int((count>0).sum()),'all_three':int((count==3).sum()),'ca_changed':int(np.count_nonzero(current[:,3])),'fields':field}
    return {'scopes':scopes,'lost_uids':sorted(left.keys()-right.keys()),'added_uids':sorted(right.keys()-left.keys()),'changed_players':rows,'controls_all':controls,'natural_associations':associations(arr[clean]),'appearances':None}


def selftest():
    m=model
    check('rate_cases',[m.budget_rate(254,7250),m.budget_rate(254,7251),m.budget_rate(254,3751,context_count=15001),m.budget_rate(254,3751,context_count=15000),m.budget_rate(255,None),m.budget_rate(255,3250),m.budget_rate(255,3251),m.budget_rate(0,6249,qualifying_official=True),m.budget_rate(0,6250,qualifying_official=True),m.budget_conversion_ratio(254,8000)]==[.275,.375,.175,.075,.025,.025,.075,.05,.025,85])
    check('budget_math',m.budget_post_gate(10,2000,-1000)==(3101000,2325000) and m.budget_post_gate(10,None,1000)==(2575000,1931250) and m.wage_raise(5,3,7)==(7,7) and m.wage_raise(5,3,5)==(5,3))
    check('sponsor_edges',[m.sponsorship_share(-101,3,330),m.sponsorship_share(101,3,331),m.sponsorship_share(3000,31,0),m.sponsorship_share(101,3,331,sentinel_end=True),m.sponsorship_share(101,0,-1)]==[-33,25,100,101,101])
    check('board_edges',[m.board_score(1,1000,0,mode=4),m.board_score(20,1000,0,mode=4),m.board_score(20,1000,25,mode=1),m.board_score(1,0,0,mode=0),m.board_combined(15,2,17,2)]==[50,600,25,1,7])
    check('rep_proposal',[m.current_rep_proposal(100,x) for x in (4499,4500,5500,5501,6000)]==[5,0,0,-5,-125])
    check('stadium_float32',m.stadium_capacity_branch(80,99) and not m.stadium_capacity_branch(80,100) and not m.stadium_capacity_branch(16777217,20971520))


def run():
    selftest(); static=audit_static(); snaps=[collect(n) for n in NAMES]; meta=[s[3] for s in snaps]
    check('dates',[x['date'] for x in meta]==['2026-d210','2026-d218','2026-d256'])
    check('same_process',len({(x['pid'],x['module_base']) for x in meta})==1)
    controls={int(e['ptr'],16):e['group'] for e in js(CAP/'perturbations_clean_results.json')}
    check('control_manifest',len(controls)==8)
    result={'schema':1,'snapshots':dict(zip(NAMES,meta)),'rep_order':TRIADS,'static':static,'intervals':{}}
    for i,j,key in [(0,1,'d210_d218'),(1,2,'d218_d256'),(0,2,'d210_d256')]:
        a,b=snaps[i],snaps[j]; pd=player_diff(a[0],b[0],(210,218)[i],controls); cd=club_diff(a[1],b[1],True); ext=club_diff(a[2],b[2],False)
        # Separate scalar totals over the original decoded UID map, including all controls.
        common=sorted(a[0].keys() & b[0].keys()); fields=pd['scopes']['all']['fields']
        check(key+'_independent_rep_counts',all(sum(a[0][u][off]!=b[0][u][off] for u in common)==fields[label]['changed'] for off,label in enumerate(TRIADS,3)))
        check(key+'_independent_core_hist',cd['byte_histogram_index_is_offset'][:368]==[sum(a[1][u][1][off]!=b[1][u][1][off] for u in a[1]) for off in range(368)])
        check(key+'_player_rows',len(pd['changed_players'])==pd['scopes']['all']['any'] and len(pd['controls_all'])==8)
        check(key+'_club_rows',cd['matched']==2000 and len(cd['object_changes'])==cd['changed_objects'] and ext['matched']==8000)
        result['intervals'][key]={'club_windows':cd,'all_complete_club_slots':ext,'players':pd}
    legacy8=js(CAP/'clean_7day_players_diff.json'); legacy46=js(CAP/'clean_30day_players_diff.json'); first=result['intervals']['d210_d218']['players']; last=result['intervals']['d210_d256']['players']
    check('legacy8_denominator',first['scopes']['natural_shift0']['n']==legacy8['matched_unperturbed_shift0_players'])
    check('legacy46_denominator',last['scopes']['shift0_all']['n']==legacy46['matched_shift0_players'])
    archived=legacy8['field_deltas']['rep_changed']; expected=Counter((r['old'],r['new']) for r in archived); observed=Counter((r['rep0'][0],r['rep1'][0]) for r in first['changed_players'] if not r['control'] and r['class_rva']=='0x4e893d8' and r['delta'][0]);check('archived_8d_rep_subset',len(archived)==200 and not(expected-observed))
    result['legacy_comparison']={'archived_rep_rows_8d':len(archived),'archived_rep_field':'0x25e','matched8_shift0_natural':legacy8['matched_unperturbed_shift0_players'],'matched46_shift0_including_controls':legacy46['matched_shift0_players']}
    # All intervals measured against the supplied build. Pin key cohort and histogram totals.
    for k,expected in zip(result['intervals'],[(34,106,2161),(53,160,6439),(64,186,6539)]):
        v=result['intervals'][k]
        check(k+'_regression',(v['club_windows']['changed_objects'],v['club_windows']['changed_rows'],v['players']['scopes']['natural']['any'])==expected)
    for n,m in zip(NAMES,meta):
        check(n+'_missing_targets',all(v['target_first_byte_captured']==0 for v in m['pointer_coverage'].values()))
    save('finance_rep_46day_diff.json',result)
    return {k:{'club_changed':v['club_windows']['changed_objects'],'club_rows_changed':v['club_windows']['changed_rows'],'all_complete_changed':v['all_complete_club_slots']['changed_objects'],'players':v['players']['scopes']['natural']} for k,v in result['intervals'].items()}


if __name__=='__main__':
    try:
        summary=run()
        diff=OUT/'finance_rep_46day_diff.json'
        save('verification.json',{'all_pass':True,'scope':'Offline binary and snapshot verification; no live function trace','checks':checks,'sources_sha256':sources,'diff_sha256':hashlib.sha256(diff.read_bytes()).hexdigest(),'summary':summary})
        print('PASS',len(checks),'checks',json.dumps(summary))
    except Exception as error:
        save('verification.json',{'all_pass':False,'checks':checks,'error':repr(error)})
        raise
