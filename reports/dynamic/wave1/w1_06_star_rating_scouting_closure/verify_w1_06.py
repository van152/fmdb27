"""Offline FM27 evidence extraction. Run with python -B verify_w1_06.py."""
import bisect
import collections
import hashlib
import json
import mmap
from pathlib import Path
import re
import statistics
import struct
import sys

import capstone
import numpy as np
import pefile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
CAP = ROOT / 'captures/wave1'
DLL = ROOT / 'bin/game_plugin.dll'
L3 = '[L3-静态反汇编确认]'
L4 = '[L4-动态实机闭环]'
OPEN = '[待Wave2/3动态Hook]'
FALSE = '[已证伪旧结论]'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


class Image:
    def __init__(self):
        self.file = DLL.open('rb')
        self.data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.code, self.ro, self.types = self.pe.sections[:3]
        d = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        raw = self.read(d.VirtualAddress, d.Size)
        self.bounds = {a:b for a,b,u in struct.iter_unpack('<III', raw) if self.in_code(a) and a<b}
        self.starts = sorted(self.bounds)
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

    def in_code(self, r):
        return self.code.VirtualAddress <= r < self.code.VirtualAddress + self.code.Misc_VirtualSize

    def read(self, r, n):
        off = self.pe.get_offset_from_rva(r)
        return self.data[off:off+n]

    def section_bytes(self, section):
        return self.data[section.PointerToRawData:section.PointerToRawData+section.SizeOfRawData]

    def owner(self, r):
        i = bisect.bisect_right(self.starts, r)-1
        if i >= 0 and r < self.bounds[self.starts[i]]:
            return self.starts[i]

    def ins(self, r):
        end = self.bounds.get(r, min(r+2048,self.starts[bisect.bisect_right(self.starts,r)] if r<self.starts[-1] else r+2048))
        out = []
        for a,n,m,o in self.cs.disasm_lite(self.read(r,end-r),r):
            out.append((a,m,o))
            if r not in self.bounds and m in ('ret','int3','jmp'):
                break
        return out

    def tables(self, names):
        ro = self.section_bytes(self.ro)
        ty = self.section_bytes(self.types)
        # MSVC x64 Complete Object Locator ends with its own image-relative RVA.
        aligned = np.frombuffer(ro[:len(ro)//4*4],dtype='<u4')
        ix = np.arange(5,len(aligned),dtype=np.uint32)
        valid = ix[(aligned[5:] == self.ro.VirtualAddress + 4*(ix-5)) & (aligned[:-5] == 1)]
        cols = collections.defaultdict(list)
        for i in valid.tolist():
            cols[int(aligned[i-2])].append(self.ro.VirtualAddress+4*(i-5))
        q = np.frombuffer(ro[:len(ro)//8*8],dtype='<u8')
        ptrs = collections.defaultdict(list)
        for i in np.flatnonzero((q>=self.base+self.ro.VirtualAddress)&(q<self.base+self.ro.VirtualAddress+len(ro))).tolist():
            ptrs[int(q[i])-self.base].append(i)
        results = {}
        for name in names:
            offset = ty.find(name.encode()+b'\0')
            td = None if offset<16 else self.types.VirtualAddress+offset-16
            tables = []
            for col in cols.get(td,[]):
                for index in ptrs[col]:
                    j = index+1
                    slots = []
                    while j<len(q) and self.in_code(int(q[j])-self.base):
                        slots.append(hex(int(q[j])-self.base)); j+=1
                    if slots:
                        tables.append(dict(col=hex(col),vtable=hex(self.ro.VirtualAddress+8*(index+1)),slots=slots))
            results[name] = dict(td=hex(td) if td else None,tables=tables)
        return results


def one(im, r):
    return next(im.cs.disasm(im.read(r, 15), r))


def rip(im, r):
    ins = one(im, r)
    match = re.search(r'\[rip ([+-]) (0x[0-9a-f]+)\]', ins.op_str)
    assert match, hex(r)
    return r + ins.size + int(match[2], 16) * (1 if match[1] == '+' else -1)


def live(im):
    snap = CAP / 'live_snapshot'
    meta = read_json(snap/'meta.json')
    summary = read_json(CAP/'wave1_capture_summary.json')
    rows = {k:read_json(CAP/f)[k] for k,f in [('players','players_corpus_all.json'),('clubs','clubs_corpus_5000.json'),('staff','staff_live_3000.json')]}
    fields = {'players':['ca','pa','rep_cur','rep_home','rep_world'], 'staff':['jpa_2c','jpp_2d','ca_da','pa_dc'], 'clubs':['rep_0xa8']}
    stats = {}
    matches = collections.Counter()
    variants = {}
    ranges = []
    club_vectors = []
    for k, group in rows.items():
        stats[k] = {}
        for field in fields[k]:
            values = [row[field] for row in group]
            stats[k][field] = dict(n=len(values), min=min(values), max=max(values), mean=round(statistics.mean(values),3), median=statistics.median(values))
        if k == 'staff':
            for row in group:
                raw = bytes.fromhex(row['raw_20_60'])
                matches['staff_raw_pair'] += tuple(raw[12:14]) == (row['jpa_2c'],row['jpp_2d'])
            continue
        blob = (snap/f'{k}_sample.bin').read_bytes()
        metadata = read_json(snap/f'{k}_sample.json')
        by_ptr = {x['ptr']:x for x in metadata}
        assert len(by_ptr) == len(metadata) == len(group) == len({row['ptr'] for row in group})
        for row in group:
            x = by_ptr[row['ptr']]
            matches[k+'_same_index'] += row['idx'] == x['idx']
            off, size = x['bin_offset'], x['bin_size']
            assert 0 <= off and off+size <= len(blob)
            obj = memoryview(blob)[off:off+size]
            ptr = int(x['ptr'],16)
            ranges.append((ptr,ptr+size))
            if k == 'clubs':
                matches['club_direct_word'] += struct.unpack_from('<H',obj,0xa8)[0] == row['rep_0xa8']
                club_vectors.append(struct.unpack_from('<Q',obj,0x18)[0])
                continue
            assert x['uid']==row['uid']
            if x.get('contract_bin_size') and x.get('contract_ptr'):
                addr = int(x['contract_ptr'],16)
                ranges.append((addr,addr+x['contract_bin_size']))
            matches['player_5_words'] += struct.unpack_from('<5h',obj,0x25e) == tuple(row[f] for f in ('rep_cur','rep_home','rep_world','ca','pa'))
            base = int(meta['module_base'],16)
            vt,vb = struct.unpack_from('<QQ',obj)
            assert vt-base == int(x['vt_rva'],16)
            delta = struct.unpack('<i',im.read(vb-base+4,4))[0]
            sub = struct.unpack_from('<Q',obj,8+delta)[0]-base
            age = struct.unpack('<Q',im.read(sub+0x130,8))[0]-im.base
            v = variants.setdefault(x['vt_rva'], dict(count=0, person_offset=hex(8+delta), date_method=hex(age), slots={hex(j*8):hex(val-im.base) for j,val in enumerate(struct.unpack('<9Q',im.read(vt-base,72)))}))
            assert v['date_method']==hex(age)
            v['count'] += 1
    ranges.sort()
    starts = [x for x,y in ranges]
    ends = np.maximum.accumulate([y for x,y in ranges]).tolist()
    covered = 0
    for addr in club_vectors:
        j = bisect.bisect_right(starts,addr)-1
        covered += j>=0 and addr+8<=ends[j]
    pools = read_json(snap/'pools_live.json')
    pmeta = read_json(CAP/'managers_and_pools_meta.json')
    selection = {k:v for k,v in pools.items() if re.search('SCOUT|REPORT|KNOWLEDGE',k)}
    common = ['SCOUTED_PERSON','SCOUTED_PERSON_TAG','MATCH_REPORT_DATA']
    headers = [{k:v for k,v in pools[n].items() if k!='rva'} for n in common]
    oracle = read_json(CAP/'live_players_native_ca_oracle_2000.json')['rows']
    raw_oracles = read_json(CAP/'native_oracles_wave1.json')
    lookup = {r['idx']:r for r in rows['players']}
    matches['oracle_identity_ca_pa'] = sum((o['uid'],o['stored_ca'],o['stored_pa']) == tuple(lookup[o['idx']][k] for k in ('uid','ca','pa')) for o in oracle)
    schemas = {k:sorted(set().union(*(r.keys() for r in group))) for k,group in {**rows,'live_oracle':oracle}.items()}
    labels = {k:[s for s in fields if re.search(r'star|report_rating|uncertain',s,re.I)] for k,fields in schemas.items()}
    assert not any(labels.values()), 'New rating columns require identity/observer join review'
    checks = {'players_raw':matches['player_5_words']==len(rows['players'])==meta['arrays']['players']['count'], 'clubs_raw':matches['club_direct_word']==len(rows['clubs'])==meta['clubs_sampled'], 'staff_slice':matches['staff_raw_pair']==len(rows['staff'])==pmeta['staff_sampled'], 'oracle_join':matches['oracle_identity_ca_pa']==len(oracle), 'module_image':im.pe.OPTIONAL_HEADER.SizeOfImage==int(summary['game_plugin_size'],16), 'pool_meta_agrees':all(selection[k]==v for k,v in pmeta['interesting_pools'].items() if k in selection)}
    return dict(grade=L4,profile=meta['profile'],date=meta['current_date_str'],stats=stats,checks=checks,byte_matches=matches,player_variants=variants,club_vector_slots_covered=covered,club_direct_zero=sum(r['rep_0xa8']==0 for r in rows['clubs']),club_direct_above_10000=sum(r['rep_0xa8']>10000 for r in rows['clubs']),pools_total=len(pools),pool_headers=selection,identical_non_rva_headers=common if headers.count(headers[0])==len(headers) else [],schemas=schemas,explicit_rating_columns=labels,live_oracle_rows=len(oracle),other_oracle_counts={k:len(v) for k,v in raw_oracles.items()})


def static(im):
    rtti = (ROOT/'legacy_mirror/fm27game/runtime/live_t25/rtti_all.txt').read_text().splitlines()
    pattern = re.compile('SCOUT|REPORT|STAR|RECOMMENDATION|ABILITY_RATING|KNOWLEDGE|PLAYER_(CURRENT|POTENTIAL)_ABILITY',re.I)
    tables = im.tables(sorted({s.strip() for s in rtti if pattern.search(s)}))
    chains = [(0x42c6760,0x42c68b6,0x1c50090),(0x42c6be0,0x42c6d9b,0x1c50090),(0x1c50090,0x1c503e6,0x1003950),(0x42c6760,0x42c68d1,0x1c50990),(0x42c6be0,0x42c6dd7,0x1c67070),(0x1c50990,0x1c509fa,0x1d16220),(0x1d16220,0x1d16295,0x1d16420),(0x1d16420,0x1d16dcb,0x1c50090),(0x1c67070,0x1c67144,0x1137630),(0x1137630,0x113764b,0x1137190),(0x1c50990,0x1c50f00,0x31bd1a0),(0x1c67070,0x1c67534,0x31bd1a0),(0x31bd1a0,0x31bd723,0x1c4eda0),(0x31bd1a0,0x31bd8a7,0x31bc4c0),(0x3c61af0,0x3c61c7f,0x1c50990),(0x3c61af0,0x3c61ced,0x1c67070)]
    edges=[]
    for fn,site,target in chains:
        assert (site,'call',hex(target)) in im.ins(fn)
        edges.append(dict(caller=hex(fn),site=hex(site),callee=hex(target)))
    for name,fn in [('CURRENT',0x42c6760),('POTENTIAL',0x42c6be0)]:
        assert tables['.?AVPLAYER_'+name+'_ABILITY_FILTER_RULE@@']['tables'][0]['slots'][33]==hex(fn)
    constants = {}
    for a in (0x1c50c9a,0x1c6736a,0x1c672da,0x1c6730f,0x1003e13,0x1003ff3,0x1c50b75,0x1d16d6a):
        addr=rip(im,a); constants[hex(a)]=dict(rva=hex(addr), f32=struct.unpack('<f',im.read(addr,4))[0])
    listing={}
    for fn in sorted(set(a for a,s,t in chains)|{0x1c4eda0,0x16765d0,0x16542e0,0x16542d0,0x16542b0,0xfdec60}):
        listing[hex(fn)]=[f'{a:#x} {m} {o}'.rstrip() for a,m,o in im.ins(fn)]
    jumps={}
    tab=rip(im,0x1c4edb5)
    for mode in (98,99):
        target=tab+struct.unpack('<i',im.read(tab+4*(mode-80),4))[0]
        assert one(im,target).mnemonic=='test'
        high=int(one(im,target+2).op_str.split(', ')[1],0)
        low=int(one(im,0x1c4ee20).op_str.split(', ')[1],0)
        jumps[hex(mode)]=dict(target=hex(target), partial=low,full=high)
    return dict(grade=L3,image_base=hex(im.base),dll_bytes=len(im.data),dll_sha256=hashlib.sha256(im.data).hexdigest(),rtti_names=len(tables),resolved_vtables=sum(len(v['tables']) for v in tables.values()),rtti=tables,edges=edges,float_constants=constants,knowledge_dispatch=jumps,disassembly=listing)


class Block:
    """Interpret only the integer instructions in the isolated threshold blocks.

    An unsupported opcode is a verification failure. No DLL is loaded or called.
    """
    def __init__(self, im, start, end):
        self.start = start
        self.ops = {a:(a+n,m,o.split(', ')) for a,n,m,o in im.cs.disasm_lite(im.read(start,end-start),start)}

    def run(self, regs, stops):
        pc = self.start
        flags = {}
        while pc not in stops:
            nxt, op, args = self.ops[pc]
            def get(k):
                if k in regs:
                    return regs[k]
                return int(k,0)
            def subflags(a,b,bits):
                mask = (1<<bits)-1
                a,b = a&mask,b&mask
                sign = 1<<(bits-1)
                sa,sb=(a^sign)-sign,(b^sign)-sign
                flags.update(ge=sa>=sb, g=sa>sb, l=sa<sb, le=sa<=sb, e=a==b, ae=a>=b, b=a<b)
            dest = args[0]
            if op=='cmp':
                subflags(get(dest), get(args[1]), 16 if dest=='ax' else 32)
            elif op in ('mov','movsx','cmovge'):
                if op!='cmovge' or flags['ge']:
                    regs[dest]=get(args[1])
            elif op=='xor':
                assert dest==args[1]
                regs[dest]=0
            elif op in ('setl','setge'):
                regs[dest]=int(flags[op[3:]])
            elif op=='add':
                regs[dest]=get(dest)+get(args[1])
            elif op=='lea':
                term = args[1]
                if term=='[r9 + r9*4 + 0x73]': regs[dest]=5*regs['r9b']+0x73
                elif term=='[rcx*4 + 0x6a]': regs[dest]=4*regs['cl']+0x6a
                else: raise AssertionError(term)
            elif op=='jmp' or op.startswith('j') and flags[op[1:]]:
                nxt=get(dest)
            elif not op.startswith('j'):
                raise AssertionError((hex(pc),op,args))
            pc=nxt
        return regs


def regression(im, chain):
    import reimpl_star_rating_v2 as model
    ca = Block(im,0x1c50ca6,0x1c50d53)
    pa = Block(im,0x1c67376,0x1c67422)
    counts=collections.Counter()
    for b in (1,27999,31999,32000,32999,33000,33999,34000,35000):
        for q in (*range(-1,201),-32768,32767):
            r=ca.run(dict(r13d=b,ax=q),{0x1c50d53,0x1c50df2})
            expected=11 if q<40 else r['sil']  # low branch's ordinary age/context path
            assert expected==model.band(q,b), (q,b,r)
            r=pa.run(dict(r14d=b,ax=q),{0x1c67422})
            assert r['bl']==model.band(q,b,potential=True)
            counts['decoded_band_comparisons']+=2
    for mode,d in chain['knowledge_dispatch'].items():
        for k in range(101):
            expected=2 if k>=d['full'] else int(k>=d['partial'])
            assert model.knowledge_status(int(mode,16),k)==expected
            counts['knowledge_table_cases']+=1
    for raw in range(1,101):
        assert model.judging(raw)==min(20,max(1,((raw*0x6667+0xccce)>>17)))
        counts['judging_raw_cases']+=1
        for ca_value in (5,60,61,80,81,100,101,130,131,192):
            d=20-model.judging(raw)
            scaled=d*205>>10 if ca_value<=60 else d>>2 if ca_value<=80 else d*171>>9 if ca_value<=100 else d>>1 if ca_value<=130 else d
            for rep in (0,ca_value*50,10000):
                delta=((rep*0x147b)>>18)-ca_value
                coeff=chain['float_constants'][hex(0x1003e13 if delta>0 else 0x1003ff3)]['f32']
                lim=int(np.float32(scaled)*np.float32(coeff))
                expected=ca_value+(min(delta,lim) if delta>0 else max(delta,lim))
                assert model.jpa_stage(raw,ca_value,rep,ca_value)==expected
                counts['jpa_branch_cases']+=1
    for raw in (1,50,100):
        for delta in range(200):
            for age in range(15,21):
                weight=max(0,min(20,model.judging(raw)+(delta&3)-2))
                weight={49:20,50:1}.get(delta%100,weight)
                weight=min(weight,{15:7,16:10,17:12,18:14,19:17,20:20}[age])
                total=180*weight+65*(20-weight)
                assert model.jpp_stage(raw,delta,age,65,180)==(total*0x66666667>>35)
                counts['jpp_blend_cases']+=1
    for k in (0,15,16,21,30,31,50,51,59,60,71,100):
        for rem in (-2,-1,0,1,2):
            for base in range(11,21):
                for potential in (False,True):
                    for age in (16,20,21,22,28):
                        for limited in (False,True):
                            lo,hi=model.rating_pair(base,k,rem,uncertain=limited,potential=potential,age_value=age,current_low=15)
                            assert 11<=lo<=hi<=20
                            counts['interval_invariant_cases']+=1
    for age,gap,expected in ((23,5,105),(24,5,103),(25,5,103),(26,5,102),(27,5,102),(28,5,None),(16,-1,None)):
        assert model.pa_score(age,100+gap,100)==expected
        counts['pa_age_boundary_cases']+=1
    for b in (0,1,27999,32000,33000,34000):
        for s in (0,1,100,28000,32768,44000,2147483647):
            for potential in (False,True):
                denom=b if potential else max(b,1)
                if denom:
                    x=int(np.float32(np.float32(s)/np.float32(denom))*np.float32(100))
                    expected=(x+32768)%65536-32768 if -2**31<=x<2**31 else 0
                else: expected=0
                assert model.percent_word(s,b,potential=potential)==expected
                counts['f32_cases']+=1
    return dict(source='离线反汇编解释、常量对照及分支单元测试；区间仅做不变量检查。均非实机标签',counts=counts)


def main():
    im=Image()
    chain=static(im)
    inputs=live(im)
    check=regression(im,chain)
    chain['live_player_vtables']=inputs['player_variants']
    chain['follow_up']=[
        dict(grade=OPEN,site='0x3c61e01',registers='RAX may be &record[0x16]; use RCX saved at function entry 0x3c61af0 as record, R8 as player. Match record+4 to player internal key.',capture='record+0/+8 i32 PA/CA scores; +0x12/+0x14 two u8 each PA/CA. Trigger refresh of player assessments and CA/PA search filters; log UI and observer in same game tick.'),
        dict(grade=OPEN,site='0x1003d3f / 0x1003bb0',registers='RSI staff object, [RSI+0x2c/0x2d] signed bytes. Save adjusted RCX at entry, RDX player, R8B mode. At 0x1003e35 R13D JPA stage; 0x1004053 R14D JPP blend.',capture='Repeat with two scouts on same player at same date, position and team; log stored CA/PA, object IDs and post-call EAX.'),
        dict(grade=OPEN,site='0x1c50f05 / 0x1c67539',registers='AL status; [RSP+0x3f] knowledge byte after query, modes 0x62/0x63. On normal query record observer +0x18 at RCX context entry to 0x31bd1a0.',capture='Compare same scout/player before and after report update; pair with filter results, UI gold/uncertain steps and age.'),
        dict(grade=OPEN,site='0x1c50c7e / 0x1c6735a',registers='CA EBP score/R13D baseline; PA EBX adjusted score/R14D baseline. At 0x1d16d3c RAX is team context, signed word +0xa8.',capture='Compare same player and scout with two reference teams, log team pointers, sorted candidate count R12 at 0x1d16d2f, and final baseline.' )]
    assert all(inputs['checks'].values())
    save('star_scouting_rva_chain.json',chain)
    save('verification.json',dict(evidence_checks_pass=True,formula_closed=False,live=inputs,static_summary={k:chain[k] for k in ('dll_sha256','dll_bytes','rtti_names','resolved_vtables','knowledge_dispatch','float_constants')},offline_tests=check,report_backtest=dict(grade=OPEN,paired_labels=0,mae=None,max_absolute_error=None,hit_rate=None),reason='Wave1 observation schemas have no paired report/UI endpoints and colours.'))
    print(json.dumps(dict(evidence_checks_pass=True,formula_closed=False,tests=check['counts'],live=inputs['byte_matches']),ensure_ascii=True))


if __name__=='__main__':
    main()
