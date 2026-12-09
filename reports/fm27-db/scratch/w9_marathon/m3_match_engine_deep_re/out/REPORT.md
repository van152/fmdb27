# FM27 比赛引擎（M3）L3 证据整合与离线模型原型

## 1. 范围、输入来源与证据分级

- 目标版本：FM27 v27.0.1。静态 DLL：`game_plugin.dll`，ImageBase `0x180000000`，大小 `398,661,632 B`，SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`。
- 分析只读；未启动/附加 `fm.exe` 或 `editor.exe`，未向游戏/用户文档目录写入。
- 主 DLL 调用图/指令证据来自 O4 SQLite 图谱 `scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite`；模型和表来自 `simatch.fmf` 导入清单 `fm27game_import/tracks/t01_jsb_core/out/jsb_inventory.json` 中带 SHA-256 的逐成员原始字节样本。清单记录该 archive SHA-256 `6fc7b8a856b08d485d90a4287340a02324e39921415d38d3a1c38d80ae05c745`、315 个成员。原型会逐个校验读取到的成员哈希后再解码，未将当前安装路径中哈希不同的另一个 `simatch.fmf` (`d68650c6…`) 混入数据。
- `fm27_match_models.py --selftest` 验证 198 个模型/模板 JSB、表计数、示例算术及 byte-hash。成员来源是导入清单内的提取 payload；清单中的整 archive 哈希是导入时记录值，本轮未重新组装/重哈希完整 FMF 容器。
- **L3** 指对 DLL 的静态反汇编/调用图锚点；**JSB 数据证据**证明配置字节和值；原型的推演公式若未被 L3 算术闭环支持，明确标记为假设，不能等同游戏行为。

## 2. xG 模型库存与模型数值

`simatch/expected_goals/models/` 有 **198** 个 JSB：17 个版本目录 × 11 射门类别 = **187 个版本化系数模型**，另有 `configs/` 下 **11 个零值模板**。11 个类别为 `free_kicks`, `headers`, `obscured_headers`, `obscured_regular`, `obscured_volleys`, `open_goal_headers`, `open_goal_regular`, `open_goal_volleys`, `penalties`, `regular`, `volleys`。每一条 member payload 以清单 SHA-256 校验，JSB 解码后重新拼接 raw token 与源字节一致。

模型保存整数系数；不同射门类别使用的 predictor 数量不同：regular/open-goal regular 为 6 个 feature + intercept；headers/volleys 类为 7 个 feature + intercept；free-kick 为 5 个 feature + intercept；penalties 只有一个 occluder-distance 系数 + intercept。配置模板中的系数均为 0，不能当成实测版本模型。

版本 `27_0_1_42` 的 `coefficient_output_regular.jsb`（SHA-256 `d3855c1757927db6395325501d87895bcee5aa27156ac9e0cdbf4893d64c832b`）系数示例：

| 项 | 原始系数 |
|---|---:|
| fraction_of_goal_visible | -37,694,361 |
| normalised_distance_to_closest_occluding_player | -21,374,321 |
| normalised_distance_to_goal | 125,066,043 |
| normalised_players_between_shot_and_goal | -71,243,980 |
| transformed_angle_from_player_facing_to_centre_of_goal | 12,178,225 |
| transformed_angle_from_shot_location_to_centre_of_goal | 28,364,978 |
| intercept | -112,102,139 |

对于给定且已按模型预处理的特征，原型可复核 raw linear dot product：

```text
linear_raw = intercept + Σ(feature_coefficient[name] * feature_value[name])
```

示例把该 regular 模型所需各 feature 全设为 `0.5`：`linear_raw = -94,453,847`。原型还给出 `linear_raw / 100,000,000` 和 sigmoid 值 `0.27998450505233435`，但 `/1e8` 及 logistic/sigmoid **只是显式实验假设**：当前已保存的 `0x00123720` 异常区间虽有一次 `cvtsi2ss`/`divss` 和 RIP 常量，但没有闭合到完整 feature→系数积累→指数/归一化输出的数据流。因此不能称该概率为 FM27 真机/运行时 xG 输出。模型输入的 feature 归一化细节也未从这些系数文件本身推出。

### xG L3 锚点与边界

- 字段/模型特征引用命中 `0x00123720`（异常目录区间约 `10,161 B`）；特征 1、2、4 精确锚点各有引用，锚点指向的 feature 3 RVA `0x05085D96` 在 O4 `strings`/`refs` 无精确记录。JSB 版本模型确实存在 `transformed_angle_from_shot_location_to_centre_of_goal`，但这不能填补其缺失 RIP 引用的代码证据。
- `0x00123720` 内可见 `cvtsi2ss` 与 `divss`，尚不能证明其用途为 feature normalization 或 model prediction。
- JSB 模型矩阵证明存在 17×11 系数文件分派的**数据**，不证明 DLL 的运行时如何选择版本/shot type；L3 尚未证明 8 个特征变换、logistic/sigmoid 预测或输出 clamp。
- round 1 全部字符串 xref、调用和反汇编见 `m3_xg_atlas_analysis.json`。

## 3. 评分配置与可复核算术

权威输入为 `simatch/player_ratings_data.jsb`：SHA-256 `762bcbc8b4dc2fe6464f076d15321cb7317ba36d4a7fc1b270d25ed8c3f677bf`，245,146 B。

- baseline/start value：`6700`。
- expected-score 配置 11 项：Exceed Significant with Win/Draw 的正向 multiplier 为 `1200`；Exceed with Win/Draw 为 `1100`；其他正负均 `1000`。以 1000 为基准可计算表值乘数 1.2/1.1/1.0；其运行时应用条件及舍入规则仍 held。
- coefficient 表有 30 组，每组 52 项；40 个 role-mask lookup 项。role mask → coefficient set 对应关系未证明，原型要求调用方显式指定 set index，不猜位置映射。
- set 0 中 Goals=`600`、Assists=`300`。原型输入计数各 1 得 raw delta `900`；选取 `Exceed Significant with Win` 后候选表算术为 `900×1200/1000=1080`。这只验证配置值与原型算式，不代表真实比赛评分程序的完整应用顺序、千分缩放或最终 clamp。
- 示例其他系数（set 0）：90min Adjuster `-720`，Tackles Won `40`，Clean Sheet `500`，Saves `100`，Team Goals For `50`，Team Goals Conceded `-100`；所有 30 组逐项值见 `m3_player_ratings_round2.json`。

### 评分 L3 链

- `0x03A99960` 注册 `player_ratings_data` 和 `expected_score_data`；13 个字段槽在 `0x0587F170..0x0587F1D0`。
- 槽引用集中于 `0x0011E100`（4,444 B），表现为 schema/data 加载处理路径，不是已确认的 terminal score calculator。`0x03A99960` 无 O4 直接 caller。
- 没有追到评分事件运行时算术、实时/赛后应用顺序、1000 缩放或角色修正终端例程。
- 完整字段注册和解析器反汇编/refs 见 `m3_player_ratings_round2.json`；逐项配置见同文件 `decoded_data`。

## 4. Momentum 与 OOP 配置

- `momentum_weightings_data.jsb` SHA-256 `7a9339626e18a40642252d48b22837081d8c2abcca4bbad84a84e84285d7752a`：48 个事件/区域行、7 种事件。值域 2–50。例：`CBE_END_SHOT_GONE_IN / FINAL_SIXTH / CENTRAL_THIRD` 配置增量 `50`；同一成功射门的最终六分区左右侧为 25。原型仅查表返回 increment，不模拟 state accumulator。
- 事件名 `CBE_END_SHOT_*` 与 momentum 表的注册引用位于 `0x04BCDAC0`；其引用不足以证明运行时累加器、衰减常数、上下限、事件顺序或 clamp。
- `oop_pitch_proximity_scores.jsb` SHA-256 `721a3ac8f45d03c999bfe40b0434be1cfb95974d003d7c58d40d4d5a445f5697`：118 组（默认与 role-specific），2832 个位置 couple；`oop_attributes_scoring.jsb` SHA-256 `101dce02aef5908e697cf32976f9044a6b447b295322631ba54782a8a885fee9`：39 个 role-position mask，没有逐属性评分权重。
- 两个 OOP 表由 `0x03E267F0` 注册。只可确认这是输入配置，未恢复运行时 IP/OOP 聚合公式。OOP/Momentum 分析明细及相关函数清单见 `m3_momentum_oop_round3.json`。

## 5. 比赛主循环、战术与 shot/fitness/injury 代码结构

这些函数 RVA 由 O4 精确函数名字符串的 RIP 引用映射；直接 call 边不覆盖虚调用，不能当完整 CFG。

| 代码锚点 | 证据与可支持解释 |
|---|---|
| `MATCH::play` `0x004764AC0` | setup 状态检查，并进入 `0x004765030` 更新/切片调度路径 |
| `MATCH::check_for_basic_time_slice_skipping` `0x004768D70` | 被 `0x004765030` 调用，控制时间切片推进/跳过相关路径 |
| `MATCH_BALL::iterate_one_slice` `0x0047606D0` | 对应精确方法名的字符串引用位于该函数；它属于球体 slice 更新路径 |
| `MATCH::setup_match_data` `0x04B99A90` | match data setup 路径 |
| `MATCH::add_goal_to_stats` `0x001830D0` | goal stats 更新 helper |
| `MATCH_MANAGER::load_tactics` `0x00095100` | 精确符号/错误日志引用；caller 包括 `0x00093C90`、`0x044E6FD0` |
| `simatch::unpack_tactical_changes` `0x04BABCC0` | 精确符号/失败日志引用；存在多个 caller |

主循环示意（实线代表 O4 direct-call/精确符号 xref；不包含所有间接边）：

```text
MATCH::play (0x4764AC0)
  └─> 0x4765030  [match update / slice scheduling]
       ├─> MATCH::check_for_basic_time_slice_skipping (0x4768D70)
       └─> 0x47606D0 [slice update path]
             └─ MATCH_BALL::iterate_one_slice method-name xref

