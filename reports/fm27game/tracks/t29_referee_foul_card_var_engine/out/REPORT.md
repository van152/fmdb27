# T29-03 FM27 裁判判罚尺度、红黄牌概率、VAR/点球判定与累计停赛(Ban) 原始逻辑逆向报告

## 交付状态
- **全部 5 个交付物已落盘**到 `<fm27game>\tracks\t29_referee_foul_card_var_engine\out\`
- **实机只读验证**：`all_pass = true`，5/5 项检查通过（PID 2436，仅只读通道）

---

## 1. 目标与环境

| 项目 | 值 |
|---|---|
| 目标二进制 | `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` |
| Build | Steam **26797085** |
| SizeOfImage | `0x1849A000` (406,938,072 B) |
| LinkTimestamp | `0x6AFF57A2` |
| 实机模块基址 | `0x7FF9BBE50000` (本次采样期间未变) |
| 实机进程 | `fm.exe` **PID 2436** (RAM ~4.08 GB) |
| 存档日期 | `2027-d305` (`0x7eb0131`) |
| 已加载对象 | 32,881 球员、19,064 俱乐部、20,719 职员 |
| 方法 | 静态 mmap 只读 (`t25_re_toolkit.py`, Capstone + `.pdata` 函数边界) + 实机只读内存 (`t25_live_broker.py`, `Win32ProcessMemory(read_only=True)`) |

### 安全红线（全程遵守）
- 严禁附加调试器（x64dbg）、严禁下断点、严禁挂起线程、严禁写 `fm.exe` 内存、严禁全进程 dump。
- 实机仅限只读 Win32 内存读取，每次读取经 `t25_live_broker.py` 全局文件锁串行化。
- **严禁全 `.text` 反汇编**：仅用 `t25_re_toolkit.py disasm` 定点反汇编目标函数（由 `.pdata` 边界限定）。
- 所有公式、常量、RVA、字段偏移必须同时有真实反汇编指令与实机只读验证交叉确认。推断项已在报告中标注 `inferred`，未臆测。

---

## 2. RTTI 类族与 vtable 定位

从 `rtti_all.txt` 及完整对象池普查（`active_pools_enriched.json` / `live_singletons.json`）定位如下关键类：

| 类 (RTTI) | TypeDescriptor RVA | 关键 vtable RVA | 对象池全局 RVA | 实测对象池 |
|---|---|---|---|---|
| `db::OFFICIAL` | `0x5855700` | **`0x508d958`** (vfunc[3]=`0x3195a20`) | `0x0587F4E0` | 761 个，slot 344，vtable 纯度 100% |
| `db::GAME_OFFICIAL` | `0x581a400` | `0x4e121c8` | `0x587A980` | 单例 |
| `simatch::MATCH_REFEREE` | `0x5848220` | `0x4f94038` | — | 比赛引擎内单场主裁判 |
| `simatch::MATCH_EXTRA_OFFICIAL` | `0x5867230` | `0x520ee58` | — | 比赛引擎内额外官员 |
| `sicomps::DISCIPLINE` | `0x58425b0` | `0x4f35ce8` | — | 竞赛纪律处理类 |
| `db::FOUL` | `0x584a4a0` | `0x500d978` | — | 犯规记录类 |
| `db::PLAYER_BAN` | — | 无 vtable (POD) | `0x0588D8A8` | 337 有效记录，slot 32 |
| `db::STARTING_BAN` | `0x5813710` | `0x4df4b88` | `0x0587A308` | 初始停赛记录 |
| `OFFICIAL_MANAGER` | `0x5856560` | `0x5091af8` | `0x587C5F0` | 裁判官员管理器单例 |
| `OFFICIAL_STATS_MANAGER` | — | `0x50e2440` | `0x5886578` | 裁判统计管理器单例 |
| `GAME_RULE_GROUP_MANAGER` | — | `0x4e19468` | `0x586B6B0` | 赛事规则组管理器（t25 前序证实） |

完整 vfunc 表与 RTTI 证据见 `referee_discipline_catalog.json`。

---

## 3. 实机对象池与裁判结构体字段映射

### 3.1 OFFICIAL 裁判对象池（db::OFFICIAL，slot 344）

实机 `chunk0_va = 0xB153AED640`，761 个槽全部命中 vtable `0x508d958`（纯度 100%）。构造函数 `0x0369FC40` 将字段置零并设固定标记，字段随数据库记录而变化。

| 偏移 | 类型 | 字段 | 值域（761 裁判实测） | 证据 |
|---|---|---|---|---|
| `0x000` | ptr | vtable (`0x508d958`) | — | 反汇编 + 实机纯度 |
| `0x008` | ptr | 第二虚表 (`0x508d948`) | — | 实机 |
| `0x048` | u8 | 裁判属性[0] | [7,20] | 实机分布 |
| `0x049` | u8 | 裁判属性[1] | [7,15] | 实机分布 |
| `0x04A` | u8 | 裁判属性[2] | [7,14] | 实机分布 |
| `0x04B` | u8 | 裁判属性[3] | [7,15] | 实机分布 |
| **`0x04C`** | **u8** | **红黄牌倾向字段**（cmp 0x0F/0x0D） | **[7,15]** | **0x03195A20 读取** |
| **`0x04D`** | **u8** | **红黄牌倾向字段**（cmp 0x0D/0x0C/8） | **[1,15]** | **0x03195A20 读取** |
| **`0x04E`** | **u8** | **Strictness 裁判判罚尺度**（cmp 7/3/0x10/8/0xF） | **[1,20]、uniq=18** | **0x03195A20 反汇编确认** |
| **`0x04F`** | **u8** | **红黄牌倾向字段**（cmp 0x0F/0x10/5） | **[1,8]** | **0x03195A20 读取** |
| `0x062` | u8 | Reputation 候选 | [183,206] | 实机分布（inferred） |
| `0x066` | u8 | 属性字段 | [1,18] | 实机分布 |
| `0x11C` | u8 | CA 当前能力 | [1,200] | 实机分布（informed inference） |
| `0x11E` | u8 | PA 潜在能力 | [1,200] | 实机分布（informed inference） |
| `0x122`–`0x128` | u8×7 | 裁判属性 | [1,20] | 实机分布 |
| `0x140` | u32 | 递增序列 ID | 464,465,466… | 实机分布 |

> `+0x4E Strictness` 已由 `0x03195A20` 的反汇编指令 `movzx eax, byte ptr [rcx+0x4e]` 并与 `7/3/0x10` 比较确认为判罚尺度核心读取点。其余 `+0x4C/+0x4D/+0x4F` 为同函数读取的红黄牌倾向字段；`Yellow Card / Red Card / Letting Game Flow` 的精确语义映射需进一步配对符号表，已标注 inferred。CA/PA/Reputation 按值域推断。

### 3.2 PLAYER_BAN 停赛记录池（db::PLAYER_BAN，slot 32，POD）

实机 `chunk0_va = 0xB1397DC030`，337 有效记录（空槽 `0xFFFFFFFF` 标记）。无 vtable，字段语义以观察值域为准：

| 偏移 | 类型 | 字段 | 观察值域 | 证据 |
|---|---|---|---|---|
| `0x00` | u32 | 球员索引/引用 | `0`、`1`、`2`、`9`、`0x75`、`0x8A`、`0x19FF`… | 实机 |
| `0x04` | u32 | 禁赛类型/掩码 | `0xFFF`、`0xF00`、`0x14FF`、`0x01FF`… | 实机 |
| `0x08` | ptr | 球员对象指针或 `0` | `0x53DBBAF0`… | 实机 |
| `0x0C` | u32 | 赛事/类型标记 | `0` 或 `0xB1` (177) | 实机 |
| `0x10` | u32 | 日期（禁赛截止/判罚日期） | `0x07EA…0x07EB`（与 current_date 同量级） | 实机 |
| `0x14` | u32 | 禁赛场次/掩码 | `0xFFFFxxxx` / `0xFF00xxxx` | 实机 |
| `0x18` | u32 | 打包标志位 | `0x03060001`、`0xFF000003`… | 实机 |
| `0x1C` | u32 | 停赛计数/严重度 | `0`、`1`、`2`、`3` | 实机 |

> `PLAYER_REMOVE_ALL_BANS` mutator（`0x026A3F80`，`vfunc[7]=0x04CB960`）写入 `player+0x10`（u16）与 `player+0x12`，实机 32,881 球员抽样 200 条中 `player+0x10` 全为 0（无活跃禁赛），与 t25_all_editor_handlers 前序证实一致。

### 3.3 球员属性名表（用于 Dirtiness / Aggression 按名查表）

| 符号名 | 字符串 RVA | 备注 |
|---|---|---|
| `aggression` | `0x508196D` | 球员攻击性 |
| `dirtiness` | `0x50819A5` | 球员肮脏/犯规倾向（t25 基线给定字段 `player+0x188`） |

犯规/红黄牌概率计算结合裁判 `Strictness` + 球员 `Dirtiness` / `Aggression` / `Tackling`，具体概率公式函数尚未在本 track 完全还原（已定位核心判罚入口）。

---

## 4. 核心函数反汇编（定点，.pdata 边界）

### 4.1 OFFICIAL::decide_card — 红黄牌判罚核心
- **RVA**: `0x03195A20`，**size**: `0x154`，**vtable `0x508d958` vfunc[3]**
- **签名**: `uint8_t __thiscall(db::OFFICIAL* this, uint8_t foul_severity)`
- **读取字段**: `referee+0x4E` (Strictness)、`referee+0x4C/+0x4D/+0x4F`（红黄牌倾向）、虚调用 `[vtable+0x5A0]`
- **返回**: 判罚码（`0x40` 为默认/无牌，或由 `edi` 位掩码组成）
- **关键指令**:
  - `movzx eax, byte ptr [rcx+0x4e]` — 读 Strictness
  - `cmp al, 7 / setb cl / shl ecx, 2` — Strictness 分档
  - `cmp al, 3 / mov edi, 0x100 / cmovge edi, ecx` — 低 Strictness → 256
  - `cmp byte ptr [rsi+0x4c], 0x0f / setge cl` — 黄牌阈值
  - `cmp al, 0x10 / setl al / and al, cl` — 复合条件
  - 虚调用 `call qword ptr [rax+0x5a0]` 读取球员属性（dirtiness/aggression 相关）
  - 返回前 `cmp byte ptr [rsi+0x4c], 0x0f / cmovl eax, edi` 等后处理
- **.pdata**: `begin 0x3195a20, end 0x3195b74`
- **唯一调用站点**: `0x0187344c`（函数 `0x01873420`）

### 4.2 MatchEngine 犯规/牌罚封装器
- **RVA**: `0x01873420`，**size**: `0x93`
- 从比赛上下文对象提取裁判指针后 `call 0x03195a20`，再做 `or ecx, 8`、`cmovl` 等后处理
- **.pdata**: `begin 0x1873420, end 0x18734b3`

### 4.3 PLAYER_REMOVE_ALL_BANS 禁赛清除 mutator
- **RVA**: `0x026A3F80`，**handler vfunc[7]**: `0x04CB960`
- **写入**: `player+0x10` (u16)、`player+0x12` (byte)
- 证据：t25_all_editor_handlers 已证实，实机 `player+0x10` 200/200 为 0

---

## 5. 配置变量与纪律规则字符串（DLL .rdata，sixml 变量表按名引用）

| 变量名 | RVA | 用途 |
|---|---|---|
| `fair_play_yellow_card_factor` | `0x4DEA04C` | 黄牌概率系数 |
| `fair_play_red_card_factor` | `0x4DEA069` | 红牌概率系数 |
| `yellow_card_info` | `0x4DEDE3F` | 黄牌信息字段 |
| `red_card_rule` | `0x4DEDE50` | 红牌规则字段 |
| `serious_red_card_info` | `0x4DEDE5E` | 严重红牌信息字段 |
| `red_card_info` | `0x4DEDE31` | 红牌信息字段 |
| `clear_yellow_cards` | `0x4DEDE89` | 黄牌清零规则字段 |
| `clear_yellow_card_bans` | `0x4DEDE9C` | 黄牌停赛清除字段 |
| `yellow_cards_no_suspension` | `0x4F54CD3` | 不触发停赛的黄牌阈值配置 |
| `suspension_yellows` | `0x4F88CA9` | 停赛黄牌计数配置 |

**禁赛阈值表**（字符串，`0x4F54CE3` 起）：`3_5_6_7_8` / `2_3_4` / `2_4_5_6` / `3_6_9` / `5_10_15` / `5_8_10_12` / `15_30_44_58_72` / `2_4_6` / `5_8_11_14_17` / `4_7_9_11` / `20_32_42_51` / `england` / `4_8_11_13_14` / `16_32_48` / `4_5_6_7` / `4_8_12_16` / `5_7_9_11` / `wales` / `usa_mls` / `4_7_10_11` / `3_5_7_9` / `5_9_12_14_15` / `4_7_10_13` / `5_9_13_17` / `4_6_8_10_12` / `3_4_5_6_7` / `12_24_36` / `5_9_12_15` / `4_6_7_8` / `5_9_13_15` / `no_ban`

这些数字串对应各联赛不同的黄牌累计停赛阶梯（例如 `5_10_15` = 第5/10/15张黄牌分别禁赛）。具体阶梯与联赛的绑定函数尚未在本 track 完全还原。

---

## 6. 实机验证结果

`verify_referee_discipline_live.py` 在 PID 2436 上重跑，**5/5 项检查全部通过**：

| 检查 | 结果 | 关键数据 |
|---|---|---|
| `static_rtti_vtables_functions` | PASS | OFFICIAL vtable 首条 vfunc `0x18318e440`（可执行段）；`decide_card` pdata `[0x3195a20, 0x3195b74]`；配置字符串全部存在 |
| `live_singletons` | PASS | GAME_OFFICIAL/OFFICIAL_MANAGER/OFFICIAL_STATS_MANAGER/GAME_RULE_GROUP_MANAGER 指针与 vtable 均匹配 |
| `official_pool` | PASS | 761/761 裁判 vtable 纯度 100%；Strictness `[1,20]`、`uniq=18`；CA/PA `[1,200]` |
| `player_ban_pool` | PASS | 337 有效 PLAYER_BAN 记录（目录 317），`+0x10` 日期与 current_date 同量级 |
| `player_ban_u16_field` | PASS | 200/200 球员 `player+0x10 == 0`（无活跃禁赛），与 PLAYER_REMOVE_ALL_BANS 一致 |

详细输出见 `verify_result.json`，25 条裁判样本已导出。

---

## 7. 未解边界（已标注，未臆测）

1. **VAR/点球判定核心函数**：RTTI 中有 `VAR` 相关字符串（`0x51F1793` “Matches not on tv have VAR rules…”），但未定位到 VAR 复核改判的具体函数 RVA 与点球判定逻辑；仅定位到配置变量与 news 字符串。
2. **犯规/红黄牌概率完整公式**：`0x03195A20` 仅为判罚码生成入口；与裁判 Strictness + 球员 Dirtiness/Aggression/Tackling 组合成最终概率的完整算术未完全还原。
3. **Yellow Card / Red Card / Letting Game Flow 的精确字段语义**：`+0x4C/+0x4D/+0x4F` 已确认为被读取，但与三个裁判尺度的具体映射尚未通过符号表交叉验证，标注 inferred。
4. **禁赛阶梯与联赛的绑定函数**：字符串表 `3_5_6_7_8`…已定位，但各联赛选用哪条阶梯的决策函数未解。
5. **CA/PA/Reputation 字段偏移**：按值域推断（`0x11C`/`0x11E`/`0x062`），尚未通过 mutator 反汇编完全绑定，标注 informed inference。

---

## 8. 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本逆向报告（RTTI/vtable 表、结构体布局、函数 RVA 与反汇编摘要、配置变量、实机统计、未解边界） |
| `referee_discipline_catalog.json` | 类/单件/池/字段/函数/常量的结构化目录 |
| `verify_referee_discipline_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机验证输出（all_pass=true，5/5 检查） |
| `DONE.md` | 本交付摘要 |

### 复现命令
```bash
cd <fm27game>/tracks/t29_referee_foul_card_var_engine/out
python verify_referee_discipline_live.py --pid 2436 --out verify_result.json

# 静态侧（参考）
cd <fm27game>
python scripts/t25_re_toolkit.py disasm 0x3195a20 --max 220
python scripts/t25_re_toolkit.py disasm 0x1873420 --max 100
python scripts/t25_re_toolkit.py vtable ".?AVOFFICIAL@db@@"
```

---

## 9. 结论

已在 **Steam FM27 build 26797085** 实机 PID 2436 上，仅通过只读内存通道，挖出裁判对象池（`db::OFFICIAL`，761 个，vtable `0x508d958`）、Strictness 判罚尺度字段（`+0x4E`，值域 1–20）、红黄牌判罚核心函数（`0x03195A20`，vfunc[3]）、比赛引擎封装器（`0x01873420`）、PLAYER_BAN 停赛记录池（`0x0588D8A8`，slot 32，337 条有效记录）与 PLAYER_REMOVE_ALL_BANS 禁赛字段（`player+0x10`），并全部在实机上只读验证通过（5/5 PASS）。VAR/点球与完整概率公式仍为后续 track 的未解边界，已如实标注，未臆测。
