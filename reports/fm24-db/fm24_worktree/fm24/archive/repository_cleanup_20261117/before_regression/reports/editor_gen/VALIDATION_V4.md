# VALIDATION_V4.md — editor.exe 隐藏测试规则镜像 + 依赖/值域激活（校验器 v4）

分支：校验增强④（schema 依赖语义化 + exe 隐藏规则镜像 → 预判"编辑器为什么拒绝"）。日期：2026-11-15。
前提不变：只读游戏目录/用户文档，输出只写工作区，`python -I`，不启动游戏/编辑器。工具链 Python 3.12 标准库；`editor_rule_scan.py` 的引用扫描另用工作区已有的 numpy+capstone（缺失时该脚本不可用，校验器本体不受影响）。

## 0. 结论总览

| 项 | 结果 |
|---|---|
| exe 隐藏规则侦查 | editor.exe 字符串池 + rip 相对引用扫描（`scripts/editor_rule_scan.py`）：**71 个规则种子，69 个定位到代码引用**，规则清单 ≥20 条全部带 VA 证据（§2 表）；机读 VA 证据常量 58 条 |
| v4 自动化规则 | `scripts/editor_dep_checks.py`：3 层 —— schema 依赖（统计+条件缺失 INFO）、schema 值域（1,224 字段 min/max）、exe 镜像规则（4 条自动化：olvl 快照/槽位唯一/fixture plan 互斥/db_change 值域） |
| 真实数据回归 | **8 份用户 XML + 13 份用户 DBC 档案 + 官方 Stadium improvements：0 ERROR、0 新误报**（v4 相对当前代码的 v3 基线只增加 INFO 级 `conditional_field_missing`，且全部命中已知被拒的手写插入形状） |
| 已知被拒 fixture | `ssds_corner_add.xml` 保持 `FAIL`（1 ERROR `db_change_add_to_no_add_list`，默认模式与 `--tests db` 均成立）；v3 拦截不回退 |
| 预判清单 | `validation_v4/批量-边角看台-预判清单.md`：7 个"编辑器可能挑剔的点"+ 快速判读表；已链接进 `batch_corner_stands/实测说明.md` |
| 边界 fixture | `fixtures/edge_cases_v3.xml`：0 ERROR，v3 的 4 个 WARNING 原样保留 + 2 条新增 INFO（Nagr/Ssds 合成插入缺依赖字段，符合预期） |

## 1. 方法

### 1.1 exe 侦查（复用 EXE_ENUMS.md 方法，未走 IDA）

1. `ida/editor.i64` 打开失败（"Database is empty / error 4"，数据库损坏），且另一并行会话正占用 IDALIB（fm.* 松散文件在写）。**沿用上一轮验证过的 capstone 手工反汇编路线**。
2. `scripts/editor_rule_scan.py`（新）：
   - 从 editor.exe（只读副本 `input/editor.exe`）提取 ASCII 字符串池（VA 段 0x1418d5000–0x141960000），以 71 条"规则措辞"为种子（must/should/invalid/missing/already…，覆盖 stadium/comp/league/cup/fixture/squad/editor-guard 8 个域，种子全文见 `validation_v4/evidence/strings_domain_asserts.txt`）；
   - 每条种子向前扩展到完整断言串（lea 目标是整串起点），在两个可执行段（.rdata raw 0x600–0x1758600、.reloc raw 0x1af8a00–0x467f200）做 **rip 相对 disp32 引用扫描**（numpy 向量化，与 `exe_enum_probe.py` 同法）；
   - 命中点做**对齐校正反汇编**（多起点尝试直至覆盖引用地址的指令解出正确的 rip 操作数），提取窗口内 cmp/test 立即数、**schema 字段 4cc 立即数**（含反序存储形式）、同函数内引用的全部兄弟字符串（"错误字符串表"）；
   - 指针表扫描：.rdata 中指向字符串池的连续 qword ≥4 才算表——**结果为 0**，证明 editor.exe 的规则消息全部经代码内 lea 引用，无独立错误字符串表。
