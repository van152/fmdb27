"""Offline FM simulation comparison. Only bounded reads of named PE regions."""
from pathlib import Path
from bisect import bisect_right
from collections import Counter
import struct
import json
import hashlib
import re
import sys
import capstone as cs
from capstone.x86_const import X86_REG_RIP, X86_OP_MEM, X86_OP_IMM

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DEC = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)
DEC.detail = True


def hits(data, pattern):
    offset = data.find(pattern)
    while offset >= 0:
        yield offset
        offset = data.find(pattern, offset + 1)


class Image:
    def __init__(self, version):
        self.version = version
        name, code, data, types = ('bin/fm24/fm.exe', '.sdata', '.idata', '.xtls') if version == 24 else ('bin/game_plugin.dll', '.xtext', '.text', '.xdata')
        self.path = ROOT / name
        self.sections = {}
        with self.path.open('rb') as f:
            header = f.read(4096)
            pe = struct.unpack_from('<I', header, 60)[0]
            opt = pe + 24
            self.base = struct.unpack_from('<Q', header, opt + 24)[0]
            exception, length = struct.unpack_from('<II', header, opt + 112 + 24)
            start = opt + struct.unpack_from('<H', header, pe + 20)[0]
            for n in range(struct.unpack_from('<H', header, pe + 6)[0]):
                at = start + n * 40
                section = header[at:at+8].rstrip(b'\0').decode()
                if section not in (code, data, types, '.xcode'):
                    continue
                size, va, raw, pos = struct.unpack_from('<4I', header, at+8)
                if section == '.xcode':
                    assert va <= exception and exception + length <= va + raw and length % 12 == 0
                    f.seek(pos + exception - va)
                    table = f.read(length)
                    continue
                f.seek(pos)
                self.sections[section] = va, f.read(min(raw,size))
        self.codeva, self.code = self.sections[code]
        self.datava, self.data = self.sections[data]
        self.typeva, self.types = self.sections[types]
        self.functions = {a:b for a,b,_ in struct.iter_unpack('<III', table) if self.codeva <= a < b <= self.codeva+len(self.code)}
        self.starts = sorted(self.functions)

    def get(self, rva, n):
        for va, data in self.sections.values():
            if va <= rva and rva+n <= va+len(data):
                return data[rva-va:rva-va+n]
        raise ValueError(hex(rva))

    def entry(self, rva):
        i = bisect_right(self.starts,rva)-1
        if i >= 0 and rva < self.functions[self.starts[i]]:
            return self.starts[i]

    def dis(self, start, end):
        return DEC.disasm(self.get(start,end-start), start)

    def rtti(self, token):
        name = ('.?AV'+token+'@@').encode()+b'\0'
        result = []
        for u in hits(self.types, name):
            td = self.typeva + u - 16
            for o in hits(self.data, struct.pack('<I',td)):
                col = self.datava + o - 12
                if o < 12 or self.data[o-12:o-8] != b'\x01\0\0\0' or self.data[o+8:o+12] != struct.pack('<I',col):
                    continue
                for v in hits(self.data, struct.pack('<Q', self.base+col)):
                    slots = [x-self.base for x in struct.unpack_from('<4Q',self.data,v+8)]
                    result.append((td,col,self.datava+v+8,slots))
        return result

    def refs(self, targets):
        # Standard x64 RIP-relative lea reg,[rip+disp32].
        result = {t:[] for t in targets}
        for m in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',self.code):
            i=m.start(); r=self.codeva+i
            t=r+7+struct.unpack_from('<i',self.code,i+3)[0]
            if t in result:
                result[t].append(r)
        return result


def rip(i):
    return next((i.address+i.size+o.mem.disp for o in i.operands if o.type==X86_OP_MEM and o.mem.base==X86_REG_RIP),None)


