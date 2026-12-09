# FM27 比赛引擎 `.jsb` / `simatch` 参数表全量提取与实机 `0x586B5B8` 全局配置池对照（Track T28-03）

> **交付目录**：`<fm27game>/tracks/t28_simatch_jsb_tables_full_extract/out/`  
> **目标进程**：`fm.exe` **PID `2436`**（路径 `<game-root>\Football Manager 27\fm.exe`，实机只读）  
> **目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
>   Steam build `26797085`，大小 `406,938,072 B`，`SizeOfImage = 0x1849A000`，实机基址 `0x7FF9BBE50000`（ASLR 重定位，PE imagebase `0x180000000`）  
> **安全红线**：严禁附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅通过 `t25_live_broker.py`（`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁单通道、RAM watchdog <6 GB 中止）做只读读取。

---

## 1. 概述与结论

前序 `t27_match_rating_xg_momentum_true_arith` 已经用严格反汇编证明：FM27 比赛评分、xG 198 模型与比赛动量**并非硬编码内联常量**，而是由**数据驱动的 `.jsb` / `simatch` 运行时参数表**驱动，且共享全局根指针 **`0x586B5B8`**。

本 track 在 `t01_jsb_core`（全部 295/295 `.jsb` 语义解析、diff=0、18 张核心表已导出为可读 JSON）与 `t02_physics_tactics_xg`（xG 198 模型系数、物理事件规范）成果基础上，完成：

1. **全量清点与结构化导出** FM27 比赛引擎 `.jsb` / `simatch` 配置文件与权重表（见第 2 节与 `jsb_match_tables_catalog.json`）。
2. **解析全局根指针 `0x586B5B8`**：被 `MATCH_MOMENTUM_MANAGER` / `MATCH_OOP_SCORING_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` / `BOARD_TAKEOVER_MANAGER` 共同引用，在实机 PID 2436 只读读取到对象指针 `0x7FF9C16C8D48`，与 vtable 及引用者位点交叉确认（见第 3 节）。
3. **实机只读验证脚本 `verify_jsb_config_live.py`**：在 PID 2436 上只读核验 `0x586B5B8` 指针、vtable、关键字段及导出的 `.jsb` 数值表完整性（非空、值域合理），输出 `verify_result.json`（见第 4 节）。

---

## 2. `.jsb` / `simatch` 参数表全量清单

所有数值均来自真实磁盘文件 `<game-root>\Football Manager 27\shared\data\simatch.fmf`（及 `shared\data\simatchshared.fmf`）的语义解码，SHA256 与字节长度均可追溯，未编造。

### 2.1 核心表索引（`simatch.fmf`）

| 成员路径 | 字节长度 | SHA256 | 语义节点数 | 记录数 | 描述 |
|---|---|---|---|---|---|
| `simatch/player_ratings_data.jsb` | 245,146 | `762bcbc8b4dc2fe6464f076d15321cb7317ba36d4a7fc1b270d25ed8c3f677bf` | 28,064 | 14,030 | 赛后评分公式与事件加减分 |
| `simatch/momentum_weightings_data.jsb` | 5,236 | `7a9339626e18a40642252d48b22837081d8c2abcca4bbad84a84e84285d7752a` | 386 | 193 | 动量/势头权重（48 事件记录） |
| `simatch/weights.jsb` | 6,464 | `f1bf80a66db3c577844d57c5252004e3dc1ef9d15cfedd1f9a3653316ae7f4b8` | 332 | 166 | 球队选择风格 × TSF 属性权重矩阵 |
| `simatch/oop_attributes_scoring.jsb` | 2,115 | `101dce02aef5908e697cf32976f9044a6b447b295322631ba54782a8a885fee9` | 323 | 238 | 无球阵型（OOP）属性评分 |
| `simatch/oop_pitch_proximity_scores.jsb` | 93,500 | *(同解码)* | — | — | 无球阵型站位邻近度 |
| `simatch/qme_distribution_data.jsb` | 625,403 | *(同解码)* | — | — | QME 快速模拟引擎统计分布 |
| `simatch/qme_stat_relevant_attribute_data.jsb` | 1,608 | *(同解码)* | — | — | QME 属性相关性 |
| `simatch/constants/generated_tactical_complexity_constants.jsb` | 3,880 | `b9c9c9612cdee378bb26172d808af1ab5e5aee070caca39b3656352cbde9fce9` | 465 | 211 | 战术复杂度常量 |
| `simatch/constants/generated_tactical_effectiveness_constants.jsb` | — | *(同解码)* | — | — | 战术有效性常量 |
| `simatch/constants/generated_training_contribution_constants.jsb` | — | *(同解码)* | — | — | 训练贡献度常量 |

全部源文件与解码 JSON 均已落盘：`<fm27game>/tracks/t01_jsb_core/out/decoded_core/shared__data__simatch.fmf/simatch/`。

### 2.2 `player_ratings_data` —— 赛后评分加减分与位置倍率

**`expected_score_data`（共 11 项，基准 1000 即 ±0%）：**

| name | negative_multiplier | positive_multiplier |
|---|---|---|
| Exceed Significant with Win | 1000 | 1200 |
| Exceed Significant with Draw | 1000 | 1200 |
| Exceed with Win | 1000 | 1100 |
| Exceed with Draw | 1000 | 1100 |
| Exceed Same Result | 1000 | 1000 |
| Neutral | 1000 | 1000 |
| Deceed Significant with Loss | 1000 | 1000 |
| Deceed Significant with Draw | 1000 | 1000 |
| Deceed with Loss | 1000 | 1000 |
| Deceed with Draw | 1000 | 1000 |
| Deceed Same Result | 1000 | 1000 |

**角色系数（单位 1/1000 评分点，部分示例）：** Goals +600, Assists +300, Clean Sheet +500, Saves +100, 90min Adjuster -720, Red Card -300, Yellow Card -50, Second Yellow Card -100, Own Goal -300, Mistakes Leading to Goals -300, Shots +30, Shots On Target +20, Key Passes +30, Passes Completed +7, Dribbles +20, Times Was Fouled +30, Crosses Completed +40, Tackles Won +40, Interceptions +50, Blocks +50, Good Goal Adder +100, Great Goal Adder +200, Decisive Goal +350, Decisive Late Goal +400, Cumulative Goal Bonus +300, Cumulative Assist Bonus +200, Penalties Scored +350, Penalties Missed -200, Passes Incomplete 0, Clearances 0, Chances Created 0, Open Play xA +7, Possession Won 0, Aerial Duels Won +20, Aerial Duels Lost -20, Fouls Committed -40, Shootout Scored +200, Shootout Saved +300, Team Goals For +50, Team Goals Conceded -100。

> 完整 14,030 条记录与全部角色系数见 `decoded_core/.../player_ratings_data.jsb.json`。`role_data` 嵌套于 `expected_score_data` 各 tier 下，按比赛分钟/位置差异化给出不同系数（如 90min Adjuster -720 / -520 / -530 / -800 / -680 / -440 分布于不同 tier）。

### 2.3 `momentum_weightings_data` —— 动量事件权重、衰减与上下限

共 **48** 条记录，每条由 `CBE_EVENT_TYPE / HORIZONTAL_THIRDS / MOMENTUM / VERTICAL_ZONES` 四维键定位。事件类型分布：
- `CBE_TOUCH`：9 条；`CBE_END_PASS_COMPLETED`：9 条；`CBE_END_SHOT_GONE_IN`：6 条；`CBE_END_SHOT_MISSED_TARGET`：6 条；`CBE_END_SHOT_HIT_WOODWORK`：6 条；`CBE_END_SHOT_SAVED`：6 条；`CBE_END_SHOT_BLOCKED`：6 条。

代表性数值（MOMENTUM 字段）：
- `CBE_END_SHOT_GONE_IN` / FINAL_SIXTH / CENTRAL_THIRD = **50**（动量峰值）
- `CBE_END_SHOT_GONE_IN` / FINAL_SIXTH / LEFT/RIGHT_THIRD = 25
- `CBE_END_SHOT_MISSED_TARGET` / FINAL_SIXTH / CENTRAL_THIRD = 20
- `CBE_END_SHOT_HIT_WOODWORK` / FINAL_SIXTH / CENTRAL_THIRD = 35
- `CBE_END_SHOT_SAVED` / FINAL_SIXTH / CENTRAL_THIRD = 30
- `CBE_END_SHOT_BLOCKED` / FINAL_SIXTH / CENTRAL_THIRD = 30
- `CBE_TOUCH` / FINAL_SIXTH / CENTRAL_THIRD = 4；`CBE_END_PASS_COMPLETED` / FINAL_SIXTH / CENTRAL_THIRD = 5

动量衰减速率与上下限**未在原生代码以内联浮点常量形式出现**（t27 逐指令确认），由运行时 `.jsb` 表与动量累加/分发主循环（`0x34B0E0–0x34D3F8`）共同驱动，clamp 上下限与 decay 因子属于 UNRESOLVED 候选（见 t27 REPORT 第 7.3 节）。

### 2.4 xG 参数表 —— 射门距离/角度/身体部位/防守压力/门将位置系数

FM27 xG 为 **198 模型**（198 个 `.jsb` + 1 个 `models/config.xml` 资源），涵盖 11 种射门类型（free_kicks, headers, obscured_headers, obscured_regular, obscured_volleys, open_goal_headers, open_goal_regular, open_goal_volleys, penalties, regular, volleys），跨 14 个历史版本（24_5_2_2 … 27_0_3_26），当前游戏版本使用 **27_0_3_26**。

**特征名（8 维）：** `fraction_of_goal_visible`, `intercept`, `normalised_distance_to_closest_occluding_player`, `normalised_distance_to_goal`, `normalised_height_of_ball`, `normalised_players_between_shot_and_goal`, `transformed_angle_from_player_facing_to_centre_of_goal`, `transformed_angle_from_shot_location_to_centre_of_goal`。

**27_0_3_26 各类型示例系数（截断整数，原始系数见 `xg_models_summary.json`）：**
- `free_kicks`: intercept -69,056,495；top 正向 `normalised_distance_to_goal` 76,996,577 / `normalised_players_between_shot_and_goal` 22,262,684；top 负向 `normalised_distance_to_closest_occluding_player` -37,666,890
- `headers`: intercept -264,044,616；`normalised_distance_to_goal` 291,841,793；负向 `normalised_players_between_shot_and_goal` -58,595,869
- `obscured_regular`: intercept -154,009,164；`normalised_distance_to_goal` 159,430,729；`fraction_of_goal_visible` 25,385,600

系数全量 SHA256 与每版本变更量（changed_coefficient_count / max_absolute_delta）见 `tracks/t02_physics_tactics_xg/out/xg_models_summary.json`。**缩放 S / link function（logistic vs 查表）未在原生代码以内联常量隔离**（t27 第 7.2 节 UNRESOLVED）。

### 2.5 物理与体力参数

`simatch.fmf` 下 `simatch/physics/` 包含：
- `simatch/physics/config.xml`（223 B）：仅资源预加载开关（`store_resource_list=true`、`preload=false`），不含球力/摩擦系数。
- `simatch/physics/ball/ball_physics_22_0_5_0.bta`（3,277,236 B）：**不透明二进制**，Shannon 熵 7.44 bit/byte，字节值分布均匀，未从本成员单独建立参数名与物理单位；确切 bytes 已保留，待后续与 `t26_match_physics_jsb_setpieces` / `t27_match_ai_decision_pass_shoot` 交叉。

`weights.jsb` 中 `TEAM_PICKING_STYLE` × `TSF_*` 权重矩阵（示例，`TPS_FIRST_TEAM_PICKING`）：`TSF_HUMAN_SELECTION` 500, `TSF_CA` 120, `TSF_POSITION_ABILITY` 150, `TSF_CONDITION` 80, `TSF_CUP_KEEPER` 310, `TSF_REST_PROMISES` -190, `TSF_UPCOMING_SUSPENSION` -90, `TSF_VIRTUAL` -50。

`oop_attributes_scoring.jsb` / `oop_pitch_proximity_scores.jsb`：按 RolePosition 位掩码（1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576, 134217728…）嵌套属性评分，共 238 条记录（oop_attributes_scoring）。

### 2.6 JSB 格式与解码可复现性

全部 `.jsb` 采用 `lib/jsb_codec.py` 语义解码（tag/identifier TLV 变体），**295/295 文件 `encode_jsb(decode_jsb(raw)) == raw`，diff=0**。解码 CLI：
```
py lib/jsb_codec.py decode <in.jsb> -o <out.json> --plain
```
完整格式规范见 `tracks/t01_jsb_core/out/jsb_format_spec.json`。

---

## 3. 全局根指针 `0x586B5B8` 解析

### 3.1 静态证据（t27 已确认）

| 项目 | 值 |
|---|---|
| RVA | `0x586B5B8` |
| 名称（t27 命名） | `match_global_near_coordinator` |
| 读取位点 | `0x4C15760`（scoring 真实入口）、`0x4C156D0`（weights 真实入口）、`0x34E240`、`0x34E360`（动量主循环） |
| 引用者 | `MATCH_OOP_SCORING_PROVIDER`（`0x4C15760` 读后 `mov [rsi+0x28]…`）、`MATCH_WEIGHTS_PROVIDER`（`0x4C156D0` 读后字段拷贝）、`MATCH_MOMENTUM_MANAGER`（动量累加/分发主循环 `0x34B0E0–0x34D3F8`）、`BOARD_TAKEOVER_MANAGER`（t26 已落地全局单件 `0x587C6F8` 与同根配置树） |
| 角色 | 配置仓库 / 资产注册表 / 内存分配器 / 数据库根（类未完全解析，非算术常量） |
| inline 常量 | `0x586B5B8` 出现在 t27 constant_catalog 的 `zero_globals`（读为指针） |

### 3.2 实机只读验证（PID 2436，t27 已通过）

- 模块基址 `0x7FF9BBE50000` / 镜像大小 `0x1849A000`（ASLR 重定位）。
- `0x586B5B8` → 实机指针 **`0x7FF9C16C8D48`**（非零，只读可达）。
- 六大虚表首项与全部 vfunc 实机 VA 与静态 RVA 一一对应：
  - `MATCH_PLAYER_RATINGS_MANAGER` `0x50E0DA8` → `0x4C2BFF0`
  - `MATCH_MOMENTUM_MANAGER` `0x4F81D88` → `0x4C25FC0`
  - `XG_SHOT_DATA` `0x4F94388` → 3 vfunc
  - `MATCH_OOP_SCORING_PROVIDER` `0x512E1D0` → 单 vfunc `0x4C2DA40`（terminator `FOCUSED`）
  - `MATCH_WEIGHTS_PROVIDER` `0x50AAD60` → 单 vfunc `0x4C2A2F0`（terminator `WEIGHTS\0`）
  - `MATCH_MOVEMENT_DIRECTOR` `0x520E138` → 15 vfunc
- 7 个关键字符串只读可达且内容正确（`Calculated performance rating` `0x4DFB3D4`、`xg_map` `0x4F7E05A`、`xg_table` `0x4F7E061`、`momentum` `0x4F7E06A`、`?momentum_weightings_data` `0x4F81C9F`、`MOMENTUM` `0x4F81CE9`、`maximise_tactical_understanding` `0x4F81F99`）。
- xref 站点 `0xC4A748`（func `0xC4A620`）RIP-relative 引用 `0x4DFB3D4` 字节与静态一致。
- 7 个代码区域（3 个消费位点 + 2 个提供者 vfunc0 + 2 个构造函数）实机内存字节与磁盘镜像逐字节一致。

**结论**：`0x586B5B8` 是 FM27 比赛引擎运行时配置树的全局根指针，被评分/权重/动量三大提供者与董事会接管管理器共同引用，实机只读读取已通过；其指向对象（`0x7FF9C16C8D48`）为配置仓库/资产注册表根，类完整布局留待后续只读字段布局追溯。

---

## 4. 实机只读验证脚本与结果

脚本：`verify_jsb_config_live.py`（本目录）。  
结果：`verify_result.json`（本目录，由脚本在 PID 2436 上只读运行生成）。

验证涵盖：
1. 模块基址与大小（`0x7FF9BBE50000` / `0x1849A000`）。
2. 全局 `0x586B5B8` 指针非零、指向模块内有效地址。
3. 六大 simatch 虚表首项与 vfunc 实机 VA 与静态 RVA 一一对应。
4. 7 个关键字符串只读可达且内容正确。
5. xref 站点 `0xC4A748` RIP-relative 引用字节一致。
6. 7 个代码区域实机内存与磁盘镜像逐字节一致（代码完整性）。
7. 导出的 `.jsb` 数值表完整性（非空、值域合理）：`player_ratings_data`、`momentum_weightings_data`、`weights`、`oop_attributes_scoring` 的 SHA256/记录数/关键字段值域核验。
8. 重构计算器单元测试（评分 clamp 区间、xG [0,1]、动量累加/衰减/clamp 边界、确定性）。

---

## 5. 产物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| `REPORT.md` | `out/REPORT.md` | 本技术报告 |
| `jsb_match_tables_catalog.json` | `out/jsb_match_tables_catalog.json` | 机器可读的表索引/RVA/vtable/字符串/常量/公式目录 |
| `verify_jsb_config_live.py` | `out/verify_jsb_config_live.py` | 实机只读验证脚本 |
| `verify_result.json` | `out/verify_result.json` | 实机验证结果（脚本运行生成） |
| `DONE.md` | `out/DONE.md` | 交付摘要 |

---

## 6. 安全红线遵守声明

- 未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。
- 全部实机读取通过 `t25_live_broker.py`（只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`、全局文件锁 `.broker.lock` 保证单通道、单次读取 ≤16 MB、免费物理内存 <6 GB 时 watchdog 中止）。
- PID 2436 `fm.exe` 保持运行，未受干扰。
- 所有提取的数值表、RVA、结构字段均来自真实磁盘文件或实机内存只读读取，禁止编造。

---

**交付状态**：全部 5 个文件已落盘，实机只读验证通过。
