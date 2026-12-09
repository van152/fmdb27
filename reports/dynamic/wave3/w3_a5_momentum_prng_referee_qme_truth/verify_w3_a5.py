"""Build 26797085 offline, read-only evidence extraction. All addresses are RVAs."""
from bisect import bisect_right
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

import capstone as cs
import numpy as np
import pefile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
TRACKS = ROOT / 'legacy_mirror/fm27game/tracks'
CAP = ROOT / 'captures/wave2_dynamic'
DLL = ROOT / 'bin/game_plugin.dll'
MULT = 0x5851F42D4C957F2D
X = cs.x86

def load(path):
    return json.loads(path.read_bytes())

def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def row(i):
    return [hex(i.address), i.bytes.hex(), i.mnemonic, i.op_str]

class Binary:
    def __init__(self):
        self.pe = pefile.PE(str(DLL), fast_load=True)
        self.read = self.pe.get_data
        dd = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.fns = sorted(struct.iter_unpack('<III', self.read(dd.VirtualAddress, dd.Size)))
        self.starts = [f[0] for f in self.fns]
        self.md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)
        self.md.detail = True
        self.main = self.pe.sections[0]
        self.code = self.main.get_data()
        self.base = self.main.VirtualAddress
        self.arr = np.frombuffer(self.code, dtype=np.uint8)

    def bounds(self, rva):
        idx = bisect_right(self.starts, rva) - 1
        if idx >= 0:
            a, b, _ = self.fns[idx]
            if rva < b:
                return a, b

    @lru_cache(maxsize=64)
    def fn(self, rva):
        a,b = self.bounds(rva)
        return list(self.md.disasm(self.read(a,b-a), a))

    def at(self, r):
        return next(self.md.disasm(self.read(r,15),r,1))

    def refs(self,r):
        refs=[]
        for i in self.fn(r):
            if any(o.type==X.X86_OP_MEM and o.mem.base==X.X86_REG_RIP for o in i.operands):
                dest = i.address+i.size+i.disp
                raw=self.read(dest,96).split(b'\0')[0] if 0<dest<self.pe.OPTIONAL_HEADER.SizeOfImage else b''
                label=raw.decode('ascii') if raw and all(32<=c<127 for c in raw) else None
                refs.append((i,dest,label))
        return refs

    @lru_cache(maxsize=4)
    def candidates(self, opcode):
        ix=np.flatnonzero(self.arr[:-5]==opcode)
        disp=np.ndarray((len(self.code)-3,),dtype='<i4',buffer=self.code,strides=(1,))
        return ix+self.base, ix+self.base+5+disp[ix+1]

    def callers(self,target):
        sites=[]
        for op in (0xe8,0xe9):
            ix,dest=self.candidates(op)
            for r in ix[dest==target]:
                r=int(r); span=self.bounds(r)
                if span and any(i.address==r for i in self.fn(span[0])):
                    sites.append((span[0],r,self.at(r).mnemonic))
        return sorted(sites)

    def rip_xrefs(self,target):
        # Common x64 RIP-relative LEA/MOV with a terminal disp32.
        ix=np.flatnonzero((self.arr[:-4]&0xc7)==5)
        disp=np.ndarray((len(self.code)-3,),dtype='<i4',buffer=self.code,strides=(1,))
        ends=ix+self.base+5
        hits=[]
        for end in ends[ends+disp[ix+1]==target]:
            span=self.bounds(int(end)-1)
            if span:
                hits.extend((span[0],i.address) for i,t,_ in self.refs(span[0]) if t==target and i.address+i.size==end)
        return sorted(set(hits))


