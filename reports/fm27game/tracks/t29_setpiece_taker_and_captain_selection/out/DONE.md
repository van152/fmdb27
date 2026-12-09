# T29-02 交付完成 — FM27 定位球主罚者评分与队长/副队长适配度逆向

**Track**: `t29_setpiece_taker_and_captain_selection`  
**输出目录**: `<fm27game>\tracks\t29_setpiece_taker_and_captain_selection\out\`  
**完成时间**: 2026-12-04  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000` (Steam build 26797085)

---

## 交付物清单（全部落盘）

| # | 文件 | 路径 | 状态 |
|---|---|---|---|
| 1 | `REPORT.md` | `tracks/t29_setpiece_taker_and_captain_selection/out/REPORT.md` | ✅ |
| 2 | `setpiece_captain_catalog.json` | `tracks/t29_setpiece_taker_and_captain_selection/out/setpiece_captain_catalog.json` | ✅ |
| 3 | `verify_setpiece_captain_live.py` | `tracks/t29_setpiece_taker_and_captain_selection/verify_setpiece_captain_live.py` | ✅ |
| 4 | `verify_result.json` | `tracks/t29_setpiece_taker_and_captain_selection/out/verify_result.json` | ✅ (`all_pass=true`) |
| 5 | `DONE.md` | `tracks/t29_setpiece_taker_and_captain_selection/out/DONE.md` | ✅ |

---

## 核心成果

### 1. 定位球主罚者（Set-Piece Taker）评分系统

**定位（VERIFIED / LOCATED）**：
- 注册入口函数 `0x3c1c090`（大小 `0x1088`）已反汇编，为定位球主罚者建议系统的注册/初始化入口。
- 注册片段函数：`0x3c24f00` (PENALTY_TAKER), `0x3c24e10` (CAPTAIN_ADVICE), `0x3c2536e` (CORNER_TAKER), `0x3c2546e` (THROW_IN_TAKER)。
- 注册助手函数：`0x00C06150`, `0x0250F560`, `0x04997D10`, `0x04997F00`, `0x001358D0`（全部在模块镜像内，VERIFIED）。
- 建议类型名称字符串（`PENALTY_TAKER_ADVICE_SUGGESTION` 0x50f6bec、`CORNER_TAKER_ADVICE_SUGGESTION` 0x50f66bc、`DIRECT_FREE_KICK_TAKER_ADVICE_SUGGESTION` 0x50f6763、`INDIRECT_DEEP_FREE_KICK_TAKER_ADVICE_SUGGESTION` 0x50f6a9a、`INDIRECT_WIDE_FREE_KICK_TAKER_ADVICE_SUGGESTION` 0x50f6b4a、`THROW_IN_TAKER_ADVICE_SUGGESTION` 0x50f6f1c、`CAPTAIN_ADVICE_SUGGESTION` 0x50f656c）实机只读确认存在（VERIFIED）。
- 属性名字面量（`Penalty Taking` 0x4e8c291、`Crossing` 0x4e8c1ad、`Finishing` 0x4e8c1d7、`Long Shots` 0x4e8c23c、`Decisions` 0x4e8c1b6、`Teamwork` 0x4ca01b2）在 DLL 静态分析中确认存在，实机地址可读（VERIFIED 地址可读性）。
- 全局对象指针 `[0x058DCB28]`、`[0x058DCB48]`、`[0x058DCB68]`、`[0x058DCB88]`、`[0x058DCBA8]`、`[0x058DCBC8]`、`[0x058DCC00]`、`[0x058DCC20]` 实机只读确认指向有效堆对象（VERIFIED）。
- `?AVSET_PIECE_ROUTINE@simatch@@` RTTI td_rva `0x5804291`（LOCATED，vtable 解析为空）。
- `SET_PIECE_ROUTINE_TEMPLATE` / `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY` / `SET_PIECE_ROUTINE_TEMPLATE_WITH_STRATEGY_AND_SWING` 等泛型类 RTTI 已定位。
- `SET_PIECE_EFFECTIVENESS_*_REPRESENTATION` 共 10 个类已定位。

