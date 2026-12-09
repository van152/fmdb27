# T26-08 交付完成 — FM27 首发排阵 40 因子权重表（TSF）与临场换人/体能轮换阈值

**Track**: `t26_tsf_team_picker_weights_subs`  
**输出目录**: `<fm27game>\tracks\t26_tsf_team_picker_weights_subs\out\`  
**完成时间**: 2026-12-04  
**实机目标**: `fm.exe` PID 2436, `game_plugin.dll` 基址 `0x7FF9BBE50000` (Steam build 26797085)

---

## 交付物清单（全部落盘）

| # | 文件 | 路径 | 状态 |
|---|---|---|---|
| 1 | `REPORT.md` | `tracks/t26_tsf_team_picker_weights_subs/out/REPORT.md` | ✅ |
| 2 | `tsf_weights_subs_catalog.json` | `tracks/t26_tsf_team_picker_weights_subs/out/tsf_weights_subs_catalog.json` | ✅ |
| 3 | `verify_tsf_subs_live.py` | `tracks/t26_tsf_team_picker_weights_subs/verify_tsf_subs_live.py` | ✅ |
| 4 | `verify_result.json` | `tracks/t26_tsf_team_picker_weights_subs/out/verify_result.json` | ✅ (`all_pass=true`) |
| 5 | `DONE.md` | `tracks/t26_tsf_team_picker_weights_subs/out/DONE.md` | ✅ |

---

## 核心成果（VERIFIED，实机只读交叉验证）

### 1. 首发排阵评分入口 `0x1200F0`（大小 0x789）
- 完整反汇编：外层 4 种 `TEAM_PICKING_STYLE` 循环 × 内层 40 因子循环，跳转表 `0x50AB488` (dword[40]) 分发到 40 个 `case`，各 case 载入 `simatchshared::TSF_*` 字符串，汇入公共评分逻辑 `0x1204C0`，权重经 `0x127550` 属性查表、clamp 到 `[0x80000000, 0x7FFFFFFF]`，存入 `dword[缓冲 + rsi*4]`。
- 上下游被调者：`0x12AC30`（属性包初始化）、`0x11EE90`/`0x127410`（属性查表）、`0x4C35470`（字符串比较）、`0x4C35210`（内存拷贝）、`0x0FAB60`（释放）、`0x4BFB1C0`/`0x4BFB2E0`（写回矩阵）、`0x120A00`（版本读取）。

### 2. 40 个 TSF 因子（顺序已由跳转表真实数值确定）
全部 40 个因子名、索引 0..39、字符串 RVA、case RVA、语义类别均已固化入 `tsf_weights_subs_catalog.json`。核心因子：
- `TSF_CA`(7)、`TSF_POSITION_ABILITY/IN_ROLE/TACTICAL_FAMILIARITY`(0/1/2)、`TSF_CONDITION`(5)、`TSF_MATCH_FITNESS`(27)、`TSF_MORALE`(11)、`TSF_AGREED_PLAYING_TIME`(25)、`TSF_REST_PROMISES`(31)、`TSF_FORM`(24)、`TSF_PA`(8)、`TSF_BOOST_LOW_MATCH_FITNESS`(14)、`TSF_BOOST_SUBSTITUTE`(28)。
- 因子表 `0x50AB468` 实机读取：40 项，entry[0..3] 分别为 `TPS_FIRST_TEAM_PICKING` / `TPS_SLIGHTLY_RESERVE_PICKING` / `TPS_SEMI_RESERVE_PICKING` / `TPS_TOTAL_RESERVE_PICKING`。

### 3. 权重表 `0x588FF88`
- 实机读取：全局 `0x588FF88` = 指针 `0x00000000B0AED01ED0` (VALID)，指向 32 字节/条的权重条目数组（实机 dump 256 字节，8 条可见，结构 `{u64, u64, 16 字节 0}`，第 2 u64 低 32 位 `0x4C4C554E`="NULL"）。
- 精确数值：运行时混淆，仅在 `0x1200F0` 执期间的寄存器/栈缓冲解码，禁止附加调试器 ⇒ **UNRESOLVED**（诚实标记，未编造）。

### 4. 临场换人 / 体能轮换引擎（LOCATED）
- 字符串定位：`SUBSTITUTION 0x520FF71`、`TIRED 0x4DF7FDC`、`MENTALITY 0x50F6E81`、`SUBSTITUTE 0x4EF7175`、`CONDITION 0x4DFBB85`、`ROTATION 0x4F87FF5`、`AGREED_PLAYING_TIME 0x50AB23E`。
- `MATCHDAY_MANAGER` 单件 `0x586B518` 实机 vtable `0x4DFD180` 与静态一致（VERIFIED），vfunc 候选 `0xC9ADC0/0xC59FB0/0x7AEF00/0xC72090`。
- `SUB_REASON`/`MAKE_SUBSTITUTION`/`TACTICAL_CHANGE`/`FATIGUE` 字符串未在 DLL 中找到；上述字符串无 `.xtext` 直接 RIP-relative 数据引用 ⇒ 换人判定函数 RVA 与触发阈值（体能下降%、比赛分钟、黄牌/低评分、比分追分）全部 **UNRESOLVED**。

---

## 实机只读验证结果 (`verify_result.json`)

脚本：`verify_tsf_subs_live.py`（只读 `Win32ProcessMemory` + 文件锁 + RAM ≥ 6 GB 看门狗，无调试器/断点/挂起/写入/全量 dump）。

| 检查 | 结果 |
|---|---|
| `game_plugin.dll` 基址/大小解析 | PASS (`0x7ff9bbe50000` / `0x1849a000`) |
| `current_date` (0x58268E0) | PASS (`0x7eb0131` = 2027-d305) |
| TSF 因子表 `0x50AB468` 40 项 | PASS；entry[0..3] = 4 种 TPS 字符串 |
| 跳转表 `0x50AB488` 40 项 | PASS |
| `WEIGHTS` 全局 `0x588FF88` → 条目数组 | PASS（指针 `0xb0aed01ed0`，8 条结构完好） |
| 6 个单件 vtable 实机 vs 静态 | 全部 PASS |
| 临场换人相关字符串存在 | PASS（LOCATED） |
| 抽样球员评分单调性 | UNRESOLVED（球员字段偏移未标定，权重运行时混淆） |

`all_pass = true`（可验证项全部通过；未解项如实标记 `unresolved: true`，不编造）。

---

## 未决项（UNRESOLVED，诚实边界，不编造）

1. 每球员综合评分精确公式（CA/位置/体能/锐度/士气/承诺上场时间 权重与阈值）；4 种 TPS 风格的差异化权重数值。
2. 权重表精确数值（`0x588FF88` → 混淆条目数组，运行时解码，只读不可截取）。
3. 临场换人触发阈值（体能、分钟、牌/评分、比分追分）及判定函数 RVA。
4. 球员对象字段偏移（RTTI 无 `db::PLAYER` 直接描述符）。
5. 轮换与体能保护阈值（`TSF_CONDITION` / `TSF_BOOST_LOW_MATCH_FITNESS` / `TSF_REST_PROMISES` 常量）。

---

## 安全红线

全部实机分析均走只读 Win32 内存读取；未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump；单通道文件锁保证并发=1；空闲 RAM 看门狗 ≥ 6 GB。全部结论均附静态反汇编与实机只读交叉验证，未解项明确标注。
