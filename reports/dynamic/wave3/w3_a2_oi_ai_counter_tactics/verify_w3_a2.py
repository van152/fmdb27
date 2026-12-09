"""Rebuild the W3-A2 evidence from the local PE and capture files. Run with python -B."""
import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT / 'legacy_mirror/fm27game/scripts'))
from t25_re_toolkit import PluginToolkit
import capstone
from capstone.x86 import X86_REG_RIP, X86_OP_MEM
import reimpl_oi_ai_counter_v2 as model

DLL_HASH = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
CHAIN = OUT / 'oi_ai_counter_rva_chain.json'
VERIFY = OUT / 'verification.json'
CAP = ROOT / 'captures'
LEVEL3 = '[L3-静态反汇编确认]'
LEVEL4 = '[L4-真机动态实锤]'
PENDING = '[待后续定向Hook]'


def check(value, message):
    if not value:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def stats(values):
    return dict(n=len(values), min=min(values), max=max(values), mean=mean(values), median=median(values), histogram=dict(sorted(Counter(values).items())))


# Contiguous basic blocks, [start, stop), not contiguous execution across entries.
BLOCKS = {
    'manager_to_change_builder': [(0x2af2a70,0x2af2abd),(0x2af2e15,0x2af2e3c),(0x2af1942,0x2af1968)],
    'advice_copy_handoff': [(0x3c12bd5,0x3c12c0e),(0x40be6d,0x40be80),(0x2bc3c70,0x2bc3c7b)],
    'position_event_creation': [(0x2af2490,0x2af25b2)],
    'keyed_event_creation': [(0x2af25e7,0x2af260a),(0x2af2739,0x2af27a7)],
    'event_apply': [(0x42f8fc0,0x42f9080)],
    'key_lookup': [(0x333fd40,0x333fd72)],
    'marking': [(0x488bb0e,0x488bb74),(0x488bc02,0x488bc1f),(0x488c2f0,0x488c31f)],
    'pressing': [(0x48e9e13,0x48e9ee1),(0x48ea297,0x48ea2d3),(0x486d95c,0x486d99b)],
    'tackling': [(0x489e405,0x489e435),(0x48a5415,0x48a547d),(0x489e36f,0x489e37d),(0x489ec71,0x489ec7d),(0x48a0caa,0x48a0cb4),(0x490527c,0x49052bd),(0x4905334,0x4905338)],
    'foot': [(0x496f962,0x496f991),(0x496fd98,0x496fdc3),(0x49703e4,0x4970437),(0x497047e,0x49704d1),(0x497569e,0x497570c),(0x4972876,0x49728ac),(0x4973046,0x4973091),(0x4970504,0x497052d)],
    'substitution_producer_and_process': [(0x2af1fb5,0x2af1fd4),(0x2af2001,0x2af2029),(0x2af2057,0x2af2073),(0x2af21e3,0x2af2217),(0x42f72c1,0x42f7335),(0x42f78cf,0x42f78dd),(0x42f7cb2,0x42f7cb9),(0x42f7d46,0x42f7d4d)],
    'selection_and_load_diagnostics': [(0x4983984,0x49839a7),(0x4984106,0x4984122),(0x4984536,0x4984552),(0x944bc,0x944df)],
    'staff_basis': [(0xfdd7de,0xfdd7f6),(0xfdd832,0xfdd867),(0x1871bb0,0x1871bbf),(0x3b9a23e,0x3b9a25a),(0x3b9a266,0x3b9a27f),(0x1865eee,0x1865efe),(0x1863196,0x18631ab)],
    'Nrot_Nint': [(0x18635ab,0x18635b8),(0x186492a,0x1864951),(0x1863e12,0x1863e46),(0x1866d4e,0x1866d62),(0x1866bea,0x1866bf7),(0x18690eb,0x18690f2),(0x2fa4908,0x2fa4918),(0x2fa49e8,0x2fa49f8)],
    'pressing_integer_product': [(0x48ea006,0x48ea045)],
    'foot_display_dispatch': [(0x3c1b557,0x3c1b56b),(0x332fd2f,0x332fd4b),(0x332fd73,0x332fdc4)],
    'tackling_display_dispatch': [(0x3c1bfd7,0x3c1bfeb),(0x332f9c1,0x332f9e0),(0x332fa0a,0x332fa54)],
    'legacy_sites': [(0x34fa24,0x34fa2b),(0x35e640,0x35e647),(0x2f5bbcf,0x2f5bbf0)]}


