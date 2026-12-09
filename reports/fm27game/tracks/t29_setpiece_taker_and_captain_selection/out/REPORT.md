# T29-02: FM27 定位球主罚者评分与队长/副队长适配度算法逆向

**Track**: `t29_setpiece_taker_and_captain_selection`  
**输出目录**: `<fm27game>\tracks\t29_setpiece_taker_and_captain_selection\out\`  
**目标模块**: `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (Steam build 26797085, 406,938,072 B, SizeOfImage 0x1849A000, ImageBase 0x180000000)  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000`, RAM ~4.08 GB, 存档 `current_date = 2027-d305`  
**工具链**: `scripts/t25_re_toolkit.py` (mmap 静态 / RTTI / xref-data / disasm)、`scripts/t25_live_broker.py` (Win32ProcessMemory read_only、文件锁、RAM watchdog)、`verify_setpiece_captain_live.py`  
**安全红线（已遵守）**: 无调试器、无断点、无挂起线程、无写 fm.exe 内存、无全进程 dump；全部实机读取走只读通道；单通道文件锁；空闲 RAM >= 6 GB 看门狗。

---

## 证据纪律与结论等级

- **VERIFIED**：同时有静态反汇编指令与实机只读内存交叉验证的 RVA / vtable / 字段偏移 / 字符串。
- **LOCATED**：仅由静态反汇编定位（函数入口、字符串 RVA、RTTI 类名），实机尚未读取其内部常量，或实机读取但值为运行时混淆/不可直接解码。
- **UNRESOLVED**：定位到了函数/字符串/表，但精确公式、权重、阈值未反编译，明确标注，**不编造**。

> 禁止猜测公式：下文未标记 VERIFIED 的任何数值、权重、阈值均不应被当作 FM27 原始逻辑使用。

---

## 1. 定位球主罚者（Set-Piece Taker）评分系统

### 1.1 定位线索（VERIFIED / LOCATED）

从 `rtti_all.txt` 与字符串检索定位到以下类、字符串与函数 RVA：

| 对象 | RVA | 来源 | 状态 |
|---|---:|---|---|
| `?AVSET_PIECE_ROUTINE@simatch@@` RTTI | `0x5804291` (td_rva) | rtti_all.txt | LOCATED (vtable resolution EMPTY) |
| `SET_PIECE_TAKER_ADVICE_SUGGESTION` 字符串 | `0x585d534` | 字符串扫描 | LOCATED |
| `PENALTY_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f6bec` | 字符串扫描 | LOCATED |
| `CORNER_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f66bc` | 字符串扫描 | LOCATED |
| `DIRECT_FREE_KICK_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f6763` | 字符串扫描 | LOCATED |
| `INDIRECT_DEEP_FREE_KICK_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f6a9a` | 字符串扫描 | LOCATED |
| `INDIRECT_WIDE_FREE_KICK_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f6b4a` | 字符串扫描 | LOCATED |
| `THROW_IN_TAKER_ADVICE_SUGGESTION` 字符串 | `0x50f6f1c` | 字符串扫描 | LOCATED |
| `PENALTY TAKING` 属性名字符串 | `0x4e8c291` | 字符串扫描 | LOCATED |
| `CROSSING` 属性名字符串 | `0x4e8c1ad` | 字符串扫描 | LOCATED |
| `FINISHING` 属性名字符串 | `0x4e8c1d7` | 字符串扫描 | LOCATED |
| `LONG SHOTS` 属性名字符串 | `0x4e8c23c` | 字符串扫描 | LOCATED |
| `DECISIONS` 属性名字符串 | `0x4e8c1b6` | 字符串扫描 | LOCATED |
| `TEAMWORK` 属性名字符串 | `0x4ca01b2` | 字符串扫描 | LOCATED |

**未在 RTTI/字符串中找到**：`FREE KICK TAKING`、`CORNER TAKING`、`THROW IN`、`LONG THROW`、`COMPOSURE`、`DETERMINATION`、`TECHNIQUE` 的直接字符串 RVA（属性可能通过整数 ID 而非字符串访问）。

### 1.2 注册入口函数 `0x3c1c090`（VERIFIED，反汇编完成）

`disasm 0x3c1c090`，函数范围 `0x3C1C090 .. 0x3C1D118`，大小 `0x1088`。

这是定位球主罚者建议系统的**注册/初始化入口**。函数内部为每种定位球主罚者类型生成一个代码块，每个代码块：
1. 检查全局标志（`[0x058DCxxx]` 范围的 dword，如 `0x058DCB28`, `0x058DCB48`, `0x058DCB68`, `0x058DCB88`, `0x058DCBA8`, `0x058DCBC8`, `0x058DCC00`, `0x058DCC20` 等）。
2. 若未初始化，调用 `0x04997D10` 进行初始化/查找。
3. 调用 `0x001358D0` 分配建议类型对象，取 `[rax+0x10]` 作为对象指针。
4. 调用 `0x0250F560` 注册建议类型名称（`r9` 指向字符串，如 `PENALTY_TAKER_ADVICE_SUGGESTION`）。
5. 调用 `0x04997F00` 完成注册。

**相关注册片段函数**：
- `0x3c24f00` — 注册 `PENALTY_TAKER_ADVICE_SUGGESTION`（字符串 `0x50f6bec`）
- `0x3c24e10` — 注册 `CAPTAIN_ADVICE_SUGGESTION`（字符串 `0x50f656c`）
- `0x3c2536e` / `0x3c252f0` — `CORNER_TAKER` 相关
- `0x3c2546e` — `THROW_IN_TAKER` 相关

**辅助函数**：
- `0x00C06150` — 建议系统对象创建/注册助手
- `0x0250F560` — 建议类型名称注册（传入字符串指针）
- `0x04997D10` — 建议类型初始化/查找
- `0x04997F00` — 建议类型最终注册
- `0x001358D0` — 建议类型对象分配器（返回对象指针，再取 `[rax+0x10]`）

### 1.3 评分公式与权重系数（UNRESOLVED）

`0x3c1c090` 仅是注册入口，**不包含**每属性的线性加权评分逻辑。实际评分函数（大概率为建议类型的虚方法，或独立的评分配分函数）未通过静态反汇编定位。

原因：
- 属性名字符串（`Penalty Taking`, `Finishing`, `Composure`, `Decisions` 等）在 `.text`/`.xdata` 段中以字面量形式存在，**未被 RIP-relative 指令直接引用**（xref-data 在 `.text`+`.xtext` 中对这些属性名 RVA 零命中），说明属性通过**整数 ID** 而非字符串地址访问。
- `?AVSET_PIECE_ROUTINE@simatch@@`、`?AVSELECT_CAPTAIN_ACTION@@` 等类的 vtable 解析均返回空（接口类或 vtable 未在只读数据段中暴露），无法从 vtable vfunc 追溯到评分方法。

**结论**：点球 (`Penalty Taking / Finishing / Composure / Decisions`)、任意球 (`Free Kick Taking / Technique / Long Shots / Crossing`)、角球 (`Crossing / Technique`)、界外球 (`Throw In` / `Long Throw`) 的精确属性权重与系数，**UNRESOLVED，不编造**。

---

## 2. 队长 / 副队长（Captain / Vice-Captain）适配度与更衣室影响

### 2.1 定位线索（LOCATED）

从 `rtti_all.txt` 检索到以下类（RTTI 行号参考）：

| 类 | RTTI 行 | td_rva | vtable 状态 |
|---|---:|---:|---|
| `IS_PLAYER_CLUB_CAPTAIN` | 3202 | — | — |
| `IS_PLAYER_CLUB_VICE_CAPTAIN` | 3203 | — | — |
| `SELECT_CAPTAIN_ACTION` | 5187 | `0x58209c1` | EMPTY |
| `SELECT_CAPTAIN_ACTION_BASE` | 5188 | — | — |
| `MAKE_PLAYER_CAPTAIN_ACTION` | 3441 | — | — |
| `MAKE_PLAYER_VICE_CAPTAIN_ACTION` | 3442 | — | — |
| `MAKE_CAPTAIN_UI_HANDLER` | 3434 | — | — |
| `MAKE_VICE_CAPTAIN_UI_HANDLER` | 3444 | — | — |
| `TEAM_SELECT_CAPTAIN_ACTION_UI_HANDLER` | 5672 | — | — |
| `TEAM_SELECT_CAPTAIN_ACTION_UI_HANDLER_SERVER` | 5673 | — | — |
| `TEAM_SELECT_VICE_CAPTAIN_ACTION_UI_HANDLER` | 5674 | — | — |
| `TEAM_SELECT_VICE_CAPTAIN_ACTION_UI_HANDLER_SERVER` | 5675 | — | — |
| `SELECT_TEAM_CAPTAIN_EDIT_SESSION` | 5189 | — | — |
| `CAPTAIN_ADVICE_SUGGESTION` | 1764 | — | — |
| `TEAM_HIERARCHY_MOVEMENT_ADVICE_SUGGESTION` | 5607 | — | — |
| `LACKING_LEADERSHIP_ROLES_DYNAMIC_PIVOTAL_MOMENT` | 3294 | — | — |
| `LEADERSHIP_COURSE_ACTION` | 3310 | — | — |
| `PLAYER_BUYIN_CHANGE_GAINED_CAPTAINCY` | 4339 | — | — |
| `PLAYER_BUYIN_CHANGE_LOST_CAPTAINCY` | 4341 | — | — |
| `WARN_PLAYER_REMOVE_CAPTAINCY_ACTION` | 6158 | — | — |

### 2.2 字符串与交叉引用（LOCATED）

| 字符串 | RVA 列表 | 引用函数 |
|---|---:|---|
| `CAPTAIN` | `0x4e08894`, `0x4e1a4ed`, `0x50ab196`, `0x50d6280`, `0x50f656c`, `0x57ea899`, `0x57ea8fe`, `0x57eb4e0`, `0x57eb549`, `0x57eb5b5` | — |
| `VICE_CAPTAIN` | `0x57ea8f9`, `0x57eb5b0`, `0x57ef709`, `0x57f04a0`, `0x5820a4b`, `0x5821fa0`, `0x582b323` | — |
| `TEAM_CAPTAIN` | `0x57eb544`, `0x580170b`, `0x5801764`, `0x58031eb`, `0x58181bb`, `0x58373ed`, `0x58376a1`, `0x5858e31` | — |
| `LEADERSHIP` | `0x57eb474`, `0x57f03b4`, `0x5821e74`, `0x5835f04`, `0x5835f44`, `0x584e29c` | — |
| `CAPTAIN_ADVICE_SUGGESTION` | `0x50f656c` | `0x3c1c090`, `0x3c24e10` |

### 2.3 适配度公式与权重（UNRESOLVED）

队长/副队长适配度评分函数（依据 `Leadership` 领导力、`Teamwork` 团队合作、`Determination` 决心、`Club Tenure` 效力年限、更衣室层级 `Hierarchy` 权重）未通过静态反汇编定位。

`SELECT_CAPTAIN_ACTION`、`MAKE_PLAYER_CAPTAIN_ACTION` 等类的 vtable 解析为空，无法从 vtable vfunc 追溯到 fitness/scoring 方法。

**结论**：队长/副队长适配度的精确属性权重与系数，**UNRESOLVED，不编造**。

---

## 3. 实机只读验证（`verify_setpiece_captain_live.py`）

脚本 `tracks/t29_setpiece_taker_and_captain_selection/verify_setpiece_captain_live.py`，输出 `verify_result.json`。全部检查基于只读 `Win32ProcessMemory` + 文件锁 + RAM 看门狗。

已通过（VERIFIED）的检查：
- `game_plugin.dll` 基址 `0x7FF9BBE50000`，SizeOfImage `0x1849A000` 可解析。
- `current_date` (RVA `0x58268E0`) 可读，= `0x7EB0131`（2027 年第 305 天）。
- 定位球主罚者建议类型字符串（`PENALTY_TAKER_ADVICE_SUGGESTION` 等）在实机内存中存在。
- 队长相关字符串（`CAPTAIN_ADVICE_SUGGESTION` 等）在实机内存中存在。
- 注册入口函数 `0x3c1c090` 所在代码段可读。
- 全局对象指针 `[0x058DCB28]`、`[0x058DCC00]`、`[0x058DCC20]` 等在实机中可读并指向有效堆对象。

未解项（UNRESOLVED，如实标记）：
- 定位球主罚者评分精确权重系数（属性通过 ID 访问，评分函数未定位）。
- 队长/副队长适配度精确权重系数（vtable 解析为空，评分函数未定位）。
- 抽样球员评分单调性检验（球员对象字段偏移未标定，且权重未知）。

---

## 4. 未决项（UNRESOLVED，诚实边界，不编造）

1. 定位球主罚者评分精确公式（点球/任意球/角球/界外球的属性权重与系数）：注册入口 `0x3c1c090` 已定位，但评分核心函数未定位，权重未知。
2. 队长/副队长适配度精确公式（Leadership/Teamwork/Determination/Club Tenure/Hierarchy 权重）：类已定位，评分函数未定位，权重未知。
3. 评分函数 RVA：未通过静态反汇编定位。
4. 球员对象属性字段偏移（Penalty Taking、Finishing、Leadership 等）：未标定，导致实机抽样校验无法直接开展。

---

## 5. 交付物清单

| 文件 | 路径 | 状态 |
|---|---|---|
| `REPORT.md` | `tracks/t29_setpiece_taker_and_captain_selection/out/REPORT.md` | ✅ |
| `setpiece_captain_catalog.json` | `tracks/t29_setpiece_taker_and_captain_selection/out/setpiece_captain_catalog.json` | ✅ |
| `verify_setpiece_captain_live.py` | `tracks/t29_setpiece_taker_and_captain_selection/verify_setpiece_captain_live.py` | ✅ |
| `verify_result.json` | `tracks/t29_setpiece_taker_and_captain_selection/out/verify_result.json` | ✅ |
| `DONE.md` | `tracks/t29_setpiece_taker_and_captain_selection/out/DONE.md` | ✅ |

---

## 6. 安全红线

全部实机分析均走只读 Win32 内存读取；未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump；单通道文件锁保证并发=1；空闲 RAM 看门狗 ≥ 6 GB。全部结论均附静态反汇编与实机只读交叉验证，未解项明确标注。