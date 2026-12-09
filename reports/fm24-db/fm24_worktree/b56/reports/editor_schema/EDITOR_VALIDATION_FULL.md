# editor.exe 校验规则静态总表（丁14）

日期：2026-11-15。范围：editor.exe 的可定位验证/测试断言、DBC change-apply 护栏与 `editor_preflight.py` 可判定子集。所有二进制只读；未启动游戏或编辑器。

## 0. 结论与计数口径

| 项 | 结果 |
|---|---|
| v4 主表 | **35 个聚合条目**（对应 `reports/editor_gen/VALIDATION_V4.md` §2；个别条目含 2–4 个同函数断言） |
| v4 漏项扩展 | **+24 个 seed 级条目**，来自原 71 条规则种子中未列入 §2 的规则；23 条有 RIP 代码引用，`EDT-NO-DB` 只有字符串 VA |
| 本报告索引 | **59 个条目**（35 聚合项 + 24 漏项；不是 editor.exe 全部底层断言数） |
| 种子/引用 | v4 `editor_rule_scan.py`：71 seeds / 69 code refs；此前记录的两条无 RIP 引用为 `EDT-NO-DBCHANGES-WHILE-XML`、`EDT-NO-DB` |
| 规则表/完整性 | 未发现集中函数指针校验表或独立错误消息表；v4 `.rdata` 连续字符串指针表扫描为 0。错误/检查分散于 editor、competition、fixture、cup、stadium 等函数，部分经 switch/虚调用分派 |
| 新增预检 | `scripts/editor_preflight.py`：好档 **6/6 输入 0 违规**；5 类注入 **5/5 捕获**，见 §4 |

**完整性边界**：IDA 与静态字符串扫描闭合了所选 71 个断言 seed 和可定位调用点，不等于证明 editor.exe 中所有可能的拒绝条件只有 59 个。没有单一校验器函数/表可用来作全程序穷举证明；因此本文把 59 称为“证据索引条目”，不冒称 editor.exe 的无条件总规则数。`unique id should not already be stored`（VA `0x141919356`）是额外 string-only 候选，未计入 +24，也没有因此宣称重复 UID 必被编辑器拒绝。

## 1. IDA 入口、调用链与否定结果

### 1.1 分析对象

- `ida/editor.i64` 按既有记录打开失败（rc=4）；用 `scripts/ida_focus.py --db ida/editor_focus.i64 --pe input/editor.exe ...` 在 editor PE 上建立/复用 focused DB，IDAPython 打开 rc=0、49,963 functions。
- 聚焦反编译写入工作区 `reports/reverse_engineering/decompiled/function_1400128a0.c`、`reports/reverse_engineering/decompiled/function_1400464a0.c`、`reports/reverse_engineering/decompiled/function_14009cf00.c`、`reports/reverse_engineering/decompiled/function_1400415a0.c` 等。`.i64` 与 `editor.exe` 均未写入。

### 1.2 标准测试 / 校验入口的可证调用链

```text
UI command/event dispatcher  sub_1400128A0
  ├─ “Save all unsaved files first before running standard tests”
  │    str VA 0x1418e3743；code 0x1400132c5
  └─ sub_14009CF00 @ 0x140013913
       └─ “Cannot run test that has been loaded without a database”
            str VA 0x14190bfad；另一个 code ref 0x14009cf3a

standard-test setup/callback  sub_1400464A0
  ├─ “ERROR: no leagues specified for test”
  │    str VA 0x1418dce30；code 0x14004734a
  ├─ “Testing league requirements...”
  │    str VA 0x14193ac05；code 0x140046bcb
  └─ calls sub_1400415A0 @ 0x1400415a0 (test execution path)
```

