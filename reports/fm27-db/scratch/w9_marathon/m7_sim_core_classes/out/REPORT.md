# M7 第5轮：FM27 生涯模拟核心架构综合报告

## 1. 执行摘要

本报告汇总 M7 第1–4轮 RTTI/虚表拓扑、静态反汇编、O4 直接调用邻域、常量扫描与 O1 玩家属性记录校验。目标二进制 `game_plugin.dll` SHA-256：`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`。仅做只读静态分析，未启动或挂接游戏/编辑器。

综合自检：**PASS**；O1 SQLite integrity=`ok`，player_attributes=521,500 行，uid distinct=521,500，69B 五样本 native-reader 验证=PASS。

重要结论：已建立类与子对象拓扑、构造函数候选、虚表槽及一跳调用证据，但不把 manager 命名、流程字符串或字符串引用当作算法证明。伤病触发/恢复天数、体能/士气公式、薪资谈判/财政预算/董事会信任/声望更新公式、磁盘属性块到 game_plugin 运行期对象字段的全量映射，在当前证据下仍未闭合。

## 2. 证据等级与来源边界

| 来源 | 用途 | 边界 |
|---|---|---|
| M5 `v2701_rtti_vtables.sqlite` | 4,138 类虚表图谱中的 RTTI、继承、虚表、slot、构造候选 | slot 函数以异常目录入口约束；覆盖是保守的，不是所有 ABI 形态 |
| O4 `v2701_plugin_atlas.sqlite` | game_plugin.dll 函数范围、直接调用、字符串/引用图谱 | 直接 call 图；不包含完整 CFG、所有间接虚调用或语义标签 |
| 只读 PE + Capstone | 候选函数线性指令与 RVA、寄存器内存位移 | 不是反编译器；函数体有长度上限，寄存器位移不等于已知成员语义 |
| O1 SQLite + O1 验证产物 | people 行属性区、69B 与字段顺序、SQLite闭合 | O1 的 69B reader L3 证据来自 editor.exe，不能直接移植为 game_plugin 对象布局 |

所有支撑 JSON 与源报告列在第 10 节。综合 JSON 不复制数十 MB 反汇编，而保存精简拓扑、关键计数、流程标记、检查结果与源文件哈希；完整字节和指令留在分轮 JSON。

## 3. 第1轮：管理器总体拓扑

关键词包括 MANAGER、CALENDAR、DAILY、WEEKLY、MONTHLY、INJURY、MORALE、CONTRACT、FINANCE、HAPPINESS。包含匹配存在类别重叠，可能包括 UI、数据库 schema、模板、lambda 与第三方类。
- RTTI 类 880；虚表 574；虚函数槽 1015；构造候选 1140。
- M5 base-array 邻接继承边 1354；带 O4 调用邻域的函数 874。
- 这建立了类型拓扑和首轮语义候选池；不能据日/周/月关键词断言精确的 scheduler 或触发顺序。

### 3.1 首轮重点 RTTI 类型摘录

| RTTI 类型 | 虚表 (对象偏移/slots) | slot 函数 RVA | 构造候选 RVA |
|---|---|---|---|
| `.?AV?$MANUAL_SINGLETON@VBOARD_TAKEOVER_MANAGER@@@sicore@@` | 0x502AD88(+0,n=1) | 0x35FDEC0 | 0x35EF360, 0x35FD880, 0x35FDEC0, 0x1360E9F0 |
| `.?AV?$MANUAL_SINGLETON@VCONTRACT_MANAGER@@@sicore@@` | 0x4E98808(+0,n=1) | 0x18FFBD0 | 0x1896290, 0x1896F10, 0x18FFBD0 |
| `.?AV?$MANUAL_SINGLETON@VFINANCE_MANAGER@@@sicore@@` | 0x4E9A2D8(+0,n=1) | 0x193E8C0 | 0x191F3C0, 0x193E8C0, 0xE1343E0 |
| `.?AV?$MANUAL_SINGLETON@VINJURY_MANAGER@@@sicore@@` | 0x4FCEC10(+0,n=1) | 0x2EF2B10 | 0x2EB29D0, 0x2EB36C0, 0x2EF2B10 |
| `.?AV?$MANUAL_SINGLETON@VMORALE_MANAGER@@@sicore@@` | 0x4D8DD40(+0,n=1) | 0xA99630 | 0xA62680, 0xA99630, 0x2522080, 0x25220C0 |
| `.?AV?$MANUAL_SINGLETON@VPITCH_CONDITION_MANAGER@@@sicore@@` | 0x502A760(+0,n=1) | 0x35D5950 | 0x35D5920, 0x35D5950 |
| `.?AVBOARD_TAKEOVER_MANAGER@@` | 0x502ABD8(+0,n=1) | 0x35FD880 | 0x1360E9F0 |
| `.?AVCONTRACT_MANAGER@@` | 0x4E984B8(+0,n=1), 0x4E984C8(+8,n=2) | 0x18F59E0, 0x18F5A10, 0x18AC5D0 | 0x1896290, 0x1896290 |
| `.?AVFINANCE_MANAGER@@` | 0x4E99FB0(+0,n=1), 0x4E99FC8(+8,n=1) | 0x193C740, 0x193C770 | 0xE1343E0, 0xE1343E0 |
| `.?AVINJURY_MANAGER@@` | 0x4FCE8B8(+0,n=1), 0x4FCE8C8(+8,n=1) | 0x2EEF5F0, 0x2EEF620 | 0x2EB29D0, 0x2EB29D0 |
| `.?AVMORALE_MANAGER@@` | 0x4F10728(+0,n=1), 0x4F10738(+8,n=2) | 0x2522080, 0x25220C0, 0x24C2590 | 0xA62680, 0xA62680 |
| `.?AVPITCH_CONDITION_MANAGER@@` | 0x502A6B0(+0,n=1) | 0x35D5920 | 0xA62680 |

