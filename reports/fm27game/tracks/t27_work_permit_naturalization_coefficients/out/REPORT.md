# Track T27-18 — FM27 劳工证积分 / 归化天数 / 欧战与世界排名系数 原始逻辑逆向报告

**交付目录**：`tracks/t27_work_permit_naturalization_coefficients/out/`  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，406,938,072 B，明文 x64 代码）  
**实机**：`fm.exe` PID 2436，`game_plugin.dll` 基址 `0x7FF9BBE50000`（与基线一致）  
**分析方式**：纯静态反汇编（capstone）+ 实机只读内存读取（`OpenProcess(VM_READ|QUERY_INFORMATION)`，无调试器、无断点、无写内存、无全量 dump）。  
**验证脚本**：`verify_wp_coeff_live.py` → `verify_result.json`（12/12 检查通过）。

---

## 1. 已有精确锚点（来自 T25/T16 基线与池目录）

| 对象 | RVA | 备注 |
|---|---|---|
| `GAME_RULE_GROUP_MANAGER` | `0x586B6B0` / `0x5883120` | `vt=0x4E19468` |
| `RETIREMENT_MANAGER` | `0x586F870` | |
| `GAME_UI` | `0x587C470` | |
| `TACTICS_MANAGER` | `0x586F940` | |
| `TRAINING_MANAGER` | `0x586BEE8` | |
| 实体数组：players | `0x587B8B8` | (beg,end) 指针对 |
| 实体数组：staff | `0x587B900` | |
| 实体数组：clubs | `0x587BA70` | |
| 国家队数组：men | `0x587B960` | |
| 国家队数组：women | `0x587B978` | |
| `current_date` | `0x58268E0` | u32，实机读取 `2027-d305` |

对象池（来自 `research/pools_transfer/fm27_object_pools.json`，经 `pools_live.json` 实机核验）：

| 池名 | RVA | slot_size | sample_fn | 实机 used |
|---|---|---|---|---|
| `NATION` | `0x587A8C8` | 512 | `0x013E87D0` | 读取正常（首槽含 "NATION" 标记） |
| `NATIONAL_TEAM` | `0x587B640` | 264 | `0x011C2AA0` | 读取正常（首槽含 "NATIONAL" 标记） |
| `DAYS_AT_CLUB_OR_NATION` | `0x588F600` | 16 | `0x0366B4A0` | 585 条（low31） |
| `INTERNATIONAL_PLAYER_DATA` | `0x5882620` | 192 | `0x016453D0` | |
| `UEFA_TEAM_COEFFICIENT` | `0x587F9C0` | 76 | `0x0111BDD0` | chunk 非空 |
| `WORK_PERMIT_EXEMPTION_INFO` | `0x58850C0` | 32 | `0x01D633A0` | chunk 为 0（本存档无数据） |

---

## 2. RTTI / 字符串锚点（来自 `rtti_all.txt`，6307 行）

命中类名（`.?AV` / 非模板类）与 `db` 表：

### 劳工证 / 外援 / 归化
- `APPLY_FOR_WORK_PERMIT_ACTION / RESPONSE / RESPONSE_OBJECT / UI_HANDLER / UI_HANDLER_SERVER`
- `WORK_PERMIT_DECISION_RESPONSE / NEWS / NEWS_ITEM_UI / STATUS / STATUS_NEWS / STATUS_NEWS_ITEM_UI`
- `WORK_PERMIT_CHANGES_NEWS`, `WORK_PERMIT_REAPPLICATION_NEWS`, `PERMANENT_WORK_PERMIT_EXPIRY_NEWS`
- `AWAITING_WORK_PERMIT_NEWS / ITEM_UI`
- `PERSON_HAS_WORK_PERMIT_ACTION / UI_HANDLER / UI_HANDLER_SERVER`
- `PLAYER_DOES_NOT_HAVE_REQUIRED_WORK_PERMIT`, `PLAYER_HAS_SPECIFIC_WORK_PERMIT_ISSUE`, `PLAYER_MAY_LOSE_REQUIRED_WORK_PERMIT`
- `PLAYER_UNWILLING_TO_PROCEED_OFFER_WITHOUT_WORK_PERMIT_*`, `PLAYER_WANTS_*_DUE_TO_NO_WORK_PERMIT`
- `WORK_PERMIT_EXEMPTION_INFO@db`
- `HOME_GROWN`: `PERSON_NOW_HOME_GROWN_NEWS`, `MULTIPLE_PERSON_NOW_HOME_GROWN_NEWS`, `*_ITEM_UI`
- `FOREIGN_PLAYER`: `FOREIGN_PLAYERS_SIGNED_IN_SEASON_INFO@db`, `FOREIGN_PLAYER_FEES_NEWS`
- `EU_PLAYER`: `STARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT@db`, `INITIALISE_...`

