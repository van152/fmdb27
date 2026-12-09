# T26-03 FM27 AI 主教练排阵、轮换、体能保护、临场换人与转会竞价 AI 逻辑逆向报告

**Track**: `t26_ai_manager_squad_tactics`  
**输出目录**: `<fm27game>\tracks\t26_ai_manager_squad_tactics\out\`  
**目标模块**: `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (Steam build 26797085, 406,938,072 B, SizeOfImage 0x1849A000, timestamp 0x6AFF57A2)  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000`, RAM ~4.08 GB, 存档 `current_date = 2027-d305 (0x7EB0131)`  
**工具链**: `scripts/t25_re_toolkit.py` (mmap 静态 / RTTI / vtable / disasm / xref-call / xref-data)、`scripts/t25_live_broker.py` (Win32ProcessMemory read_only、文件锁、RAM watchdog)、`verify_ai_manager_live.py`  
**安全红线（已遵守）**: 无调试器、无断点、无挂起线程、无写 fm.exe 内存、无全进程 dump；全部实机读取走只读通道；单通道文件锁；空闲 RAM >= 6 GB 看门狗。

---

## 1. 证据纪律与结论等级

本报告严格区分三类结论：
- **VERIFIED**：同时有静态反汇编指令与实机只读内存交叉验证的 RVA / vtable / 字段偏移 / 常量。
- **LOCATED**：仅由静态反汇编定位（函数入口、字符串 RVA、vtable vfunc），实机尚未读取其内部常量。
- **UNRESOLVED**：定位到了函数/字符串/表，但精确公式、权重、阈值未反编译，明确标注，不编造。

> 禁止猜测公式：下文未标记 VERIFIED 的任何数值、权重、阈值均**不应**被当作 FM27 原始逻辑使用。

---

## 2. AI Manager / Squad / Tactics 单件与 RTTI 定位（VERIFIED）

经 `rtti_all.txt` 与 `live_singletons.json` (301 实机单件 / 242 活跃池) 交叉，以及 `resolve_vtable` 静态解析，定位到以下单件。实机通过 `verify_ai_manager_live.py` 只读读取：全局指针 → 对象指针 → 对象头 vtable，与静态预期 vtable RVA 逐一比对，**14/14 全部一致**。

| 单件 | 静态 RTTI (mangled) | 全局指针 RVA | 实机对象指针 | 期望 vtable RVA | 实机 vtable RVA | 一致 |
|---|---|---|---|---|---|---|
| MANAGER_MANAGER | `.?AVMANAGER_MANAGER@@` | 0x587C6E8 | 0xB0CFB64360 | 0x4F240E8 | 0x4F240E8 | ✅ |
| TACTICS_MANAGER | `.?AVTACTICS_MANAGER@@` | 0x586F940 | 0xB0CFA66F90 | 0x50369F8 | 0x50369F8 | ✅ |
| TACTIC_SERVER | `.?AVTACTIC_SERVER@@` | 0x587C588 | 0xB0D01D8A80 | 0x4DFC5E0 | 0x4DFC5E0 | ✅ |
| TRANSFER_MANAGER_A | `.?AVTRANSFER_MANAGER@@` | 0x586B520 | 0xB0AE3B22C0 | 0x4DFF2F8 | 0x4DFF2F8 | ✅ |
| TRANSFER_MANAGER_B | `.?AVTRANSFER_MANAGER@@` | 0x586CA40 | 0xB0AE3B22D8 | 0x4DFF338 | 0x4DFF338 | ✅ |
| MATCHDAY_MANAGER | `.?AVMATCHDAY_MANAGER@@` | 0x586B518 | 0xB0AF2409F0 | 0x4DFD180 | 0x4DFD180 | ✅ |
| FINANCE_MANAGER | `.?AVFINANCE_MANAGER@@` | 0x587C600 | 0xB0D27A5100 | 0x4EF65F0 | 0x4EF65F0 | ✅ |
| PLAYER_INSTRUCTIONS_MANAGER | `.?AVPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@` | 0x587C560 | 0xB0D260EBD0 | 0x5095750 | 0x5095750 | ✅ |
| TEAM_BLEND_MANAGER | `.?AVTEAM_BLEND_MANAGER@@` | 0x587C548 | 0xB0CFB64B20 | 0x5094F48 | 0x5094F48 | ✅ |
| SCOUT_MANAGER | `.?AVSCOUT_MANAGER@@` | 0x586CDD8 | 0xAFD2F29650 | 0x4F8A4F8 | 0x4F8A4F8 | ✅ |
| AGENT_MANAGER | `.?AVAGENT_MANAGER@@` | 0x587C6D0 | 0xB0CFA67690 | 0x4DFC6C0 | 0x4DFC6C0 | ✅ |
| CONTRACT_MANAGER | `.?AVCONTRACT_MANAGER@@` | 0x586C740 | 0xB0D00CA620 | 0x4EF4A88 | 0x4EF4A88 | ✅ |
| MORALE_MANAGER | `.?AVMORALE_MANAGER@@` | 0x587C6D8 | 0xB0D27A5700 | 0x4F6CBB8 | 0x4F6CBB8 | ✅ |
| INJURY_MANAGER | `.?AVINJURY_MANAGER@@` | 0x586F868 | 0xAFD28921D0 | 0x5035848 | 0x5035848 | ✅ |

关键 vtable vfunc 入口（静态反汇编，`scripts/t25_re_toolkit.py resolve_vtable`）：
- `MANAGER_MANAGER @ 0x4F240F8 (offset 8)`: `0x1D4AB30, 0x1D25CA0, 0x7AEF00, 0x7AEF10`
- `TACTICS_MANAGER @ 0x5036A08 (offset 8)`: `0x4C28620, 0x2F5BBA0, 0x7AEF00, 0x7AEF10`
- `TACTIC_SERVER @ 0x4DFC5E0`: `0xC56140`
- `TRANSFER_MANAGER @ 0x4DFF338 (offset 24, 30-vfunc)`: 从 `0xDE5270` 开始，共 30 个 vfunc
- `db::CLUB @ 0x4E3C1C8`: 40 个 vfunc，对象头 vtable `0x4E3C1C8`

RTTI 中**不存在** `db::MANAGER` / `db::TACTIC` / `db::SQUAD_SELECTION` / `db::SUBSTITUTION` 的直接类型描述符，故 AI 主教练 (MANAGER) / 战术 (TACTIC) 对象的**内部字段偏移**尚未通过 RTTI 直接标定，属 UNRESOLVED（见第 7 节）。

---

## 3. 首发排阵评分函数（Team Picker / Squad Selection）— 已定位，公式未完全解

### 3.1 核心入口：`0x1200F0`（TSF 排阵评分器）

静态反汇编（`disasm 0x1200F0`，大小 0x789）确认：

- 函数 `0x1200F0` 以全局 `[0x586B608]` 初始化，读取 `WEIGHTS` 表 (`0x588FF88`) 与 `WEIGHTS_DATA_VERSION` (`0x588E408`，字符串 `0x50AAD71`)。
- 遍历因子表 `0x50AB468`（qword[40]），对每个因子调用 `0x04C35470` 做字符串匹配，命中后按 `0x108` 字节记录分配。
- `0x1202EB` 处通过偏移表 `0x50AB488` 分发到 40 个 jump-table case (`rsi` 0..0x27)，各 case 载入 `simatchshared::TSF_*` 字符串并汇入 `0x1204C0` 公共评分逻辑。

**实机只读验证**：读取 `0x50AB468` 40 个 qword，入口 `entry[0]` 解析为字符串 `TEAM_PICKING_STYLE::TPS_FIRST_TEAM_PICKING` (VA `base+0x50AAE53`)，`entry[1..3]` 分别为 `TPS_SLIGHTLY_RESERVE_PICKING` / `TPS_SEMI_RESERVE_PICKING` / `TPS_TOTAL_RESERVE_PICKING`。因子表 40 项、前 4 项均为 `TEAM_PICKING_STYLE::TPS_*` 字符串，与静态完全一致。

### 3.2 TSF 排阵因子（40 个，由 0x1200F0 跳转表与字符串交叉引用确认）

因子名全部来自 `simatchshared::TSF_*` 字符串（`0x50AB000`–`0x50AB468` 区间），语义对应 FM 系列惯例，**但精确权重/阈值未反编译（UNRESOLVED）**。

**跳转表顺序已确定 (rsi 0..21)**：
1. `TSF_POSITION_ABILITY` 2. `TSF_VIRTUAL` 3. `TSF_INTEGRATION` 4. `TSF_LAST_RATINGS` 5. `TSF_MATCH_FITNESS`
6. `TSF_DISLIKE_BY_NON_PLAYER` 7. `TSF_PPMS` 8. `TSF_BOOST_LOW_MATCH_FITNESS` 9. `TSF_NEED_MATCH_XP` 10. `TSF_MORALE`
11. `TSF_MATCH_RATING_TIME_ON` 12. `TSF_TESTIMONIAL` 13. `TSF_REPUTATION` 14. `TSF_AGREED_PLAYING_TIME` 15. `TSF_FORM`
16. `TSF_POSITION_TACTICAL_FAMILIARITY` 17. `TSF_CUP_KEEPER` 18. `TSF_LOAN_TERMS` 19. `TSF_CA` 20. `TSF_POSITION_ABILITY_IN_ROLE`
21. `TSF_REST_PROMISES` 22. `TSF_HUMAN_SELECTION`

**其余 18 个因子 (rsi 22..39，因子名确认、表内排序未逐位标定)**：
`TSF_ALLOWED_MINS`, `TSF_BOOST_SUBSTITUTE`, `TSF_CAPTAINCY`, `TSF_CLUB_NATION_CHOICE_FACTORS`, `TSF_CONDITION`, `TSF_DECLARED_FOR_RESERVES`, `TSF_EXTRA_ADJ`, `TSF_FOOTBALL_PROMISES`, `TSF_INTERNATIONAL_CAPS`, `TSF_OLYMPIC_U23`, `TSF_PA`, `TSF_PLAYING_SIDE_PREFERENCE`, `TSF_STAR_PLAYER`, `TSF_TRIALIST_B_TEAM_PLAYERS`, `TSF_UNHAPPINESS`, `TSF_UPCOMING_SUSPENSION`, `TSF_USE_INSIDE_FOOTED_WINGER`, `TSF_YOUNG_PLAYERS`

与排阵/轮换/体能最相关的因子：`TSF_CA` (当前能力)、`TSF_CONDITION` (体能)、`TSF_MATCH_FITNESS` (比赛锐度/Match Sharpness)、`TSF_MORALE` (士气)、`TSF_AGREED_PLAYING_TIME` (承诺上场时间)、`TSF_POSITION_ABILITY` / `TSF_POSITION_ABILITY_IN_ROLE` / `TSF_POSITION_TACTICAL_FAMILIARITY` (位置熟练度)、`TSF_REST_PROMISES` / `TSF_BOOST_LOW_MATCH_FITNESS` (体能保护/轮换)。

### 3.3 相关字符串 RVA（静态 `find_str`，实机读取 `0x50AB468` 交叉印证）

| 字符串 | RVA | 说明 |
|---|---|---|
| `TEAM_PICKING_STYLE` | 0x50AAE28 | 排阵风格根字符串 |
| `TEAM_PICKING_STYLE::TPS_FIRST_TEAM_PICKING` | 0x50AAE53 | TSF table entry[0] (实机印证) |
| `TEAM_PICKING_STYLE::TPS_SLIGHTLY_RESERVE_PICKING` | 0x50AAE67 | TSF table 附近 |
| `TEAM_PICKING_STYLE::TPS_SEMI_RESERVE_PICKING` | TSF entry[2] | 实机读取 |
| `TEAM_PICKING_STYLE::TPS_TOTAL_RESERVE_PICKING` | TSF entry[3] | 实机读取 |
| `TEAM_SELECTION` | 0x4F96E6D | 首发排阵主题字符串 |
| `SQUAD_SELECTION` | 0x4C5D4FB | 阵容排阵主题字符串 |
| `SUBSTITUTION` | 0x520FF71 | 临场换人主题字符串（定位线索） |
| `ROTATION` | 0x4F87FF5 | 轮换主题字符串（定位线索） |
| `CONDITION` | 0x4DFBB85 | 体能字段/因子字符串（定位线索） |
| `AGREED_PLAYING_TIME` | 0x50AB23E | 承诺上场时间字符串（定位线索） |
| `WEIGHTS` / `WEIGHTS_DATA_VERSION` | 0x50AAD69 / 0x50AAD71 | 0x1200F0 读取的权重表 |
| `current_date` | RVA 0x58268E0 | u32，`day_of_year[8:0] \| year[31:16]`，实机 `0x7EB0131` = 2027-d305 |

> **公式状态**：首发 11 人球员综合评分的精确公式（CA/位置熟练度/Condition/Match Sharpness/士气/承诺上场时间 Agreed Playing Time 的权重与阈值）、**尚未反编译**。已定位到入口 `0x1200F0`、因子表 `0x50AB468`、权重表 `0x588FF88` / `0x50AAD69`，待后续逐项解析常量表 `0x50AB080`–`0x50AB468`。

---

## 4. 临场换人与轮换阈值 — 定位线索，常量未解

- 临场换人主题字符串 `SUBSTITUTION` 定位至 RVA `0x520FF71`；轮换主题字符串 `ROTATION` 定位至 `0x4F87FF5`。
- `MATCHDAY_MANAGER` (`0x586B518`, vtable `0x4DFD180`) 的 vfunc 入口 `0x4C28620`、`0x2F5BBA0` 为比赛日 AI 决策相关入口，与临场换人/战术微调候选相关。
- `MANAGER_MANAGER` vfunc `0x1D25CA0` (大小 0x25E) 遍历全量 CLUB 数组 `[0x587BA70]`，读取 `current_date` `[0x58268E0]`，按日期 (day_of_year `0x1FF` 位、常量 `0x5DC`=1500 / `0x3E8`=1000) 做俱乐部/球员状态滚动，per-club 再遍历内部数组 `[rcx+0x18]`/`[rcx+0x20]` 并对 `[rax+0xA0]->[rax+0xC8]` 处 `byte [rcx+0x74]` (值<=4) 做 `bt` 位测试。该函数与赛程/轮换/伤病状态维护相关，但**具体换人触发阈值（体能下降百分比、比赛分钟、黄牌/评分过低、比分落后追分）尚未反编译**。
- 体能保护相关因子 `TSF_CONDITION`、`TSF_BOOST_LOW_MATCH_FITNESS`、`TSF_REST_PROMISES` 已在 TSF 列表中定位，精确阈值 UNRESOLVED。

---

## 5. AI 转会目标筛选与报价评估 — 定位线索，常量未解

- `TRANSFER_MANAGER` 两处全局单件：`0x586B520` (vtable `0x4DFF2F8`) 与 `0x586CA40` (vtable `0x4DFF338`，30-vfunc 接口，入口 `0xDE5270`)，实机 vtable 均与静态一致。
- 相关管理器：`SCOUT_MANAGER` (`0x586CDD8`, vt `0x4F8A4F8`)、`AGENT_MANAGER` (`0x587C6D0`, vt `0x4DFC6C0`)、`CONTRACT_MANAGER` (`0x586C740`, vt `0x4EF4A88`)。
- 按位置补强、预算上限、年龄/CA/声望过滤的精确逻辑与常量，**未反编译（UNRESOLVED）**。定位线索：`TRANSFER_MANAGER` 30 个 vfunc 从 `0xDE5270` 开始，以及 `SCOUT_MANAGER`/`AGENT_MANAGER`/`CONTRACT_MANAGER`。

---

## 6. 实机只读验证（VERIFIED，all_pass=true）

脚本 `tracks/t26_ai_manager_squad_tactics/verify_ai_manager_live.py`，输出 `out/verify_result.json`。全部检查通过：

| 检查 | 结果 |
|---|---|
| `current_date` (0x58268E0) | pass，实机 `0x7EB0131` = year 2027 / day_of_year 305 |
| 14 个 AI/战术/转会单件 vtable | 14/14 pass，实机对象指针 → vtable 与静态期望完全一致 |
| TSF 因子表 `0x50AB468` | pass，40 项，`entry[0..3]` 均为 `TEAM_PICKING_STYLE::TPS_*` 字符串 |
| `db::CLUB` 数组 `0x587BA70` | pass，实机 19,064 家俱乐部，采样 50 家，vtable 均为 `0x4E3C1C8` |

验证命令：
```powershell
python tracks\t26_ai_manager_squad_tactics\verify_ai_manager_live.py --pid 2436 --clubs 50 --out tracks\t26_ai_manager_squad_tactics\out\verify_result.json
```

---

## 7. 未决项（UNRESOLVED，不编造）

1. 首发排阵每球员综合评分精确公式（权重与阈值）：入口 `0x1200F0`、因子表 `0x50AB468`、权重表 `0x588FF88`/`0x50AAD69` 已定位，常量表待解。
2. 临场换人触发阈值（体能下降、比赛分钟、黄牌/评分、比分落后追分）：字符串 `SUBSTITUTION 0x520FF71`、`ROTATION 0x4F87FF5`、`MATCHDAY_MANAGER 0x4DFD180` 已定位，常量未解。
3. 轮换与体能保护阈值：`TSF_CONDITION`、`TSF_BOOST_LOW_MATCH_FITNESS`、`TSF_REST_PROMISES` 已定位，常量未解。
4. AI 转会目标筛选与报价评估（位置补强/预算/年龄/CA/声望）：`TRANSFER_MANAGER` vtable `0x4DFF338` (30 vfuncs from `0xDE5270`) + `SCOUT`/`AGENT`/`CONTRACT` 管理器已定位，过滤逻辑与预算常量未解。
5. `MANAGER` / `TACTIC` / `SQUAD` 对象内部字段偏移：RTTI 表中无对应直接类型描述符，需通过单件逐字段标定（partial）。

---

## 8. 交付物清单

| 文件 | 路径 | 状态 |
|---|---|---|
| `REPORT.md` | `tracks/t26_ai_manager_squad_tactics/out/REPORT.md` | ✅ |
| `ai_manager_catalog.json` | `tracks/t26_ai_manager_squad_tactics/out/ai_manager_catalog.json` | ✅ |
| `verify_ai_manager_live.py` | `tracks/t26_ai_manager_squad_tactics/verify_ai_manager_live.py` | ✅ |
| `verify_result.json` | `tracks/t26_ai_manager_squad_tactics/out/verify_result.json` | ✅ (all_pass=true) |
| `DONE.md` | `tracks/t26_ai_manager_squad_tactics/out/DONE.md` | ✅ |

全部 5 个交付物已落盘，实机只读验证通过。