MATCH::setup_match_data (0x4B99A90)     MATCH::add_goal_to_stats (0x1830D0)
MATCH_MANAGER::load_tactics (0x95100)   unpack_tactical_changes (0x4BABCC0)
```

- shot 数据字段 `shot_data`/`shot_types_used` 在 `0x0429B960` 的引用路径，`was_shot_a_goal` 在 `0x042B77D0`；这是数据字段/序列化处理证据，不是 shot decision。
- RTTI 候选包含 `MATCH_PLAYER`、`MATCH_DOCTOR`、`MATCH_PHYSIO`、`INJURE_PLAYER`、`MATCH_INJURY_INPUT`、`MATCH_SYSTEM`、`XG_SHOT_DATA`；RTTI 仅证明类型候选，未形成伤病/疲劳消费函数的可靠映射。`fatigue`/`Conditioning` 可见字符串的引用不在已锚定主循环链上。
- 本轮未能恢复伤病判定/体能累积/射门概率的终端算法；不把训练或新闻文案当作引擎逻辑。round 4 详细 xrefs、调用点和 2 层 main-loop 图见 `m3_match_core_round4.json`（包含机器指令摘录）。

## 6. 原型 API / 执行方法

文件：`scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py`。只使用 Python 3.12、项目已有 `jsb_codec.py`、`fm27_config.py` 和导入清单/成员样本；不写游戏目录。启动时校验 archive provenance 及每条成员 SHA-256；未找到/哈希不符时失败而不是回退猜值。

```text
py -V:3.12 -B scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py --help
py -V:3.12 -B scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py --selftest
py -V:3.12 -B scratch/w9_marathon/m3_match_engine_deep_re/out/fm27_match_models.py --summary
```

示例（真实 feature 输入必须由调用方预处理）：

```text
--xg regular --version 27_0_1_42 \
  --feature fraction_of_goal_visible=0.5 \
  --feature normalised_distance_to_closest_occluding_player=0.5 \
  --feature normalised_distance_to_goal=0.5 \
  --feature normalised_players_between_shot_and_goal=0.5 \
  --feature transformed_angle_from_player_facing_to_centre_of_goal=0.5 \
  --feature transformed_angle_from_shot_location_to_centre_of_goal=0.5