def collect(t):
    digest = hashlib.sha256(t.mm).hexdigest()
    check(digest == DLL_HASH and t.image_base == 0x180000000, 'build mismatch')
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    boundaries = {}
    def disasm(start, end):
        fn = t.find_func(start)
        if fn:
            if fn not in boundaries:
                boundaries[fn] = {r for r, _, _, _ in md.disasm_lite(t.read_rva(fn[0], fn[1]-fn[0]), fn[0])}
            check(start in boundaries[fn], f'not an instruction boundary {start:x}')
        rows = []
        for i in md.disasm(t.read_rva(start,end-start), start):
            row = dict(rva=hex(i.address), bytes=i.bytes.hex(), instruction=(i.mnemonic+' '+i.op_str).strip())
            for op in i.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    target = i.address+i.size+op.mem.disp
                    row['target_rva'] = hex(target)
                    raw = t.read_rva(target,192)
                    if i.mnemonic in ('movss','mulss'):
                        row['f32_bytes'] = raw[:4].hex()
                        row['f32'] = struct.unpack_from('<f', raw)[0]
                    if i.mnemonic == 'lea':
                        s = raw.split(b'\0')[0]
                        if len(s)>4 and all(32<=c<127 for c in s): row['text'] = s.decode('ascii')
            rows.append(row)
        check(rows and int(rows[-1]['rva'],16)+len(bytes.fromhex(rows[-1]['bytes'])) == end, f'block end {start:x}..{end:x}')
        return rows
    def table(vt, name, slots):
        actual = t.vtable_to_rtti(vt)
        check(actual and actual.split('@')[0].endswith(name), f'RTTI {vt:x}: {actual}')
        col = struct.unpack('<Q',t.read_rva(vt-8,8))[0]-t.image_base
        sig,offset,_,td,_,self_rva = struct.unpack('<6I',t.read_rva(col,24))
        check(sig == 1 and self_rva == col, 'COL')
        methods = {str(k):hex(struct.unpack('<Q',t.read_rva(vt+8*k,8))[0]-t.image_base) for k in slots}
        return dict(rtti=actual,vtable=hex(vt),col=hex(col),td=hex(td),subobject_offset=offset,slots=methods)
    tables = {}
    groups = dict(BLOCKS)
    for key, name, vt, clone, setter, tail in [
        ('foot','WEAK_FOOT',0x50f4f28,0x3c1b290,0x3c1b410,0x3c1b4f8),('marking','MARKING',0x50f5028,0x3c1b610,0x3c1b790,0x3c1b878),('pressing','PRESSING_TRIGGER',0x50f5128,0x3c1b990,0x3c1bb10,0x3c1bbf8),('tackling','TACKLING',0x50f5228,0x3c1bd10,0x3c1be90,0x3c1bf78)]:
        tab = table(vt,'ADD_'+name+'_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION',[7,23,28]); tables[key]=tab
        check(tab['slots']['23']==hex(setter) and tab['slots']['7']==hex(clone),'advice slot')
        groups['writer_'+key]=[(tail,t.find_func(setter)[1]),(clone,t.find_func(clone)[1])]
    for key,vt,name,slots in [('manager',0x50369f8,'TACTICS_MANAGER',[0]),('manager_secondary',0x5036a08,'TACTICS_MANAGER',[0,1]),('oi_event',0x5210388,'TACTICS_CHANGE_OPP_PLAYER_SPECIFIC',range(5)),('sub_event',0x520ff38,'SUBSTITUTION_TACTIC_CHANGE',range(5)),('staff',0x4eecf78,'ACTUAL_NON_PLAYER',[1,2]),('dual',0x50eb028,'ACTUAL_PLAYER_AND_NON_PLAYER',[1,2])]: tables[key]=table(vt,name,slots)
    data={k:[row for a,e in ranges for row in disasm(a,e)] for k,ranges in groups.items()}
    index={row['rva']:row for rows in data.values() for row in rows}
    for r,val in [(0x4972891,.25),(0x4973061,.25),(0x488bb67,10.),(0x488bc02,5.),(0x488bc0e,3.)]:check(index[hex(r)]['f32']==val,'constant '+hex(r))
    check(index['0x2af2a70']['target_rva']=='0x586f940' and tables['oi_event']['slots']['3']=='0x42f8fc0' and tables['sub_event']['slots']['3']=='0x42f72a0','typed event path')
    check(t.read_rva(int(index['0x4973073']['target_rva'],16),16)==bytes.fromhex('00000080')*4,'sign mask')
    ranges={}
    for a,e in [(0x340000,0x360000),(0x4700000,0x4980000)]:
        raw=t.read_rva(a,e-a); ranges[hex(a)]={'end_exclusive':hex(e),'raw_disp32_counts':{hex(k):raw.count(struct.pack('<I',k)) for k in (0x1750,0x1754,0x1758,0x15380)}}
    display = {}
    for kind,addr,expected in [('foot',0x50537a4,[0x332fd4b,0x332fd97,0x332fd73,0x332fd85]),('tackling',0x5053794,[0x332f9e0,0x332fa35,0x332fa0a,0x332fa1c])]:
        raw=t.read_rva(addr,16); targets=[addr+i for i in struct.unpack('<4i',raw)];check(targets==expected,'display jump table')
        display[kind]=dict(table=hex(addr),raw=raw.hex(),targets_by_code=list(map(hex,targets)))
    return dict(display_dispatch=display,build_sha256=digest,image_base=hex(t.image_base),image_size=hex(t.size_of_image),level=LEVEL3,tables=tables,disassembly=data,region_scan=ranges,limits={'field_order':['marking','pressing','tackling','foot'],'ui_enum_labels':None,'ai_policy':None,'foul_multiplier':None,'pass_shot_penalty':None,'direct_advice_to_event_object_identity':None},dynamic=dynamic(t))


