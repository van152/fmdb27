from pathlib import Path
from collections import Counter, defaultdict
from bisect import bisect_right
import capstone, hashlib, json, re, struct, sys
import pefile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / 'out'
ME = (0x4700000, 0x49b0000)
L4 = '[L4-真机动态实锤]'
L3 = '[L3-静态反汇编确认]'
OPEN = '[待进一步动态验证]'
FALSE = '[已证伪旧结论]'
SHA = '4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee'

def hx(n):
    return f'0x{n:X}'

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def save(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(data if isinstance(data,str) else json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    tmp.replace(path)

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def flag(idx):
    return 0 if idx==255 else 1 << (idx & 63)

def unlearn(mask, idx):
    return 1 + int(bool(mask & flag(idx)))

def learn(mask, idx, rules, tail):
    f = flag(idx)
    if mask & f:
        return 1
    for a,b in rules:
        if (a & mask == a and b & f == b) or (a & f == a and b & mask == b):
            return 1
    return 2-int((tail & 65535)==0xfc18)

def snapshot():
    rawdir = ROOT/'captures/wave1/live_snapshot'
    corpus = load(ROOT/'captures/wave1/players_corpus_all.json')['players']
    raw = (rawdir/'players_sample.bin').read_bytes()
    meta = load(rawdir/'players_sample.json')
    def key(r): return int(r['ptr'],16),r['idx']
    index = {key(r):r for r in meta}
    assert len(index)==len(meta)==len(corpus)==len({key(r) for r in corpus})
    offsets=set(range(0x3c8-7)); diff=Counter(); masks=[]
    for row in corpus:
        info=index[key(row)]; pos=info['bin_offset']; target=int(row['ppm_mask'],16)
        assert info['bin_size']>=0x3c8 and pos+info['bin_size']<=len(raw)
        value=struct.unpack_from('<Q',raw,pos+0x348)[0]
        offsets={o for o in offsets if struct.unpack_from('<Q',raw,pos+o)[0]==target}
        diff[(value^target).bit_count()]+=1; masks.append(value)
    counts=[sum(m>>b&1 for m in masks) for b in range(64)]
    baseline=load(ROOT/'wave1/w1_07_ppm_64_consumers/ppm_64_consumers_and_matrix.json')['summary']['bit_counts']
    return masks, counts, {'offset_candidates':[hx(o) for o in sorted(offsets)],'player_records':len(masks),'nonzero':sum(map(bool,masks)),'xor_popcount_histogram':dict(diff),'marginal_absolute_error_histogram':dict(Counter(abs(a-b) for a,b in zip(baseline,counts,strict=True))),'pair_12_13':sum(m&0x3000==0x3000 for m in masks),'action_labeled_observations':0,'match_effect_error_distribution':None}

def gate_data(p,md,masks):
    ins={}; rtti={}; base=p.OPTIONAL_HEADER.ImageBase
    for name,start,end,vt in [('learn',0x3e2c270,0x3e2c38b,0x4e74d48),('unlearn',0x3e2c390,0x3e2c444,0x4e74e18)]:
        ins[name]=[{'rva':hx(i.address),'bytes':bytes(i.bytes).hex(' '),'asm':(i.mnemonic+' '+i.op_str).strip()} for i in md.disasm(p.get_data(start,end-start),start)]
        col=struct.unpack('<Q',p.get_data(vt-8,8))[0]-base
        desc=struct.unpack('<I',p.get_data(col+12,4))[0]
        slot=struct.unpack('<Q',p.get_data(vt+8,8))[0]-base
        rtti[name]={'vtable':hx(vt),'descriptor':hx(desc),'class':p.get_data(desc+16,160).split(b'\0')[0].decode('ascii'),'slot_1':hx(slot)}
    cursor=0x3e2c31e+struct.unpack('<i',p.get_data(0x3e2c31a,4))[0]
    assert cursor==0x4f1bd50
    rules=[]; records=[]; a=1
    while a and len(rules)<256:
        b,nxt=struct.unpack('<QQ',p.get_data(cursor,16)); rules.append((a,b))
        records.append({'cursor_rva':hx(cursor),'a':hx(a),'b':hx(b),'next_a':hx(nxt),'both_subsets_present':sum(m&a==a and m&b==b for m in masks)})
        a=nxt; cursor+=16
    assert not a
    return rules,{'instructions':ins,'rtti':rtti,'rules':records,'level':L3}

def scan(p,md):
    x=p.sections[0]; origin=x.VirtualAddress; code=x.get_data(); d=p.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    funcs=sorted(set((a,b) for a,b,_ in struct.iter_unpack('<III',p.get_data(d.VirtualAddress,d.Size)) if origin<=a<b<=origin+x.Misc_VirtualSize))
    field=re.compile(r'\+ 0x(34[89a-f])\]'); encoded=re.compile(rb'[\x48-\x4f]\x03\x00\x00'); stack=re.compile(r'\b(?:rsp|rbp)\b')
    counts=Counter(); forms=Counter(); bybit=defaultdict(list); intervals=[]; short=[]; regional=Counter()
    out=OUT/'candidates.jsonl'; temp=out.with_suffix('.tmp')
    with temp.open('w',encoding='utf-8') as f:
        for a,b in funcs:
            me=a<ME[1] and b>ME[0]; buf=code[a-origin:b-origin]
            if a<=0x499c4f5<b: continue
            if not me and not encoded.search(buf) and a not in (0x1659fa0,0x3e2c270,0x3e2c390): continue
            zone='ME' if me else 'outside'; counts[zone+'_runtime_ranges']+=1
            seq=list(md.disasm_lite(buf,a)); end=seq[-1][0]+seq[-1][1] if seq else a
            counts[zone+'_instructions']+=len(seq)
            if end<b: short.append([hx(a),hx(end),hx(b)])
            if me and min(end,ME[1])>max(a,ME[0]): intervals.append((max(a,ME[0]),min(end,ME[1])))
            for k,(addr,size,op,args) in enumerate(seq):
                inside=ME[0]<=addr<ME[1]; hit=field.search(args) if not stack.search(args) else None
                if not inside and not hit: continue
                parts=args.rsplit(', ',1); n=None
                if len(parts)==2:
                    try: n=int(parts[-1],0)
                    except ValueError: pass
                typ=None
                if hit: typ='field_displacement_'+op
                elif op in ('bt','bts','btr','btc'): typ=op
                elif op=='test': typ='test_imm' if n is not None else 'test_reg_or_mem'
                elif op=='and' and n and n>0 and n.bit_count()==1: typ='and_onehot'
                elif op in ('shr','sar') and any(o=='and' and ar==parts[0]+', 1' for _,_,o,ar in seq[k+1:k+5]): typ='shift_and1_window'
                if not typ: continue
                loc='ME' if inside else 'outside'; forms[loc+'/'+typ]+=1
                row={'rva':hx(addr),'runtime_begin':hx(a),'zone':loc,'form':typ,'asm':op+' '+args,'bytes':buf[addr-a:addr-a+size].hex(' '),'level':OPEN}
                if inside and op=='test' and n and n>0 and '[' in args and not stack.search(args):
                    m=re.search(r'\+ (0x[0-9a-f]+)\]',args)
                    if m: regional[m[1]]+=1
                if hit and op in ('bt','test') and n is not None and n>=0:
                    width=next((w for t,w in [('qword',64),('dword',32),('word',16),('byte',8)] if t+' ptr' in args),0)
                    for j in range(width):
                        bit=(int(hit[1],16)-0x348)*8+j
                        if bit<64 and ((op=='bt' and n==j) or (op=='test' and n>>j&1)): bybit[bit].append(hx(addr))
                if hit: row['next_instructions']=[[hx(na),o,ar] for na,_,o,ar in seq[k+1:k+6]]
                f.write(json.dumps(row,ensure_ascii=False)+'\n')
    temp.replace(out); merged=[]
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]: merged[-1][1]=max(merged[-1][1],b)
        else: merged.append([a,b])
    gaps=[]; last=ME[0]
    for a,b in merged:
        if a>last: gaps.append([hx(last),hx(a)])
        last=b
    if last<ME[1]: gaps.append([hx(last),hx(ME[1])])
    summary={'counts':counts,'forms':forms,'candidate_rows':sum(forms.values()),'ME_decoded_bytes':sum(b-a for a,b in merged),'ME_gaps':gaps,'early_decode_stops':short,'ME_test_disp_counts':regional.most_common(),'candidate_index':'out/candidates.jsonl'}
    save(OUT/'coverage.json',summary)
    return summary,bybit

def label_scan(p):
    phrases=['runs with ball','runs_with_ball','runswithball','places shots','places_shots','placesshots','shoots from distance','shoots_from_distance','killer balls','killer_balls','preferred_move','preferredmove','player_trait','playertrait','own_player_learn_ppm']
    hits=[]
    for s in p.sections[1:4]:
        data=s.get_data().lower()
        for phrase in phrases:
            for enc in ('ascii','utf-16le'):
                for m in re.finditer(re.escape(phrase.encode(enc)),data): hits.append([phrase,enc,hx(s.VirtualAddress+m.start())])
    save(OUT/'strings.json',{'phrases':phrases,'sections':[s.Name.decode().rstrip(chr(0)) for s in p.sections[1:4]],'hits':hits})
    return hits

def main():
    assert sys.version_info[:2]==(3,14)
    OUT.mkdir(exist_ok=True)
    dll=ROOT/'bin/game_plugin.dll'; p=pefile.PE(str(dll),fast_load=True)
    binary={'path':'bin/game_plugin.dll','ImageBase':hx(p.OPTIONAL_HEADER.ImageBase),'bytes':dll.stat().st_size,'sha256':digest(dll)}
    assert binary['sha256']==SHA and binary['bytes']==406938072 and binary['ImageBase']=='0x180000000'
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
    masks,counts,samples=snapshot(); rules,gates=gate_data(p,md,masks); save(OUT/'gates.json',gates)
    hits=label_scan(p); coverage,bybit=scan(p,md)
    traits=[{'bit':i,'mask':f'0x{1<<i:016X}','object_byte':'+'+hx(0x348+i//8),'byte_bit':i%8,'observed':counts[i],'observation_level':L4,'official_name':None,'match_consumers':[],'scenario':None,'match_effect':None,'semantic_level':OPEN,'nonmatch_gates':['0x3E2C312','0x3E2C421'],'pair_cursors':[r['cursor_rva'] for r,(a,b) in zip(gates['rules'],rules) if (a|b)>>i&1],'untyped_field_sites':bybit[i]} for i in range(64)]
    catalog={'binary':binary,'player_size':'0x3C8','mask_offset':'+0x348','traits':traits,'nonmatch_gates':gates,'coverage':'out/coverage.json','string_evidence':'out/strings.json','candidate_index':'out/candidates.jsonl'}
    save(HERE/'ppm_64_consumer_catalog.json',catalog)
    samples.update({'static_candidate_rows':coverage['candidate_rows'],'learn_pair_iterations':len(rules)})
    checks={'binary_identity':binary['sha256']==SHA,'offset':samples['offset_candidates']==['0x348'],'raw_comparison':samples['xor_popcount_histogram']=={0:12815},'bit_counts':samples['marginal_absolute_error_histogram']=={0:64},'learn_slot':gates['rtti']['learn']['slot_1']=='0x3E2C270' and 'LEARN_PPM' in gates['rtti']['learn']['class'],'unlearn_slot':gates['rtti']['unlearn']['slot_1']=='0x3E2C390' and 'UNLEARN_PPM' in gates['rtti']['unlearn']['class'],'unlearn_cases':all(unlearn(1<<i,i)==2 and unlearn(0,i)==1 for i in range(64)) and unlearn(-1,255)==1,'learn_cases':all(learn(1<<i,i,rules,0)==1 for i in range(64)) and learn(0,255,rules,0)==2 and learn(0,255,rules,0xfc18)==1,'learn_rule_end':rules[0]==(1,2) and gates['rules'][-1]['next_a']=='0x0','scan':coverage['ME_decoded_bytes']>0 and coverage['candidate_rows']>0,'catalog':len(load(HERE/'ppm_64_consumer_catalog.json')['traits'])==64}
    scope={'range':[hx(n) for n in ME],'decoded_bytes':coverage['ME_decoded_bytes'],'outside':'displacement-prefiltered primary game code runtime ranges','match_effects_confirmed':0,'official_names_confirmed':0,'nonmatch_gate_functions_confirmed':2,'exhaustive_consumers':False}
    report=[f'# W5-07 · FM27 球员习惯动作的对象布局与消费点',f'{L4} 原始快照确认掩码位于 `ACTUAL_PLAYER+0x348..+0x34F`。对象大小为 `0x3C8`。{L3} 可从 RTTI 追到两个非赛中规则入口，并重放学习门和遗忘门的返回码。{OPEN} 本次确认的官方位名称和比赛动作数值修正均为 0/64。64 行目录保留未知项。','## 基线与量化核验',f"{L4} FM27 ImageBase `{binary['ImageBase']}`，大小 {binary['bytes']:,} 字节，SHA-256 `{SHA}`。本文所有代码地址均为 RVA。以 `(ptr, idx)` 将 Wave 1 全部 {len(masks):,} 行与同次采集的 `live_snapshot/players_sample.json`、`.bin` 一一连接。在对象内枚举连续八字节窗口，符合全部导出掩码的位置仅 `{samples['offset_candidates']}`。逐人异或后置位数量分布 `{samples['xor_popcount_histogram']}`，非零 {samples['nonzero']:,} 人；64 项边际人数与 W1 的绝对误差分布 `{samples['marginal_absolute_error_histogram']}`。比较双方来自同次采集。",'## 指令级证据与可执行公式',f"{L3} `{gates['rtti']['learn']['class']}`、`{gates['rtti']['unlearn']['class']}` 的虚表槽 1 分别指向 `0x3E2C270` 和 `0x3E2C390`。两者由动作 `+0x74` 读取 ID。由转换结果 `[rax+8]` 所指表的 `+8` 读取有符号调整量，再从 `[rax+adjustment+0xA0]` 取位图 P。该子对象与快照对象的基址换算仍缺证据。",f'{L3} 对有效动作对象及成功解析的球员，令 `F=0 if id==255 else 1<<(id&63)`。遗忘门返回 `1+int(bool(P&F))`。学习门在 `P&F` 非零时返回 1，否则顺序检查 `(A,B)`。若 `(A&P)==A 且 (B&F)==B` 或 `(A&F)==A 且 (B&P)==B`，返回 1；遍历结束返回 `2-int((tail&65535)==0xFC18)`，tail 来自 `0x1660E00`。可执行实现为本轨脚本的 `learn`、`unlearn`。提前返回的完整指令见 `out/gates.json`。',f'{FALSE} 将遗忘门的 `cmp r8,1` 解作“等于 1”会错判 bit 1..63。`sbb dil,0` 消费无符号借位，任何非零交集均返回 2。W1 自 `0x4F1BD50` 水平读取两个 qword 的方法也不能重放学习门的配对顺序。首轮 A 来自寄存器初值 1，B 来自当前游标；下一 A 从当前游标 `+8` 取得，再将游标加 16。直到下一 A 为零，共 {len(rules)} 轮。返回码的 UI 含义和是否强制遗忘未确证。','| RVA | 原始字节 | 反汇编 |\n|---|---|---|']
    selected={0x3e2c2e3,0x3e2c2ed,0x3e2c2f3,0x3e2c307,0x3e2c312,0x3e2c317,0x3e2c330,0x3e2c334,0x3e2c33d,0x3e2c342,0x3e2c347,0x3e2c34c,0x3e2c421,0x3e2c429,0x3e2c430}
    report[-1]+='\n'+'\n'.join(f"| `{r['rva']}` | `{r['bytes']}` | `{r['asm']}` |" for group in gates['instructions'].values() for r in group if int(r['rva'],16) in selected)
    report.extend(['## 比赛区扫描与证据边界',f"{L3} 请求区间 `[0x4700000,0x49B0000)` 共 {ME[1]-ME[0]:,} 字节，从异常目录入口线性解码的区间并集为 {coverage['ME_decoded_bytes']:,} 字节。跳过真值表标识的栈保护存根所属范围。区外扫描主代码区带对象偏移编码的函数及已知规则函数。ME 内对 bt 系列、test、单比特 and、邻近 shr/sar 与 and 1 建索引；区外保留非栈同位移指令。全轨共 {coverage['candidate_rows']:,} 行。`out/coverage.json` 列出缺口、解码终止点和分类数；`out/candidates.jsonl` 给出指令及函数片段起点。",f'{OPEN} 同位移访问混有虚表槽和其他对象。未确认间接 helper、字段副本及跨基本块传播，无法以扫描命中数推算场景覆盖率。具备动作标签的对照样本为 0，比赛概率、评分乘数和误差分布不可估计。普通数据区 ASCII、UTF-16LE 关键词及地址在 `out/strings.json`，共 {len(hits)} 次命中。尚缺绑定显示名与位编号的枚举。', '## 逐位记录',f'{L4} `has(i)=(raw[0x348+i//8]>>(i%8))&1`。{OPEN} 下表的名称和比赛效果均缺独立证据；每位涉及的训练规则游标与未定型候选另见 JSON。','| bit | 字节 / 位 | 持有人数 | 官方名 | 比赛效果 |\n|---:|---|---:|---|---|\n'+'\n'.join(f"| {t['bit']} | `{t['object_byte']}` / {t['byte_bit']} | {t['observed']} | 待核实 | 待核实 |" for t in traits),'## 未闭合项与复现',f"{L4} 本样本 bit 12 与 13 同时持有 {samples['pair_12_13']} 人。共现只能检验持有状态。{OPEN} 仍缺从原始掩码到比赛球员对象、具体动作和数值修正的证据链。传球、射门、盘带、跑位、防守、定位球和门将场景均未取得可复核的逐位归因。",'在本轨目录执行 `py -3.14 verify_w5_07.py`。脚本重读 DLL 与快照，生成报告、目录、候选和 verification.json。`artifact_verification_pass` 衡量交付物检查；`all_pass` 还要求引擎目标闭合。'])
    save(HERE/'REPORT.md','\n\n'.join(report)+'\n'); checks['report_nonempty']=(HERE/'REPORT.md').stat().st_size>0
    result={'all_pass':False,'artifact_verification_pass':all(checks.values()),'exact_engine_closed':False,'samples':samples,'checks':checks,'scope':scope,'binary':binary,'python':sys.version.split()[0]}
    save(HERE/'verification.json',result)
    print(json.dumps({'sizes':{n:(HERE/n).stat().st_size for n in ['REPORT.md','verification.json','ppm_64_consumer_catalog.json']},'checks':checks,'scope':scope,'samples':samples},ensure_ascii=True))
    assert load(HERE/'verification.json')['artifact_verification_pass']

if __name__=='__main__':
    main()