## 4. 第2轮：伤病、体能与士气

范围选择 63 个 seed，并将 O4 一跳 callee 展开至 586 个函数；常量引用条目数 0。

### 4.1 类型和流程证据

核心 RTTI 包括 `INJURY_MANAGER`、`PITCH_CONDITION_MANAGER`、`MORALE_MANAGER` 与对应 `MANUAL_SINGLETON`。函数边界、构造候选、虚函数以及一跳 calls 全部保留在 `m7_sim_core_disassembly.json`。O4 字符串库可见如下流程标签：

- Injury：`/GAME/INJURIES/MIDNIGHT_UPDATE`、`PROCESSING_RECOVERIES`、`PROCESSING_DANGER_DATES`、`PROCESSING_PAST_INJURIES`、`PROCESSING_RECURRING_INJURIES`、`PROCESSING_SOCIAL_MEDIA_INJURY_TRIGGERS`。
- Morale：`/GAME/MORALE/UPDATING_CLUB_MORALE`、`UPDATING_MORALE_BASED_UPON_CLUB_SITUATION`、`UPDATING_PLAYER_MOTIVATION_OFFSET`、`UPDATING_PLAYER_MORALE`、`UPDATING_PLAYER_INTERNATIONAL_MORALE`。
- 领域键：`injury_severity_id`、`reoccurring_injury`、`player_injury_susceptibility_id`、`FINISHED_MATCH_CONDITION` 等。

流程标签是字符串存在证据。因 O4 对这些流程字符串没有可用的精确 xref，且类本身的虚函数槽不等价于主模拟实现，目前不能证明触发条件或代码执行顺序。

### 4.2 本轮未闭合问题

- Injury trigger: unknown。
- Recovery duration/day count: unknown。
- Fitness/condition update formula: unknown。
- Player/club morale arithmetic: unknown。
- 精确常量表：未在选定函数中解出 SS/SD 浮点引用。
- 不输出算法伪代码，以免把名称和线性指令误写成实测逻辑。

## 5. 第3轮：合同、财政、董事会与声望

范围命中 230 个相关类型，核心类型用于函数选择 29 个，seed 72，直接 callee 展开后的函数 814；SS/SD float 常量数 0。

### 5.1 核心管理器虚表

| 类型 | vftable | slot RVA | 构造候选 RVA |
|---|---|---|---|
| `.?AVCONTRACT_MANAGER@@` | 0x4E984B8, 0x4E984C8 | 0x18F59E0, 0x18F5A10, 0x18AC5D0 | 0x1896290, 0x1896290 |
| `.?AV?$MANUAL_SINGLETON@VCONTRACT_MANAGER@@@sicore@@` | 0x4E98808 | 0x18FFBD0 | 0x1896290, 0x1896F10, 0x18FFBD0 |
| `.?AVFINANCE_MANAGER@@` | 0x4E99FB0, 0x4E99FC8 | 0x193C740, 0x193C770 | 0xE1343E0, 0xE1343E0 |
| `.?AV?$MANUAL_SINGLETON@VFINANCE_MANAGER@@@sicore@@` | 0x4E9A2D8 | 0x193E8C0 | 0x191F3C0, 0x193E8C0, 0xE1343E0 |
| `.?AVBOARD_TAKEOVER_MANAGER@@` | 0x502ABD8 | 0x35FD880 | 0x1360E9F0 |
| `.?AV?$MANUAL_SINGLETON@VBOARD_TAKEOVER_MANAGER@@@sicore@@` | 0x502AD88 | 0x35FDEC0 | 0x35EF360, 0x35FD880, 0x35FDEC0, 0x1360E9F0 |