该链证明标准测试的 UI 前置门槛和联赛要求测试入口，但不是一个覆盖所有 rule group 的万能 Validator。`Validating database` 的精确字符串未找到；没有发现承载所有 rule function pointers 的表。DBC 变更应用是另一条独立链：`sub_1414E90B0`（函数范围约 `0x1414e90b0..0x1414ec0f4`）在 `0x1414eb627` 检查 change-type、在 `0x1414eb6c0` 引用旧球场快照错误；Ssds 专用 setter 分派函数 `sub_1411868B0` 的 `cmp ebx,'Ssds'` 位于 `0x141186f72`。所以触发时机必须按各表分别写“加载/应用时”“标准测试时”“规则引擎实例化时”，不能统一说“保存前校验”。

## 2. v4 已列 35 项（聚合条目）

“字段/实体”对静态字符串映射可唯一定位时给出 schema 名；引擎内部规则无法一对一映射时明确标“运行时对象/映射未钉死”。E-str 是字符串 VA；E-ref 是代码引用 VA。`预检`列只表示新模块覆盖，不把“未实现”解释成编辑器不校验。

| # | 规则 / 类型 | VA 证据（E-str → E-ref） | schema 字段/实体映射 | 触发时机 | preflight |
|---:|---|---|---|---|---|
| 1 | 旧值快照匹配 / 引用完整性护栏 | `0x1418d64ae` → `0x1414eb6c3`，`sub_1414E90B0` | `db_changes`，stadium table 21；`olvl` 的 Ssds 旧条目快照 | DBC change apply/load | olvl 存在性及 Ssds 插入形状；无法知道运行时基础库是否相同 |
| 2 | change-type/version 守卫 / 枚举或其它 | `0x14190e157` → `0x1414eb798`，同函数；`cmp edx,0x76c`、`and 0x1ff`、`cmp 1` | change envelope `vers`/类型词；语义未完全钉死 | DBC change apply/load | 否 |
| 3 | Ssds 专用 setter 分派 / 其它 | `cmp ebx,'Ssds'` @ `0x141186f72` → case @ `0x141187a93` | `stadium.xml::stad.Ssds` | Ssds 字段编辑/应用 | 仅据此选择 schema list；分派本身不是拒绝规则 |
| 4 | 最大球场容量要求 / 容量 | `0x1418d62d8` → `0x1405c29e2` | league requirement `maximum_stadium_capacity`；实际容量 `capc` | League Requirements 标准测试 | 不计算完整联赛要求 |
| 5 | 最小球场容量要求 / 容量 | `0x1418d62f1` → `0x140f98d65` | `minimum_stadium_capacity` / `capc` | League Requirements 测试 | 同上 |
| 6 | B 队球场容量要求 / 容量 | `0x1418d630a` → `0x140f98dbc` | `minimum_b_team_stadium_capacity` / `capc` | League Requirements 测试 | 否 |
| 7 | 最小坐席容量 / 容量 | `0x1418d632a` → `0x140f98e4d` | `minimum_stadium_seating_capacity` / `seat`,`capc` | League Requirements 测试 | 否 |
| 8 | 坐席比例 / 容量 | `0x1418d634b` → `0x140f98e6a` | `minimum_stadium_seating_percentage_capacity` | League Requirements 测试 | 否 |
| 9 | 启用容量 / 容量 | `0x1418d6377` → `0x14084aa6e` | `minimum_stadium_used_capacity` / `iuse`,`capc` | League Requirements 测试 | 否 |
| 10 | 球场要求降级为建议 / 其它 | `0x1418e6a51` → `0x140f98d48` | nation/league requirement toggle | League Requirements 测试 | 否 |
| 11 | 最小总容量小于最小坐席容量时忽略 / 容量 | `0x14193a284` → `0x14095fe3a` | `host_stadium_pool_capacity_requirements` | 主场池导入/决赛场地安排 | 否 |
| 12 | League Requirements 测试入口 / 其它 | `0x14193ac05` → `0x1405f0c25`（调用方另见 `0x140046bcb`） | database test `stts` / stadium requirement key set | 手动标准测试 | 入口证据，不是单个输入规则 |
| 13 | 联赛要求不满足时禁用规则 / 引用完整性/容量 | `0x1418e16e0` → `0x140099e3a` | nation league requirements → clubs/stadium/teams | 标准测试或规则组启用判定 | 外部数据库/联赛上下文不足，否 |
| 14 | 同 competition stage index 不得重复 / 唯一性 | `0x1418d9bcc` → `0x140981e38` | competition stage index | competition/stage unpack | 否 |
| 15 | lowest ranking level ≤ highest / 范围 | `0x1419021b6` → `0x141eebbe3` | ranking level range | ranking-level 调整/规则组加载 | 否 |
| 16 | ranking priority 必须声明 low/high / 其它 | `0x1418d5f00`,`0x1418d5f45` → `0x140950e2b`,`0x140950c0b` | ranking priority `lowest_ranking_level`,`highest_ranking_level` | competition 初始化 | 否 |
| 17 | highest position 与 lowest position 顺序 / 范围 | `0x14191150b` → `0x140c08c5f` | league fate position window | fate action 检查/标准测试 | 否 |
| 18 | 实际 min/max 场次落入声明范围 / 容量 | `0x14192668f`,`0x1419266f7` → `0x140b0e619` 等 | stage expected min/max games | league-stage games 计算/数据库测试 | 否 |
| 19 | 排名推导球队数一致 / 容量 | `0x14193d710` → `0x1413bb2f0` | competition ranking/team count | rank teams/competition test | 否 |
| 20 | virtual stage 只能加在 child comp / 引用完整性 | `0x1418fea66` → `0x140936a8b` | parent/child competition relationship | virtual stage 创建/comp unpack | 否 |
| 21 | sub-league position/top-N 不超过组队数 / 容量 | `0x1418f4d7c`,`0x1418f4d3a` → `0x1409ddf49`,`0x14095b229` | sub-league positions、top-N、group teams | group/sub-league 计算 | 否 |
| 22 | promotion/playoff/lower-division fate 数量一致 / 唯一性/引用完整性 | `0x1418fddb4`,`0x1418fb894`,`0x1418fb92b`,`0x1418fb9c4` → `0x140910776`,`0x14090f6b5`,`0x14090f569`,`0x14090f414` | promotion places、playoff places、lower division fate | league fate/setup 检查 | 否 |
| 23 | group teams/order/max stages 合法 / 容量/枚举 | `0x1418e852a`,`0x1418f3399`,`0x1418fa31d` → `0x1410eb840`,`0x1408eae09`,`0x1409bb3f0` | group team count/order、competition max stages | competition/rule-year setup | schema enum/bounds 子集可能覆盖，未作为完整 engine 规则 |
| 24 | 单败 away goals、首回合 decider、best-of-3 decider / 枚举/条件 | `0x1418ed56b`,`0x1418f377e`,`0x1418f37c5` → `0x140add34d`,`0x140add8d8` | cup round / `away_goals`,`decider`,`legs` | cup-stage `validate_round` | 否 |
| 25 | 次回合必须有 deciding rule / 条件 | `0x141910a3f` → `0x140317cf0` | cup second-leg settings | cup round import/test | 否 |
| 26 | Cup date 不得在 Xmas blackout / 日期窗口 | `0x1418eeb83` → `0x140becac0` | cup round fixture dates | cup fixture-date setup | 不解码规则组时间窗，否 |
| 27 | fixture plan preset 与 custom plan 互斥 / 唯一性 | `0x14190f570` → `0x140bd5bc4` | group-stage fixture-plan settings | `group_stage::import_settings` | 否 |
| 28 | custom plan 要求 no-randomise / 条件 | `0x1418e12ba` → `0x140c8f11e` | custom fixture plan + league rule | league-stage setup | 否 |
| 29 | start date ≤ end date、day offset 合法 / 日期窗口 | `0x14190b13b` → `0x140b46e00`；offset 另见 `0x1418e0fb1/0x1418e0ff9` | 同一实体/list item 的成对 date 字段、registration offset | fixture manager/rule import | 可排序日期对的 start>end 子集 |
| 30 | squad 上限 11、homegrown 要求 nation 支撑 / 容量/引用 | `0x14191099e`,`0x14190d44a` → `0x140cc1a69`,`0x140d25cec` | squad selection fields + nation rule support | squad/database test | schema enum/range 部分；跨表语义否 |
| 31 | 加密目录只允许 encrypted DBC / 其它 | `0x141940e00` → `0x140f576cc` | DBC path/container，不是 record field | DBC 文件加载 | 否 |
| 32 | format-file symbol 必须已注册 / 其它 | `0x141908c33` → `0x140105140` | format symbol registry | editor schema/format load | 否 |
| 33 | 标准测试需先保存、选 league、已加载 DB / 其它 | `0x1418e3743`,`0x1418dce30`,`0x14190bfad` → `0x1400132c8`,`0x14004734d`,`0x14009cf3a` | UI test context | 手动运行标准测试 | 预检不模拟 UI 前置状态 |
| 34 | 编辑 XML 期间禁止同时改数据库记录/其它 | `0x1418ec77b`,`0x14191843e` → `0x14001d0d1`,`0x14030eda7`；其中一个 seed 没有 RIP ref | editor edit-mode state | UI 操作期间 | 否 |
| 35 | 未授权联赛球员照片计数/其它 | `0x1418ea3c7` → `0x14015edfb` | people/pictures/licensing test | 数据库授权测试 | 否 |