3. 输出：`validation_v4/exe_rule_evidence.json`（每规则：完整串 VA、代码引用 VA 列表、函数起始估计、窗口/函数级常量与兄弟串）+ `exe_rule_evidence.md`（摘要表）。
4. 深挖样例：变更应用分派函数 0x1414eb608（`evidence/disasm_change_apply_1414eb608.txt`）——同函数内可见 `Invalid change type`（0x14190e157）守卫（`cmp edx,0x76c` + `and 0x1ff`/`cmp 1`）与 `Old stadium doesn't match with current entry`（0x1418d64ae）快照比对；球场面板 S 属性二叉分派（0x141186900–0x14118805b）中 `cmp ebx,'Ssds'` @0x141186f72 → Ssds 处理器 0x141187a93。

### 1.2 schema 依赖/值域激活

- master.json：**1,295 个字段带 dependencies、34 个带 hidden_dependencies**（后者全部在 basic league format/dates/playoffs 家族，条件只有 `equals active_comp/inactive`）。依赖条件操作符分布：exists 1367（936 false/431 true）、not_equals 839、equals 540、contains 8、does_not_contain 4、其余 5。
- 真实数据覆盖统计（v4 `dependencies` 层，§4 表）：依赖型字段在 8 份用户 XML 中实际出现 40 种（世界系）／37 种（中国入欧洲），如 `competition`(46)、`minimum/maximum_number_teams`(14+14)、`capc/seat`(各 128)、`day_of_week`(51)、`qualified_type`(53) 等。
- 值域：1,224 个字段同时带 min/max（如 stadium `capc 0..100000`、`sage 0..200`、`indx` 枚举 0..7、comp test 年份 `1990..2100`）。

### 1.3 校准过程（误报→0 的三次迭代，如实记录）

初版直接套 schema min/max + 依赖告警，在真实通过的数据上产生 4–23 条/文件误报，全部修正：

1. **哨兵值**：真实通过数据中 `top_position=0`、`group_index=0`、`number_places=0`、`discipline_index=-1` 均为"未使用/无"语义 → 哨兵集合 {0, -1}；官方 SI 的 olvl `sage=255`（0xFF"未知"）→ 补 255。
2. **olvl/odvl 豁免**：官方 SI olvl 快照出现 `sage=58362`（uint16 wire 真值），远超 schema UI 范围 0..200 —— 快照是数据库原始状态镜像，不是 UI 输入 → 依赖评估与值域检查都跳过 olvl/odvl 子树。
3. **歧义绑定豁免**：`maximum_number_teams` 等码被多个面板复用且范围不同（2..50 vs 用户实际 54 且通过）→ 同码多源或范围不一致时跳过值域检查。

## 2. exe 隐藏规则清单（每条带 VA 证据）

证据 = 字符串在 editor.exe 的 VA（E-str）+ 引用它的代码 VA（E-ref）/函数估计（E-fn）。完整机读证据：`validation_v4/exe_rule_evidence.json`；72 种子全表：`exe_rule_evidence.md`。以下 24 条按域分组（★ = 已自动化进 v4 校验器）。

**A. 变更应用守卫（与本次实测最直接相关）**

| # | 规则 | E-str | E-ref / E-fn |
|---|---|---|---|
| 1 | 球场更新前快照必须匹配当前条目，否则该变更不应用（"Old stadium doesn't match with current entry"） | 0x1418d64ae | 0x1414eb6c3 / fn 0x1414eb608 |
| 2 | 变更类型守卫：版本/类型词不满足时报 "Invalid change type"（`cmp 0x76c`+`and 0x1ff`/`cmp 1`） | 0x14190e157 | 0x1414eb798 / fn 0x1414eb608 |
| 3 | Ssds 有专用面板分派（S 码二叉搜索，`cmp ebx,'Ssds'`）→ 槽位更新走专用处理器而非通用列表操作 | 0x141186f72(cmp) | → 0x141187a93 / fn 0x141186900..0x14118805b |

**B. 球场/看台（league requirements 测试族）**

