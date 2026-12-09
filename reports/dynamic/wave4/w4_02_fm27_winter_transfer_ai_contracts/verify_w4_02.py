"""Rebuild outputs and independently compare CSVs with FM27 capture bytes and PE instructions."""
from collections import Counter
from pathlib import Path
from statistics import median
import csv
import hashlib
import json
import struct
import sys
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
import reimpl_transfer_ai as model

OUT, CAP = model.OUT, model.CAP
STATIC = '[L3-静态反汇编确认]'
LIVE = '[L4-真机动态实锤]'
OPEN = '[待进一步动态验证]'


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n',encoding='utf-8')


def binary_evidence(check):
    path=model.ROOT/'bin/game_plugin.dll'
    # Read PE headers only, then read explicit business-code/data ranges by file offset.
    with path.open('rb') as f:
        pe=pefile.PE(data=f.read(4096),fast_load=True)
        base=pe.OPTIONAL_HEADER.ImageBase
        check('PE build size and base',base==0x180000000 and path.stat().st_size==406938072 and pe.OPTIONAL_HEADER.SizeOfImage==0x1849a000)
        def read(r,n):
            f.seek(pe.get_offset_from_rva(r));return f.read(n)
        def q(r):return struct.unpack('<Q',read(r,8))[0]
        md=Cs(CS_ARCH_X86,CS_MODE_64)
        anchors={0xdbb7d0:'call 0x1ad84e0',0x1ad85b7:'call 0x1ad8be0',0x1ad85c9:'call 0x1d53250',0x1ad85e0:'call qword ptr [rax + 0x70]',0xdbe281:'test sil, sil',0xdbe28a:'mov al, 1',0x24137c0:'movsxd rcx, dword ptr [rsi + 0x20]',0x24137c4:'imul rcx, rax',0x24137c8:'cmp rcx, 0x1dcd6500',0x24137d5:'cmovl r14, rcx',0x2413885:'mov word ptr [rdx + 4], 0xffff',0x241388b:'mov byte ptr [rdx + 6], bl',0x241388e:'mov byte ptr [rdx + 7], 0',0x2413cc2:'mov dword ptr [rcx + 0x20], edx',0x2413cc5:'call 0x24136a0',0x2413cd1:'mulss xmm0, dword ptr [rip + 0x2849727]',0x2413cd9:'cvttss2si edi, xmm0',0x2413cdf:'cmove edi, eax',0x2413ddb:'cmp dword ptr [rcx], edi',0x1407fbb:'mov dword ptr [rcx + 0x234], eax',0x3e2aa38:'mov ebx, dword ptr [rdi + 0x238]',0x3e2aa66:'mov ebp, 0x88070001',0x3e2aa91:'sar rax, 3',0x3e2aa9e:'movzx edx, byte ptr [r12 + rdi + 6]',0x3e2aaa9:'bt ebp, edx',0x3e2aab4:'call 0x24245a0',0x3e2aabb:'jne 0x3e2aa83',0x3e2aacc:'jl 0x3e2aa80',0x3e2aad0:'lea eax, [rdx - 0x37]',0x3e2aad3:'cmp al, 2',0x3e2aade:'cmp ebx, dword ptr [r14]',0x3e2aae1:'setg al',0x3e2aae7:'sub bpl, al',0x3e2ad14:'call 0x24245a0',0x3e2ad3e:'cmp edi, dword ptr [r14]',0x3e2907a:'movzx eax, byte ptr [rax + 0x1ee]',0x3e29081:'and al, 0x1c',0x3e29088:'sbb dil, 0',0x3e10e12:'cmp dword ptr [rax + 0x9c], 0',0x3e10e19:'jle 0x3e10eeb',0x3e0e5d9:'call 0x2541450',0x254147d:'mov rax, qword ptr [rcx + 0x18]',0x254181f:'call 0x2541c30',0x2541a29:'cmp eax, ecx',0x2541a40:'mov eax, 0x7c',0x2541a45:'cmova eax, r14d',0xed249c:'cmp byte ptr [rdi + 0x48], 1'}
        anchors.update({0x254209b:'mov edx, dword ptr [rcx + 0x118]',0x25420a5:'test dword ptr [rcx + 0x160], edi',0x254212d:'mov ecx, dword ptr [rcx + 0x3e8]',0x254213c:'lea ecx, [rax + rax]',0x254213f:'cmp rax, 3',0x2542143:'adc cl, 0xff',0x2542169:'mulss xmm0, dword ptr [rip + 0x271735f]',0x2542221:'sub al, byte ptr [rbp - 0x19]',0x25422d6:'call 0x2572180',0x2572204:'inc byte ptr [rax]'})
        check('squad multiplier',read(0x4c594d0,4)==struct.pack('<f',0.75))
        for hits in range(12):
            slots=[4]*hits+[8]*(11-hits)
            raw=[0,2,4,5,7,9,11,13,15,17,19,21][hits]
            check('squad demand synthetic hits '+str(hits),model.squad_mask_requirement(slots,4)==raw and model.squad_mask_requirement(slots,4,True,True)==int(raw*.75)+1)
        evidence={}
        for r,expect in anchors.items():
            i=next(md.disasm(read(r,15),r));actual=i.mnemonic+' '+i.op_str
            evidence[hex(r)]={'raw':i.bytes.hex(' '),'instruction':actual};check('instruction '+hex(r),actual==expect)
        vtables={0x4e7e068:('PLAYER_HAS_SET_ASKING_PRICE_WHICH_REFLECTS_RELEASE_CLAUSE_RULE',0x3e2a920),0x4e7e138:('PLAYER_HAS_PROPOSED_ASKING_PRICE_WHICH_REFLECTS_RELEASE_CLAUSE_RULE',0x3e2ab20),0x4e7d3e8:('PLAYER_AGENT_DEMANDS_EFFECTED_BY_PREVIOUS_ENQUEIRES_RULE',0x3e28f70),0x4e73bb8:('CLUB_ALLOW_TRANSFER_BUDGET_RULE',0x3e10df0),0x4e72628:('CLUB_SQUAD_NEEDS_STRENGTHENING_RULE',0x3e0e590)}
        types={}
        for vt,(name,fn) in vtables.items():
            col=q(vt-8)-base;_,_,_,td,_,self_rva=struct.unpack('<6I',read(col,24));raw=read(td+16,160).split(b'\0')[0].decode();actual=q(vt+8)-base
            check('RTTI '+name,self_rva==col and raw=='.?AV'+name+'@@' and actual==fn);types[name]=dict(descriptor=hex(td),locator=hex(col),vtable=hex(vt),function=hex(actual))
        mask_calls=[];edx=None
        for i in md.disasm(read(0x2541814,0x2541a05-0x2541814),0x2541814):
            if i.mnemonic=='mov' and i.op_str.startswith('edx, '):edx=int(i.op_str[5:],0)
            if i.mnemonic=='call' and i.op_str=='0x2541c30':mask_calls.append(edx)
        check('squad helper mask arguments',mask_calls==[1]+[1<<i for i in range(2,15)])
        check('float multiplier bytes',read(0x4c5d400,4)==bytes.fromhex('cdcc8c3f'))
        check('manager dispatch slot',q(0x4dff338+24)-base==0xdbb790)
        return dict(grade=STATIC,instructions=evidence,rtti=types,squad_masks=mask_calls)