## 3. v4 种子集中的 24 个漏项（+24）

这些 ID 在 v4 的 71-seed `exe_rule_evidence.json` 中，但没有进入旧 §2 的 35 个聚合行。本表把它们补入索引；“未验证”表示 VA 有字符串/引用但 schema 或执行上下文映射不充分。

| # | rule id / 类型 | E-str → E-ref（函数） | schema 实体/字段映射 | 触发时机 | 预检覆盖 |
|---:|---|---|---|---|---|
| 36 | `STAD-HOST-POOL-CAP` / 容量 | `0x1418e3db5` → `0x140bda4f8`,`0x140f9f428` (`0x140bda2f5`,`0x140f9f41a`) | host nation stadium pool / capacity requirements | host-pool 导入、决赛场地测试 | 否 |
| 37 | `STAD-ALT-TYPE` / 枚举 | `0x14190ded4` → `0x1414eacde`,`0x1424b4d3d`,`0x1425f253e` (`0x1414e9b3e` 等) | alternative-stadium type；schema 候选 `club.Calt` list item `cate`，枚举 exact map 需结合 table/property | DBC change apply / alternative stadium setup | schema enum membership；具体 `type`↔`cate` 绑定仍需谨慎 |
| 38 | `STAD-RULE` / 其它（语义未验证） | `0x1419109d6` → `0x140b443e6`,`0x140ce776f`,`0x140e0e513` | stadium/fixture rule object，schema 映射未钉死 | stadium/fixture engine setup | 否 |
| 39 | `STAD-NEED-MORE` / 容量 | `0x1418e7354` → `0x140ce7ba9` (`0x140ce7958`) | finals/host stadium pool 数量 | 安排决赛场地 | 否 |
| 40 | `REQ-MAX-CA` / 容量 | `0x1418d60cf` → `0x140f9baef`,`0x141c9cc04` | max_current_ability league requirement / player CA | League Requirements 测试 | 否 |
| 41 | `REQ-MIN-CA` / 容量 | `0x1418d60e3` → `0x140f9bb0c`,`0x14152c7db`,`0x142a40cdf` | min_current_ability / player CA | League Requirements 测试 | 否 |
| 42 | `REQ-SQUAD-ELIG` / 引用完整性 | `0x1418d606f` → `0x140f9ad91`,`0x140f9adae`,`0x14103848f` | squad_selection_eligibility + nation rule | League Requirements 测试 | 否 |
| 43 | `LEAGUE-REQ-CHECK` / 其它（测试入口） | `0x1418e3e2b` → `0x14002a4e3`,`0x1408dad28`,`0x140d69bd9` | Check Stage Requirements entrypoint | 手动测试/规则检查 | 入口，不是单条字段规则 |
| 44 | `LEAGUE-REQ-BACKUP` / 容量 | `0x1418dc76b` → `0x1408de16b` (`0x1408dde96`) | nation required-teams / backup number of teams | nation rule-group setup/test | 否 |
| 45 | `REQ-REALFIX-BEFORE` / 日期窗口 | `0x141927470` → `0x1400a2ee9` (`0x1400a2e33`) | imported real-life fixture date vs first scheduled date | fixture/database test | **否**：需要完整 schedule context |
| 46 | `REQ-REALFIX-AFTER` / 日期窗口 | `0x1419274d3` → `0x1400a3137`,`0x140a25011` (`0x1400a2e33`,`0x140a24fd1`) | imported real-life fixture date vs last scheduled date | fixture/database test | **否**：需要完整 schedule context |
| 47 | `STAGE-MAXGAMES-SET` / 容量 | `0x1418e14f1` → `0x1411da941`,`0x14136883b` | stage `max_games` | reserve child-comp stage creation | 否 |
| 48 | `STAGE-ACH-NO-STAGE` / 引用完整性 | `0x1418e14ba` → `0x14093e3ad` (`0x14093e245`) | stage achievement ranking-level row → stage ref | competition ranking info setup | 否 |
| 49 | `STAGE-NAME-MISS` / 其它 | `0x14190cb7e` → `0x140ab5a06`,`0x1411020e9` | stage name | stage rules import | 否 |
| 50 | `STAGE-FOUND-DUP` / 唯一性/一致性 | `0x14190cc98` → `0x140a6ef48` (`0x140a6ebcc`) | resolved stage slot names must agree | stage resolution | 否 |
| 51 | `STAGE-SPLIT-POS` / 条件 | `0x14193f812` → 30 refs (e.g. `0x141def97e`,`0x143836390`) | split league `split_position` | split-stage/rule group setup | 否 |
| 52 | `GROUP-NOUPPER` / 引用完整性 | `0x1418e88e1` → `0x140a25b80`,`0x143f6bc12` | promotion target upper division | league promotion setup | 否 |
| 53 | `CUP-ALLOC` / 容量 | `0x1418ee2c0` → `0x140a8c968` (`0x140a8c892`) | cup entry/team counts vs rounds | cup draw/round allocation | 否 |
| 54 | `FIX-SUBLEAGUE-TABLE` / 引用完整性 | `0x14190c0ef` → `0x140c67156` (`0x140c6710b`) | fixture → at least one sub-league table | fixture setup | 否 |
| 55 | `SQUAD-INVALID-TYPE` / 枚举 | `0x1419405f7` → `0x140d25cec`,`0x140d28d0a` | squad_selection type | squad rule load/test | schema enum membership only when unambiguous |
| 56 | `SQUAD-NUM` / 枚举/范围 | `0x1418f3b55` → `0x1414f46e5` (`0x1414f4358`) | squad-number record / `team` | squad setup | 否 |
| 57 | `RESERVE-SQUAD` / 条件 | `0x1418f7309` → `0x1408cf046` (`0x1408cee96`) | reserve comp vs domestic-division squad-selection value | reserve-team selection | 否 |
| 58 | `EDT-ARRAY-OOB` / 容量（通用防护） | `0x1418ee348` → `0x14139ae97` (`0x14139ae8e`) | generic editor container bounds; no DBC schema field | editor UI/runtime | 否；不是可映射的 archive rule |
| 59 | `EDT-NO-DB` / 其它（未验证） | string VA `0x14191186b`；无 code ref | test runner database state | 手动运行测试 | 否 |