```

支持 `--rating-set N --event 'Goals=1' --event 'Assists=1'` 与可选 `--multiplier 'Exceed Significant with Win'`；Momentum 支持 `--momentum-event ... --zone ... --third ...`。输入 feature/event 名必须确实存在于加载模型/表中；缺失 feature 或未知字段报错。

### 原型边界

- `predict_xg` 精确回报 raw weighted sum；固定点 scale 和 sigmoid 输出单独标注 `assumption`。它不是经游戏引擎校准的胜率/官方 xG。
- `rating_delta` 是用户指定 coefficient set 和事件次数的直接配置算术，不自动确定角色/位置组，也不声称游戏采用该舍入/缩放。
- `momentum_increment` 只检索配置的增量，不模拟动量状态、衰减或 clamp。OOP 表加载用于审计与后续研究，本原型不伪造缺失的 OOP 聚合公式。
- 未建模战术状态机、球员实时体能/伤病、射门机会生成、球轨迹、比分随机数和间接/虚调用。

## 7. 证据索引、常量与交付

- `m3_xg_atlas_analysis.json`：9 个 xG/评分/momentum/OOP anchor、O4 refs/callers/callees、xG anchor functions 的指令摘录。
- `m3_player_ratings_round2.json`、`REPORT_round2.md`：30×52 coefficient 数据、11 个 expected-score 倍数、40 个 role masks、槽引用与 loader disassembly。
- `m3_momentum_oop_round3.json`、`REPORT_round3.md`：48 momentum 行、OOP 网格/masks 与引用函数。
- `m3_match_core_round4.json`、`REPORT_round4.md`：tactics、play/slice/Ball、shot data 与 fitness/injury RTTI/string xrefs、函数反汇编和 direct-call 邻域。
- `fm27_match_models.py --selftest` 通过：198 个 xG JSB（187+11）、17 个版本、11 类射门类型；baseline 6700、30×52 rating coefficients、11 expected-score entries、40 role lookup rows、48 momentum rows；固定 fixture 得 rating raw delta 900、1.2 multiplier 候选值 1080、final-sixth central successful-shot momentum increment 50；regular xG raw dot product fixture 为 `-94,453,847`。

**结论**：现在可以复现真实配置表读取、系数的 raw dot product、指定评分事件的 raw coefficient sum 和单格 momentum lookup；还不能宣称复现游戏的完整 xG 概率、实时评分/动量状态或比赛模拟结果。所有尚无指令级闭合的分支/缩放/映射均保持 unknown/held。