# Half-open ranges denote selected straight-line instruction listings. Some end
# limits fall before the next complete instruction. No decoding crosses a limit.
WINDOWS = {
 'marking': ([(0x44b1a1f,0x44b1b77)],[(0x488baaa,0x488bb74),(0x488bc02,0x488bc1f)]),
 'pressing': ([(0x1b5efed,0x1b5f101)],[(0x48e9e13,0x48e9eda)]),
 'tackling': ([(0x1b3f695,0x1b3f6ac),(0x1b3f710,0x1b3f73b),(0x1b3fa10,0x1b3fa4c),(0x5363e5b,0x5363ed4)],[(0x489e36f,0x489e38a),(0x489e427,0x489e442),(0x489ec71,0x489ec7d),(0x48a0caa,0x48a0cb4)]),
 'foot': ([(0x534988c,0x5349896),(0x53498c1,0x53499d1),(0x5349a48,0x5349bf6)],[(0x496f962,0x496f991),(0x4970403,0x4970437),(0x497049d,0x49704d1),(0x4972876,0x49728bf),(0x4973046,0x4973091)]),
 'momentum': ([(0x1a3e589,0x1a3e5ba),(0x5271dc,0x5271f5),(0x1c70084,0x1c7008b),(0x1c6cacd,0x1c6cad6),(0x1c6d190,0x1c6d1ac),(0x1c6d35d,0x1c6d383),(0x1c6d390,0x1c6d3ae)],[(0x269757c,0x2697584),(0x26978c0,0x26978f5),(0x2697a32,0x2697a5a)]),
 'pcg': ([(0x43b77cc,0x43b781b)],[(0x477a86b,0x477a8d9)]),
 'normal': ([(0x52f7650,0x52f76d1),(0x52f77a0,0x52f77a8),(0x1248975,0x12489c7)],[(0x4576100,0x4576182),(0x456619d,0x45661a2),(0x37ced7d,0x37cedc9)]),
 'poisson': ([(0x52f71d2,0x52f7221),(0x52f72cc,0x52f72e8),(0x52f74ad,0x52f74de)],[(0x4575bda,0x4575c02),(0x4575ccb,0x4575ce0),(0x4575dfa,0x4575e36)]),
 'setpieces': ([(0x2884348,0x288440d),(0x288440d,0x2884456),(0x288450a,0x28845bd)],[(0x126d41c,0x126d45e),(0x126d537,0x126d5d5),(0x126d611,0x126d661)]),
 'candidate_weight': ([(0x2af1c47,0x2af1c62),(0x2af1e2c,0x2af1e4f)],[(0x3c2073a,0x3c20755),(0x3c20893,0x3c208b8)]),
 'gk': ([(0x2728f25,0x2728f63)],[(0x1daaff5,0x1dab022)]),
 'event': ([(0x1c30760,0x1c30841)],[(0x42f8fc0,0x42f9050)])}


def record(im, i):
    row = {'rva':hex(i.address),'bytes':i.bytes.hex(),'asm':(i.mnemonic+' '+i.op_str).strip()}
    t = rip(i)
    if t is not None:
        row['rip_target'] = hex(t)
        if im.datava <= t <= im.datava+len(im.data)-8:
            row['target_bytes_8'] = im.get(t,8).hex()
    return row


def listing(im, ranges):
    return [record(im,i) for lo,hi in ranges for i in im.dis(lo,hi)]


def one(im,a):
    return next(im.dis(a,a+15))


def capture(im,file):
    raw=(ROOT/file).read_bytes(); data=json.loads(raw)
    result={'sha256':hashlib.sha256(raw).hexdigest(),'file':file,'phases':{}}
    boundaries={}
    for phase,body in data.items():
        rows=[]
        src=body['top'] if isinstance(body,dict) else body
        for item in src:
            r=int(item['rva'],16); e=im.entry(r)
            row=dict(item,unwind=hex(e) if e is not None else None)
            if e is not None:
                if e not in boundaries:
                    boundaries[e]={a for a,_,_,_ in DEC.disasm_lite(im.get(e,im.functions[e]-e),e)}
                row['boundary']=r in boundaries[e]
                if row['boundary']:row.update(record(im,one(im,r)))
            rows.append(row)
        stats={k:v for k,v in body.items() if k!='top'} if isinstance(body,dict) else {}
        result['phases'][phase]=dict(stats,listed=len(src),listed_hits=sum(r.get('hits',r.get('active_hits',0)) for r in src),rows=rows)
    return result