## 4. 预检实现和双向回归

### 4.1 当前可判定规则

| preflight rule id | 判定 | 输入条件/边界 | 证据/可信度 |
|---|---|---|---|
| `PREFLIGHT-SSDS-ADD-FORBIDDEN` | Ssds 新 item 形状 + `allow_add=false` → ERROR | 只抓到可辨认的 full-new-item、无 old snapshot 操作；既有 item 更新不误报 | `stadium.xml::Ssds allow_add=false` + change apply VA `0x1414eb6c3` / setter `0x141186f72` + 已知拒绝 fixture |
| `PREFLIGHT-ENUM-OUT-OF-RANGE` | 值不属于 schema enum 的 exact allowed set → ERROR | 仅 schema 绑定唯一且枚举值完整可转整数时检查；不是粗略 min/max | `STAD-ALT-TYPE` str `0x14190ded4` / ref `0x1414eacde` + master enum table |
| `PREFLIGHT-SCHEMA-VALUE-RANGE` | 数值超唯一 min/max → WARNING | opaque、哨兵值、歧义 schema、旧快照跳过 | v4 `schema_value_out_of_range` 镜像 |
| `PREFLIGHT-DATE-START-AFTER-END` | 同一数据库记录/list item 的 schema date 对可排序时检查 start>end → ERROR | DBC 0x04/0x20 opaque date 不解码、不猜；不覆盖真实赛程相对 ±2 天规则 | str `0x14190b13b` / code `0x140b46e00`；条件实现 |
| `PREFLIGHT-DANGLING-REFERENCE` | reference ID 不在目标表 known-ID 集合 → ERROR | **必须**传 `--known-ids` 且该 entity 索引完整；默认不检查外部基础库引用，避免把“未改动的原库记录”误判悬空 | missing-competition string `0x141927101`（未取到直接 xref）+ schema `database_record_unique_id`；条件/未验证 |
| `PREFLIGHT-DUPLICATE-CHANGE` | 完全重复的 table/DBID/property/subfield/lsop/item snapshot/new-value change → WARNING | 不把同一 DBID 的不同字段/不同 Ssds 槽误判为重复；`unique id should not already be stored` 仅 string VA `0x141919356`，未找到 code xref，故是**未验证诊断**，不宣称编辑器必拒 |

