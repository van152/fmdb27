"""Reproduce W5-11 from the simulation sections and archived player records."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from evidence_reader import HERE, ROOT, Image
from fm24_vs_fm27_sim_diff import run, fatigue, f32


def snapshot(version):
    if version == '24':
        folder = ROOT/'captures/wave4_fm24'
        stem = 'fm24_pool1_t0'
        rows = json.loads((folder/(stem+'.json')).read_text(encoding='utf-8'))['records']
        offset = 0x1d0
    else:
        folder = ROOT/'captures/wave4_fm27/snap_t_d243'
        stem = 'players_sample'
        rows = json.loads((folder/(stem+'.json')).read_text(encoding='utf-8'))
        offset = 0x234
    blob = (folder/(stem+'.bin')).read_bytes()
    vals = [struct.unpack_from('<i',blob,r['bin_offset']+offset)[0] for r in rows]
    return dict(n=len(vals),minus_one=vals.count(-1),zero=vals.count(0),cap=vals.count(300000000))


def save(path, content):
    temp = path.with_suffix(path.suffix+'.tmp')
    temp.write_text(content, encoding='utf-8')
    temp.replace(path)


def main():
    d=run()
    old,new=Image('24'),Image('27')
    # FM24 has signed sentinels and a fixed stride. The adjacent size vector begins one byte after the final row.
    raw=old.get(0x5a79300,121)
    old_rows=[list(raw[i:i+11].split(b'\xff',1)[0]) for i in range(0,121,11)]
    new_rows=d['categories']['new_rows']
    groups=[[0,1],[2,3]]+[[i] for i in range(4,11)]
    checks={}
    checks['python_314']=sys.version_info[:2]==(3,14)
    checks['build_size_base']=(old.base,new.base,old.path.stat().st_size,new.path.stat().st_size)==(0x140000000,0x180000000,491339776,406938072)
    checks['training_ordered_union']=all(sum((old_rows[i] for i in group),[])==row for group,row in zip(groups,new_rows,strict=True))
    checks['training_consumer']=old.get(0x29039f8,7).hex()=='4c8d2501591703' and old.get(0x2903a2a,3).hex()=='4584ed' and new.get(0x2ecde66,7).hex()=='4c8d054b431602'
    checks['training_width']=old.get(0x38f1e12,4)==bytes.fromhex('4883fb0b') and '9' in d['code']['27']['loop'][0]['asm']
    checks['reputation_table']=d['valuation']['24']==d['valuation']['27'] and len(set(d['valuation']['24']))==21
    for ver,rva,x in [('24',0x21aa858,.85),('27',0x16861f7,.9)]:
        rows=d['code'][ver]['quote']
        checks['quote_factor_'+ver]=any(i['rva']==hex(rva) and i.get('scalar')==f32(x) for i in rows)
        checks['quote_caps_'+ver]=all(any(i['asm'].startswith('cmp ') and i['asm'].endswith(hex(v)) for i in rows) for v in (120000000,90000000,60000000,65000000))
        checks['fatigue_scalars_'+ver]=all(any(i.get('scalar')==f32(v) for i in d['code'][ver]['fatigue']) for v in (-250,.4,1))
    checks['board_ids']=d['board_ids']['24']==d['board_ids']['27']==[0,1,3,4,7,11,14]
    checks['calendar_400y']=d['calendar']==dict(tp=4800,tn=141297,fp=0,fn=0)
    checks['annual_table']=old.get(0x5c889ac,12)==new.get(0x4e5aa6c,12)==struct.pack('<3f',.8,.9,.95)
    checks['annual_consumer']=old.get(0x4c4f07d,13).hex()=='488d0528990301f30f1054b8fc'
    samples={v:snapshot(v) for v in ('24','27')}
    checks['snapshot24']=samples['24']==dict(n=3000,minus_one=0,zero=643,cap=668)
    checks['snapshot27']=samples['27']==dict(n=13360,minus_one=66,zero=2462,cap=1029)
    errors=[abs(fatigue(j)-(1 if j<251 else 1.4-.0016*min(j,500))) for j in range(-32768,32768)]
    errors.sort()
    samples.update(calendar=d['calendar'],fatigue={'n':len(errors),'abs_p50':errors[32767],'abs_p95':errors[62258],'abs_max':errors[-1]},native_paired={'n':0,'error_distribution':None})
    checks['fatigue_i16_domain']=errors[-1]<1e-7
    extra={}
    for key,im,addr,n in [('old_projection',old,0x29039e5,0x51),('old_board',old,0x2e12d91,47),('old_board_average',old,0x2e13962,0x6c),('old_annual',old,0x4c4f07d,0x25),('old_generation_calls',old,0x362cc7c,34),('old_300m',old,0x2197475,20),('new_300m',new,0x166f015,64)]:
        extra[key]=[im.row(i) for i in im.ins(addr,n)]
    d['categories']={'old_table':'0x5a79300','old_rows':old_rows,'new_table':'0x50321b8','new_rows':new_rows,'groups':groups}
    d['additional_sites']=extra
    (HERE/'out').mkdir(exist_ok=True)
    save(HERE/'out/evidence.json',json.dumps(d,ensure_ascii=False,indent=2))
    report='''# W5-11　FM24 与 FM27 外围模拟系统对照

## 结论摘要

[L3-静态反汇编确认] 训练类别的两次合并可定位到属性成员。FM24 旧 0、1 行按原顺序拼成 FM27 体能行，旧 2、3 行拼成门将行。旧 4 至 10 行依次对应新 2 至 8 行，属性成员及顺序均相同。这个结论覆盖属性投影层。课程名、负荷和最终成长的等价性仍待验证。

[L3-静态反汇编确认] 身价表 21 档逐项相等，位置掩码 `0x6C` 路径却从 `0.85f` 调至 `0.90f`。疲惫门限、董事会七个分派码和年度评分的三个连续惩罚值都有两代指令或数据证据。

## 基线与复现方法

[L3-静态反汇编确认] 所列地址均为 RVA。FM24 `fm.exe` 的 ImageBase 为 `0x140000000`，FM27 `game_plugin.dll` 为 `0x180000000`。按 PE 节头分别只取 `.sdata/.idata` 与 `.xtext/.text`，逐窗口反汇编并解析 RIP 相对常量。`verification.json` 记录文件大小、ImageBase 和本次读取的业务段 SHA-256。全文件哈希基线见 `docs/TRUTH_TABLE.md`。`out/evidence.json` 包含指令地址、字节、操作数、表成员及引用目标。原生动态输出、静态公式重放和存档字段分开计数。

## 市场身价

[L3-静态反汇编确认] W4-01 与 W5-30 的调用图将公共入口定位在 FM24 `0x21953E0`、FM27 `0x166E970`。声望报价分别为 `0x21AA640` 和 `0x1685FB0`。在 `0x5A4F614` 和 `0x4E8A06C` 直接读出 21 个小端 int32，逐档差值全部为零。报价函数内各优先分支上限为 120M、90M、60M、65M、60M；FM24 `0x21AA858` 和 FM27 `0x16861F7` 的 `mulss` 引用不同单精度常量。局部放大比例为 `0.90/0.85`，上限、截断和分支选择会改变最终结果，统一市场通胀系数尚无依据。

[L3-静态反汇编确认] FM24 `0x362376B` 和 FM27 `0x316B7DA` 分别在新建球员的 `+0x1D0` 和 `+0x234` 写入 `−1`。300M 同时可充当封顶值。出生时的初始化写点与估价输出需分开解释。

[L4-真机动态实锤] 重读 FM24 pool1_t0 向量前 3,000 人，−1、0、300M 各为 0、643、668 人；FM27 d243 共 13,360 人，对应 66、2,462、1,029 人。两组存档与选样不同，未作逐人跨代价格误差估计。

## 青训、PA 与性格

[L3-静态反汇编确认] FM24 `0x2613ED4` 引用 `youth_rating`，`0x2613F06` 用 `66 89 83 8C 07 00 00` 写 `+0x78C`。FM27 对应字段为 `+0x86C`。FM24 `0x362CC88` 调参数准备 `0x3627E00`，随后 `0x362CC99` 调球员创建 `0x3623630`，同一参数块经 RBX 传入。FM27 在 `0x3176A2E/0x3176A4B` 有相同阶段顺序，能力对的计算位于 `0x3697020`。

[L3-静态反汇编确认] FM27 的四个分支分别在 `0x1166C6E`、`0x36986FE`、`0x1166052`、`0x3699BF4` 附近。每处 U 为本次 u32 随机输出。逐项计算 `50+(U*50>>32)≤rating`、`10+(U*150>>32)<C`、`min(80,v+(U*(R+C)>>31))`、`(U*15>>32)<F`。分析脚本 `youth_gates` 可对给定输入重放各表达式。实际引擎每处可使用不同抽样。

[待进一步动态验证] FM24 字段绑定与出生调用链已找到，四个消费门及其 PA 输出仍需逐分支配对。没有出生事件、主管身份与性格写回三者的配对，无法判断性格遗传率是否改版。W4-03 的性格横截面也无法给出该概率。

## 训练、疲惫与伤病

[L3-静态反汇编确认] FM24 `0x38F1E12` 的 `48 83 FB 0B` 控制 11 槽训练循环，FM27 `0x16DB89C` 控制 9 槽循环。旧表 `0x5A79300` 每行 11 字节，成员字节为负时结束，满行按计数退出。`0x29039E5..0x2903A2D` 构造行号乘 11、加载成员并检查符号。新表 `0x50321B8` 每行 19 字节，首字节给出有效长度。下表为零基槽号及直接读取的成员编号。

|FM24 槽|FM27 槽|属性索引（十进制）|
|---|---|---|
'''
    for j,g in enumerate(groups):
        report+=f"|{'+'.join(map(str,g))}|{j}|{' / '.join(', '.join(map(str,old_rows[i])) for i in g)}|\n"
    report+='''
[L3-静态反汇编确认] 旧 0 覆盖工作投入、爆发力、力量、耐力、速度，旧 1 覆盖弹跳、平衡、灵活和自然体能。两条旧门将行分别含 7 与 11 项，合计 18 项。九组按顺序逐项比较，完整成员同时保留。属性命名沿用 W5-05。

[L3-静态反汇编确认] FM24 训练核心 `0x38F1890` 在 `0x38F1D5D` 读有符号 `+0x1F6`；FM27 `0x16DB2A0` 在 `0x16DB78B` 读 `+0x25A`。随后都以 `3D FB 00 00 00` 比较 251。低于阈值取 1，其余逐步单精度计算 `1+((min(j,500)-250)/(-250))*0.4`。遍历全体 65,536 个 int16 输入相对实数式的绝对误差分布见下方验证结果。

[L3-静态反汇编确认] FM27 医疗分支 `0x2F37148` 的 `49 6B D0 46` 乘 70，结合高位缩放得到配置比例 `30+(70*U>>32)`，范围 30–99。它参与医疗配置缩放。[待进一步动态验证] FM24 对应医疗消费点、两代单次新伤触发条件及条件概率均缺事件级验证。疲惫训练乘数不能用作伤病触发率。

## 董事会、国家队及奖项

[L3-静态反汇编确认] FM24 `0x2E12D94` 的 `49 83 FD 07` 与 FM27 `0x21CBFC1` 限定七项。表 `0x5AB8A30` 和 `0x4F44034` 同为 `00 01 03 04 07 0B 0E`。FM24 `0x2E12DB8` 取相对跳表项。`0x2E13978` 的 `66 83 F8 65` 比较 101，随后 `setl` 并向分母加 `1+(v<101)`。FM27 在 case 3 的两组条件成立时，先分别整除、乘 0.6/0.4 并分别截断。[待进一步动态验证] FM24 七路同码与低分双计不足以证明同一 case 对两组均值沿用 60/40。

[L3-静态反汇编确认] FM27 国家队意愿末端 `0x30F3A26..0x30F3A52` 给出 `T−O≥H−8*(250−a)`。还有早退门。[待进一步动态验证] FM24 尚欠该过滤器的虚表槽及末端操作数链，整式继承未确认。

[L3-静态反汇编确认] FM27 奖项月初门 `0x22A3898` 使用 `u16(2141*j+1305)≤2140`；闰年及 3 月起算的 j 换算见 `month_gate`。对 1800–2199 年逐日与公历核对，146,097 天中真阳性 4,800、真阴性 141,297，误报与漏报均为零。[待进一步动态验证] 此重放覆盖 FM27 的公式，FM24 奖项调度入口尚缺相同日期块的调用上下文。

[L3-静态反汇编确认] FM24 年度评分同构片段 `0x4C4F07D` 以 `48 8D 05 28 99 03 01` 取表 `0x5C889AC`，按 `4*k−4` 读 float 并乘后截断，随后读统计 `+0x22/+0x23`。表与 FM27 `0x4E5AA6C` 的 12 字节相同，k=1、2、3 对应 0.8、0.9、0.95。具体具名奖项和候选历史实际采用此路径的比例待验证。

## 旧结论与证据边界

[已证伪旧结论] 将 FM27 的九个槽直接按原编号套到 FM24，会错配体能和门将成员并漏掉末尾类别。将 `+0x1F4` 当作 FM27 身价也会读到训练字节。奖项月初常数在已确认的 FM27 分支作用于年内日序，不能当作候选人评分权重。

[待进一步动态验证] 全引擎重放所需的联赛档表、出生随机状态、单次训练与伤病事件、国家队过滤器调用参数及奖项配置均未按事件对齐。完整原生预测配对数为 0，误差分布为 null。`all_pass` 仅汇总列出的可复查检查；`exact_engine_closed` 保持 false。

## 复现

在本轨目录依次运行 `py -3.14 -B fm24_vs_fm27_sim_diff.py` 和 `py -3.14 -B verify_w5_11.py`。后者重新读取业务段与快照并生成报告、逐指令证据及验证 JSON。
'''
    report+=f"\n[L3-静态反汇编确认] 疲惫公式绝对误差 P50={errors[32767]:.9g}，P95={errors[62258]:.9g}，最大={errors[-1]:.9g}。此项比较单精度重放与实数表达式。\n"
    save(HERE/'REPORT.md',report)
    checks['artifacts_nonempty']=all((HERE/p).stat().st_size>0 for p in ('REPORT.md','out/evidence.json','fm24_vs_fm27_sim_diff.py','verify_w5_11.py'))
    passed=all(checks.values())
    verification=dict(all_pass=passed,artifact_verification_pass=passed,exact_engine_closed=False,samples=samples,checks=checks,scope='Paired static sites and archived player fields; no matched native end-to-end events',binary=d['binary'],report_sha256=hashlib.sha256((HERE/'REPORT.md').read_bytes()).hexdigest())
    save(HERE/'verification.json',json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
    assert json.loads((HERE/'verification.json').read_text(encoding='utf-8'))==verification
    print('REPORT.md', (HERE/'REPORT.md').stat().st_size,'verification.json',(HERE/'verification.json').stat().st_size,'failed',[k for k,v in checks.items() if not v])
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
