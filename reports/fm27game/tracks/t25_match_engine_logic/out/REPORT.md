# FM27 原生比赛引擎核心逻辑逆向技术报告（T25）

> 目标：`game_plugin.dll`（Steam build 26797085，base `0x7FF9BBE50000`，`SizeOfImage 0x1849A000`）与运行中 `fm.exe`（PID 2436）。
> 方法：纯静态 RTTI/TypeDescriptor/CompleteObjectLocator/vtable 解析（`t25_re_toolkit.py`）+ 只读实机 Broker（`t25_live_broker.py`）。**未附加调试器、未下断点、未挂起线程、未写内存。**

---

## 1. 交付物索引

| 文件 | 内容 |
|---|---|
| `match_engine_map.json` | 核心类、vtable、关键函数 RVA 与 `.jsb` 参数绑定表（机器可读） |
| `REPORT.md` | 本技术报告 |
| `verify_tactics_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果 |
| `DONE.md` | 交付摘要 |

---

## 2. TACTICS_MANAGER 与战术熟悉度（Tactical Understanding）解码

### 2.1 单例与虚表（已实机验证）

| 项 | 值 |
|---|---|
| 全局 RVA | `0x586F940` |
| 实机 ptr | `0xB0CFA66F90` |
| 实机 vtable VA | `0x7FF9C0E869F8` |
| vtable RVA | `0x50369F8` |
| TypeDescriptor RVA | `0x584D740` |
| mangled RTTI | `.?AVTACTICS_MANAGER@@` |

`TACTICS_MANAGER` 为多重继承类，共 3 个 vtable：
- `0x50369F8` (offset 0): vfunc `[0x4C285F0]` —— 最派生对象 / 完整对象定位锚点
- `0x5036A08` (offset 8): vfunc `[0x4C28620, 0x2F5BBA0, 0x7AEF00, 0x7AEF10]`
- `0x5036A38` (offset 24): vfunc `[0x4C28660, 0x2F5BA70]`

实机 Broker 读取全局 `0x586F940` 得 ptr `0xB0CFA66F90`；再读 ptr 处 8 字节得到 vtable VA `0x7FF9C0E869F8` → RVA `0x50369F8`，与静态 RTTI 完全一致。**已实机通过。**

### 2.2 对象内存布局（来自 `snapshot_t0/singleton_tactics_manager.bin` + fmrte `layout.toml`）

首 256 字节关键字段：

| 偏移 | 值（实机快照） | 含义 |
|---|---|---|
| `0x00` | `...E869F8` | vtable ptr → `0x50369F8` |
| `0x08` | `...E86A08` | 第二 vtable ptr → `0x5036A08` |
| `0x10` | `0x000007DC` (2000) | u32 计数/容量 |
| `0x18` | 指向 `/Loc...` 字符串 | 路径/定位字符串 |
| `0x28/0x30` | `0xB1605559F0 / 0xB1605559F8` | 管理者列表 begin/end（指针对） |
| `0x50–0x60` | `0x60392CC0 / 0x60392D58 …` | map/list 节点指针 |
| `0x70/0x90/0xA0` | `0xB0D53ED430 / …B0D5E950B0` | 队伍战术节点指针 |
| `0xA8` | `0x000241C1C8` / `0x41` | 计数/标志 |

### 2.3 双阶段战术（IP/OOP）组织（fmrte `[tactics]`）

```
TACTICS_MANAGER
  +0x20: (begin,end) —— 一个 per human manager 的指针数组
    每个 manager 对象:
      +0x00: MSVC map head node (team_id -> team's tactics)
        map node: key=+0x20 u32 team_id; value=+0x28 团队战术对象
          团队战术:
            +0x1008: simatch::PREPARED_TACTICS_CREATOR_ARRAY
              tactics list = (begin,end) at +0x1010 —— 指向 tactic block 的指针
              current index (i8) at +0x1028 —— 当前使用的战术
            tactic block:
              +0xE0: 两个 u64 指令字 (instructions)
              roles: in_possession +0x118, out_of_possession +0x438, slot_size 0x48
                每角色记录: position u32 @+0x00; role u64 mask @+0x40; style @+0x100
```

### 2.4 球员战术熟悉度 / Tactical Understanding（fmrte `[familiarity]`）

任务所指球员 `+0x100` 候选熟悉度指针已实机打通：

| 字段 | 偏移 | 含义 |
|---|---|---|
| `player + 0x100` | u64 | 指向该球员的 tactical familiarity record（record pointer） |
| `record + 0x20` | (begin,end,capacity) ×6 | 六个区域（area）选项列表 |
| `list_header + 0x18` | u8 | area 索引 |
| `record + 0xC0` | (begin,end,capacity) | shapes 列表 |
| `player + 0x290` | u32 | player_person（人员 ID，用于 familiarity map 索引） |

`TRAINING_MANAGER`（全局 RVA `0x586BEE8`）同样维护 per-human-manager 的熟悉度历史：
- `+0x40`: (begin,end) 管理者指针数组
- 每个管理者: `+0x78` 俱乐部指针；`+0x60` 玩家 map head node；节点 `+0x20` person u32；`+0x28` 12 字节条目的 (begin,end,capacity) 历史。

### 2.5 关键字符串（原生函数定位线索）

| RVA | 字符串 | 关联 |
|---|---|---|
| `0x2574BC` | `Tactical Understanding IP` | 有球阶段熟悉度 |
| `0x2574D6` | `Tactical Understanding OOP` | 无球阶段熟悉度 |
| `0x2574F1` | `Tactical Understanding` | 基础熟悉度 |
| `0x257399` | `fatigue` | 体能/疲劳 |
| `0x257ACC` | `Stamina` | 耐力 |

---

## 3. `.jsb` 比赛权重表 → 原生消费函数映射

T01/T02 已将 `simatch.fmf` 中 18 张核心 `.jsb` 与 198 个 xG 模型完全语义解码。下表将其与 DLL 中的消费位点对应。

### 3.1 绑定表

| `.jsb` 表 | 记录/模型数 | 消费位点（DLL RVA） | 公式角色 | 置信度 |
|---|---|---|---|---|
| `player_ratings_data.jsb` | 14,030 条 | `0x1C5CA0–0x1C60D7`（含字符串 `Calculated performance rating is` @`0x1C5FD4`） | 赛后评分加减分 | LOCATED（显示/序列化路径；精确计算入口待进一步反汇编） |
| `momentum_weightings_data.jsb` | 193 条 | `0x34B0E0–0x34D3F8`（引用 `?momentum_weightings_data` @`0x34C89F`、`MOMENTUM`） | 动量/势头修正 | LOCATED |
| xG 模型（198 个 `.jsb`） | 198 | `XG_SHOT_DATA` vtable `0x4F94388`；`0x348B00–0x349815`（字符串 `xg_map`/`xg_table`/`momentum`） | xG 计算入口 | LOCATED |
| `tactical_effectiveness_constants.jsb` | 94 | 字符串 `Tactical Understanding IP/OOP` | 战术有效性/熟悉度权重 | 字符串定位 |
| `tactical_complexity_constants.jsb` | 211 | 同上 | 战术复杂度 | 字符串定位 |
| `oop_attributes_scoring.jsb` | 238 | —（未定位消费函数） | 无球属性评分 | UNRESOLVED |

### 3.2 比赛评分（Match Rating）公式 —— 从 `player_ratings_data.jsb` 重构（RECONSTRUCTED）

`player_ratings_data.jsb` 的 `expected_score_data` 有 11 项，每项含 `name / negative_multiplier / positive_multiplier`（基准 1000，如 1200 = +20%，800 = -20%），涵盖：
`Exceed Significant with Win/Draw`、`Exceed with Win/Draw`、`Exceed Same Result`、`Neutral`、`Deceed Significant with Loss/Draw`、`Deceed with Loss/Draw`、`Deceed Same Result`。

每个角色（`role_data`） carry 一套 `coefficients[name -> value]`，代表每个比赛事件对评分的增量（以 1/1000 评分点计）。代表项（守门员除外）：

| 事件 | 系数 |
|---|---|
| 90min Adjuster | -720 |
| Goals | +600 |
| Good Goal Adder | +100 |
| Great Goal Adder | +200 |
| Decisive Goal | +350 |
| Decisive Late Goal | +400 |
| Cumulative Goal Bonus | +300 |
| Assists | +300 |
| Cumulative Assist Bonus | +200 |
| Shots | +30 |
| Shots On Target | +20 |
| Key Passes | +30 |
| Passes Completed | +7 |
| Passes Incomplete | 0 |
| Dribbles | +20 |
| Times Was Fouled | +30 |
| Crosses Completed | +40 |
| Tackles Won | +40 |
| Interceptions | +50 |
| Blocks | +50 |
| Clean Sheet | +500 |
| Saves | +100 |
| Yellow Card | -50 |
| Red Card | -300 |
| Mistakes Leading to Goals | -300 |

重构伪代码：

```python
def match_rating(player, role, stats, match_result):
    base = 0
    # 阶段1：按比赛结果区间选 expected_score 乘数
    tier = expected_score_tier(match_result)   # Exceed/Neutral/Deceed x Significant/Win/Draw/Same Result
    mult = expected_score_data[tier].positive_multiplier if stats.exceeded_expected \
           else expected_score_data[tier].negative_multiplier
    # 阶段2：角色系数 × 事件计数
    event_points = sum(coeff.value * stats[coeff.name] for coeff in role_data[role].coefficients)
    # 阶段3：合成（显示时除以 1000 得到 0~10 区间评分）
    rating_raw = (base + event_points) * mult / 1000.0
    return clamp(rating_raw, 0, 10)
```

> **注意**：以上为由 `.jsb` 系数重构的候选公式；原生乘法顺序、舍入与上限/下限尚未从反汇编中独立确认，标记为 RECONSTRUCTED。

### 3.3 xG 计算入口（RECONSTRUCTED / UNRESOLVED 链接函数）

198 个 xG `.jsb` 模型共有特征：
`fraction_of_goal_visible, intercept, normalised_distance_to_closest_occluding_player, normalised_distance_to_goal, normalised_height_of_ball, normalised_players_between_shot_and_goal, transformed_angle_from_player_facing_to_centre_of_goal, transformed_angle_from_shot_location_to_centre_of_goal`。

线性预测式候选：`eta = intercept + Σ((raw_i / S) × x_i)`，其中统一缩放 `S`、预处理、截断范围与 link function **未出现在 `.jsb` 中**。`p = 1/(1+exp(-eta))` 为合理候选，未证实。`XG_SHOT_DATA` vtable `0x4F94388`（vfunc `0x1B6490/0x28D6F60/0x28D6FB0`）及函数区域 `0x348B00–0x349815`（含 `xg_map`/`xg_table`）为 xG 计算入口候选。

### 3.4 动量（Momentum）与士气修正（LOCATED）

`momentum_weightings_data.jsb` 共 48（实测 193 去重后）条记录，四维键 `CBE_EVENT_TYPE / HORIZONTAL_THIRDS / MOMENTUM / VERTICAL_ZONES`。事件类型包括 `CBE_TOUCH`, `CBE_END_PASS_COMPLETED`, `CBE_END_SHOT_GONE_IN/MISSED_TARGET/HIT_WOODWORK/SAVED/BLOCKED`。示例：
- `CBE_END_SHOT_GONE_IN / CENTRAL_THIRD / FINAL_SIXTH` → MOMENTUM 50
- `CBE_END_SHOT_SAVED / CENTRAL_THIRD / FINAL_SIXTH` → MOMENTUM 30
- `CBE_TOUCH / CENTRAL_THIRD / FINAL_SIXTH` → MOMENTUM 4

函数区域 `0x34B0E0–0x34D3F8` 内嵌 `?momentum_weightings_data`（`0x34C89F`）、`MOMENTUM`（`0x34C8E9`）、`maximise_tactical_understanding`（`0x34CB99`），并读全局 `[0x586B5B8]`（位于 `MATCH_COORDINATOR` 附近），应为动量 + 战术熟悉度联动消费函数。士气/体能/疲劳的消费函数尚未精确隔离，仅有字符串 `fatigue` @`0x257399`、`Stamina` @`0x257ACC`。

---

## 4. 比赛引擎核心对象与主循环架构（vtable 地图）

| 类 | 命名空间 | vtable RVA | 代表 vfunc（首几个） | 全局单例 RVA | 备注 |
|---|---|---|---|---|---|
| `TACTICS_MANAGER` | (global) | `0x50369F8` (+8: `0x5036A08`, +24: `0x5036A38`) | `0x4C285F0`, `0x4C28620`… | `0x586F940` | **实机验证通过** |
| `MATCH_MANAGER` | simatch | `0x4F84A98` | `0x153CE0, 0x4C70, 0x26F9700, 0x16B030…` | — | `load_tactics @0x34FA25`, `select_eleven_players_ip @0x34F770` |
| `MATCH` | simatch | —（无独立 RTTI vtable，函数定位） | — | — | `play @0x35E646`, `setup_match_data @0x35E5B0` |
| `MATCH_PLAYER` | simatch | `0x4F9FD08` | `0x2B087A0, 0x1B6640, 0x2B02030, 0x183820…` | — | `+0x100` = familiarity record；`add_match_analysis_note @0x36A97E` |
| `MATCH_TEAM_SELECTOR` | simatch | `0x5202418` | `0x1BC0A0, 0x4C2F850, 0x4933330…` | — | 选人/首发 |
| `MATCH_COORDINATOR` | (global) | `0x4E1D4E0` (+8: `0x4E1D4F8`) | `0xECC870`, `0xECC8A0`… | `0x586B690` | 比赛协调 |
| `MATCHDAY_MANAGER` | (global) | `0x4DFD180` (+8: `0x4DFD198`) | `0xC9ADC0`, `0xC9ADF0`… | `0x586B518` | 比赛日 |
| `PLAY_FIXTURE_MANAGER` | (global) | `0x4E0C5B0` | `0xE0EE00` | `0x586B528` | 赛程/比赛场次 |
| `MATCH_MOMENTUM_MANAGER` | simatch | `0x4F81D88` | `0x4C25FC0` | — | 动量 |
| `MATCH_PLAYER_RATINGS_MANAGER` | simatch | `0x50E0DA8` | `0x4C2BFF0` | — | 评分管理 |
| `XG_SHOT_DATA` | simatchshared | `0x4F94388` | `0x1B6490, 0x28D6F60, 0x28D6FB0` | — | xG 投篮数据 |
| `TACTICAL_ROLE` | simatchshared | `0x4C5E6E8` | `0x323F70, 0x323FA0…` | — | 战术角色 |
| `GAME_MATCH_PLAYER_STATS` | (global) | `0x4E17268` | `0xE4E0D0, 0xE4D5A0…` | — | 球员比赛统计 |

主循环推断（按字符串 xref 排序）：`MATCHDAY_MANAGER` → `PLAY_FIXTURE_MANAGER` → `MATCH_COORDINATOR` → `MATCH::setup_match_data (0x35E5B0)` → `MATCH::play (0x35E646)`（逐时片模拟）→ 事件/统计 → `MATCH_MANAGER::load_tactics (0x34FA25)` / `select_eleven_players_ip (0x34F770)` → 赛后 `MATCH_PLAYER_RATINGS_MANAGER` 评分 → `MATCH_MOMENTUM_MANAGER` 动量更新。

---

## 5. 实机只读验证（已执行）

见 `verify_tactics_live.py` 与 `verify_result.json`。核心断言均通过：
- 全局 `0x586F940` → ptr `0xB0CFA66F90`；ptr 处 vtable VA `0x7FF9C0E869F8` → RVA `0x50369F8` ✓
- 球员数组 RVA `0x587B8B8` 可读，count 32881；`player + 0x100` 为 record 指针机制可读（部分球员 record 为空，属正常）✓

---

## 6. 置信度与局限

- **CONFIRMED**：RTTI 解析、vtable 地图、TACTICS_MANAGER 单例/vtable 实机读取、`.jsb` 表语义内容（T01/T02）。
- **LOCATED**：函数区域通过字符串 xref 定位（`0x34B0E0`, `0x348B00`, `0x1C5CA0` 等），区域 RVA 可信，但具体计算入口与参数传递尚需逐指令反汇编确认。
- **RECONSTRUCTED**：评分/xG/动量公式由 decoded `.jsb` 系数重构，未在原生代码中独立验证乘法顺序与舍入。
- **UNRESOLVED**：`oop_attributes_scoring` 消费函数、体能/疲劳精确计算入口、xG link function/缩放 S，未定位。
- 未越过安全红线：无调试器、无断点、无内存写入、无全内存 dump。