def mnemonic_pairs(im,entry):
    raw=im.get(entry,im.functions[entry]-entry)
    ops=[m for _,_,m,_ in DEC.disasm_lite(raw,entry) if m not in ('nop','int3')]
    return Counter(zip(ops,ops[1:])),len(ops)


def main():
    x,y=Image(24),Image(27); checks={}; evidence={}; metrics={}; rtti={}; sections={}
    for name,pair in WINDOWS.items():
        evidence[name]={str(im.version):listing(im,ranges) for im,ranges in zip((x,y),pair)}
    for im,expected in [(x,'ca7df32e05961ab0c30bfba932502df196fa14c46639ce51683ea243dc837c03'),(y,'0e3d62e40666a7a8900c17f701b646703734e8949e9edb24febb1333151b128b')]:
        v=str(im.version); sections[v]={k:dict(rva=hex(a),bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for k,(a,b) in im.sections.items()}
        checks['code_sha_'+v]=hashlib.sha256(im.code).hexdigest()==expected
        rtti[v]={}
        for name,slot in [('MATCH_MOMENTUM_MANAGER@simatch',0),('NORMAL_DISTRIBUTION@simatchshared',1),('POISSON_DISTRIBUTION@simatchshared',1),('TACTICS_CHANGE_OPP_PLAYER_SPECIFIC@simatch',3)]:
            td,col,vt,slots=im.rtti(name)[0];rtti[v][name]={'descriptor':hex(td),'locator':hex(col),'vtable':hex(vt),'slot':slot,'method':hex(slots[slot])}
            known={'MATCH_MOMENTUM_MANAGER@simatch':(0x1c6ee90,0x4c25fc0),'NORMAL_DISTRIBUTION@simatchshared':(0x52f7620,0x45760c0),'POISSON_DISTRIBUTION@simatchshared':(0x52f7150,0x4575b40),'TACTICS_CHANGE_OPP_PLAYER_SPECIFIC@simatch':(0x1c30760,0x42f8fc0)}
            checks[name+v]=slots[slot]==known[name][im.version==27]
    consts=[]
    for im,sites in [(x,[(0x44b1aff,10),(0x44b1b52,7),(0x44b1b67,3),(0x534990b,10),(0x5349a9c,10),(0x1c6cacd,-1),(0x52f720e,12),(0x2af1c47,19),(0x2af1c50,320),(0x2af1c59,1)]),(y,[(0x488bb67,10),(0x488bc02,5),(0x488bc0e,3),(0x4972891,.25),(0x4973061,.25),(0x269757c,-1),(0x4575bdf,12),(0x3c2073a,19),(0x3c20743,320),(0x3c2074c,1)])]:
        for a,val in sites:
            i=one(im,a); t=rip(i); size=8 if i.mnemonic=='movsd' else 4; raw=im.get(t,size); actual=struct.unpack('<d' if size==8 else '<f',raw)[0];checks['literal_'+hex(a)]=actual==val
            consts.append(dict(version=im.version,site=hex(a),target=hex(t),bytes=raw.hex(),value=actual))
    verify_asm={24:{0x1b5f0cb:'mov edx, 1',0x1b5f0d6:'mov r14d, 0x14',0x5363e65:'call 0x1b3f7f0',0x5363e6a:'mov ebp, 0xfffffff0',0x5363e7d:'call 0x1b3f640',0x5363e85:'lea ebp, [rax*4 - 0xc]',0x53499b7:'lea eax, [rsi + 0xa]',0x5349b3f:'lea eax, [rsi - 0xa]',0x1c6d364:'je 0x1c6d390',0x1c6d376:'addss xmm6, xmm6',0x1c6d37a:'divss xmm6, xmm0',0x1c6d37e:'addss xmm6, xmm11',0x52f76cc:'call 0x52f7750',0x52f77a3:'call 0x12486c0',0x12489aa:'and eax, 0x9d2c5680',0x12489b6:'and ecx, 0xefc60000',0x2728f42:'jb 0x2728f63',0x5271f0:'call 0x1c6c930'},27:{0x48e9eaf:'mov eax, 0x14',0x489e377:'je 0x48a0caa',0x489e42f:'je 0x489ec71',0x489ec71:'mov eax, 0xfffffff8',0x48a0caa:'mov eax, 0xfffffff0',0x497307a:'addss xmm0, dword ptr [rsp + 0xd0]',0x2697a4b:'divss xmm13, xmm0',0x457617d:'call 0x4566110',0x456619d:'call 0x37ceaa0',0x1dab006:'jl 0x1dab022'}}
    for im in (x,y):
        for a,s in verify_asm[im.version].items():checks['insn_'+hex(a)]=record(im,one(im,a))['asm']==s
    multiplier=0x5851f42d4c957f2d; pat=struct.pack('<Q',multiplier)
    pcg_counts=[im.code.count(pat) for im in (x,y)];checks['code_pcg_counts']=pcg_counts==[3561,3588]
    for im,a in [(x,0x43b77e0),(y,0x477a892)]:checks['pcg_movabs'+str(im.version)]=one(im,a).operands[1].imm==multiplier
    checks['manager_anchor']=x.get(0x63190f8-24,64).startswith(b'.?AV?$MANUAL_SINGLETON@VMATCH_MOMENTUM_MANAGER@simatch@@@sicore@@'[:64])
    checks['manager_global']=rip(one(x,0x1a3e5b3))==rip(one(x,0x5271dc))==0x637b8b0
    checks['manager_vt']=rip(one(x,0x1a3e589))==0x5a1d350
    checks['weight_key']=x.get(rip(one(x,0x1c70084)),25)==b'momentum_weightings_data\0'
    old24=json.loads((ROOT/'scripts/fm24_static_scan.json').read_text(encoding='utf-8-sig'))['pcg_hits']
    audit_path=ROOT/'wave3/w3_a5_momentum_prng_referee_qme_truth/momentum_prng_qme_audit.json'
    old27=json.loads(audit_path.read_text(encoding='utf8'))['PRNG']['原始字节全文件']
    checks['archived_counts']=[old24,old27]==[3631,3630]
    tables={}
    for im,a,expected in [(x,0x2884353,[0x2884363,0x28843a1,0x28843a9,0x28843b1,0x288440d]),(y,0x126d41c,[0x126d42c,0x126d579,0x126d569,0x126d571,0x126d45e])]:
        t=rip(one(im,a));raw=im.get(t,20);targets=[t+d for d in struct.unpack('<5i',raw)];checks['setpiece_table'+str(im.version)]=targets==expected;tables[str(im.version)]=dict(rva=hex(t),bytes=raw.hex(),targets=list(map(hex,targets)))
    for im in (x,y):
        getters={}
        for kind,token in enumerate(('ATTACK_CORNER_ROUTINE','ATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE','ATTACK_FREE_KICK_WIDE_ROUTINE','ATTACK_FREE_KICK_DEEP_ROUTINE','ATTACK_THROW_IN_ROUTINE'),5):
            _,_,vt,_=im.rtti(token+'@simatch')[0]
            method=struct.unpack('<Q',im.get(vt+48,8))[0]-im.base
            raw=im.get(method,3)
            checks[f'type_{im.version}_{kind}']=raw==bytes((0xb0,kind,0xc3))
            getters[token]={'vt':hex(vt),'slot_6':hex(method),'bytes':raw.hex()}
        tables[str(im.version)]['type_getters']=getters
    for name,a,b in [('momentum',0x1c6c930,0x2697400),('pressing',0x1b5efe0,0x48e9e00),('normal',0x52f7620,0x45760c0),('poisson',0x52f7150,0x4575b40),('MT',0x12486c0,0x37ceaa0)]:
        ca,na=mnemonic_pairs(x,a); cb,nb=mnemonic_pairs(y,b); shared=(ca&cb).total(); metrics[name]=dict(entries=[hex(a),hex(b)],instructions=[na,nb],bigrams_in_common=shared,bigram_dice=2*shared/(na+nb-2),size_bytes=[x.functions[a]-a,y.functions[b]-b])
    c24=capture(x,'captures/wave4_fm24/fm24_rip_active_vs_idle.json');c27=capture(y,'captures/wave2_dynamic/rip_active_vs_idle_diff.json'); h=c27['phases']['active_only_hot_rvas']['rows'];hot=[r for r in h if 0x4700000<=int(r['rva'],16)<0x4980000]
    checks['fm27_hot']=len(hot)==19 and len({r['unwind'] for r in hot})==17 and all(r.get('boundary') for r in hot)
    qhits=[r for r in c24['phases']['active2']['rows'] if r['unwind']==hex(0x52f7620)];checks['fm24_QME_RIPs']={r['rva'] for r in qhits if r.get('boundary')}=={'0x52f7655','0x52f765d'}
    checks['capture24_sha']=c24['sha256']=='563443f27d2e7a5b6f269ad23b01ae72ca0c90091563497d08663065f70b38a0';checks['capture27_sha']=c27['sha256']=='35f8f073c10babb4397d190f1f5e4e4402828bd12dc610f9f37eed929c3fe76e'
    # Independent reference for the native SSE sequence on small, exactly
    # representable integer sums. The comparison is against rational arithmetic.
    f32=lambda a:struct.unpack('<f',struct.pack('<f',a))[0]
    errors=[]
    for a in range(65):
        for b in range(65):
            ref=(a-b)/(a+b) if a+b else 0.; got=f32(f32(f32(2*a)/f32(a+b))-1.) if a+b else 0.;errors.append(abs(ref-got))
    checks['momentum_numeric']=max(errors)<=2**-23
    output=dict(all_pass=all(checks.values()),check_count=len(checks),pass_rate=sum(checks.values())/len(checks),checks=checks,sections=sections,rtti=rtti,constants=consts,setpiece_tables=tables,pcg_main_code_counts=pcg_counts,archived_whole_file_counts=[old24,old27],whole_file_counts_independently_verified=False,structure=metrics,captures={'24':c24,'27':c27},sample_counts={'fm24_QME_normal_listed_RIPs':len(qhits),'fm27_ME_window_differential_RIPs':len(hot),'paired_match_outcomes':0,'momentum_synthetic':len(errors)},errors={'momentum_synthetic_max_abs':max(errors),'native_outcome_error':None},findings={'marking_floats_24_27':[[10,7,3],[10,5,3]],'marking_branches_identical':False,'foot_24':'lookup index +/-10 mod 360','foot_27':'signed XY-component offset 0.25*D','tackle_local_values':[-8,-16],'press_codes_1_2':[1,20],'momentum':'sum==0 ? 0 : 2*A/(A+B)-1','QME_poisson_lambda_split':12,'whole_engine_rewrite_fraction':None},instructions=evidence)
    path=OUT/'verification.json'; temp=path.with_suffix('.tmp');temp.write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8');temp.replace(path)
    print('all_pass',output['all_pass'],'checks',len(checks),'failed',[k for k,v in checks.items() if not v]);return 0 if output['all_pass'] else 1


if __name__=='__main__':
    sys.exit(main())