| # | 规则 | E-str | E-ref / E-fn |
|---|---|---|---|
| 4 | requirement key `maximum_stadium_capacity`：球场容量上限 | 0x1418d62d8 | 0x1405c29e2 / fn 0x1405c291c, 0x140f98d00 |
| 5 | `minimum_stadium_capacity` | 0x1418d62f1 | 0x140f98d65 / fn 0x140f98d00 |
| 6 | `minimum_b_team_stadium_capacity` | 0x1418d630a | 0x140f98dbc / fn 0x140f98d00 |
| 7 | `minimum_stadium_seating_capacity`（坐席容量下限 → seat=true 槽位） | 0x1418d632a | 0x140f98e4d / fn 0x140f98d00 |
| 8 | `minimum_stadium_seating_percentage_capacity` | 0x1418d634b | 0x140f98e6a / fn 0x140f98d00 |
| 9 | `minimum_stadium_used_capacity`（used capacity → iuse） | 0x1418d6377 | 0x14084aa6e / fn 0x14084aa47, 0x140f98d00 |
| 10 | `stadium_requirements_are_recommendations` 开关（把球场要求降级为建议） | 0x1418e6a51 | 0x140f98d48 / fn 0x140f98d00 |
| 11 | 主场池守卫：min capacity < min seating capacity 时忽略该要求 | 0x14193a284 | 0x14095fe3a / fn 0x14095fe3a |
| 12 | league requirements 测试入口（"Testing league requirements..."，同函数引用 city/club 等键） | 0x14193ac05 | 0x1405f0c25 / fn 0x1405f0747 |
| 13 | 联赛要求不满足 → 编辑器警告 "Rules disabled for [%nation#1]" | 0x1418e16e0 | 0x140099e3a / fn 0x140099d1a |

**C. 赛制/阶段结构**

| # | 规则 | E-str | E-ref / E-fn |
|---|---|---|---|
| 14 | stage index 重复（"stage already found at index"） | 0x1418d9bcc | 0x140981e38 / fn 0x140981c2f |
| 15 | lowest_ranking_level ≤ highest_ranking_level | 0x1419021b6 | 0x141eebbe3 / fn 0x141eebb73, 0x142a60cc4(.reloc) |
| 16 | ranking level priority 必须声明 lowest/highest（两条） | 0x1418d5f00 / 0x1418d5f45 | 0x140950e2b / 0x140950c0b, 0x140950c0b / 0x14095094b |
| 17 | highest_position_possible ≤ lowest_position_possible（倒序位次） | 0x14191150b | 0x140c08c5f / fn 0x140c083c5 (league_stage.cpp check_league_fates) |
| 18 | 阶段实际 min/max 场次必须落在声明区间（"doesn't fit inside expected range"） | 0x14192668f/0x1419266f7 | 0x140b0e619 / fn 0x14049bdbc, 0x140c689d8 (calculate_min_and_max_league_games) |
| 19 | 球队数 = 排名推导期望值（"doesn't match expected number of teams from rankings"） | 0x14193d710 | 0x1413bb2f0 / fn 0x140934cfc (rank_teams) |
| 20 | 虚拟 stage 只能挂子竞争（"stages should not be added virtually to parent comps"） | 0x1418fea66 | 0x140936a8b / fn 0x140936a1c (add_virtual_stage) |
| 21 | sub-league 位置窗口 ≤ 组内球队数；"results against top N teams" 的 N ≤ 球队数 | 0x1418f4d7c / 0x1418f4d3a | 0x1409ddf49 / fn 0x1409ddc50 (calculate_group_sub_league) |
| 22 | 升降级/附加赛名额跨级一致（playoff=division、promoted、lower division 三条 match 规则） | 0x1418fddb4 / 0x1418fb894 / 0x1418fb92b / 0x1418fb9c4 | 0x140910776 / 0x14090f6b5 / 0x14090f569 / 0x14090f414 / fn 0x140910171, 0x14090f65a |
| 23 | group 球队数/排序/max stages 合法 | 0x1418e852a / 0x1418f3399 / 0x1418fa31d | 0x1410eb840 / 0x1408eae09 / 0x1409bb3f0（get_rules_for_year 函数内含 4cc 立即数 cnti/comp/enyr/styr/type/year） |

