import json
import sys
from fractions import Fraction
from analyze_rules import DLL, HERE, OUT, SHA, Game
from reimpl_competition_rules import COEFFICIENT_KEYS, permit_band, season_replay


def publish(path, data):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(data, encoding='utf-8')
    tmp.replace(path)
    if not data.strip() or path.read_text(encoding='utf-8') != data:
        raise OSError(path)


def main():
    g = Game()
    checks = {'python_314': sys.version_info[:2] == (3, 14), 'binary_identity': g.sha == SHA and DLL.stat().st_size == 406938072 and g.base == 0x180000000}
    anchors = json.loads((OUT/'anchors.json').read_text(encoding='utf-8'))
    regs = [*COEFFICIENT_KEYS, 'number_of_years_for_coefficients', 'prize_money', 'match_tv_money', 'gate_receipts', 'parachute_money', 'parachute_money_list', 'work_permit_appeal_flags']
    modes = ['five_year_coefficient', 'five_year_coefficient_then_recent_coefficients', 'seven_year_coefficient', 'multi_year_coefficient', 'multi_year_coefficient_then_recent_coefficients']
    refs = ['NATION_COMPETITION_REPUTATION_OVERRIDE', 'sicomps::ACTUAL_COMP::add_prize_money', 'work_permit_points.csv', 'work_permit_renewal.csv']
    rows = []
    table = ['|业务名称|指令 RVA|名称 RVA|LEA 字节|属性 ID 或相等分支目标|','|---|---|---|---|---|']
    for name in regs + modes + refs:
        anchor = next(a for a in anchors if a['text'] == name and a['lea'])
        site = int(anchor['lea'][0], 16)
        ops = g.disasm(site, 29 if name in regs else 23 if name in modes else 52)
        raw = bytes.fromhex(ops[0][1])
        dst = site + len(raw) + int.from_bytes(raw[-4:], 'little', signed=True)
        ok = ops[0][2] == 'lea' and 'rip' in ops[0][3] and dst == int(anchor['rva'], 16) and g.pe.get_data(dst, len(name)+1) == name.encode() + bytes(1)
        value = '—'
        if name in regs:
            imm = next((int(o[3].split(', ')[1], 0) for o in ops if o[2] == 'mov' and o[3].startswith('r8d, ')), None)
            ok = ok and imm is not None and imm == COEFFICIENT_KEYS.get(name, imm) and any(o[2:] == ['call','0x9e8c40'] for o in ops)
            value = hex(imm) if imm is not None else '缺失'
        elif name in modes:
            ok = ok and ops[2][2:] == ['call','0x4c35450'] and ops[3][2:] == ['test','eax, eax'] and ops[4][2] == 'je'
            value = ops[4][3]
        checks[name] = bool(ok)
        rows.append({'name':name,'site':hex(site),'target':hex(dst),'instructions':ops,'verified':bool(ok)})
        table.append(f'|`{name}`|`{site:#x}`|`{dst:#x}`|`{raw.hex(" ")}`|{value}|')
    publish(OUT/'instruction_evidence.json', json.dumps(rows, indent=2))
    seasons = [(4,0),(2,3,4),(1,0),(8,4),(0,0),(10,4),(6,0,0)]
    expected = list(map(Fraction,['2','5','11/2','23/2','23/2','33/2','31/2']))
    got = season_replay(seasons, window=5)
    errors = [str(abs(a-b)) for a,b in zip(got,expected,strict=True)]
    checks['seven_synthetic_seasons'] = got == expected
    points = [0,9,10,11,14,15,16]
    labels = ['below','below','hearing','hearing','hearing','automatic','automatic']
    bands = [permit_band(x,hearing_min=10,automatic_min=15) for x in points]
    misses = sum(a != b for a,b in zip(bands,labels,strict=True))
    checks['permit_boundaries'] = misses == 0
    hg = []
    for name in ('homegrown_players_15_21_from_club','homegrown_players_15_21_from_nation'):
        anchor = next(a for a in anchors if a['text'] == name)
        rva = int(anchor['rva'],16)
        checks[name] = g.pe.get_data(rva,len(name)+1) == name.encode()+bytes(1)
        hg.append(f'`{name}` 位于 RVA `{rva:#x}`')
    report = ['# W5-04　FM27 赛事规则机器码核验','','## 结论与基线','','[L3-静态反汇编确认] 胜、平、阶段成就分别注册独立属性。五年、七年与可变年数模式分别进入不同的字符串比较分支。','','[待进一步动态验证] 本次真实比赛、赛季或申请与引擎输出配对的样本数为 0。实际误差分布不可估计，四个业务子系统均未完成端到端闭环。','',f'目标文件 `bin/game_plugin.dll`，{DLL.stat().st_size:,} 字节，SHA-256 `{g.sha}`，ImageBase `{g.base:#x}`。地址均为 RVA。对 `.xtext` 中的业务指令解码，从 RIP 相对位移还原名称地址，并逐字节核验 NUL 结尾名称。','','## 机器码证据','','[L3-静态反汇编确认] 注册序列将属性标识送入 R8D 并调用 `0x9e8c40`。模式解析调用 `0x4c35450`，测试 EAX 后按相等条件跳转。完整反汇编和字节见 `out/instruction_evidence.json`。','',*table,'','## 可执行公式与量化校验','','[待进一步动态验证] 合成情景按季取给定参赛队得分的平均数，再对最近五季求和。七季输入为 `' + str(seasons) + '`，期望轨迹为 `2, 5, 11/2, 23/2, 23/2, 33/2, 31/2`，实际轨迹为 `' + ', '.join(map(str,got)) + '`，逐季绝对误差为 `' + ', '.join(errors) + '`。窗口与分母来自情景假设。','','[待进一步动态验证] 题设情景使用 10 分听证下限与 15 分自动通过下限。输入 `' + str(points) + '` 得到 `' + str(bands) + '`，与期望不符的有 ' + str(misses) + '/7。该分类仅检验给定积分的边界。','','## 业务缺口与纠偏','','- [待进一步动态验证] 系数属性 ID 未连到实际加分值、参赛队分母、国家系数 20% 保底、并列排名或名额写回。','- [待进一步动态验证] 声望覆盖项仅确认名称引用。赛季末写回、俱乐部战绩、平均 CA、转会投入、阻尼和步长均缺消费路径证据。','- [待进一步动态验证] 奖金诊断名称与转播、门票及伞金配置项尚未连到金额、分配比例或逐季入账。','- [待进一步动态验证] 劳工证积分与续签 CSV 名称引用未给出 FIFA 排名、原联赛分档、出场积分或 ESC 名额。' + '；'.join(hg) + '。两处名称可以区分配置，培养期的累计和裁决仍未知。','- [已证伪旧结论] 真值表 F 段纠正了直接读取 `club+0xA8` 的旧做法。已知俱乐部声望路径为 `club+0x18 → [begin] → team+0xA8`，不能代替赛事声望写回证据。','','## 复现','','在本轨目录依次执行以下命令。`all_pass` 仅覆盖静态工件和合成情景。','','```powershell','py -3.14 -B analyze_rules.py','py -3.14 -B reimpl_competition_rules.py','py -3.14 -B verify_w5_04.py','```','']
    publish(HERE/'REPORT.md', chr(10).join(report))
    checks['nonempty_artifacts'] = all((HERE/n).stat().st_size > 0 for n in ('REPORT.md','out/instruction_evidence.json','out/anchors.json','reimpl_competition_rules.py','verify_w5_04.py'))
    passed = all(checks.values())
    result = {'all_pass':passed,'artifact_verification_pass':passed,'exact_engine_closed':False,'samples':{'code_sites':len(rows),'scenario_seasons':len(seasons),'season_abs_errors':errors,'scenario_permit_cases':len(points),'permit_mismatches':misses,'paired_engine_samples':0,'engine_error_distribution':None},'checks':checks,'scope':'Static registrations, mode comparisons, named references and synthetic fixtures. Full engine formulas unresolved.','binary':{'path':'bin/game_plugin.dll','size':DLL.stat().st_size,'sha256':g.sha,'image_base':hex(g.base)}}
    publish(HERE/'verification.json', json.dumps(result,ensure_ascii=False,indent=2)+chr(10))
    print('failed checks', [k for k,v in checks.items() if not v])
    return int(not passed)


if __name__ == '__main__':
    sys.exit(main())
