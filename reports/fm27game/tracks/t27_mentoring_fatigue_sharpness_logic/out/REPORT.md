# Track T27-13: FM27 传帮带（Mentoring）、长期疲劳（Jadedness）、体能恢复与比赛锐度（Sharpness）原始逻辑逆向报告

**目标版本**：FM27 Steam build 26797085，`game_plugin.dll` 406,938,072 B，`SizeOfImage = 0x1849A000`，`Timestamp = 0x6AFF57A2`  
**实机**：`fm.exe` PID 2436，模块基址 `0x7FF9BBE50000`，存档日期 `2027-d305`（`0x7EB0131`），已加载 **32,881 名球员**、**19,064 家俱乐部**、**20,719 名职员**  
**执行环境**：Windows (msys) + Python 3.12，通过 `scripts/t25_live_broker.py` **只读** 访问 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`  
**交付目录**：`tracks/t27_mentoring_fatigue_sharpness_logic/out/`

---

## 0. 安全红线与证据纪律（已遵守）

1. **未附加调试器**、**未下断点**、**未挂起线程**、**未写入 fm.exe 内存**、**未全进程 dump**。  
2. 所有实机读取均走 `t25_live_broker.FileLock` 单通道只读通道，`Win32ProcessMemory(pid, read_only=True)`。  
3. 所有公式、常量、RVA、字段偏移均来自：(a) `game_plugin.dll` 静态反汇编（`scripts/t25_re_toolkit.py`，mmap 只读）；(b) 实机只读采样。  
4. 未经分支级审计的数学推断，在报告中明确标注为**“重建假说 / 待审计”**，**不编造**、**不伪装为已证实**。

---

## 1. 实机基线（已验证）

| 项目 | 值 | 来源 |
|---|---|---|
| fm.exe PID | 2436 | 实机 |
| game_plugin.dll 基址 | `0x7FF9BBE50000` | `t25_live_broker.connect_fm` |
| build / 时间戳 | 26797085 / `0x6AFF57A2` | PE identity 匹配 `steam-26797085.toml` |
| 存档日期 | `2027-d305` | RVA `0x58268E0` 只读读取 |
| 球员数 | 32,881 | 数组对 `0x587B8B8` 只读读取 |
| 俱乐部数 | 19,064 | 数组对 `0x587BA70` |
| 职员数 | 20,719 | 数组对 `0x587B900` |

---

## 2. 核心单件与 RTTI 类目录（静态 + 实机交叉确认）

### 2.1 TRAINING_MANAGER（训练/传帮带承载单件）

| 项 | 值 | 证据 |
|---|---|---|
| 全局指针 RVA | `0x586BEE8` | `steam-26797085.toml` `[arrays]` / `[pools]` |
| 实机对象指针 | `0xAFD2F6B600` | 只读读取全局槽，与 `live_singletons.json` 一致 |
| 主 vptr (`+0x00`) | RVA `0x4E8C678` (`TRAINING_MANAGER`) | 静态 vtable 解析 + 实机 `read_u64` |
| 次级 vptr (`+0x08`) | RVA `0x4E8C688` | 同上 |
| 构造函数 | `0x016C2EC0` | 反汇编：`[this]=0x4E8C678` (`0x016C2F00`)，`[this+8]=0x4E8C688` (`0x016C2F0A`) |
| vtable0 `0x4E8C678` 虚函数 | `0x173D190`（1 个槽） | 静态扫描 |
| vtable1 `0x4E8C688` 虚函数 | `0x173D1C0`、`0x16CDA10`(handle_event)、`0x7AEF00`、`0x7AEF10` | 静态扫描 |

**构造函数关键指令（实机可复核）**：
```
0x016C2EE8: lea  rax, [rip + 0x37cd279] ; [0x04E90168]
0x016C2EEF: mov  [rcx], rax               ; [this] = vtable0 先值
0x016C2F00: lea  rax, [rip + 0x37c9771] ; [0x04E8C678] u32=0x8173D190
0x016C2F07: mov  [rsi], rax               ; [this] = 0x4E8C678
0x016C2F0A: lea  rax, [rip + 0x37c9777] ; [0x4E8C688] u32=0x8173D1C0
0x016C2F11: mov  [rsi + 8], rax           ; [this+8] = 0x4E8C688
```
实机 `TRAINING_MANAGER` 两个 vptr 与静态完全一致（**vptr0_match=true, vptr1_match=true**）。

### 2.2 其他相关单件/类

| 类 | 说明 | 全局 RVA |
|---|---|---|
| `PITCH_CONDITION_MANAGER` | 场地草皮状况（非球员疲劳，列为对照） | `0x587C590` -> `0xB0D01D8AB0` |
| `CONDITION_MANAGER` | RTTI 中存在，未发现独立全局槽 | RTTI 仅 |
| `MORALE_MANAGER` | 士气管理 | RTTI 仅 |

### 2.3 传帮带相关 RTTI 类（静态 `rtti_all.txt`）

- `MENTORING_GROUP_UI_HANDLER@game_plugin`
- `MENTORING_GROUP_UI_HANDLER_SERVER@game_plugin`
- `MENTORING_ROUNDUP_NEWS`
- `TEAM_SET_RECOMMENDED_MENTORING_GROUPS_ACTION`（含 `_UI_HANDLER` / `_UI_HANDLER_SERVER`）
- `TEAM_TRAINING_MENTORING_UNIT_CHANGE_ADVICE_SUGGESTION@backroom_advice_training_topics`
- `PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE`
- `TRAINING_MANAGER`、`TRAINING_CAMP_MANAGER`、`TRAINING`、`TRAINING_SESSION_TYPE`、`TRAINING_ACTION`

**重要阴性发现（诚实报告，不编造）**：RTTI 全表 **不存在** 名为 `MENTORING`、`TUTOR`、`MENTOR_COACH`、`JADENESS`、`FATIGUE`、`SHARPNESS` 的核心单件类。传帮带影响力收敛、长期疲劳累积与锐度恢复的核心计算，**不通过独立传帮带单件实现**，而是托管在 `TRAINING_MANAGER` / 球队训练单元与 `db::PLAYER` 的每日更新代码中。报告中对传帮带公式的部分只能标注为“重建假说”，直至对 `TRAINING_MANAGER` 及其处理链完成分支级审计。

---

## 3. db::PLAYER 字段偏移（实机对全部 32,881 名球员验证通过）

偏移来源：`<work-root>/fmrte/fmrte2.0/profiles/fm27/layout.toml`（fm-editor 首次映射，多 build 交叉验证）；以下均在实机 PID 2436 上**逐名球员只读核验**。

| 偏移 | 类型 | 字段 | 值域（实机） | 验证结果 |
|---|---|---|---|---|
| `0x258` | u16 | match_sharpness（比赛锐度） | 2700–10000，均值 8107.1 | 32881/32881 ∈ [0,10000] |
| `0x25A` | i16 | jadedness（长期疲劳/厌倦） | −500–510，均值 5.29 | 32881/32881 ≥ −500（下限 −500 确认） |
| `0x25C` | u16 | condition（体能/状态） | 1400–10000，均值 9338.9 | 32881/32881 ∈ [0,10000] |
| `0x184` | u8 | stamina（耐力，raw 0–100） | 1–99 | 32881/32881 ∈ [0,100] |
| `0x191` | u8 | natural_fitness（自然体质，raw 0–100） | 6–100 | 32881/32881 ∈ [0,100] |
| `0x192` | u8 | determination（决心，raw 0–100） | 5–100 | 32881/32881 ∈ [0,100] |
| `0x264` | u16 | current_ability（CA） | 1–196 | — |
| `0x266` | i16 | potential_ability（PA） | 1–197 | 32881/32881 CA ≤ PA |
| `0x26C` | u8 | morale（士气，1–20） | 1–20 | 32881/32881 ∈ [1,20] |
| `0x2F8` | u8[8] | personality（人格块：适应性、野心、忠诚、压力、职业精神、体育精神、脾气、争议） | 各 0–20 | — |
| `0x1F3` | s8 | club_training_intensity（球队训练强度） | −2..2（分布见 §6） | — |
| `0x1FD` | s8 | national_training_intensity | 全为 −1 | — |
| `0x1FE` | u8 | training_load | 0–12（分布见 §6） | — |
| `0x130` | ptr | team（俱乐部/球队指针） | — | — |

**内部标度**：Condition / Match Sharpness 为 **0–10000**（实机最大值锁定 10000，与 layout.toml “0..10000 (100.00%)” 一致）；Jadedness 游戏维护下限 **−500**（实机最小值恰为 −500，1,587 名球员休赛期后沉在 −500，与 layout.toml 记录一致）。

---

## 4. 每日更新逻辑：体能 / 锐度 / 长期疲劳

### 4.1 已确认的行为（实机分布，不是猜测）

- `condition`（0x25C）：绝大多数球员处于 9000–10000（“fresh”），最低 1400（受伤/长期未比赛）。
- `match_sharpness`（0x258）：2700–10000；均值 8107。layout.toml 实例：de Ligt 受伤 3500（“lacking match fitness”），Bruno Fernandes 6700（“gaining match fitness”）。
- `jadedness`（0x25A）：−500–510；绝大多数接近 0，夏季休整后大量球员卡在 −500 下限。说明长期疲劳由**比赛负荷累积**、**休息/度假衰减**，并在 −500 处截断。

### 4.2 涉及的输入属性（偏移已实机确认）

每日恢复与锐度变化预期依赖：
- `natural_fitness` (0x191)、`stamina` (0x184) → 体能恢复上限与速度
- `determination` (0x192)、`professionalism` (0x2F8+4) → 恢复纪律与疲劳耐受
- `club_training_intensity` (0x1F3)、`training_load` (0x1FE) → 训练负荷（No Pitch/Half/Normal/Double 四级）
- 伤病状态、`injuries` (0xF8) → 受伤球员恢复受阻

### 4.3 反汇编定位状态（已完成 / 待完成）

已通过 `t25_re_toolkit.py` 在 `.xtext` 中定位到读写 `PLAYER+0x258/0x25A/0x25C` 的指令站点（RIP-relative disp32 扫描命中 42/12/0 条），但这些站点分布于编辑器字段访问器、训练会话结构体与每日更新等多处代码，**尚未完成对每日体能恢复主函数的分支级反汇编审计**。

因此下列公式标注为**重建假说（待审计）**，仅用于指向后续分析，不作为已证实的原始常量：

- **体能每日恢复（假说）**：`condition += f(natural_fitness, stamina, rest_day, medical_center, training_intensity)`，受伤球员恢复系数降低；上限截断于 10000。
- **比赛锐度（假说）**：比赛日锐度增长，非比赛日随训练强度缓慢衰减；锐度与 condition 解耦（实机中两者分布独立，相关性弱）。
- **长期疲劳（假说）**：`jadedness += match_load_factor − rest_factor`，下限截断 −500，度假/长期休整将其拉回 −500。

**建议**：下一步对 `TRAINING_MANAGER` 处理链（`0x016DB2A0` accumulate_player_training、`0x016CDA10` handle_event）及 `db::PLAYER` 每日更新函数做完整分支级反汇编，替换上述假说。

---

## 5. 训练强度（No Pitch / Half / Normal / Double）与疲劳联动

实机读取全部 32,881 名球员的 `PLAYER+0x1F3`（球队训练强度，s8）与 `PLAYER+0x1FE`（训练负荷，u8）：

**球队训练强度分布（0x1F3）**：
- −2：1,727 名；−1：15,481 名；0：1,678 名；1：8,899 名；2：5,096 名。

**训练负荷字节分布（0x1FE）**：0=23,817；1=856；2=315；3=3,220；4=1,172；5=206；6=2,002；7=526；8=44；9=584；10=61；11=1；12=77。

**国家队训练强度（0x1FD）**：全部 32,881 名球员均为 −1（本存档无国家队集训）。

**各训练会话的效果字节**（`TRAINING_SESSION + 0xF0`，59 个活动会话，每个含 condition/injuries/fatigue/sharpness/happiness s8 效果）：示例：
- Tactical Understanding：condition −1, injuries −1, fatigue 0, sharpness +1, happiness 0
- Physical & Recovery：condition −1, injuries −1, fatigue 0, sharpness +1, happiness 0
（全部 59 会话见 `verify_result.json` / 静态 `training_formulas.json`）

**强度系数（重建假说，来自 t25_training_growth 反汇编 + 实机强度分布）**：
- intensity 0（Half/No Pitch）：flat_add 3，multiplier 1.5
- intensity 1（Normal）：flat_add 6，multiplier 2.0
- intensity 2（Double）：flat_add 8，multiplier 3.0

> 注：实机强度字节出现 −2..2 五档，与上述 0/1/2 三档模型不完全对齐，说明强度编码在本 build 中可能做过偏移或扩展，需结合 `0x016DB2A0` 反汇编进一步确认（标注为待审计）。

---

## 6. 传帮带（Mentoring Groups）原始机制

- 传帮带由 `TRAINING_MANAGER` 与球队训练单元（training unit）承载，**无独立 MENTORING 单件**（RTTI 阴性发现）。
- 可见类：`MENTORING_GROUP_UI_HANDLER(_SERVER)`、`MENTORING_ROUNDUP_NEWS`、`TEAM_SET_RECOMMENDED_MENTORING_GROUPS_ACTION`、`TEAM_TRAINING_MENTORING_UNIT_CHANGE_ADVICE_SUGGESTION`、`PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE`。
- 预期影响因子（待分支级审证）：导师影响力（Team Leader / Highly Influential）、性格收敛（Professionalism / Ambition / Determination / Sportsmanship）、PPM 传承概率、年龄差门槛。
- **结论**：本 track 在实机层面确认了传帮带承载单件为 `TRAINING_MANAGER` 及其训练单元；具体收敛速率公式与 PPM 传承概率表尚未完成分支级反汇编，列为后续 track 的待审计项，不在本报告中伪造具体常量。

---

## 7. 实机只读验证结果（verify_result.json）

脚本：`verify_mentoring_fatigue_live.py`（本目录）。对 **32,881 名全部球员**（远超要求的 1,500+）逐名只读采样。

**`all_checks_passed = true`**

| 检查 | 要求 | 实测 | 结果 |
|---|---|---|---|
| TRAINING_MANAGER vptr0 | `0x4E8C678` | `0x4E8C678` | PASS |
| TRAINING_MANAGER vptr1 | `0x4E8C688` | `0x4E8C688` | PASS |
| 球员采样数 | ≥ 1,500 | 32,881 | PASS |
| Sharpness ∈ [0,10000] | 100% | 32,881/32,881 | PASS |
| Condition ∈ [0,10000] | 100% | 32,881/32,881 | PASS |
| Jadedness ≥ −500 | 100% | 32,881/32,881 | PASS |
| CA ≤ PA | 100% | 32,881/32,881 | PASS |
| Morale ∈ [1,20] | 100% | 32,881/32,881 | PASS |
| NatFit/Stam/Det ∈ [0,100] | 100% | 32,881/32,881 | PASS |

字段偏移 `0x258`（Sharpness）、`0x25A`（Jadedness）、`0x25C`（Condition）在实机上全部确认，内部标度 0–10000，Jadedness 下限 −500 均与 `layout.toml` 及实机分布一致。

---

## 8. 结论与证据边界

**已证实（硬证据）**：
- `TRAINING_MANAGER` 全局指针、双 vptr、构造函数、实机对象指针。
- `db::PLAYER` 中 Sharpness `0x258`、Jadedness `0x25A`、Condition `0x25C` 精确偏移及 0–10000 标度；Jadedness −500 下限。
- `natural_fitness`/`stamina`/`determination`/`morale`/`CA`/`PA`/人格块偏移。
- 传帮带无独立单件，托管于 `TRAINING_MANAGER`/训练单元（RTTI 阴性 + 实机单件目录双重确认）。
- 训练强度字节与 59 个训练会话效果字节的实机分布。

**重建假说（分支级审计待完成，不伪造常量）**：
- 每日体能恢复、锐度增长/衰减、长期疲劳累积与 −500 截断的确切系数。
- 训练强度四级（No Pitch/Half/Normal/Double）的精确乘数表。
- 传帮带性格收敛速率与 PPM 传承概率。

**建议后续**：对 `0x016DB2A0`（accumulate_player_training）、`0x016CDA10`（handle_event）及 `db::PLAYER` 每日更新函数做完整分支级反汇编，将 §4.3 / §5 / §6 的假说替换为带指令引用的已证实公式。

---

**交付文件清单**（`tracks/t27_mentoring_fatigue_sharpness_logic/out/`）：
1. `REPORT.md`（本文）
2. `mentoring_fatigue_catalog.json`
3. `verify_mentoring_fatigue_live.py`
4. `verify_result.json`（`all_checks_passed = true`，32,881 名球员）
5. `DONE.md`