**D. 杯赛/赛程/阵容**

| # | 规则 | E-str | E-ref / E-fn |
|---|---|---|---|
| 24 | 单败轮不得设客场进球规则；三局两胜必须有决胜规则；首回合不得带决胜（CUP_SETTINGS::validate_round 三条同函数） | 0x1418ed56b / 0x1418f37c5 / 0x1418f377e | 0x140add34d / 0x140add8d8 / fn 0x140add34d (cup_stage.cpp) |
| 25 | 次回合必须有决胜规则 | 0x141910a3f | 0x140317cf0 / fn 0x140317b17 |
| 26 | 杯赛日期不得落在圣诞窗口（"Cannot have date around Xmas"） | 0x1418eeb83 | 0x140becac0 / fn 0x140beca64 |
| 27 | fixture_plan 预设与自定义 plan 互斥（group_stage.cpp import_settings） | 0x14190f570 | 0x140bd5bc4 / fn 0x140bd59fc |
| 28 | 自定义 plan 要求联赛 no-randomise 规则 | 0x1418e12ba | 0x140c8f11e / fn 0x140c8eedd |
| 29 | 赛程日期区间 start ≤ end；day offset 合法（fixture_rules.cpp，7 处引用） | 0x14190b13b / 0x1418e0fb1 / 0x1418e0ff9 | 0x141056958 / 0x140b5d671.. |
| 30 | squad selection 规则数值上限 11 人；homegrown 类型需要 nation 规则支撑 | 0x14191099e / 0x14190d44a | 0x140cc1a69 / 0x140d25cec |

**E. 编辑器护栏（加载/测试运行）**

| # | 规则 | E-str | E-ref / E-fn |
|---|---|---|---|
| 31 | 只接受加密 DBC 的目录（"Attempting to load a non-encrypted DBC…"） | 0x141940e00 | 0x140f576cc |
| 32 | format 文件符号必须已注册（"found unregistered symbol … need to rebuild editor exe"） | 0x141908c33 | 0x140105140 |
| 33 | 跑标准测试前必须保存全部未存文件；测试需指定联赛；需已加载数据库（测试运行器内含 ETtf/ETts/ETCS 4cc 立即数 = 数据库测试记录码注册证据） | 0x1418e3743 / 0x1418dce30 / 0x14190bfad | 0x1400132c8 / 0x14004734d / 0x14009cf3a |
| 34 | 编辑 XML 规则文件时禁止改数据库记录（编辑模式互斥，两条镜像） | 0x1418ec77b / 0x14191843e | 0x14001d0d1 / 0x14030eda7 |
| 35 | 数据库测试：授权守卫（统计无授权联赛球员照片数） | 0x1418ea389/0x1418ea3c7 | 0x14015edfb |

（§2 共列出 35 条去重后的具体规则；机读种子 71 个，其中 69 个取得代码引用；仅 `Cannot make database changes whilst editing xml files` 与 `ERROR: no database available` 两条未找到 rip 相对引用——推测经寄存器间接或被虚拟化代码引用，串 VA 本身仍是证据。）

## 3. v4 自动化规则集（`scripts/editor_dep_checks.py`）