def dynamic(t):
    w1=CAP/'wave1'; w2=CAP/'wave2_dynamic'; live=w1/'live_snapshot'
    staff=load(w1/'staff_live_3000.json'); rows=staff['staff']; players=load(live/'players_sample.json'); binary=(live/'players_sample.bin').read_bytes(); base=int(load(live/'meta.json')['module_base'],16)
    dual={int(p['ptr'],16)+0x280:p for p in players if p['vt_rva']=='0x50eaaf8'}
    rot=[]; subs=[]; nrot_dual=[]
    for row in rows:
        raw=bytes.fromhex(row['raw_20_60']); check(len(raw)==64,'staff slice')
        for label,off in [('jpa_2c',0x2c),('jpp_2d',0x2d),('people_mgmt_2e',0x2e),('physio_30',0x30),('sports_sci_31',0x31)]:check(raw[off-32]==row[label],label)
        vb=int(row['vt_rva'],16);check(vb in (0x4eecf08,0x50eaae0) and struct.unpack_from('<i',t.read_rva(vb+4,4))[0]==256,'staff layout')
        rot.append(raw[7]);ptr=int(row['ptr'],16)
        if vb==0x50eaae0:
            p=dual[ptr]; b=binary[p['bin_offset']:p['bin_offset']+p['bin_size']];start=0x280
            check(b[start+32:start+96]==raw and struct.unpack_from('<Q',b,start)[0]==base+vb and struct.unpack_from('<Q',b,start+256)[0]==base+0x50eb028 and struct.unpack_from('<i',b,start+252)[0]==0,'cross-capture row mismatch')
            subs.append(b[start+0x16]); nrot_dual.append(raw[7])
    check(len(set(s['ptr'] for s in rows))==len(rows)==staff['sampled']==3000,'staff uniqueness');check(all(1<=v<=20 for v in rot+subs),'attribute range')
    snapshots=[]; blobs=[]
    for folder in [live,w2/'clean_snap_t0',w2/'clean_snap_t1',w2/'clean_snap_t30']:
        meta=load(folder/'meta.json');m=meta['singletons']['tactics_manager'];b=(folder/'singleton_tactics_manager.bin').read_bytes();module=int(meta['module_base'],16);vts=[hex(v-module) for v in struct.unpack_from('<QQ',b)]
        check(vts==['0x50369f8','0x5036a08'] and m['global_rva']=='0x586f940' and vts[0]==m['vtable_rva'],'singleton');blobs.append(b)
        snapshots.append(dict(source=folder.relative_to(ROOT).as_posix(),date=meta['current_date_str'],pid=meta['pid'],ptr=m['ptr'],vptrs=vts,byte_length=len(b),sha256=hashlib.sha256(b).hexdigest()))
    rip=load(w2/'rip_active_vs_idle_diff.json');gentle=load(w2/'rip_gentle_active.json');hot=[]
    for row in rip['active_only_hot_rvas']:
        r=int(row['rva'],16);fn=t.find_func(r);hot.append(dict(**row,range_member=0x4700000<=r<0x4980000,pdata=[hex(v) for v in fn] if fn else None))
    check(len(hot)==22 and sum(r['range_member'] for r in hot)==19,'hot sample bounds')
    trace=load(w2/'breakpoint_traces_live.json'); passb=load(w2/'live_breakpoints_passb.json')
    check(trace['total_debug_events']==0 and all(not v for v in passb.values()),'unexpected new traces: inspect before reuse')
    return dict(level=LEVEL4,trace_debug_events=trace['total_debug_events'],passb_register_samples=sum(map(len,passb.values())),staff_total=staff['total'],staff_types=dict(Counter(r['vt_rva'] for r in rows)),Nrot=stats(rot),Nint_overlap=stats(subs),Nrot_same_overlap=stats(nrot_dual),Nint_missing=len(rows)-len(subs),published_fields={k:stats([r[k] for r in rows]) for k in ('jpa_2c','jpp_2d','people_mgmt_2e','physio_30','sports_sci_31','ca_da','pa_dc')},snapshots=snapshots,changed_bytes={name:sum(a!=b for a,b in zip(blobs[i],blobs[j],strict=True)) for name,i,j in [('t0_t1',1,2),('t1_t30',2,3),('t0_t30',1,3)]},active_only_hot=hot,gentle_sweeps=gentle['sweeps'],gentle_hits_in_window=sum(q['hits'] for q in gentle['top'] if 0x4700000<=int(q['rva'],16)<0x4980000),native_paired_decisions=0)