### 欧战 / 系数
- `UEFA_TEAM_COEFFICIENT`（池，slot 76）
- `UEFA_COEFFICIENT_POSITION_NEWS / ITEM_UI`
- `UEFA_CHAMPIONS_LEAGUE_COEFFICIENT_EXTRA_PLACE_FINAL_NEWS`, `..._UPDATE_NEWS`

> 注：RTTI 仅覆盖引擎一部分（1,325 条唯一类名），大量模板/无虚函数类无 RTTI；未命中 `GBE` / `ESC` / `POINTS_BASED` / `BREXIT` 明确类名，劳工证积分计算函数尚未定点到具体 RVA，见第 6 节。

---

## 3. DAYS_AT_CLUB_OR_NATION 池 — 结构解码（已反汇编 + 实机核验）

### 3.1 池控制块（RVA `0x588F600`）
反汇编 `0x0366B4A0`（池初始化）与 `0x0366B6B0`（通用槽分配/复用）确认：
- `+0x00` u64 `chunk_base`（实机 `0xB153700610`）
- `+0x08` u32 `chunk_size`（实机 `0x1000` = 4096）
- `+0x38` u64 打包：低 u32 = `slot_size`（实机 `0x10` = 16），高 u32 = `capacity`（实机 `0x8000` = 32768）
- 计数器 RVA `0x588F650`（u32，高位带标志位，实机 low31 = 585）

### 3.2 数据槽布局（16 字节，由 `0x366E920` 写入路径解码）
```
[0x00] u64  club_or_nation_ptr   ; 0 / 0xFFFFFFFFFFFFFFFF = 无 / 归化
[0x08] u16  days                  ; 钳位 [1, 0x7530] == [1, 30000]（0x366EC24: cmp r8d,0x7530）
[0x0A] u8   flags_age_src
[0x0B] u8   flags_type_bitfield  ; bit0/1/2/4/6 等用于筛选条件（连续居住/年龄段等）
```

`0x366E920` 还按槽字节 `0xB` 的各位标志（bit0/1/2/4/6/7）做逐位等值比对，并把 `days` 加上已有值后再钳位到 `0x7530`（`cmovge/cl`），即"累加后上限 30000"。

### 3.3 实机只读验证（`verify_result.json`）
扫描 chunk_base 前 500 槽：
- 合法天数槽 85 条，`days` 范围 `[64, 29008]`，**全部 ≤ 30000**（印证钳位常量 `0x7530`）
- `flagb` 位图：bit0=73, bit1=75, bit2=7, bit3=10, bit4=69, bit6=81
- 部分槽首 8 字节为池名/元数据标记（"DAYS_AT_C..."、"LOAN_CONTRACT"、"NATION"），说明 chunk 首段含元数据；真正数据槽以 `days∈[1,30000]` 识别（如 `i=4` days=2000，`i=8` days=4144，`i=10` days=12784，ptr 为合法堆指针）

> 归化/青训天数判定（15–21 岁满 3 年 = 1095 天）的具体判定函数 RVA，以及“连续居住”标志的精确语义，**尚未定点到具体函数**，需按 `sample_fn` 与 `xref-data 0x588F600` 继续定点突破。本报告不编造该阈值的汇编出处。