| 层 | 检查 | 级别 | 语义 |
|---|---|---|---|
| L1 依赖 | `dep_not_satisfied`/`hidden_dep_not_satisfied`（v3 原有，未动） | WARNING | 序列化了 UI 条件未满足的字段 → 非编辑器手笔 |
| L1 依赖 | `conditional_field_missing`（新，INFO） | INFO | 触发条件满足但依赖字段缺失；白名单限定 stadium_stand 家族（exis=true → capc/cond/sage/iuse/tclo/seat/roof/rofs/tunn/reno），按 (family,path,missing-set) 聚合 |
| L1 依赖 | 统计 | - | 每文件输出依赖字段覆盖、满足/不满足计数、hidden 违规计数（进 `v4_checks.dependencies`） |
| L2 值域 | `schema_value_out_of_range` | WARNING | 唯一 schema 绑定 + 非哨兵 {0,-1,255} + 非 olvl/odvl 的标量越界；db_changes 信封字段豁免 |
| L3 exe | ★`exe_stadium_update_without_old_snapshot` | WARNING | table 21 lsop=1 更新缺 olvl（规则 #1 镜像；官方 15,319 条全部带 12 字段快照） |
| L3 exe | ★`exe_stadium_duplicate_slot_index` | WARNING | 一个 Ssds 列表内 indx 重复（规则 #3 + indx 枚举 0..8 槽语义） |
| L3 exe | ★`exe_fixture_plan_conflict` | WARNING | group_stage_fixture_plan 预设与 group_custom_fixture_plan 列表同时非空（规则 #27 镜像） |
| L3 exe | ★`db_change_value_out_of_field_range` | WARNING | lsop=1 更新的 value 越过 id 标记字段（4cc 解码）的 schema 范围（capc 0..100000 等；哨兵豁免同 L2） |

v3 本体行为零改动：`editor_validate.py` 只新增 import、`run_v4_checks` 调用（可 `--no-v4` 关闭）、`validator_version=4` 与 `v4_checks` 输出；v3 的审计与告警代码全部原样。`editor_db_tests.py` 的调用签名不变。

## 4. 回归结果

### 4.1 用户 8 XML（v4 vs 当前代码的 v3 基线 `--no-v4`）

| 文件 | v3base | v4 | 新增 |
|---|---|---|---|
| 世界0.26.1 / 世界0.3.2 / 中国入欧洲 / config / _debug_Csti_alias / _debug_Ssds_nested_full | 0E | 0E | 无 |
| 世界0.3.2-球场修复 | 0E/118W | 0E/118W | +2 INFO conditional_field_missing（128 条手写插入，**已知被拒形状**） |
| _debug_Ssds_exchange_test | 0E/2W | 0E/2W | +2 INFO（合成交换测试缺 8 个依赖字段，合成文件预期） |
| 全部 | - | - | **0 新 ERROR、0 新 WARNING** |

依赖覆盖统计（世界0.26.1）：40 种依赖型字段 / 178 处（153 满足、25 序列化但条件不满足、6 处 hidden_dep 不满足——均为统计，v3 告警代码未重复触发）；值域检查 392 处 0 违规；中国入欧洲 962 满足/89 统计性不满足、值域 629 处 0 违规。

### 4.2 DBC 档案（12 份用户 + 官方 Stadium improvements，经 lenient 审计投影 `dbc_xml/*.audit.xml`）

| 档案 | 记录数 | 结果 |
|---|---|---|
| Stadium improvements（官方） | 16,024 | **PASS_WITH_WARNINGS 0E**（仅 debug_only 聚合 1W + 4 处投影噪声 field_code_not_in_schema） |
| 世界0.25 / 0.25a / 0.26 / 0.26.1 / 0.26.2 / 0.26.2-test / 0.3 / 0.3.1 / 0.3.2 / 中国入欧洲 / 大庆-边角看台-proto / 工农杯 / 英格兰入欧+无劳工证+12-5 | 9,348–10,309（小档案 11–217） | **全部 0 ERROR**；0.26+ 时代档案各 2 条 INFO conditional_field_missing（即用户 128 条手写边角看台插入尝试——已知被拒数据的指纹，非误报） |
| 值域 | - | SI 值域检查 0 违规（olvl 豁免后）；0.26.1 的 128 处 shape-A 值 0 违规 |

注：审计投影对旧档案的 opaque wire 类型（0x04/0x20/0x0d）按无符号标量投影（`editor_v4_regression.py` 内 lenient 投影器，不改动 `batch_corner_stands.py` 本体）；SI 的 3 条 `byte_type0d` 信封值由此保持可解析。

### 4.3 已知被拒 fixture 与边界

