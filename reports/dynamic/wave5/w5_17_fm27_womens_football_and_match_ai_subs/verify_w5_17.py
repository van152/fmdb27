"""Offline verifier for W5-17. Run with py -3.14 -B verify_w5_17.py."""
import hashlib
import json
import math
import statistics
import struct
import sys
from functools import lru_cache

from inspect_w5_17 import DLL, HERE, Image
import reimpl_wmn_and_ai_subs as model

EXPECTED_HASH = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'
OPEN = ['sex-tagged RCA invocation and all physics coefficients', 'female anthropometry and attribute distributions', 'transfer market pool isolation and general wage/value multiplier', 'card and rating cutoffs, forced injury choice', 'all scoring weights and first AI-only dispatch', 'red-card formation, named mentality, home/away and team-strength triggers']


def main():
    im = Image()
    checks = []
    samples = {}

    def check(name, actual, expected):
        checks.append(dict(name=name, actual=actual, expected=expected, passed=actual == expected))

    @lru_cache(None)
    def listing(start, end):
        return {i.address: i for i in im.ins(start, end-start)}

    def at(addr):
        bounds = im.fun(addr)
        return listing(*bounds)[addr] if bounds else next(im.ins(addr, 15))

    def rip(addr):
        i = at(addr)
        return i.address + i.size + i.operands[-1].mem.disp

    def string(addr):
        return im.data(addr, 200).split(b'\0')[0].decode('ascii')

    def fvalue(addr):
        return struct.unpack('<f', im.data(rip(addr), 4))[0]

    sha = hashlib.sha256(im.m).hexdigest()
    binary = dict(path='bin/game_plugin.dll', sha256=sha, size=len(im.m), image_base=hex(im.base), image_size=hex(im.pe.OPTIONAL_HEADER.SizeOfImage), timestamp=hex(im.pe.FILE_HEADER.TimeDateStamp))
    check('binary identity', [sha,len(im.m),im.base,im.pe.OPTIONAL_HEADER.SizeOfImage,im.pe.FILE_HEADER.TimeDateStamp], [EXPECTED_HASH,406938072,0x180000000,0x1849a000,0x6aff57a2])
    check('interpreter', list(sys.version_info[:2]), [3,14])
    truth = (DLL.parents[1]/'docs/TRUTH_TABLE.md').read_text(encoding='utf-8')
    check('truth table baseline', all(k in truth for k in [EXPECTED_HASH,'0x017590D0','0x4DDA234','0x166E970']), True)
    sites = {
        0x3170135:'movzx ecx, byte ptr [rdx + 0xb9]', 0x317013c:'mov byte ptr [rsi + 0x108], cl',
        0x317400d:'cmp byte ptr [rsi + 0x108], 1',0x31741b4:'cmp dword ptr [rcx + 0xc], 0x72',0x31741c6:'cmp dword ptr [rax + 0xc], 0x72',0x31741d1:'mov byte ptr [rsi + 0x10b], al',
        0x3174774:'call 0x3697020',0x3699383:'movzx r8d, byte ptr [r11 + 0x108]',0x369938b:'mov rdx, qword ptr [rdx + r8*8 + 0x108]',0x317479a:'mov word ptr [rsi + 0xfe], ax',
        0x316b80f:'movsxd rax, dword ptr [rax + 8]',0x316b813:'lea rdx, [rsi + rax + 8]',0x316b821:'call 0x3691090',0x36911eb:'movsxd rax, dword ptr [rax + 4]',0x36911f8:'cmp byte ptr [rdi + 0x108], 1',0x3691218:'jne 0x369124e',0x369122d:'or byte ptr [r12 + 0x21], 0x10',0x3691248:'and byte ptr [r12 + 0x21], 0xef',
        0x166f5c7:'test byte ptr [rdi + rax + 0x21], 0x10',0x166f5cc:'jne 0x166f98f',0x166f98f:'mov dword ptr [rsp + 0xb4], 0',0x1671186:'call 0x1689d00',0x2be9dbe:'cmp r8b, byte ptr [r9 + 0xb9]',
        0x175916e:'lea r15, [r14 + 8]',0x17592db:'call 0x175c030',0x2f21790:'call 0x17590d0',0x2f217e9:'call 0x17590d0',
        0x3c50cd2:'cmp byte ptr [rdi], 5',0x3c50d04:'cmp byte ptr [r8 + 0x24], 0xb',0x3c50d20:'jle 0x3c50fb3',0x3c50d5d:'jle 0x3c50e7d',0x3c50e8f:'call qword ptr [r9 + 0x170]',0x3c50e96:'add eax, esi',0x3c50e9b:'jle 0x3c50fb3',0x3c50eb0:'mulss xmm0, xmm1',
        0x2bea524:'test sil, sil',0x2bea545:'xorps xmm1, xmmword ptr [rip + 0x20707f4]',0x2bea559:'call 0x4c35430',0x2bea570:'divss xmm12, xmm0',
        0x69ef1:'call 0x92bb0',0x6a03c:'call 0x49812d0',0x4981ea9:'call 0x105d80',0x1065b7:'call 0x495f4f0',0x1065eb:'mov dword ptr [rcx + r15*4], ebx',0x10665e:'call 0x495f4f0',0x1066b3:'call 0x4933dc0',0x495fb4c:'movsxd rax, dword ptr [rdi + 0x2214]',0x495fc8e:'cmp ebp, 0x1b57',0x495fcc8:'idiv r14d',0x495fd7b:'imul ebp, dword ptr [r10 + 0x14]',0x4960efd:'mov eax, 0xff676980',
        0x4981c7a:'lea r10d, [rdx + r10 + 0x37]',0x4981c84:'cmp cl, 0x3b',0x4981c8d:'cmp cl, 0x59',0x4981ca4:'cmp cl, 0x55',0x4983143:'imul ecx, edx, 0xf0',0x498315d:'jg 0x4981cad',0x4983579:'jge 0x4981cad',
        0x92d2f:'imul r8, rax, -0x77777777',0x92d4d:'cmp r8b, 0x50',0x934dd:'cmp r8b, 0x3c',0x92e6f:'mov byte ptr [rsi + 0x1925], dil',0x9385d:'mov byte ptr [rsi + 0x1925], dil',0x495e2fb:'movzx ebx, byte ptr [r8 + 0x1925]',
        0x2af2057:'call 0x2b0c510',0x2af206d:'je 0x2af21e3',0x2af21e3:'mov byte ptr [rax + 0xd], 4',0x2af2201:'mov byte ptr [rax + 0x10], sil',0x2af2205:'mov byte ptr [rax + 0x11], bpl',0x42f74a5:'mov edx, 0x92',0x42f74aa:'bt edx, eax',0x42f74b3:'cmp byte ptr [rdi + 0x1235], 2',0x42f763a:'mov byte ptr [rdi + 0x23c6], 1',0x42f797e:'dec byte ptr [rax + 0x3375]'}
    for addr, expected in sites.items():
        ins = at(addr)
        check(f'{addr:#x} {ins.bytes.hex()}', f'{ins.mnemonic} {ins.op_str}', expected)
    for addr, expected in [(0x3c50f22,'virtual sicomps::WMN_NWSL_HELPER::get_weekly_salary_cap_reduction'),(0x4984106,'simatch::MATCH_MANAGER::select_eleven_players_ip'),(0x42f793c,'virtual simatch::SUBSTITUTION_TACTIC_CHANGE::process'),(0x1c8901,'o(GenderIndex)='),(0x1c89b2,'o(HeightMeters)='),(0x1c89ed,'o(WeightKilograms)='),(0x1cd497,'o(matchGender)=')]:
        check(f'diagnostic {addr:#x}', string(rip(addr)), expected)
    check('outgoing diagnostic', string(rip(0x42f7d46)).startswith('The player coming off is not on the field or temporarily off injured'),True)
    for addr, expected in [(0x3c50eb4,100),(0x3c50ebc,52),(0x2bea529,600),(0x2bea534,400),(0x2bea551,10),(0x2bea55e,1),(0x47473c4,model.f32(1/24)),(0x47473cf,model.f32(-1/48))]:
        check(f'RIP float {addr:#x}',fvalue(addr),expected)
    check('pitch +8 metres',struct.unpack('<f',im.data(0x4dda23c,4))[0],model.f32(16.459))
    check('negation sign mask',im.data(rip(0x2bea545),16).hex(),'00000080'*4)
    thunk = next(im.ins(0x4c35430,6)); iat = thunk.address + thunk.size + thunk.operands[0].mem.disp
    hint_name, = struct.unpack('<Q', im.data(iat,8))
    check('CRT target through thunk and IAT',string(hint_name+2),'powf')
    types = list(im.strings(rb'^\.\?AVWMN_.*@sicomps@@$'))
    samples['wmn_types'] = {hex(a):s for a,s in types}
    check('WMN helper count',len(types),26)
    for name, vt, slot, target in [('WMN_NWSL_HELPER@sicomps',0x51e80d8,2,0x3c50c50),('SUBSTITUTION_TACTIC_CHANGE@simatch',0x520ff38,3,0x42f72a0)]:
        tables = {v:slots for _,_,v,slots in im.rtti('.?AV'+name+'@@')}
        check(name+' dispatch', tables.get(vt,[])[slot],target)
    def first_slots(vt):
        return [v-im.base for v, in struct.iter_unpack('<Q',im.data(vt,320))]
    women,club=first_slots(0x4e3cff8),first_slots(0x4e52768)
    check('finance differing slots among first 40',[i for i in range(40) if women[i]!=club[i]],[0,30,31,37,38,39])
    check('finance immediate returns',[[next(im.ins(t,12)).operands[-1].imm for t in table[37:40]] for table in (women,club)],[[5000,2500,500],[25000,12500,2000]])
    samples['ca_rel32_sites']=[{'caller':hex(f),'instruction':hex(a)} for _,a,f in im.references([0x17590d0],True)]
    check('bounded RCA direct sites',len(samples['ca_rel32_sites']),29)
    root=DLL.parents[1]; folder=root/'captures/wave4_fm27/snap_t0'
    rows=json.loads((folder/'players_sample.json').read_bytes()); data=(folder/'players_sample.bin').read_bytes(); base=int(json.loads((folder/'meta.json').read_bytes())['module_base'],16)
    def qword(data,off): return struct.unpack_from('<Q',data,off)[0]
    groups={0:[],1:[]}; excluded=0
    for row in rows:
        o=row['bin_offset']
        if row['shift'] or row['bin_size']<0x3c8 or qword(data,o)-base!=0x4e893d8:
            excluded+=1
            continue
        vb1=qword(data,o+8)-base
        sub=8+struct.unpack('<i',im.data(vb1+8,4))[0]
        vb2=qword(data,o+sub+8)-base
        flag=sub+struct.unpack('<i',im.data(vb2+4,4))[0]+0x21
        if flag!=0x2a1: raise ValueError('unexpected ACTUAL_PLAYER vbtable chain')
        groups[int(bool(data[o+flag]&0x10))].append(data[o+0x22e])
    counts=[len(v) for v in groups.values()]; check('snapshot gender bit counts, excluded',counts+[excluded],[13324,0,38])
    samples['snapshot']={'path':'captures/wave4_fm27/snap_t0','date':'2026-d210','rows':len(rows),'eligible':sum(counts),'excluded':excluded,'set_bit':counts[1],'clear_bit_height_median_cm':statistics.median(groups[0]),'sha256':hashlib.sha256(data).hexdigest()}
    cases=[('gender_byte_after_init',(5,1,0,0),21),('gender_byte_after_init',(5,1,1,0),5),('gender_byte_after_init',(21,0,0,0),5),('gender_byte_after_init',(0,1,1,1),16),('youth_flag_10b',(1,None,114),1),('youth_flag_10b',(0,114,114),0),('youth_flag_10b',(1,None,None),0),('nwsl_weekly_reduction',(-200,5400,25),25.0),('nwsl_weekly_reduction',(-500,500,100),0.0),('nwsl_weekly_reduction',(1,10000,25),0.0),('nwsl_weekly_reduction',(0,5200,-1),0.0),('ranking_expectation',(1400,1000,1),model.f32(1/model.f32(1.1))),('ranking_expectation',(1000,1400,1),model.f32(1/11)),('ranking_expectation',(1000,1000,0),0.5),('tactical_code_at_60',(59,),3),('tactical_code_at_60',(60,),2),('fitness_penalty_core',(7000,250),-20),('fitness_penalty_core',(10000,250),0),('capped_score_term',(-300,5),0),('capped_score_term',(-20,5),1175),('capped_score_term',(1,5),1275)]
    for m,k,cap,mode,clock,expected in [(54,0,3,0,2000,0),(55,0,3,0,1200,1),(59,6,3,0,2000,0),(60,0,3,0,1199,0),(60,0,3,0,1200,2),(70,5,3,0,2399,0),(70,5,3,0,2400,2),(80,0,3,1,3000,0),(85,0,3,1,1200,0),(85,0,3,1,1201,3),(90,0,3,1,1,3)]:
        cases.append(('lineup_window',(m,k,cap,mode,0,clock),expected))
    for name,args,expected in cases: check(f'{name}{args}',getattr(model,name)(*args),expected)
    check('status mask all bytes',[x for x in range(256) if model.substitution_status_gate(x,0)],[1,4,7]);check('incoming gate',[x for x in range(256) if model.substitution_status_gate(x,2)],[])
    # Replay the zero-extended high half, wraparound ADD, sign and low-byte INC.
    def clock_asm(tick):
        high=((tick * -0x77777777) >> 32) & 0xffffffff
        value=(high+tick)&0xffffffff
        return (1+(value>>7)+(value>>31))&255
    clocks=range(0,240*121);check('minute code vs multiply/shift',sum(model.match_minute_code(t)!=clock_asm(t) for t in clocks),0)
    samples.update(model_vectors=len(cases),clock_inputs=len(clocks),live_matches=0)
    names=['inspect_w5_17.py','reimpl_wmn_and_ai_subs.py','verify_w5_17.py','REPORT.md']
    artifacts={n:{'bytes':(HERE/n).stat().st_size,'sha256':hashlib.sha256((HERE/n).read_bytes()).hexdigest()} for n in names}
    check('all text deliverables nonempty and below 200 KB',all(0<x['bytes']<200000 for x in artifacts.values()),True)
    passed=all(c['passed'] for c in checks)
    result=dict(all_pass=passed,artifact_verification_pass=passed,exact_engine_closed=False,binary=binary,python=sys.version,scope={'method':'offline PE disassembly, archived capture and bounded branch replay','open':OPEN},samples=samples,checks=checks,artifacts=artifacts)
    path=HERE/'verification.json'; payload=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    if len(payload)>=200000: raise ValueError('verification exceeds output limit')
    tmp=path.with_suffix('.tmp');tmp.write_bytes(payload);tmp.replace(path)
    if json.loads(path.read_bytes())!=result: raise RuntimeError('JSON read-back mismatch')
    print(f'{sum(c["passed"] for c in checks)}/{len(checks)} checks, JSON {path.stat().st_size} bytes, REPORT {artifacts["REPORT.md"]["bytes"]} bytes')
    for c in checks:
        if not c['passed']: print(c)
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
