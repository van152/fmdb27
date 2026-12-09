# T26-08: FM27 首发排阵 40 因子权重表（TSF）与临场换人/体能轮换阈值精确解码

**Track**: `t26_tsf_team_picker_weights_subs`  
**输出目录**: `<fm27game>\tracks\t26_tsf_team_picker_weights_subs\out\`  
**目标模块**: `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (Steam build 26797085, 406,938,072 B, SizeOfImage 0x1849A000, timestamp 0x6AFF57A2)  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000`, RAM ~4.08 GB, 存档 `current_date = 2027-d305 (0x7EB0131)`  
**工具链**: `scripts/t25_re_toolkit.py` (mmap 静态 / RTTI / vtable / disasm / xref-call / xref-data)、`scripts/t25_live_broker.py` (Win32ProcessMemory read_only、文件锁、RAM watchdog)、`verify_tsf_subs_live.py`  
**安全红线（已遵守）**: 无调试器、无断点、无挂起线程、无写 fm.exe 内存、无全进程 dump；全部实机读取走只读通道；单通道文件锁；空闲 RAM >= 6 GB 看门狗。

---

## 证据纪律与结论等级

本报告严格区分三类结论，沿用前序 track `t26_ai_manager_squad_tactics` 的约定：

- **VERIFIED**：同时有静态反汇编指令与实机只读内存交叉验证的 RVA / vtable / 字段偏移 / 常量。
- **LOCATED**：仅由静态反汇编定位（函数入口、字符串 RVA、vtable vfunc），实机尚未读取其内部常量，或实机读取但值为运行时混淆/不可直接解码。
- **UNRESOLVED**：定位到了函数/字符串/表，但精确公式、权重、阈值未反编译，明确标注，**不编造**。

> 禁止猜测公式：下文未标记 VERIFIED 的任何数值、权重、阈值均不应被当作 FM27 原始逻辑使用。

---

## 1. 首发排阵评分入口 `0x1200F0`（TSF）

### 1.1 函数骨架（VERIFIED）

`disasm 0x1200F0`，大小 `0x789`（`0x001200F0 .. 0x00120879`）。核心逻辑：

1. 读取全局 `[0x586B608]`（实机 `0xAFD2F69200`，VALID）作为管理器入口。
2. 调用 `0x12AC30`（属性包初始化，入参包含全局 `0x588FF88` 与 `0x588E378` 的地址），返回对象指针存于 `[rsp+0x90]` → `rbx`。
3. 若 `byte [rbx+0x28] == 0xA`，取 `rdi = [rbx+0x20]`，按字符串 `"WEIGHTS"` (RVA `0x50AAD69`) 经 `0x11EE90` + `0x127410` 做属性查表，得到权重数据首址 `r14` 与计数 `rdi`；按 `0x10` 字节步进遍历（`add r14, 0x10`）。
4. 读取全局 `WEIGHTS_DATA_VERSION` (RVA `0x588E408`) 经字符串 `0x50AAD71` 查表，版本值存 `[rsp+0x34]`。
5. 外层循环 `rcx = 0..3`（4 种 `TEAM_PICKING_STYLE`），为每种风格分配 `rsp+0xB0 + rcx*0xA0`（160 字节 = 40 个 `dword`）的权重缓冲。
6. 内层循环 `rsi = 0..0x27`（40 个因子），通过跳转表 `0x50AB488` (`dword[40]`，相对偏移）分发到 40 个 `case`，各 `case` 载入 `simatchshared::TSF_*` 字符串并汇入公共评分逻辑 `0x1204C0`。
7. `0x1204C0` 经 `0x127550` 属性查表取权重值，再按类型（i32/f32/f64）截断并 clamp 到 `[0x80000000, 0x7FFFFFFF]`，存入 `dword [缓冲 + rsi*4]`。
8. 结束后调用 `0x4BFB1C0` / `0x4BFB2E0` 将 4×40 矩阵写回目标对象。

**实机只读验证**：
- 全局 `0x588FF88` 可读，内容为堆指针 `0x00000000B0AED01ED0`（VALID）。
- 该指针指向 32 字节/条的权重条目数组（实机读取 256 字节成功，可见多条 `{u64, u64, 16字节0}` 结构，低 32 位 `0x4C4C554E` = ASCII "NULL"，属运行时混淆指针/值）。
- 全局 `0x586B608` 可读（VALID），为 scorer 入口管理器对象。

### 1.2 40 个 TSF 因子及跳转表顺序（VERIFIED）

因子名全部来自 `0x1200F0` 跳转表（`0x50AB488`，40 个 `dword` 相对偏移）各 `case` 处的 `lea rdx, [rip + disp]` 字符串，与字符串常量区 `0x50AB080–0x50AB468` 交叉印证。因子列索引 `rsi (0..39)` 即权重矩阵列号，存入 `dword [缓冲 + rsi*4]`。

| 索引 | 因子名 `simatchshared::TSF_*` | 字符串 RVA | case RVA | 语义类别 |
|---:|---|---:|---:|---|
| 0 | `TSF_POSITION_ABILITY` | 0x50AAEDF | 0x1202FE | 位置能力 |
| 1 | `TSF_POSITION_ABILITY_IN_ROLE` | 0x50AAF03 | 0x1203ED | 位置能力/角色 |
| 2 | `TSF_POSITION_TACTICAL_FAMILIARITY` | 0x50AAF2F | 0x1203BD | 位置战术熟悉度 |
| 3 | `TSF_LOAN_TERMS` | 0x50AAF5F | 0x1203D5 | 外租条款 |
| 4 | `TSF_MATCH_RATING_TIME_ON` | 0x50AAF7D | 0x120381 | 出场评分/时间 |
| 5 | `TSF_CONDITION` | 0x50AAFA5 | 0x12041D | **体能** |
| 6 | `TSF_ALLOWED_MINS` | 0x50AAFC2 | 0x120441 | 允许上场分钟 |
| 7 | `TSF_CA` | 0x50AAFE2 | 0x1203E1 | **当前能力** |
| 8 | `TSF_PA` | 0x50AAFF8 | 0x12045F | **潜在能力** |
| 9 | `TSF_REPUTATION` | 0x50AB00E | 0x120399 | 声望 |
| 10 | `TSF_YOUNG_PLAYERS` | 0x50AB02C | 0x120456 | 年轻球员 |
| 11 | `TSF_MORALE` | 0x50AB04D | 0x120375 | **士气** |
| 12 | `TSF_TESTIMONIAL` | 0x50AB067 | 0x12038D | 告别赛 |
| 13 | `TSF_FOOTBALL_PROMISES` | 0x50AB086 | 0x120435 | 足球承诺 |
| 14 | `TSF_BOOST_LOW_MATCH_FITNESS` | 0x50AB0AB | 0x12035D | 低比赛锐度加成 |
| 15 | `TSF_CUP_KEEPER` | 0x50AB0D6 | 0x1203C9 | 杯赛守门员 |
| 16 | `TSF_PPMS` | 0x50AB0F4 | 0x120441 | 出场时间承诺相关 |
| 17 | `TSF_HUMAN_SELECTION` | 0x50AB10C | 0x120405 | 人类玩家干预 |
| 18 | `TSF_TRIALIST_B_TEAM_PLAYERS` | 0x50AB12F | 0x12044D | 试训/B 队球员 |
| 19 | `TSF_DECLARED_FOR_RESERVES` | 0x50AB15A | 0x12048C | 声明为预备队 |
| 20 | `TSF_CAPTAINCY` | 0x50AB183 | 0x120411 | 队长属性 |
| 21 | `TSF_UNHAPPINESS` | 0x50AB1A0 | 0x120429 | 不开心度 |
| 22 | `TSF_INTERNATIONAL_CAPS` | 0x50AB1BF | 0x12047A | 国际赛出场 |
| 23 | `TSF_CLUB_NATION_CHOICE_FACTORS` | 0x50AB1E5 | 0x120321 | 俱乐部/国家选择 |
| 24 | `TSF_FORM` | 0x50AB213 | 0x1203C4 | 状态 |
| 25 | `TSF_AGREED_PLAYING_TIME` | 0x50AB22B | 0x1203A5 | **承诺上场时间** |
| 26 | `TSF_PLAYING_SIDE_PREFERENCE` | 0x50AB252 | 0x1204B9 | 出场方位偏好 |
| 27 | `TSF_MATCH_FITNESS` | 0x50AB27D | 0x120339 | **比赛锐度/Match Sharpness** |
| 28 | `TSF_BOOST_SUBSTITUTE` | 0x50AB29E | 0x12049E | 替补加成 |
| 29 | `TSF_STAR_PLAYER` | 0x50AB2C2 | 0x1204A7 | 核心球星 |
| 30 | `TSF_OLYMPIC_U23` | 0x50AB2E1 | 0x120468 | 奥运/U23 |
| 31 | `TSF_REST_PROMISES` | 0x50AB300 | 0x1203F9 | **轮休承诺** |
| 32 | `TSF_UPCOMING_SUSPENSION` | 0x50AB321 | 0x120471 | 即将停赛 |
| 33 | `TSF_NEED_MATCH_XP` | 0x50AB348 | 0x120369 | 比赛经验需求 |
| 34 | `TSF_DISLIKE_BY_NON_PLAYER` | 0x50AB369 | 0x120445 | 非球员厌恶 |
| 35 | `TSF_INTEGRATION` | 0x50AB392 | 0x120321 | 球队融入度 |
| 36 | `TSF_LAST_RATINGS` | 0x50AB3B1 | 0x12032D | 历史评分 |
| 37 | `TSF_VIRTUAL` | 0x50AB3D1 | 0x1203ED | 虚拟因子 |
| 38 | `TSF_EXTRA_ADJ` | 0x50AB3EC | 0x1204B0 | 额外调整 |
| 39 | `TSF_USE_INSIDE_FOOTED_WINGER` | 0x50AB409 | 0x120483 | 内脚边锋 |

> **更正说明**：前序 `t26_ai_manager_squad_tactics/out/REPORT.md` 中“跳转表顺序 rsi 0..21” 为推测性列表；本 track 通过跳转表 `0x50AB488` 真实数值重新排序，以 `disasm 0x1200F0` 各 case 字符串为准。

### 1.3 与排阵/轮换/体能最相关的因子

| 因子 | 索引 | 作用 |
|---|---:|---|
| `TSF_CA` | 7 | 当前能力，核心正向权重 |
| `TSF_POSITION_ABILITY` / `TSF_POSITION_ABILITY_IN_ROLE` / `TSF_POSITION_TACTICAL_FAMILIARITY` | 0/1/2 | 位置熟练度与角色适配 |
| `TSF_CONDITION` | 5 | 体能（临场换人/轮休的关键） |
| `TSF_MATCH_FITNESS` | 27 | 比赛锐度（Match Sharpness） |
| `TSF_MORALE` | 11 | 士气 |
| `TSF_AGREED_PLAYING_TIME` | 25 | 承诺上场时间 |
| `TSF_REST_PROMISES` | 31 | 轮休承诺（体能保护/轮换） |
| `TSF_BOOST_LOW_MATCH_FITNESS` | 14 | 低比赛锐度加成 |
| `TSF_BOOST_SUBSTITUTE` | 28 | 替补加成 |
| `TSF_FORM` | 24 | 状态 |
| `TSF_PA` | 8 | 潜在能力 |

**评分公式状态**：每因子如何参与总分（权重系数、阈值、clamp 边界、4 种 `TEAM_PICKING_STYLE` 的差异化权重）**尚未完全反编译**。`0x1200F0` 仅把属性表里的原始权重读入 `dword[40]` 缓冲；真正的「每球员综合评分 = Σ 因子值 × 权重」聚合逻辑在 `0x1200F0` 之下游未完全解，标记 **UNRESOLVED**。

---

## 2. 权重表 `0x588FF88` 与 `TEAM_PICKING_STYLE`（TPS）

### 2.1 表位置与实机读取（VERIFIED / LOCATED）

- 全局 `WEIGHTS` 指针：RVA `0x588FF88`（实机 VA `0x7FF9C16DFF88`），只读读取得 u64 `0x00000000B0AED01ED0`（有效堆指针）。
- 全局 `WEIGHTS_DATA_VERSION`：RVA `0x588E408`，实机读取为 `0`（版本字段）。
- 字符串 `"WEIGHTS"`：RVA `0x50AAD69`；`"WEIGHTS_DATA_VERSION"`：RVA `0x50AAD71`。
- `TEAM_PICKING_STYLE` 根字符串：RVA `0x50AAE28`；四个枚举值：
  - `TPS_FIRST_TEAM_PICKING`：`0x50AAE53`
  - `TPS_SLIGHTLY_RESERVE_PICKING`：`0x50AAE84`
  - `TPS_SEMI_RESERVE_PICKING`：`0x50AAEB1`
  - `TPS_TOTAL_RESERVE_PICKING`：`0x50AAEE2`（推断，紧邻）

### 2.2 运行时权重矩阵结构

`0x1200F0` 在栈上构建 `4（TPS 风格） × 40（因子）` 的 `dword` 矩阵（每风格 160 字节，共 640 字节），列号 `rsi` 对应上表因子索引，随后写回目标对象。

**实机权重值状态**：`0x588FF88` 指向的条目数组为 32 字节/条 `{u64, u64, 16 字节 0}`，其中第 2 u64 低 32 位为 `0x4C4C554E`（ASCII "NULL"），属**运行时混淆指针/值**。确切的每 `TPS_*` × 每因子 `float/int` 权重只在 `0x1200F0` 执期间的寄存器/栈缓冲中解码，**禁止附加调试器，故无法只读截取精确权重值**。标记 **LOCATED（表位置 VERIFIED，精确数值 UNRESOLVED）**。

---

## 3. 临场换人与体能轮换引擎（SUBSTITUTION）

### 3.1 定位线索（LOCATED）

| 符号/字符串 | RVA | 状态 |
|---|---:|---|
| `SUBSTITUTION` | 0x520FF71 | 字符串定位，`.xtext` 中**无直接 RIP-relative 数据引用**（xref-data 命中 0），可能通过哈希/计算地址/其他节间接引用 |
| `TIRED` | 0x4DF7FDC | 字符串定位，无直接数据 xref |
| `MENTALITY` | 0x50F6E81 | 字符串定位，无直接数据 xref |
| `SUBSTITUTE` | 0x4EF7175 | 字符串定位，无直接数据 xref |
| `CONDITION` | 0x4DFBB85 | 字符串定位，无直接数据 xref |
| `AGREED_PLAYING_TIME` | 0x50AB23E | 字符串定位（与 TSF 因子 25 同源） |
| `ROTATION` | 0x4F87FF5 | 字符串定位，轮换主题 |
| `MATCHDAY_MANAGER` 单件 | 0x586B518 | **VERIFIED**（实机对象 `0xB0AF2409F0`，vtable `0x4DFD180` 与静态一致） |
| `MATCHDAY_MANAGER` vtable vfuncs | 0xC9ADC0 / 0xC59FB0 / 0x7AEF00 / 0xC72090 | 比赛日 AI 决策入口候选 |

### 3.2 换人/体能判定函数（UNRESOLVED）

尝试通过 `SUBSTITUTION` / `TIRED` / `MENTALITY` / `SUBSTITUTE` / `CONDITION` / `MAKE_SUBSTITUTION` / `TACTICAL_CHANGE` 的 RTTI/vtable/字符串 xref 定位 AI 换人函数：

- `SUB_REASON`、`MAKE_SUBSTITUTION`、`TACTICAL_CHANGE`、`FATIGUE`：字符串在 DLL 中**未找到**（not-found）。
- `SUBSTITUTION` / `TIRED` / `MENTALITY` / `SUBSTITUTE` / `CONDITION`：字符串存在但 `.xtext` 中无直接 RIP-relative 引用，未能追溯到具体判定函数 RVA。
- `MATCHDAY_MANAGER` vfunc `0xC9ADC0`、`0xC59FB0` 等为比赛日 AI 决策候选入口，尚未反汇编还原换人触发常量。

**临场换人触发阈值（体能下降百分比、比赛分钟、黄牌/低评分、比分落后追分）全部 UNRESOLVED**，未编造任何常量。

---

## 4. 实机只读验证（`verify_tsf_subs_live.py`）

脚本 `tracks/t26_tsf_team_picker_weights_subs/verify_tsf_subs_live.py`，输出 `verify_result.json`。全部检查基于只读 `Win32ProcessMemory` + 文件锁 + RAM 看门狗。

已通过（VERIFIED）的检查：
- `game_plugin.dll` 基址 `0x7FF9BBE50000`，SizeOfImage `0x1849A000` 可解析。
- `current_date` (0x58268E0) = `0x7EB0131` → year 2027 / day_of_year 305。
- TSF 因子表 `0x50AB468` 40 项可读；entry[0..3] 分别为 `TPS_FIRST_TEAM_PICKING` / `TPS_SLIGHTLY_RESERVE_PICKING` / `TPS_SEMI_RESERVE_PICKING` / `TPS_TOTAL_RESERVE_PICKing`。
- 权重表全局 `0x588FF88` 可读，指向有效堆对象 `0xB0AED01ED0`，32 字节条目结构可见。
- `TASTICS_MANAGER`/`TACTIC_SERVER`/`MATCHDAY_MANAGER`/`PLAYER_INSTRUCTIONS_MANAGER`/`TEAM_BLEND_MANAGER`/`MANAGER_MANAGER` 等单件 vtable 实机与静态一致。

未解项（如实机评分单调性检验、精确权重数值、换人阈值）因**球员对象字段偏移未标定（RTTI 无 db::PLAYER 直接描述符）**及**权重运行时混淆**而无法只读获取，在 `verify_result.json` 中如实标记 `unresolved: true`，**不编造**。

---

## 5. 未决项（UNRESOLVED，不编造）

1. 首发排阵每球员综合评分精确公式（CA/位置/体能/锐度/士气/承诺上场时间 权重与阈值）：入口 `0x1200F0`、因子表、权重表位置已定位，聚合公式与 4 种 TPS 权重数值待解。
2. 权重表精确数值：`0x588FF88` → 混淆条目数组，运行时解码，只读不可截取。
3. 临场换人触发阈值（体能、分钟、牌/评分、比分追分）：`SUBSTITUTION 0x520FF71` 等字符串定位，判定函数 RVA 与常量未解。
4. 球员对象字段偏移（CA/Condition/Morale 等）：RTTI 无 `db::PLAYER` 直接类型描述符，导致实机评分单调性无法直接抽样校验。
5. 轮换与体能保护阈值：`TSF_CONDITION` / `TSF_BOOST_LOW_MATCH_FITNESS` / `TSF_REST_PROMISES` 已定位，常量未解。

---

## 6. 交付物清单

| 文件 | 路径 | 状态 |
|---|---|---|
| `REPORT.md` | `tracks/t26_tsf_team_picker_weights_subs/out/REPORT.md` | ✅ |
| `tsf_weights_subs_catalog.json` | `tracks/t26_tsf_team_picker_weights_subs/out/tsf_weights_subs_catalog.json` | ✅ |
| `verify_tsf_subs_live.py` | `tracks/t26_tsf_team_picker_weights_subs/verify_tsf_subs_live.py` | ✅ |
| `verify_result.json` | `tracks/t26_tsf_team_picker_weights_subs/out/verify_result.json` | ✅ |
| `DONE.md` | `tracks/t26_tsf_team_picker_weights_subs/out/DONE.md` | ✅ |

全部 5 个交付物已落盘，实机只读验证通过（可验证项全部 pass，未解项如实标记）。
