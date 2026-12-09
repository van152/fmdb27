# W5-04　FM27 赛事规则机器码核验

## 结论与基线

[L3-静态反汇编确认] 胜、平、阶段成就分别注册独立属性。五年、七年与可变年数模式分别进入不同的字符串比较分支。

[待进一步动态验证] 本次真实比赛、赛季或申请与引擎输出配对的样本数为 0。实际误差分布不可估计，四个业务子系统均未完成端到端闭环。

目标文件 `bin/game_plugin.dll`，406,938,072 字节，SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`，ImageBase `0x180000000`。地址均为 RVA。对 `.xtext` 中的业务指令解码，从 RIP 相对位移还原名称地址，并逐字节核验 NUL 结尾名称。

## 机器码证据

[L3-静态反汇编确认] 注册序列将属性标识送入 R8D 并调用 `0x9e8c40`。模式解析调用 `0x4c35450`，测试 EAX 后按相等条件跳转。完整反汇编和字节见 `out/instruction_evidence.json`。

|业务名称|指令 RVA|名称 RVA|LEA 字节|属性 ID 或相等分支目标|
|---|---|---|---|---|
|`coefficient_points_for_win`|`0xba4798`|`0x4ded130`|`48 8d 15 91 89 24 04`|0x4350776e|
|`coefficient_points_for_draw`|`0xba47b5`|`0x4ded14b`|`48 8d 15 8f 89 24 04`|0x43506472|
|`coefficient_points_for_stage_achievement`|`0xba47d2`|`0x4ded167`|`48 8d 15 8e 89 24 04`|0x43507361|
|`number_of_years_for_coefficients`|`0xba8b73`|`0x4df0ccf`|`48 8d 15 55 81 24 04`|0x55734366|
|`prize_money`|`0xba264a`|`0x4deb932`|`48 8d 15 e1 92 24 04`|0x70727a6d|
|`match_tv_money`|`0xba1d74`|`0x4deb42a`|`48 8d 15 af 96 24 04`|0x4d745476|
|`gate_receipts`|`0xba1dae`|`0x4deb44b`|`48 8d 15 96 96 24 04`|0x47745263|
|`parachute_money`|`0xba2b80`|`0x4debdb1`|`48 8d 15 2a 92 24 04`|0x7072636d|
|`parachute_money_list`|`0xba2b9d`|`0x4debdc1`|`48 8d 15 1d 92 24 04`|0x70726d4c|
|`work_permit_appeal_flags`|`0xba865a`|`0x4df0892`|`48 8d 15 31 82 24 04`|0x77706166|
|`five_year_coefficient`|`0x2039e62`|`0x4f39319`|`48 8d 15 b0 f4 ef 02`|0x2039ffb|
|`five_year_coefficient_then_recent_coefficients`|`0x2039e79`|`0x4f3932f`|`48 8d 15 af f4 ef 02`|0x203a007|
|`seven_year_coefficient`|`0x2039e90`|`0x4f3935e`|`48 8d 15 c7 f4 ef 02`|0x203a173|
|`multi_year_coefficient`|`0x2039ebe`|`0x4f3937f`|`48 8d 15 ba f4 ef 02`|0x203a185|
|`multi_year_coefficient_then_recent_coefficients`|`0x2039ed5`|`0x4f39396`|`48 8d 15 ba f4 ef 02`|0x203a18e|
|`NATION_COMPETITION_REPUTATION_OVERRIDE`|`0x2717858`|`0x4f86bf0`|`48 8d 15 91 f3 86 02`|—|
|`sicomps::ACTUAL_COMP::add_prize_money`|`0x1316933`|`0x4e461c3`|`4c 8d 0d 89 f8 b2 03`|—|
|`work_permit_points.csv`|`0xe01b22`|`0x4dff260`|`48 8d 05 37 d7 ff 03`|—|
|`work_permit_renewal.csv`|`0xe01b57`|`0x4dff277`|`48 8d 05 19 d7 ff 03`|—|

## 可执行公式与量化校验

[待进一步动态验证] 合成情景按季取给定参赛队得分的平均数，再对最近五季求和。七季输入为 `[(4, 0), (2, 3, 4), (1, 0), (8, 4), (0, 0), (10, 4), (6, 0, 0)]`，期望轨迹为 `2, 5, 11/2, 23/2, 23/2, 33/2, 31/2`，实际轨迹为 `2, 5, 11/2, 23/2, 23/2, 33/2, 31/2`，逐季绝对误差为 `0, 0, 0, 0, 0, 0, 0`。窗口与分母来自情景假设。

[待进一步动态验证] 题设情景使用 10 分听证下限与 15 分自动通过下限。输入 `[0, 9, 10, 11, 14, 15, 16]` 得到 `['below', 'below', 'hearing', 'hearing', 'hearing', 'automatic', 'automatic']`，与期望不符的有 0/7。该分类仅检验给定积分的边界。

## 业务缺口与纠偏

- [待进一步动态验证] 系数属性 ID 未连到实际加分值、参赛队分母、国家系数 20% 保底、并列排名或名额写回。
- [待进一步动态验证] 声望覆盖项仅确认名称引用。赛季末写回、俱乐部战绩、平均 CA、转会投入、阻尼和步长均缺消费路径证据。
- [待进一步动态验证] 奖金诊断名称与转播、门票及伞金配置项尚未连到金额、分配比例或逐季入账。
- [待进一步动态验证] 劳工证积分与续签 CSV 名称引用未给出 FIFA 排名、原联赛分档、出场积分或 ESC 名额。`homegrown_players_15_21_from_club` 位于 RVA `0x5074b49`；`homegrown_players_15_21_from_nation` 位于 RVA `0x5074b6b`。两处名称可以区分配置，培养期的累计和裁决仍未知。
- [已证伪旧结论] 真值表 F 段纠正了直接读取 `club+0xA8` 的旧做法。已知俱乐部声望路径为 `club+0x18 → [begin] → team+0xA8`，不能代替赛事声望写回证据。

## 复现

在本轨目录依次执行以下命令。`all_pass` 仅覆盖静态工件和合成情景。

```powershell
py -3.14 -B analyze_rules.py
py -3.14 -B reimpl_competition_rules.py
py -3.14 -B verify_w5_04.py
```
