from bisect import bisect_right
from collections import Counter
import hashlib, json, struct, sys
import capstone, pefile
from capstone.x86 import X86_OP_MEM, X86_REG_RIP
from reimpl_me_combat import HERE, ROOT, CATALOG, raw_score, model_tables

def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def save(path, value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(value,encoding='utf-8');tmp.replace(path)

def run():
    dll=ROOT/'bin/game_plugin.dll'; h=sha(dll)
    if h!='4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee':raise ValueError('DLL hash mismatch')
    anchors={'球门几何候选':0x48bc3f0,'坐标扰动 A':0x477a8be,'坐标扰动 B':0x477a8d1,'坐标写回':0x477a9cb,'门将属性和比较':0x1dab001,'接球描述':0x7da3eb,'扑挡描述':0x7da1a5,'盘抢夹取候选':0x48667ca,'铲球 OI':0x489e427,'逼向弱脚':0x4970419,'射门结果名称':0x42fdcfa,'拦截统计':0x4bfbe6d,'旧 xG 候选键读取':0x348b31}
    evidence={};checks={}
    with pefile.PE(str(dll),fast_load=True) as pe:
        binary=dict(path='bin/game_plugin.dll',bytes=dll.stat().st_size,sha256=h,image_base=hex(pe.OPTIONAL_HEADER.ImageBase))
        dd=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]; spans=sorted((a,b) for a,b,u in struct.iter_unpack('<III',pe.get_data(dd.VirtualAddress,dd.Size)) if 0<a<b); starts=[a for a,b in spans]
        dec=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);dec.detail=True
        for name,addr in anchors.items():
            a,b=spans[bisect_right(starts,addr)-1]; rows=[]
            if a<=addr<b:
                for ins in dec.disasm(pe.get_data(a,b-a),a):
                    if ins.address>addr+64:break
                    if ins.address<addr-16:continue
                    r=dict(rva=ins.address,raw=bytes(ins.bytes).hex(),asm=ins.mnemonic+' '+ins.op_str)
                    for op in ins.operands:
                        if op.type==X86_OP_MEM and op.mem.base==X86_REG_RIP:
                            t=ins.address+ins.size+op.mem.disp;r['target']=t
                            if 0x4c40000<=t<0x57e0000:
                                buf=pe.get_data(t,96);r['target_bytes']=buf[:8].hex();label=buf.split(bytes(1))[0]
                                if len(label)>=4 and all(32<=v<127 for v in label): r['label']=label.decode()
                                if ins.mnemonic=='divss':r['divisor']=struct.unpack('<f',buf[:4])[0]
                    rows.append(r)
            evidence[name]=dict(anchor=addr,span=[a,b],aligned=any(r['rva']==addr for r in rows),rows=rows)
        checks['baseline']=binary['bytes']==406938072 and binary['image_base']=='0x180000000'
        checks['instruction_bytes']=all(pe.get_data(r['rva'],len(r['raw'])//2).hex()==r['raw'] for e in evidence.values() for r in e['rows'])
        checks['coordinate_store']=any(r['rva']==0x477a9cb and '[r15 + 0x44]' in r['asm'] for r in evidence['坐标写回']['rows'])
    catalog=json.loads(CATALOG.read_bytes());tables=model_tables();latest=catalog['latest_version'];models={k[1]:w for k,w in tables.items() if k[0]==latest};hist=Counter()
    for w in tables.values():
        features=dict.fromkeys(set(w)-{'intercept'},0)
        for k in [None,*features]:
            x=features.copy()
            if k is not None:x[k]=1
            hist[abs(raw_score(w,x)-w['intercept']-(w[k] if k is not None else 0))]+=1
    checks.update(python_314=sys.version_info[:2]==(3,14),model_inventory=len(tables)==187 and len(models)==11,raw_basis=sum(hist.values())>187 and set(hist)=={0})
    capture={}
    for key in ('breakpoint_traces_live','live_breakpoints_passb','rip_active_vs_idle_diff','rip_gentle_active'):
        p=ROOT/'captures/wave2_dynamic'/(key+'.json');capture[key]=dict(sha256=sha(p),data=json.loads(p.read_bytes()))
    out=HERE/'out';out.mkdir(exist_ok=True);ep=out/'evidence.json';save(ep,json.dumps(dict(sites=evidence,captures=capture,catalog_sha256=sha(CATALOG),latest_models=models),ensure_ascii=False,indent=2));checks['evidence_readback']=len(json.loads(ep.read_bytes())['sites'])==len(anchors)
    report=['# W5-03　FM27 射门、门将、传球与盘抢','','## 结论与基线','','[待进一步动态验证] 已读取 11 类射门模型的数值字段并核对比赛引擎局部指令。四类动作均缺少从场上输入、候选选择到同回合原生输出的完整证据。','',f'[L3-静态反汇编确认] FM27 game_plugin.dll，ImageBase `{binary["image_base"]}`，{binary["bytes"]:,} B，SHA-256 `{h}`。全文地址均为 RVA。以异常目录的区间起点解码，并回读机器码与 RIP 目标。核心区锚点及辅助业务区锚点如下。','','## 射门与 xG','','[待进一步动态验证] 镜像资源记录 17 个版本各 11 类模型。下表列出 '+latest+' 的原始整数。表源 SHA-256 `'+sha(CATALOG)+'`。运行时版本选择、单位、缩放及概率链接仍待确定。','','|射门类型|数值字段|','|---|---|']
    for kind,w in sorted(models.items()):report.append('|'+kind+'|'+'，'.join(f'`{k}={v}`' for k,v in w.items())+'|')
    report+=['','[待进一步动态验证] `raw_score(w,x) = intercept + Σ wᵢxᵢ` 仅计算镜像已解码字段的原始线性分量。头球、凌空、普通、遮挡及空门有独立资源行。远射、单刀调度，以及 Finishing、Long Shots、Composure、Technique、Balance、Decisions、弱脚、朝向、压迫距离对力度和精度的权重未确认。','','## 指令与原始字节','']
    for name,e in evidence.items():
        addr=e['anchor'];a,b=e['span'];report.extend(['### '+name,''])
        if not e['aligned']:report.extend([f'[待进一步动态验证] `{addr:#x}` 未获得展开入口连续解码的指令边界。','']);continue
        report.extend([f'[L3-静态反汇编确认] 锚点 `{addr:#x}`，展开区间 `[{a:#x}, {b:#x})`。','','```asm'])
        for r in e['rows']:
            if addr-10<=r['rva']<=addr+26: report.append(f'{r["rva"]:#010x}  {r["raw"]:24} {r["asm"]}'+(f' -> {r["target"]:#x}' if 'target' in r else '')+(' '+r['label'] if 'label' in r else '')+(f' f32={r["divisor"]}' if 'divisor' in r else ''))
        report+=['```','']
    report+=['## 动作语义与未闭合项','','[L3-静态反汇编确认] 门将属性和、接球和扑挡描述分别定位如上。W3-A3 记录 Aerial Reach、Command of Area、Handling、One On Ones、Reflexes 等属性的累加路径。[待进一步动态验证] 实际球员身高 `+0x22E` 尚未映射至场上扑救半径。缺 Positioning、Agility、出击时刻、触球、扑出、脱手、没收、目送的同次观测。','','[待进一步动态验证] 短传、直塞、长传、传中缺少候选队友评分、拦截线及期望和实际落点。坐标写回无法单独确定 Passing、Vision、Technique、Flair、Crossing、Decisions 的误差权重。','','[L3-静态反汇编确认] 盘抢夹取候选、OI 铲球与拦截统计见上。[待进一步动态验证] 双方 Dribbling、Agility、Acceleration、Pace、Flair 与 Tackling、Marking、Positioning、Anticipation、Strength 的共同消费者，以及球权、犯规和红黄牌分支尚未确认。','','## 量化验证与纠偏','',f'[待进一步动态验证] 原始整数零向量与单位向量共 {sum(hist.values())} 例，绝对误差频数 {dict(hist)}。本轨用于验证的逐球原生配对为 0，比赛动作误差分布无定义。两份断点和两份 RIP 文件的指纹与记录见 out/evidence.json。','','[已证伪旧结论] 真值表 F 段确认，22 个 RIP 各 67 次是采集轮次伪影，不能据此推断场上动作频率。[待进一步动态验证] 旧 xG 键读取及门将属性和比较缺少到原生概率和扑救写回的链。W3-A2/A3/A5 的 OI、定位球、动量及 W4-08 的 24 Hz、米制常量提供背景，动作权重仍需逐事件证据。','','## 复现','','在本轨目录执行。验证器从 DLL、模型镜像和快照重建报告与结果。','','```powershell','py -3.14 -B reimpl_me_combat.py','py -3.14 -B verify_w5_03.py','```','']
    rp=HERE/'REPORT.md';save(rp,chr(10).join(report));checks['report_readback']=rp.stat().st_size>1000 and rp.read_text(encoding='utf-8').startswith('# W5-03')
    ok=all(checks.values());res=dict(all_pass=ok,artifact_verification_pass=ok,exact_engine_closed=False,samples=dict(aligned_anchors=sum(e['aligned'] for e in evidence.values()),basis_cases=sum(hist.values()),absolute_error_histogram=dict(hist),paired_native_actions=0,native_error_distribution=None),checks=checks,scope=dict(verified='static local instructions and mirrored xG integer fields',open=['native shot and xG','goalkeeper outcome','pass decision and error','dribble, tackle, foul and cards']),binary=binary,report_sha256=sha(rp));vp=HERE/'verification.json';save(vp,json.dumps(res,ensure_ascii=False,indent=2));assert json.loads(vp.read_bytes())['report_sha256']==sha(rp);print('checks',checks);return int(not ok)

if __name__=='__main__':raise SystemExit(run())