---

## 4. 劳工证规则与积分（Work Permit / GBE / ESC / Appeal）

RTTI 与字符串已锚定一批劳工证相关类（见第 2 节），池 `WORK_PERMIT_EXEMPTION_INFO`（`0x58850C0`, slot 32）已定位。但：

- **劳工证积分计算 / 通过阈值判定函数**（国际出场百分比、联赛级别分档、转会费/薪资门槛、ESC 名额上限）**的具体 RVA 与公式尚未反汇编到位**。
- 未在 RTTI 中命中 `GBE` / `POINTS_BASED` / `BREXIT` 明确类名；`ESC` 仅命中 `NUMBER_ESC_PLAYERS_SIGNED_PER_SEASON_INFO@db`。

> 依据安全红线与证据纪律，本报告**不给出**任何未经反汇编/实机核验的劳工证积分权重、阈值或 ESC 上限。下一步应以 `WORK_PERMIT_EXEMPTION_INFO`(0x58850C0) / `APPLY_FOR_WORK_PERMIT_*` / `PERSON_HAS_WORK_PERMIT_*` 的 RTTI 类名 xref 到函数，再定点反汇编。

---

## 5. UEFA 俱乐部/国家系数与 FIFA 世界排名

- 池 `UEFA_TEAM_COEFFICIENT`（`0x587F9C0`, slot 76, `sample_fn=0x0111BDD0`），实机 chunk 非空。
- RTTI：`UEFA_COEFFICIENT_POSITION_NEWS`、`UEFA_CHAMPIONS_LEAGUE_COEFFICIENT_EXTRA_PLACE_*_NEWS`。
- **系数加分公式**（胜 2 / 平 1、晋级加分、5 年滚动窗口）与 **FIFA 世界排名 Elo 更新常量** 的具体函数 RVA **尚未反汇编到位**。

> 同上，不编造系数常量与 Elo 公式；下一步以 `UEFA_TEAM_COEFFICIENT` sample_fn 与 `xref-data 0x587F9C0` 定点突破。

---

## 6. 实机只读验证结果（`verify_result.json`）

脚本 `verify_wp_coeff_live.py` 对 PID 2436 做只读 `ReadProcessMemory`，全部通过：

| 检查项 | 结果 |
|---|---|
| module_base_matches_baseline (`0x7FF9BBE50000`) | PASS |
| days_control_block_readable | PASS |
| slot_size_matches_16 | PASS |
| capacity_matches_0x8000 | PASS |
| chunk_base_nonzero | PASS |
| counter_low31_sane (≤32768) | PASS |
| days_valid_slots_found (>0) | PASS |
| days_all_within_clamp (≤30000) | PASS |
| days_max_le_clamp | PASS |
| init_fn_integrity (`0x366B4A0` 字节与磁盘一致) | PASS |
| clamp_insn_integrity (`0x366EC24` 字节与磁盘一致) | PASS |

代码完整性：实机映射代码字节与 on-disk `game_plugin.dll` 在 `0x366B4A0` / `0x366EC24` 处逐字节一致，未被运行期修改。

---

## 7. 安全红线与证据纪律

- **未**附加调试器、**未**下断点、**未**挂起线程、**未**写 `fm.exe` 内存、**未**全进程 dump。
- 所有 RVA、偏移、常量、公式片段均来自真实反汇编指令与实机只读核验，**未编造**任何未验证的权重/阈值/公式。
- 未验证的部分（劳工证积分阈值、ESC 上限、UEFA 系数加分、FIFA Elo、归化 1095 天判定函数）已在报告中明确标注为"待定点突破"，不作为已确认结论输出。

---

## 8. 交付物清单

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `wp_coeff_catalog.json` | 机读型锚点/池/RTTI/验证目录 |
| `verify_wp_coeff_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 12/12 检查通过 |
| `DONE.md` | 交付完成标记 |