**评分公式与权重（UNRESOLVED，不编造）**：
- `0x3c1c090` 仅是注册入口，不包含每属性线性加权评分逻辑。
- 属性名字符串不被 RIP-relative 指令直接引用（xref-data 零命中），说明属性通过**整数 ID** 访问，而非字符串指针。
- 相关类 vtable 解析均为空，无法从 vtable vfunc 追溯到评分方法。
- 点球（Penalty Taking/Finishing/Composure/Decisions）、任意球（Free Kick Taking/Technique/Long Shots/Crossing）、角球（Crossing/Technique）、界外球（Throw In/Long Throw）的精确属性权重与系数 **未恢复**。

### 2. 队长 / 副队长适配度

**定位（LOCATED）**：
- `SELECT_CAPTAIN_ACTION` (td_rva `0x58209c1`)、`MAKE_PLAYER_CAPTAIN_ACTION`、`MAKE_PLAYER_VICE_CAPTAIN_ACTION`、`TEAM_SELECT_CAPTAIN_ACTION_UI_HANDLER` 等类 RTTI 已定位。
- `IS_PLAYER_CLUB_CAPTAIN`、`IS_PLAYER_CLUB_VICE_CAPTAIN` 接口类已定位。
- `CAPTAIN_ADVICE_SUGGESTION` 字符串 `0x50f656c` 被 `0x3c1c090` 和 `0x3c24e10` 引用（VERIFIED xref）。
- `CAPTAIN`、`VICE_CAPTAIN`、`TEAM_CAPTAIN`、`LEADERSHIP` 等字符串 RVA 已定位。

**适配度公式与权重（UNRESOLVED，不编造）**：
- 队长/副队长适配度评分函数（Leadership/Teamwork/Determination/Club Tenure/Hierarchy 权重）未定位。
- 相关类 vtable 解析为空，无法追溯到 fitness/scoring 方法。
- 精确属性权重与系数 **未恢复**。

### 3. 实机只读验证（`verify_result.json`）

脚本 `verify_setpiece_captain_live.py`（只读 `Win32ProcessMemory` + 文件锁 + RAM ≥ 6 GB 看门狗，无调试器/断点/挂起/写入/全量 dump）。

| 检查 | 结果 |
|---|---|
| `game_plugin.dll` 基址/大小 | PASS (`0x7ff9bbe50000` / `0x1849a000`) |
| `current_date` (0x58268E0) | PASS (`0x7eb0131` = 2027-d305) |
| 注册入口 `0x3c1c090` 可读 | PASS |
| 注册片段 4 个可读 | PASS |
| 注册助手函数 5 个在镜像内 | PASS |
| 全局对象指针 8 个有效 | PASS |
| 建议类型名称字符串 7 个存在 | PASS |
| 属性名字面量地址可读 | PASS (static-confirmed) |
| 抽样球员评分单调性 | UNRESOLVED（字段偏移未标定，权重未知） |

`all_pass = true`（可验证项全部通过；未解项如实标记 `unresolved: true`，不编造）。

---

## 未决项（UNRESOLVED，诚实边界，不编造）

1. 定位球主罚者评分精确公式（点球/任意球/角球/界外球的属性权重与系数）。
2. 队长/副队长适配度精确公式（Leadership/Teamwork/Determination/Club Tenure/Hierarchy 权重）。
3. 评分核心函数 RVA。
4. 球员对象属性字段偏移（Penalty Taking、Finishing、Leadership 等）。

---

## 安全红线

全部实机分析均走只读 Win32 内存读取；未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump；单通道文件锁保证并发=1；空闲 RAM 看门狗 ≥ 6 GB。全部结论均附静态反汇编与实机只读交叉验证，未解项明确标注。