### 5.2 财政/合同/信任状态标签

O4 有以下候选 processing 标签：

- `0x4D8CE01` `/GAME/GAME_SETUP/INITIALISING_CONTRACTS`
- `0x4D8CF28` `/GAME/GAME_SETUP/SETTING_UP_FINANCE_MANAGER`
- `0x4D8D56D` `/GAME/GAME_SETUP/UPDATING_ALL_YOUTH_CONTRACTS_AT_GAME_START`
- `0x4D8D5A9` `/GAME/GAME_SETUP/UPDATING_CERTAIN_CLUB_WAGE_BUDGETS`
- `0x4D8D5DD` `/GAME/GAME_SETUP/CALCULATING_CONFIDENCE_FOR_JOB_STATUS_LIST`
- `0x4DBDC73` `/GAME/RULE_GROUPS/PROCESSING_INITIAL_SEASON_BUDGETS_ON_SEASON_END`
- `0x4E985A8` `/GAME/CONTRACTS/CHECKING_CONTRACT_AND_LOAN_END_DATES`
- `0x4E985DD` `/GAME/CONTRACTS/REMOVING_OUTDATED_RENEGOTIATION_CONDITIONS`
- `0x4E98618` `/GAME/CONTRACTS/REMOVING_EXPIRED_CONTRACT_CLAUSES`
- `0x4E9864A` `/GAME/CONTRACTS/SENDING_MULTIPLE_CONTRACT_DECISION_NEWS`
- `0x4E98682` `/GAME/CONTRACTS/SCHEDULING_CLUB_RETAINED_LIST_PUBLICATION`
- `0x4E98770` `/GAME/CONTRACTS/CHECKING_LOAN_AND_TRIAL_CONTRACT_END_DATES`
- `0x4E987AB` `/GAME/CONTRACTS/REMOVING_DECISION_DATES`
- `0x4E987D3` `/GAME/CONTRACTS/PROCESSING_DECISION_DATES`
- `0x4E9A118` `/GAME/FINANCES/CALCULATING_ROUGH_STATS_AND_FFP_PROJECTIONS`
- `0x4E9A153` `/GAME/FINANCES/PROCESSING_MONTHLY_ACCOUNTS`
- `0x4E9A17E` `/GAME/FINANCES/PROCESSING_STADIUM_EXPANSIONS`
- `0x4E9A1AB` `/GAME/FINANCES/PROCESSING_STADIUM_PLANS`
- `0x4E9A1D3` `/GAME/FINANCES/PROCESSING_FACILITY_UPGRADES`
- `0x4E9A1FF` `/GAME/FINANCES/PROCESSING_MONTHLY_FINANCES`
- `0x4E9A22A` `/GAME/FINANCES/PROCESSING_WEEKLY_FINANCES`
- `0x4E9A254` `/GAME/FINANCES/PROCESSING_DAILY_FINANCIAL_STATE_AND_END_OF_SEASON_CHECK`
- `0x4E9A29C` `/GAME/FINANCES/PROCESSING_DAILY_BOARD_REQUESTS`
- `0x4EE3D7E` `/GAME/SETTING_UP_TEAM_CONFIDENCE`
- `0x502ACE8` `/GAME/BOARD_TAKEOVERS/PROCESSING_BOARD_TAKEOVERS`
- `0x502AD19` `/GAME/BOARD_TAKEOVERS/GETTING_CANDIDATE_FOR_TAKEOVER`
- `0x502AD4E` `/GAME/BOARD_TAKEOVERS/SPOOFING_BOARD_CHANGE`

可见静态配置字段名包括 `wage_cap`、`wage_rules_*`、`max_wage_for_salary_cap`、`allowed_yearly_wage_rise`、`yearly_wage_rise_threshold`、`wage_budget_turnover`、`budget_change`、`audit_feature_confidence`、`allow_board_confidence`、`STARTING_CONFIDENCE` 等。它们可作下一轮锚点；字段字符串本身不能给出谈判流程、预算转移公式、置信度阈值或声望增量。