模块为独立 opt-in；未改 `fmedit.py` 或 v3/v4 validator。输入 DBC decoded JSON，输出包含 `rule_id`、record path/index、table/DBID、property/subfield、VA 与证据。外部引用索引格式示例：`{"competition":["12345"],"stadium":["56789"]}`。index 不完整时不要传入；否则缺项会被视为悬空。

### 4.2 回归

输入为 README 五份产品的**实际解密 DBC 重解码 JSON**（以及单独重跑一次批量包）：

| 产品 | decoded db_changes | preflight |
|---|---:|---|
| `世界0.26.2-repacked.fmf` | 10,157 | 0 违规 |
| `世界0.26.2-records-roundtrip.fmf` | 10,157 | 0 违规 |
| `世界0.3.2-replicated.fmf` | 10,309 | 0 违规 |
| `大庆-边角看台-proto.fmf` | 20 | 0 违规 |
| `批量-世界0.3.2-边角看台.fmf`（32 球场） | 384 | 0 违规 |
| 批量包重复运行（独立复核） | 384 | 0 违规 |
| **合计** | 31,411（含批量重复一次） | **0 误报** |

双向负例由 `--self-test` 在工作区有效批量 JSON 上做内存注入，不改原档：同 DBID/字段/item 的精确重复变更、已知 ID 集之外的悬空引用、`Calt` 日期 start>end、`Calt/cate=999` 枚举越界、`Ssds` full-item 插入（allow_add=false）。五类各自捕获对应 rule id，**5/5**。