def independent(path):
    manifest=json.loads((path/'players_sample.json').read_bytes());data=(path/'players_sample.bin').read_bytes();res={};base=int(json.loads((path/'meta.json').read_bytes())['module_base'],16)
    for r in manifest:
        off=r['bin_offset'];s=248 if r['vt_rva']=='0x50eaaf8' else 0
        def val(o,n):return int.from_bytes(data[off+o:off+o+n],'little')
        uid=val(0x294+s,4);team=val(0x130,8);cp=val(0x330+s,8);loan=val(0x338+s,8);value=int.from_bytes(data[off+564:off+568],'little',signed=True);wage=expiry=None
        if r.get('contract_bin_size')==200:
            cb=r['contract_bin_offset']; assert int.from_bytes(data[cb:cb+8],'little')==base+model.FULL
            wage=int.from_bytes(data[cb+32:cb+36],'little',signed=True);expiry=int.from_bytes(data[cb+72:cb+76],'little')
        res[uid]=(team,cp,loan,value,wage,expiry)
    return res


def verify():
    checks={}
    def check(name,condition):checks[name]=bool(condition)
    static=binary_evidence(check)
    snaps,intervals=model.run()
    check('release kind mask',model.RELEASE_KINDS=={i for i in range(32) if 0x88070001>>i&1}|{55,56,57})
    entries=[(23,16,0),(10,57,0),(1,2,0),(2,31,3)]
    check('release rule synthetic strict boundary', [model.asking_price_rule(a,entries) for a in (9,10,11)]==[2,2,1] and model.asking_price_rule(99,[(4,9,0)])==0)
    check('previous enquiry outcomes all bytes',all(model.previous_enquiries_state(x)==(2 if x&28 else 1) for x in range(256)))
    check('wage threshold branch and cap synthetic',model.clause_wage_threshold(101,1)==111 and model.clause_wage_threshold(101,0)==101 and model.clause_amount(1234,5)==6170 and model.clause_amount(100_000_000,6)==500_000_000)
    raw={n:independent(CAP/n) for n in snaps}
    with (OUT/'player_changes.csv').open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    columns=('team','contract','loan','value','wage','expiry');compared=0;errors=0
    for pair,rec in intervals.items():
        a,b=pair.split(' -> ');left,right=raw[a],raw[b];rs=[r for r in rows if r['from']==a and r['to']==b];uids={int(r['uid']) for r in rs};common=left.keys()&right.keys();required={u for u in common if left[u]!=right[u]}
        check(pair+' coverage',required<=uids and len(uids)==len(rs)==rec['rows'] and len(common)==rec['matched'])
        for r in rs:
            uid=int(r['uid'])
            for side,src in [('before',left),('after',right)]:
                for field,expected in zip(columns,src[uid]):
                    s=r[field+'_'+side];actual=int(s,0) if s else None
                    compared+=1;errors+=actual!=expected
        ext=rec.pop('extensions');pct=[z[2] for z in ext if z[2] is not None];days=[z[1] for z in ext if z[1] is not None];updates=[r for r in rs if r['wage_delta'] and int(r['wage_delta'])!=0];sample=[r for r in rs if r['candidate']=='same_team_extension_candidate'];residual=[int(r['wage_after'])-model.clause_wage_threshold(int(r['wage_before']),1) for r in sample];
        rec['extension_stats']={'candidates':len(ext),'positive_base_wage_n':len(pct),'pct_min_median_max':[min(pct),median(pct),max(pct)] if pct else None,'days_left_at_left_endpoint_min_median_max':[min(days),median(days),max(days)] if days else None,'up_flat_down':[sum(t[4]>t[3] for t in ext),sum(t[4]==t[3] for t in ext),sum(t[4]<t[3] for t in ext)],'old_wage_times_1_1_exact':residual.count(0),'old_wage_times_1_1_mae':sum(map(abs,residual))/len(residual) if residual else None};rec['paired_wage_changes']=len(updates)
        check(pair+' classification totals',sum(rec['classes'].values())==len(rs))
    check('all independently decoded CSV cells agree',compared>0 and errors==0)
    hooks=json.loads((CAP/'valuation_inline_hooks.json').read_bytes());check('hook file accounting',all(v['captured']==len(v['events']) and v['total_hits']>=v['captured'] for v in hooks.values()))
    fingerprints={n:{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((CAP/n).glob('*')) if p.is_file()} for n in snaps}
    result=dict(all_pass=all(checks.values()),scope='采样、差分、静态指令与局部模型；完整经济决策仍待验证',goal_complete=False,checks=checks,passed=sum(checks.values()),checks_total=len(checks),pass_rate=sum(checks.values())/len(checks),snapshots=snaps,intervals=intervals,csv_cells=dict(compared=compared,errors=errors,agreement=1-errors/compared),hook_counts={k:v['total_hits'] for k,v in hooks.items()},missing_named_milestones=[n for n in ('snap_t_jan','snap_t_feb','snap_t_apr') if n not in snaps],findings=[{'grade':LIVE,'finding':'逐人按对象内人物标识配对，变化量及分母见 intervals。'},{'grade':STATIC,'finding':'要价规则筛选条款并与通过条件的最小有符号金额比较。1.1f 用于工资写入后的条款阈值。'},{'grade':OPEN,'finding':'缺少逐笔成交价、报价响应、经纪人回合和招募目标决策标签。'}],native_bid_prediction_error=None,confirmed_transfer_fee_samples=0,static=static,input_sha256=fingerprints)
    dump(OUT/'verification.json',result);return result


if __name__=='__main__':
    try:
        result=verify()
    except Exception as exc:
        dump(OUT/'verification.json',dict(all_pass=False,error=repr(exc)));raise
    print(f"{result['passed']}/{result['checks_total']} checks passed. {result['csv_cells']}")
    for name,ok in result['checks'].items():
        if not ok:print('FAIL',name)
    sys.exit(0 if result['all_pass'] else 1)