- Contract negotiations / wage assignment: 未由数据流闭合。
- Club cash/transfer/wage budget: 未由算术与分支闭合。
- Board confidence: 有 schema/流程标签，但阈值与变化公式未知。
- Club/person reputation: 类/新闻与字段证据不能证明更新运算。
- 未发现所选代码中的 SS/SD 常量引用；整型立即数、索引表、间接加载或未被选中的函数不因此排除。

## 6. 第4轮：PERSON / PLAYER / ATTRIBUTE 对象证据

RTTI 精确类 10；构造/虚函数 seed 45；一跳反汇编函数 287。

### 6.1 O1 69 字节磁盘记录块

`people_db` player body 中 69B slice 为 `body[30:99]`：block offset 0–14 为 15 个位置 (`GK, SW, DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR`)，offset 15–68 为 54 个 `PDxx` 值。O1 把这些字段存入 `player_attributes` 表：521,500 球员记录、uid/ordinal 唯一。O1 报告记录了 whole-file people decoder EOF closure、SQLite integrity 检查和 editor.exe Unicorn reader caller VA `0x140D50E25`。五个 fixture（Haaland、Mbappé、Yamal、Rodri、Courtois）均有 native 69B equal 的验证状态。

### 6.2 运行期 RTTI 与子对象锚点

| 类 | vftable / object_offset | 候选 constructors |
|---|---|---|
| `.?AVACTUAL_PERSON@db@@` | 0x4E9B788(+0,slots=2) | 0x194EFF0(+0), 0x194F1D0(+0) |
| `.?AVACTUAL_PLAYER@db@@` | 0x4E2BA18(+648,slots=1) | 0x15FAFC0(+648), 0x15FB370(+648) |
| `.?AVACTUAL_PLAYER_AND_NON_PLAYER@db@@` | 0x50901E8(+896,slots=5), 0x5090198(+936,slots=2) | 0x3B547B0(+936), 0x3B547B0(+896) |
| `.?AVBASIC_PERSON@db@@` | 0x507D328(+0,slots=5) | 0xCD7500(+0), 0xFA64D0(+0), 0x3A36D20(+0) |
| `.?AVPERSON@db@@` | 0x4DC5C58(+0,slots=3) | 0xD11CD0(+0), 0xF20710(+0), 0xF91290(+0), 0xFA64D0(+0), 0x15FAFC0(+0), 0x1AD3070(+0), 0x25C3D90(+0), 0x26F92F0(+0), 0x2F1F590(+0), 0x2F40990(+0), 0x309F0F0(+0), 0x3580980(+0), 0x3A5CC30(+0), 0x3A83490(+0), 0x3B547B0(+0), 0x1176B630(+0) |
| `.?AVPLAYER@db@@` | 无识别虚表 | 无候选 |
| `.?AVVIRTUAL_PLAYER@db@@` | 0x5084BF8(+48,slots=3) | 0xFA64D0(+48), 0x2757A50(+48) |

`ACTUAL_PLAYER` 的 M5 COL/vftable/constructor 证据显示一个 `object_offset=648` 的子对象虚表锚点；`VIRTUAL_PLAYER` 见 `object_offset=48`。这说明多态子对象位置可从 RTTI/vptr 写点中观察，但不能推导完整类大小或成员语义。`PLAYER@db` 在当前精准类型表中没有已识别虚表/构造候选；不据此断言它必然是抽象类。

### 6.3 磁盘到运行期对象的桥接状态

目前已证明：

1. 磁盘 people record 的 69B 属性区 → O1 按 `body[30:99]` 拆为位置与 PD 属性列。
2. 五个样本的完整 69B 与 `editor.exe` 原生读取块吻合，O1 artifacts 记录 L3 reader 入口。
3. game_plugin.dll 中 PERSON/ACTUAL_PERSON/ACTUAL_PLAYER 等 RTTI、vtable、constructor stores 与 raw operand displacements 可复核。

仍未证明：

- O1 中任意一个 69B block byte 对应 game_plugin.dll 实例内哪个 field offset。
- editor.exe 的属性读取偏移能否等价映射到 game_plugin.dll；二进制与调用上下文不同。
- 构造器/虚方法寄存器基址相对 displacement 的具体 C++ 成员名，除非存在额外字段访问 accessor 闭环。
- 完整 PLAYER/PERSON 实例大小、所有多重继承分支和动态分派目标。