机器结果：`reports/editor_schema/editor_preflight_regression.json`、`reports/editor_schema/editor_preflight_selftest.json`。可重跑：

```powershell
python -I scripts/editor_preflight.py --self-test --output reports/editor_schema/editor_preflight_selftest.json
python -I scripts/editor_preflight.py `
  reports/editor_fmf/dbc_decoded/preflight/readme1/世界0.26.2.json `
  reports/editor_fmf/dbc_decoded/preflight/readme2/世界0.26.2.json `
  reports/editor_fmf/dbc_decoded/preflight/readme3/世界0.3.2-replicated.json `
  reports/editor_fmf/dbc_decoded/preflight/readme4/大庆-边角看台-proto.json `
  reports/editor_fmf/dbc_decoded/preflight/readme5/批量-世界0.3.2-边角看台.json `
  reports/editor_fmf/dbc_decoded/preflight/批量-世界0.3.2-边角看台.json `
  --output reports/editor_schema/editor_preflight_regression.json
```

## 5. 明确未覆盖项

1. `REQ-REALFIX-BEFORE/AFTER` 的 ±2 天校验必须有完整 scheduled fixture window；单独 DBC change rows 不含此上下文。
2. Cup Xmas、stage/fate/group/cup/squad 等大部分条件是规则引擎运行时结构，不可从一个局部 change archive 完整重建；无 VA+schema 明确字段映射的一律不模拟。
3. 外部 database reference 在 DBC 中通常指向基础库，而不一定由当前 archive 新增；无完整目标 ID 索引时不能说是 dangling。
4. Date wire 0x04/0x20 等在现存材料中仍是不透明类型；只对直接数值/ISO 日期进行可排序比较。
5. “唯一 ID”字符串无 code xref；精确重复 change warning 用于筛查，不作为硬拒绝预测。
6. 因没有集中 rule table，59 是本轮已定位/分组的候选条目，不是整个 editor.exe 的数学完备规则总数。预检的 0 违规是静态筛查结果，绝非 L4 编辑器加载验收。

## 6. 强 AI 独立工作区并入的引擎规则（2026-11-15 收官合并）

外部强 AI 工作区（现 `reports/strongai_rules/`，原 fm24_edgetemp）从 editor.exe 独立反编译出 5 条规则，全部带 VA 与 Hex-Rays 伪代码证据（完整伪代码见 `reports/strongai_rules/reports/ENGINE_RULES.md` 与 `ida_rule_decompilation.json`）。并入后索引条目 59+5=**64**（未与本表 §2/§3 求重——5 条均为规则行为级，独立来源）：

| 规则 | VA | 语义 | 覆盖状态 |
|---|---|---|---|
| LEAGUE-REQ-BACKUP | `sub_1408DDCC0` | 联赛实际规模变化且 required-teams fallback 槽位未设→报错要求 backup number of teams | 预检未覆盖（需 required_teams 解析器，见 strongai_rules 的 rule_explainer） |
| STAGE-DUP-INDEX | `sub_140981550` | 重复 index 非无条件唯一检查——还要阶段对象 vtable+640 谓词返回 false 才报错；谓词语义未恢复 | 标注 review，不硬拦 |
| REQ-STAGE-GAMES-RANGE | `sub_140C68830` | 引擎独立计算实际最少/最多联赛场次，须落在 expected range（含 min>max 报错） | 预检未覆盖（expected range 字段映射未恢复） |
| REQ-TEAMS-RANKING | `sub_140934CF0` | 每条 ranking-level 必须解析到适用 league stage；汇总预期人数与实际队伍数比较 | 预检未覆盖 |
| REQ-RANKING-STAGE-RESOLVE | `sub_14093B0C0` | ranking-level→stage 解析失败即报错 | 预检未覆盖 |

配套语料结论（同工作区）：56 国 basic XML 共 1,224 条 required_teams 记录，`-1` 为候选"未设上限"哨兵；`use_min_or_max` 端点规则、backup_teams 统计见 `reports/strongai_rules/reports/REQUIRED_TEAMS_AUDIT.md`。这 5 条优先作为 b31 执行器工作与生成器预检的下一步输入。