def model_checks():
    cases=0
    for field,(index,shift) in {'foot':(1,3),'tackling':(1,0),'pressing':(0,3),'marking':(0,0)}.items():
        for old in range(256):
            for new in range(8):
                prior=bytes([old,old,0xa5]);after=model.set_instruction(prior,field,new)
                check(model.get_instruction(after,field)==new and ((after[index]^old)&~(7<<shift))==0 and after[1-index]==old and after[2]==0xa5,'bitfield');cases+=1
    for bl in (0,1):
        for code in range(8):
            r=bytes([code,0,8]);check(model.marking_cutoff(r,bl)==((5.0 if bl else 10.0) if code==1 else 3.0 if code==2 else None),'marking')
    for code in range(8):
        r=bytes([code<<3,0,0]);check(model.pressing_value(r,9,False,0)==({1:1,2:20}.get(code,9)) and model.pressing_value(r,9,True,-3)==9,'pressing')
    a=b'\0\0\x08';b=b'\1\2\0';check(model.select_record(a,[(5,b)],5)==a and model.select_record(b,[(5,a)],5)==a and model.select_record(b,[],5) is None,'lookup')
    for arm,vals in [('0x4972888',(8,12)),('0x4973058',(12,8))]:
        for side,v in enumerate(vals):check(model.foot_coordinate_arm(10,8,side,arm)==v,'foot')
    try:model.predict_ai_action()
    except model.DecisionNotRecovered:pass
    else:raise ValueError('unknown decision must fail closed')
    return cases


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--build-chain',action='store_true');args=parser.parse_args();t=PluginToolkit(ROOT/'bin/game_plugin.dll')
    result={'evidence_verified':False,'all_research_goals_closed':False,'pending_level':PENDING}
    try:
        evidence=collect(t);tests=model_checks()
        if args.build_chain:dump(CHAIN,evidence)
        check(json.loads(json.dumps(evidence))==load(CHAIN),'saved chain differs from independently recomputed evidence')
        result.update(evidence_verified=True,build_sha256=DLL_HASH,chain_sha256=hashlib.sha256(CHAIN.read_bytes()).hexdigest(),instruction_records=sum(map(len,evidence['disassembly'].values())),bitfield_cases=tests,local_branch_checks='passed',Nrot_n=evidence['dynamic']['Nrot']['n'],Nint_n=evidence['dynamic']['Nint_overlap']['n'],native_paired_decisions=0,native_error=None,unresolved=['UI enum labels','event-producing AI input and timing','foul/card and passing/shooting outcome coefficients','head coach population'])
    except Exception as exc:
        result['error']=str(exc);raise
    finally:
        t.close();dump(VERIFY,result)
    print(json.dumps(result,ensure_ascii=True))


if __name__=='__main__':main()