本轮故将 `db_bytes_to_game_plugin_runtime_offsets` 标为 unknown，不从 `648+byte_index` 或 editor helper offset 直接外推。

## 7. 跨轮拓扑结论与阅读路径

四轮组合后可将证据分成三层：

1. **生命周期与类型层**：RTTI 名称、继承树、COL object offset、vtable slot、精确构造候选。
2. **行为候选层**：虚函数静态反汇编、一跳直接 callee、M5 string refs、O4 processing/configuration labels。可定位疑似模块，但仍需要完整 CFG、间接调用闭合与参数/对象字段追踪。
3. **磁盘语义层**：O1 69B 磁盘字段及独立 editor reader closure。它和 game_plugin 运行期布局之间仍缺一条可信的映射证据链。

### 已验证核心数值

| 项目 | 结果 |
|---|---:|
| R1 RTTI keyword classes | 880 |
| R1 vtables / slots / ctor candidates | 574 / 1015 / 1140 |
| R2 disassembled functions | 586 |
| R3 disassembled functions | 814 |
| R4 runtime functions | 287 |
| O1 69B mapped columns | 69 |
| O1 player rows | 521,500 |
| O1 native 69B fixtures | 5 / 5 |

## 8. 可复跑验证脚本

在仓库根目录运行：

```powershell
py -V:3.12 -B scripts/w9_m7_round5_summary.py --selftest
py -V:3.12 -B scripts/w9_m7_round5_summary.py
```

`--selftest` 只读加载四轮 JSON、O1 SQLite 与五人校验 JSON，核对目标 DLL SHA、首轮计数、O1 integrity/行数/唯一 UID、69B=15+54 与五样本 native-read 状态。默认运行会重新生成本 `REPORT.md`、`m7_round5_summary.json` 和 `m7_round5_validation.json`。报告脚本不启动游戏或编辑器，不改源数据。

## 9. 证据限度与后续闭环建议

要推进到能写行为伪代码，下一轮应选处理路径 marker 的真正 xref/caller 函数，建立完整 CFG 并解析寄存器/堆对象字段；沿直接和间接调用追踪输入参数、字段读写、数据表索引与阈值常量；最后把 game_plugin 的运行期字段 accessor 与 O1 的 disk→record reader 对齐。对 manager 名称、配置键、新闻文本或 UI actions 的简单字符串命中，不应直接宣称业务公式。

## 10. 产物索引、复现输入与哈希

- `round1`: `<fm27-db>\scratch\w9_marathon\m7_sim_core_classes\out\m7_sim_core_classes.json`；5,991,954 bytes；SHA-256 `5f002f96c7f93cf931923c6d82bcf722853de73f8d394399fd0d29065e594c74`
- `round2`: `<fm27-db>\scratch\w9_marathon\m7_sim_core_classes\out\m7_sim_core_disassembly.json`；28,253,952 bytes；SHA-256 `2d7c3f698a0e8c1e1748a7ced0a4757fc2a10ff79056c126f3aee3e94e8d135b`
- `round3`: `<fm27-db>\scratch\w9_marathon\m7_sim_core_classes\out\m7_sim_finance_disassembly.json`；30,146,565 bytes；SHA-256 `64b91d3210eba3684badcd1438706fae7cee31d1b981faa3fed014271fa1f74f`
- `round4`: `<fm27-db>\scratch\w9_marathon\m7_sim_core_classes\out\m7_sim_player_runtime_layout.json`；21,434,407 bytes；SHA-256 `dcbaf6ff16af99d7cd7d41c5238b3912450fc94c40f066c2bef92d5a58875873`
- `o1_validation`: `<fm27-db>\scratch\w8_deep_overnight\o1_full_sqlite_warehouse\out\player_attribute_validation.json`；9,287 bytes；SHA-256 `dd2577f8a9e07a34a10971b9a2eecb5c77312d6285ca154000c5afa908d39508`
- `o1_sqlite`: `<fm27-db>\scratch\w8_deep_overnight\o1_full_sqlite_warehouse\out\fm27_warehouse.sqlite`；1,628,221,440 bytes；SHA-256 `bc93a1417155b1148286d8e48023c84fefd11a522d4662b6bcaa081b235ac170`

原始长格式反汇编数据仍保存在分轮 JSON 中；本汇总不复制其机器指令，以避免无必要地重复数十 MB 数据。