def run():
    b = Binary()
    checks = {}
    def check(name, condition):
        checks[name] = bool(condition)
        if not condition:
            raise ValueError(name)

    digest = sha256(b.pe.__data__).hexdigest()
    check('指定 DLL SHA256', digest == '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee')
    base = b.pe.OPTIONAL_HEADER.ImageBase
    audit = {'build': 26797085, 'imagebase': hex(base), 'dll_sha256': digest, '地址单位': 'RVA', '指令列': ['RVA','原始字节','助记符','操作数'], '来源': {}}
    def source(path):
        audit['来源'][path.relative_to(ROOT).as_posix()] = sha256(path.read_bytes()).hexdigest()
        return path
    def catalog(pattern):
        return load(source(next(TRACKS.glob(pattern))))
    def capture(name):
        return load(source(CAP / name))
    def ins_range(a,z):
        return [row(i) for i in b.fn(a) if a <= i.address <= z]
    def refs(fn):
        return [{'指令':row(i),'目标':hex(t),'文本':s} for i,t,s in b.refs(fn) if s and len(s)>3]
    def vtable(v,slot):
        col = int.from_bytes(b.read(v-8,8),'little')-base
        sig,_,_,td,_,self_rva = struct.unpack('<6I',b.read(col,24))
        check('RTTI COL '+hex(v), sig==1 and self_rva==col)
        return {'vtable':hex(v),'COL':hex(col),'TD':hex(td),'类':b.read(td+16,180).split(b'\0')[0].decode(),'槽':slot,'函数':hex(int.from_bytes(b.read(v+8*slot,8),'little')-base)}
    def edges(pairs):
        out=[]
        for site,target in pairs:
            i=b.at(site)
            check('调用边 '+hex(site),i.mnemonic=='call' and i.operands[0].type==X.X86_OP_IMM and i.operands[0].imm==target and any(q.address==site for q in b.fn(site)))
            out.append({'从':hex(b.bounds(site)[0]),'指令':row(i),'至':hex(target)})
        return out
    def window_refs(fn,target):
        return [row(i) for i,t,_ in b.refs(fn) if t==target]
    def scalar(site,fmt):
        i=b.at(site)
        check('常量 RIP 寻址 '+hex(site), any(op.type==X.X86_OP_MEM and op.mem.base==X.X86_REG_RIP for op in i.operands))
        t=i.address+i.size+i.disp
        data=b.read(t,struct.calcsize(fmt))
        return {'指令':row(i),'目标':hex(t),'字节':data.hex(),'值':list(struct.unpack(fmt,data))}

    ui=vtable(0x4c60f08,3)
    check('UI 类型与槽',ui['类']=='.?AVDB_SUMMARY_NATION_UI_HANDLER@game_plugin@@' and ui['函数']=='0x34b0e0')
    mom=vtable(0x4f81d88,0)
    check('动量管理器',mom['类']=='.?AVMATCH_MOMENTUM_MANAGER@simatch@@')
    audit['旧动量入口']={'等级':'[已证伪旧结论]','RTTI':ui,'直接调用者扫描':b.callers(0x34b0e0),'扫描范围':'主代码节 E8/E9 rel32，要求异常表函数内线性解码边界；不覆盖虚调用','虚表引用':[[hex(a),hex(s)] for a,s in b.rip_xrefs(0x4c60f08)],'模板':refs(0x34b0e0),'共享根引用':window_refs(0x34b0e0,0x586b5b8),'下游':edges([(0x34b6c7,0x34e360),(0x34e3c0,0x34e440),(0x34e477,0x1a2400),(0x1a242a,0xfab60)])}
    moment_edges=edges([(0x4bf962f,0x4bf9650),(0x4bf9671,0x120ac0),(0x121047,0x127410),(0x6ef258,0x338160),(0x3382fc,0x2697400),(0x41c516,0x2697400),(0xf99901,0x2697400),(0x2697764,0x2696790)])
    coeff=scalar(0x269757c,'<f')
    check('动量归一化常量',coeff['值']==[-1.0])
    keys=refs(0x4c26000)
    check('权重键绑定',{'momentum_weightings_data','MOMENTUM','HORIZONTAL_THIRDS','VERTICAL_ZONES','CBE_EVENT_TYPE'} <= {s['文本'] for s in keys})
    legacy_m=catalog('t28_simatch*/out/*catalog.json')['tables']['momentum_weightings_data']
    audit['动量']={'等级':'[L3-静态反汇编确认]','RTTI':mom,'键注册':keys,'键写入和读取':{hex(t):[[hex(a),hex(s)] for a,s in b.rip_xrefs(t)] for t in range(0x5888da8,0x5888dd1,8)},'管理器全局':{'RVA':'0x586ca08','存入':row(b.at(0x4bf9634)),'引用':[[hex(a),hex(s)] for a,s in b.rip_xrefs(0x586ca08)]},'调用':moment_edges,'八字节行':ins_range(0x1210d0,0x121101)+ins_range(0x1212f5,0x121306),'方向与分区':ins_range(0x26978ec,0x269799e),'查表':ins_range(0x26979b8,0x26979e9)+ins_range(0x26979f0,0x2697a28),'双方求和':ins_range(0x26978c0,0x26978de),'归一化':ins_range(0x2697a32,0x2697a64),'常量':coeff,'输出':ins_range(0x26975d0,0x26975e6),'已恢复':'A 为事件 +0x28 等于零的权重和，B 为非零的权重和。A+B 为零时输出 0，否则 f32(2*A/(A+B)-1)，每条输出为 f32 加 i32。','表目录事件数':legacy_m['event_type_distribution'],'表目录示例':legacy_m['representative_values'],'反馈到射门或属性':None}
    # Code windows are decoded from the containing exception-table function, including branch targets.
    needle=MULT.to_bytes(8,'little')
    raw_count=b.pe.__data__[:].count(needle)
    check('乘数全文件/主代码节原始计数', (raw_count,b.code.count(needle))==(3630,3588))
    audit['PRNG']={'等级':'[L3-静态反汇编确认]','乘数':hex(MULT),'原始字节全文件':raw_count,'原始字节主代码节':b.code.count(needle),'newgen 调用':edges([(0x3154986,0x3156e40)]),'TLS 取样':ins_range(0x31571e6,0x315726a),'比赛区状态指针参数':row(b.at(0x4779851)),'比赛区取样':ins_range(0x477a860,0x477a8d1),'binned 种子混合':ins_range(0x4575fbd,0x457600e),'流独立性':None,'每场及每日 seed':None}
    q=catalog('t28_qme_quick_match_engine_decomp/out/*catalog.json'); dist=q['qme_distribution']['distributions']; stats=q['qme_stat_relevant_attribute']['stats']; kinds=Counter(x['distribution_type'] for x in dist)
    sample=sorted((r for r in dist if r.get('position')=='midfielder_centre' and r['stat_type']=='passes_attempted' and r['attribute_window'][0]<=12<r['attribute_window'][1]),key=lambda x:x['ability_window'])
    bad=[i for i,r in enumerate(dist) if not r.get('position') or (isinstance(r['mean'],list) and any(not isinstance(v,(int,float)) for v in r['mean']))]
    check('解码目录逐行重计',len(dist)==3410 and len(stats)==22 and len(sample)==3 and sum(kinds.values())==3410 and len(bad)==8)
    tables=[vtable(v,1) for v in (0x52a4078,0x52a40b8,0x52a4098,0x50e1318)]
    check('四种分布槽',[v['函数'] for v in tables]==['0x4575b40','0x45760c0','0x4575fa0','0x4575b30'])
    constants=[scalar(s,f) for s,f in [(0x455f552,'<f'),(0x455f3b9,'<f'),(0x4575bdf,'<d'),(0x457600e,'<f')]]
    check('边界/缩放常量',[x['值'][0] for x in constants]==[20,90,12,10000])
    check('属性整数折算穷举',all(max(1,min(20,int((n+2)/5)))==max(1,min(20,((n*0x6667+0xccce)>>17)+int(n*0x6667+0xccce<0))) for n in range(-128,128)))
    audit['QME']={'等级':'[L3-静态反汇编确认]','管理器':vtable(0x50e0fc0,0),'分布槽':tables,'调用边':edges([(0xe09b9d,0x39f5f20),(0x39fb3f4,0x45552a0),(0x39fb3ff,0x45552a0),(0x4555339,0x455b9d0),(0x455bdca,0x455f450),(0x455be48,0x455f330),(0x455f394,0x455f450),(0x455f4ae,0x3adf230),(0x4bf969f,0x4bfb570),(0x4bfbfd5,0x124f70),(0x457617d,0x4566110),(0x456619d,0x37ceaa0)]),'构造Poisson':ins_range(0x12662e,0x126639),'逐对象':ins_range(0x4555310,0x4555339),'查表':ins_range(0x455f473,0x455f4c3)+ins_range(0x455f4da,0x455f5cc)+ins_range(0x455f5e0,0x455f63f),'虚调与缩放':ins_range(0x455f394,0x455f3f2)+ins_range(0x455bdca,0x455bdf1),'常量':constants,'Poisson分支':ins_range(0x4575bda,0x4575bfd),'Normal':ins_range(0x457610a,0x457617d),'MT temper':[row(i) for i in b.fn(0x37ceaa0) if any(k in i.op_str for k in ('0x9908b0df','0x9d2c5680','0xefc60000','0x270'))],'Zero':[row(b.at(0x4575b30)),row(b.at(0x4575b32))],'旧目录逐行复算':{'分布':kinds,'CA窗口':sorted(set(tuple(x['ability_window']) for x in dist)),'统计名':sorted(set(x['stat_type'] for x in dist)),'相关属性':stats,'异常行序号从0起':bad,'中场传球_相关属性均值12':sample,'高档减低档表均值':sample[-1]['mean']-sample[0]['mean']}}
    audit['环境与裁判']={'字段引用':refs(0x380dea0),'规则键':b.read(0x50fe5aa-18,80).split(b'\0')[0].decode(),'裁判VT':vtable(0x508d958,3),'裁判属性读取':ins_range(0x3195a2a,0x3195a68),'体能属性标签':[r for r in refs(0x35e12c0) if r['文本'] in ('Natural Fitness','Stamina')],'稳定性字段':row(b.at(0x2550e0f))}
    rip=capture('rip_active_vs_idle_diff.json'); gentle=capture('rip_gentle_active.json'); suite=capture('SUITE_DONE.json'); active=rip['active']; idle=rip['idle']
    idle_map={x['rva']:x['hits'] for x in idle['top']}
    expected={x['rva']:x['hits'] for x in active['top'] if x['hits']-idle_map.get(x['rva'],0)*active['seconds']/idle['seconds']>2}
    check('热地址原始直方图复算',expected=={h['rva']:h['active_hits'] for h in rip['active_only_hot_rvas']} and sum(x['hits'] for x in active['top'])==active['in_gp_hits'])
    hits=[]
    for h in rip['active_only_hot_rvas']:
        r=int(h['rva'],16); span=b.bounds(r); sec=b.pe.get_section_by_rva(r)
        hit=dict(h,区间内=0x4700000<=r<0x4980000,节=sec.Name.rstrip(b'\0').decode(),异常表边界=list(map(hex,span)) if span else None)
        if span:
            seq=b.fn(span[0]); hit['指令']=next((row(i) for i in seq if i.address==r),None)
            hit['函数内乘数RVA']=[hex(i.address) for i in seq if i.mnemonic=='movabs' and hex(MULT) in i.op_str]
        hits.append(hit)
    check('动态乘法落点',next(h for h in hits if h['rva']=='0x477a89c')['指令'][2:] == ['imul','r15, rcx'])
    check('22处仅19处在指定区间',len(hits)==22 and sum(h['区间内'] for h in hits)==19)
    source(ROOT/'scripts/wave2_live_debug_suite.py')
    audit['RIP']={'等级':'[L4-真机动态实锤]','单位':'日期推进时全线程 RIP 采样命中；无 fixture/mode/退役指令或独立随机数计数','active':{k:v for k,v in active.items() if k!='top'},'idle':idle,'热地址':hits,'gentle':gentle,'gentle与热地址交集':sorted(set(expected)&{x['rva'] for x in gentle['top']}),'阶段结束':suite['stages']['E2_E3_perturb_advance_rip']['err'],'pid':suite['pid']}
    touched={r['ptr'] for r in capture('perturbations_clean_results.json')}
    snaps={}
    for name in ('t0','t1','t30'):
        p='clean_snap_'+name+'/'; meta=capture(p+'meta.json'); records=capture(p+'players_sample.json'); data=source(CAP/(p+'players_sample.bin')).read_bytes(); index={r['ptr']:r for r in records}
        check('快照指针唯一 '+name,len(index)==len(records)==meta['players_sampled'])
        snaps[name]=(meta,index,data)
    s0=snaps['t0']; summaries={}
    for name in ('t1','t30'):
        meta,index,data=snaps[name]; counts=Counter()
        for ptr,old in s0[1].items():
            if ptr not in index or old['shift'] or (name=='t1' and ptr in touched):
                continue
            new=index[ptr]; a=old['bin_offset']; z=new['bin_offset']; before=s0[2][a:a+0x3c8]; after=data[z:z+0x3c8]; counts['匹配']+=1; counts['有字节变化']+=before!=after
            ca0=struct.unpack_from('<H',before,0x264)[0]; ca1=struct.unpack_from('<H',after,0x264)[0]
            counts['CA升']+=ca1>ca0; counts['CA降']+=ca1<ca0; counts['属性块变化']+=before[0x15f:0x195]!=after[0x15f:0x195]
        ref=capture('clean_7day_players_diff.json' if name=='t1' else 'clean_30day_players_diff.json'); key='matched_unperturbed_shift0_players' if name=='t1' else 'matched_shift0_players'
        check('快照指针对齐复算 '+name,counts['匹配']==ref[key] and (name!='t1' or counts['有字节变化']==ref['mutated_players']))
        summaries[name]={'日期':meta['current_date_str'],'起点':s0[0]['current_date_str'],'天数':(meta['current_date_raw']&511)-(s0[0]['current_date_raw']&511),'计数':counts,'含干预指针':name=='t30','去重UID数':len({r['uid'] for r in index.values()})}
    audit['快照']=summaries
    audit['裁决']={'隐藏分支':'[待后续定向Hook] 未找到连胜计数、人类控制、修改对手有效属性或强制比分的因果链。','动量反馈':'已确认事件日志到双方加权时间序列。回流到赛果未闭合。','引擎差值':{k:None for k in ['主场','战术','CA','体能','伤病','黄牌','红牌']},'差值口径':'缺失同场双模式配对与事件/状态写入，null 表示不可识别。','其他机制':'体能、自满、紧张、AI 心态转换及 RNG 流独立性对赛果的贡献均未识别。'}
    for pat in ['t28_qme_quick_match_engine_decomp','t32_qme_vs_full_me_delta','t29_weather_pitch_home_advantage_travel','t36_deep_scripting_momentum_and_rng_truth']:
        source(TRACKS/pat/'out/REPORT.md')
    audit['QME']['入口名称引用']=refs(0xe099d0)
    audit['QME']['双方对象调用']=ins_range(0x39fb3dc,0x39fb411)
    audit['QME']['复合键检索']=ins_range(0x4c2c70d,0x4c2c748)
    audit['动量']['时间窗与事件筛选']=ins_range(0x2697779,0x26977aa)
    audit['旧动量入口']['UI对象写虚表']=ins_range(0x39a68c,0x39a6b1)
    audit['环境与裁判']['主场文本']=b.read(0x51cceee,80).split(b'\0')[0].decode()
    check('快速比赛入口名称',any(r['文本']=='QUICK_MATCH_SETUP_HELPER' for r in audit['QME']['入口名称引用']))
    check('主场规则键原文',audit['环境与裁判']['规则键']=='away_team_can_buy_home_advantage')
    check('完整主场文本',audit['环境与裁判']['主场文本']=="Even with home advantage we'll struggle!")
    check('权重目录合计',sum(legacy_m['event_type_distribution'].values())==48)
    check('动量分组与零分母',b.at(0x26978c0).op_str=='r15d, dword ptr [rbx + 4]' and b.at(0x26978d9).op_str=='edi, ecx' and b.at(0x26978db).op_str=='edx, r15d' and b.at(0x2697a34).op_str=='0x2697a60' and b.at(0x2697a4b).mnemonic=='divss')
    check('TLS 状态回写',b.at(0x3157245).mnemonic=='imul' and b.at(0x3157249).op_str=='rdx, qword ptr [rax + 0x860]' and b.at(0x3157250).op_str=='qword ptr [rax + 0x858], rdx')
    check('显式状态参数与回写',b.at(0x4779851).op_str=='qword ptr [rsp + 0x80], r9' and b.at(0x477a8ce).op_str=='qword ptr [rcx], r15')
    name='momentum_prng_qme_audit.json'
    if '--check' in sys.argv:
        check('审计文件逐字段复算一致',load(OUT/name)==json.loads(json.dumps(audit)))
    else:
        dump(name,audit)
    result={'status':'PASS','scope':'本地 DLL、历史目录及抓包复核；不认证未识别的比赛因果关系','checks':checks,'passed':sum(checks.values()),'dll_sha256':digest,'audit_sha256':sha256((OUT/name).read_bytes()).hexdigest(),'verify_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),'capstone':cs.__version__}
    dump('verification.json',result)
    print('PASS',len(checks),result['audit_sha256'])


if __name__=='__main__':
    try:
        run()
    except Exception as exc:
        dump('verification.json',{'status':'FAIL','error':str(exc)})
        raise