| 输入 | v3 | v4 | 判定 |
|---|---|---|---|
| `reports/qa/fixtures/ssds_corner_add.xml`（默认模式） | FAIL 1E/2W | **FAIL 1E/3W**：ERROR 不变，新增 WARNING `exe_stadium_update_without_old_snapshot`（该插入形状本就无 olvl，方向一致）+ 2 INFO | **v3 拦截保持** |
| 同上 `--tests db` | FAIL 1E | FAIL 1E，`database_test_mirror.static_check_summary.errors=1` | 保持 |
| `fixtures/edge_cases_v3.xml` | 0E/4W | 0E/4W + 2 INFO | v3 §4.3 边界行为不变 |
| `validation_v4/negative_case_v4.xml`（合成负例：capc=200000、无 olvl） | - | WARNING `db_change_value_out_of_field_range` + 2×`exe_stadium_update_without_old_snapshot` | 4 条自动化规则全部可触发 |

误报率：**12+1 档案 + 8 XML 上 0 条 v4 误报**（新增 issue 全部为 INFO 且只命中已知被拒/合成形状）；v4 相对 v3 基线在真实通过数据上的告警增量为 0。

### 4.4 批量产物（预测输入）

`批量-世界0.3.2-边角看台-validator_projection.xml`：PASS_WITH_WARNINGS（仅既有 debug_only 聚合），v4 三层全部干净：384 条全 `update_item_field`、capc 显式值域检查 128/128 通过、384/384 带 12 字段 olvl、无重复槽位。官方 SI 形状对照：激活空槽触达字段 `{capc,exis,seat}` 为官方多数派形状（705 槽），本批 128 槽全部同形。

## 5. 产物清单

| 路径 | 内容 |
|---|---|
| `scripts/editor_rule_scan.py` | exe 规则种子→引用→函数特征扫描器（新） |
| `scripts/editor_dep_checks.py` | v4 三层规则模块（新；EXE_EVIDENCE 58 条 VA 证据常量） |
| `scripts/editor_v4_regression.py` | 回归运行器（新；8 XML 双跑 diff + 14 档案投影校验 + fixture + batch） |
| `scripts/editor_validate.py` | 最小接入（v4 调用、`--no-v4`、validator_version=4；v3 行为不变） |
| `validation_v4/exe_rule_evidence.json/.md` | 机读规则证据（串 VA/引用 VA/函数/常量/兄弟串） |
| `validation_v4/evidence/` | 字符串挖掘清单 ×4、0x1414eb608 变更应用函数反汇编、0x1415e7f10 看台处理器反汇编 |
| `validation_v4/regression_summary.json` + `xml_runs/`、`dbc_xml/`、`db_mode/` | 全部回归原始输出 |
| `validation_v4/批量-边角看台-预判清单.md` | 实测预判（7 挑剔点 + 判读表；已链入 `batch_corner_stands/实测说明.md`） |
| `validation_v4/batch_projection_v4.json`、`negative_case_v4.*` | 批量 v4 报告、自动化规则负例验证 |

## 6. 已知边界

1. 规则措辞 → schema 字段码的映射只有一部分被钉死（fixture_plan、split_position、away_goals 等）；§2 中 C/D 组多数规则是"引擎结构守卫"，其操作对象是运行时对象而非 XML 字段，故未自动化——误报风险不可控的部分一律只报告不拦截。
2. `Invalid change type` 的 `0x76c`/`0x1ff` 常量语义未定（0x76c=1900 在 exe 有 131 处比较，无法唯一归因）；version=3569 与官方一致是经验性依据。
3. 依赖统计的"条件不满足"计数 ≠ 编辑器拒绝：依赖条件引用的上下文可能由 UI 状态而非记录本身决定；v3 的同名 WARNING 逻辑与范围保持原样。
4. IDA 数据库 `ida/editor.i64` 损坏（打开报错 4）；本轮全部证据来自 capstone 静态反汇编。若需 Hex-Rays 级确认（如 0x76c 语义），需重建 editor.i64。
5. 预判清单 P1–P7 是静态分析能给出的最远端点；真实加载行为仍以实测为准（这正是本轮的目标输入）。
