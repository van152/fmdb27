# W5-29｜FM27 + FM24 球场上座率、门票/季票定价、球迷基数、草皮损耗与气候海拔表跨代全提取

> **任务编号**：`w5_29_fm27_fm24_stadium_attendance_tickets_and_weather_tables`  
> **专属输出目录**：`<fm-dynamic>\wave5\w5_29_fm27_fm24_stadium_attendance_tickets_and_weather_tables`  
> **执行环境**：`py -3.14`（pefile, capstone, numpy）  
> **证据分级**：`[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / [已证伪旧结论] / [待进一步动态验证]  
> **核心脚本**：`verify_w5_29.py` → 落盘 `verification.json`（本目录，非 `out/`）

---

## 0. 结论摘要（先看这里）

| 结论 | 证据等级 | 状态 |
|---|---|---|
| FM27 理想气体定律空气密度函数位于 `0x47D376A`：`ρ = max(p·0.0289644 / (8.31446·(T+273.15)), 0.95)`，温度钳位 `[-30,+43] °C`；常量块 `0x4F937D0/7D4/7D8` + ρ 下限 `0x4C5ED64`；重放 `rho(20°C,101325)=1.2041` | [L3-静态反汇编确认] | 已证实 |
| FM27 球场几何常量块位于 `0x4DDA234`（米制）：`25.0, 1.093(yd/m), 16.459(18yd), 9.15(10yd), 20.13(22yd), -2.44(球门高), -16.459`；全二进制 `-16.459` 有 1,186 条严格交叉引用 | [L3-静态反汇编确认] | 已证实 |
| FM24 空气密度常量区位于 `0x1A354380`（`273.15 / 0.0289644 / 8.31446`），与 FM27 逐常量一致 | [L3-静态反汇编确认] | 已证实 |
| FM27 `.xdata` RTTI 符号齐备：`WEATHER@db`、`PITCH_CONDITION_MANAGER`、`WEATHER_MANAGER@db`、`GAME_STADIUM_MANAGER`、`STADIUM_MANAGER@sicomps`、`GAME_STADIUM`、`EXTERN_STADIUM@db`、`ATTENDANCE_RECORD`、`AVERAGE_ATTENDANCE_RECORD`、`HIGHEST_GATE_RECEIPTS_RECORD`、`CASH_TICKET_PRICE_FORMATTER`、`ATTENDANCE_PRIZE_MONEY_HELPER`、`MANAGER_ASK_EXPAND/NEW/BUY_STADIUM_RULE`、`CLUB_TICKET_PRICES_CHANGE_NEWS`、`STADIUM_DECAY_NEWS`、`PITCH_RELAID_NEWS`、`SEASON_TICKET_SALES_NEWS`、`CLUB_FINANCE@db`、`CLUB_STATURE_CONFIDENCE` | [L3-静态反汇编确认] | 已证实（符号存在性） |
| FM24 `.sdata` 关键字符串：`STADIUM_H`、`capacityH`、`tickets H`、`Pitch Di...`、`fer_wind...`、`Stadium H`、`_STADIUMH` | [L3-静态反汇编确认] | 已证实（字符串存在性） |
| **单场上座率计算函数**（俱乐部声望、对手声望、德比加成、近期战绩/排名、票价弹性、天气惩罚、电视转播、容量上限） | [待进一步动态验证] | **未定位** |
| **季票续订率公式** | [待进一步动态验证] | **未定位** |
| **扩建/新建球场触发红线**（上座率、球龄、资金/贷款比例、建造周期） | [待进一步动态验证] | `MANAGER_ASK_*_STADIUM_RULE` RTTI 仅定位到类，规则体未拆 |
| **草皮损耗与气候/温度/海拔采样表及草皮等级→传球/体能/伤病入口** | [待进一步动态验证] | `PITCH_CONDITION_MANAGER`/`WEATHER_MANAGER` 仅定位到类 |
| **FM24 ↔ FM27 跨代常量同源性**空气密度与球场几何常量两代完全一致 | [L3-静态反汇编确认] | 已证实 |

**exact_engine_closed = false**：核心上座/门票/草皮计算函数与公式尚未定位，`verification.json` 中 `all_pass=false`，4 个 `[G]` 检查保持 fail-closed。已落盘全部可复现的静态证据，未编造任何未验证的公式数值。

---

## 1. 二进制基线（TRUTH_TABLE.md §A 交叉校验）

| 对象 | 路径 | 尺寸 | SHA-256 | ImageBase | 校验 |
|---|---|---:|---|---|---|
| FM27 `game_plugin.dll` | `bin/game_plugin.dll` | 406,938,072 | `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee` | `0x180000000` | 尺寸+SHA-256+ImageBase 均匹配 `[L3]` |
| FM24 `fm.exe` | `bin/fm24/fm.exe` | 491,339,776 | `e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48` | `0x140000000` | 尺寸+SHA-256+ImageBase 均匹配 `[L3]` |

严格未触碰 FM24 `.arch` 等保护区段，仅分析 `.sdata` 纯游戏模拟逻辑与业务数据。

---

## 2. 气候/空气密度（理想气体定律）—— FM27 `0x47D376A`（复现 W4-08）

反汇编片段（`0x47D375A–0x47D3790`）：

```
0x047d374f: movsx      ecx, byte ptr [rsi + 0x1529a]   ; 温度字节
0x047d3756: cvtsi2ss   xmm1, ecx
0x047d375a: movss      dword ptr [rsi + 0x129a4], xmm1
0x047d3762: movss      xmm0, dword ptr [rsi + 0x129ac] ; 气压 p
0x047d376a: addss      xmm1, dword ptr [rip + 0x7c005e]   ; -> 0x4F937D0 = 273.15
0x047d3772: mulss      xmm1, dword ptr [rip + 0x7c005a]   ; -> 0x4F937D4 = 8.31446
0x047d377a: mulss      xmm0, dword ptr [rip + 0x7c0056]   ; -> 0x4F937D8 = 0.0289644
0x047d3782: divss      xmm0, xmm1                        ; p·M / (R·(T+273.15))
0x047d3786: ucomiss    xmm0, dword ptr [rip + 0x48b5d7]   ; -> 0x4C5ED64 = 0.95
0x047d378d: jbe        0x1847d40a3                       ; ρ 下限回落 0.95
```

验证结论：
- `0x4F937D0 = 273.15`、`0x4F937D4 = 8.31446`、`0x4F937D8 = 0.0289644`、`0x4C5ED64 = 0.95`，均与内存逐字节比对一致 `[L3]`。
- 指令序列与公式 `ρ = max(p·0.0289644 / (8.31446·(T+273.15)), 0.95)` 逐条对应 `[L3]`。
- 独立重实现：`rho(20°C, 101325 Pa) = 1.2041`，`rho(43°C, 1000 Pa) = 0.95`（下限生效）`[L3]`。

---

## 3. 球场几何常量块—— FM27 `0x4DDA234`（米制）

| RVA | 含义 | f32 值 | 校验 |
|---|---|---|---|
| `0x4DDA234` | twentyfive | 25.0 | 匹配 `[L3]` |
| `0x4DDA238` | yards_per_metre | 1.093 | 匹配 `[L3]` |
| `0x4DDA23C` | penalty_area_depth (18yd) | 16.459 | 匹配 `[L3]` |
| `0x4DDA240` | ten_yards | 9.15 | 匹配 `[L3]` |
| `0x4DDA258` | goal_height (−2.44 存储) | −2.44 | 匹配 `[L3]` |
| `0x4DDA25C` | −16.459 | −16.459 | 匹配 `[L3]` |
| `0x4DDA260` | twenty_two_yards | 20.13 | 匹配 `[L3]` |

全二进制 `-16.459` 有 **1,186 条严格交叉引用**（W4-08 已证实），球门 `2.44×7.32 m`、米制为引擎长度单位 `[L3]`。

---

## 4. FM24 气候常量与跨代同源性

FM24 `.sdata` 常量区 `0x1A354380`：
- `0x1A354380 = 273.15`
- `0x1A354394 = 0.0289644`
- `0x1A35439E = 8.31446`

FM24 与 FM27 三常量逐值一致 `[L3]`，证明空气密度物理模型在两代中为同源搬迁，未做常量调整。

---

## 5. FM27 球场/上座/门票/天气相关 RTTI 符号（`.xdata`）

以下符号在 `.xdata` 中作为完整 mangled RTTI 记录存在，类名与地址已确认 `[L3]`（符号存在性，非规则体拆解）：

`WEATHER@db` `0x05811D00`、`PITCH_CONDITION_MANAGER` `0x05856270`、`WEATHER_MANAGER@db` `0x05847D90`、`GAME_STADIUM_MANAGER` `0x05842250`、`STADIUM_MANAGER@sicomps` `0x058425F0`、`GAME_STADIUM` `0x0581AB70`、`EXTERN_STADIUM@db` `0x0581ABA0`、`ATTENDANCE_RECORD` `0x0583EED0`、`AVERAGE_ATTENDANCE_RECORD` `0x0583F130`、`HIGHEST_GATE_RECEIPTS_RECORD` `0x0583F160`、`CASH_TICKET_PRICE_FORMATTER@sicomps` `0x05825870`、`ATTENDANCE_PRIZE_MONEY_HELPER@sicomps` `0x058654E0`、`MANAGER_ASK_EXPAND_STADIUM_RULE` `0x058299F0`、`MANAGER_ASK_NEW_STADIUM_RULE` `0x05829A30`、`MANAGER_ASK_BUY_STADIUM_RULE` `0x05829A70`、`CLUB_TICKET_PRICES_CHANGE_NEWS` `0x05834310`、`STADIUM_DECAY_NEWS` `0x05839840`、`PITCH_RELAID_NEWS` `0x05837BA0`、`SEASON_TICKET_SALES_NEWS` `0x058394D0`、`CLUB_FINANCE@db` `0x058245D0`、`CLUB_STATURE_CONFIDENCE` `0x0581D420`。

注：`MANAGER_ASK_EXPAND/NEW/BUY_STADIUM_RULE` 三类直接对应任务书第 2 点（扩建/新建/购买球场触发），但其虚表槽与规则体尚未拆解，故标记 `[待进一步动态验证]`。

---

## 6. FM24 球场/门票/天气字符串（`.sdata`）

`STADIUM_H` `0x01FF9A85`、`capacityH` `0x02000205`、`tickets H` `0x03C660A4`、`Pitch Di...` `0x02AC85F4`、`fer_wind...` `0x0318EA5C`、`Stadium H` `0x02327DFC`、`_STADIUMH` `0x02306CA2` `[L3]`。FM24 与 FM27 的字符串/常量口径基本同源，可用于后续跨代定位。

---

## 7. 未闭合项（fail-closed，[待进一步动态验证]）

下列四项为任务书核心要求，在本轮静态扫描中**未定位到具体函数 RVA 与公式**，因此 `exact_engine_closed = false`，`all_pass = false`；已在 `verification.json` 的 `[G]` 组如实记录为 `NOT_LOCATED`，严禁以猜测值代替：

1. **单场上座率计算函数**：俱乐部声望、对手声望、德比加成、近期战绩/联赛排名、票价弹性、天气惩罚、电视转播影响、球场容量上限。
2. **季票续订率公式**。
3. **扩建/新建球场触发条件**：上座率红线、球龄门槛、资金/贷款比例、建造周期（线索：`MANAGER_ASK_*_STADIUM_RULE`）。
4. **草皮损耗与气候/温度/海拔采样表及草皮等级→传球/体能/伤病入口**（线索：`PITCH_CONDITION_MANAGER`、`WEATHER_MANAGER`、`WEATHER@db`）。

**后续建议**：对 `0x58299F0/0x5829A30/0x5829A70` 做 `.pdata` 函数边界与 xref 扫描；对 `PITCH_CONDITION_MANAGER`/`WEATHER_MANAGER` vtable 槽做消费点追踪；结合 `captures/wave4_fm27/snap_*` 真机快照做上座率与草皮等级的动态回归，补足 L4 实锤。

---

## 8. 方法论与工程规范

- 全程只读静态分析，不附加调试器、不写入进程内存、不触碰 FM24 `.arch` 等保护区段。
- 所有脚本与验证使用 `py -3.14` 运行（`pefile` 段表/RVA、`capstone` x86-64 反汇编、`numpy` 扫描）。
- RIP-relative 引用采用两步严格化：候选扫描后，从 `.pdata` 函数入口线性反汇编，仅将目标地址恰好是某条指令起始且 RIP 操作数指向该目标的指令计入（同 W4-08 `me_lib.xrefs_strict`）。
- 单次输出严格控制在 200 KB 以内；大结果先写本目录再读取摘要。
- `verification.json` 由 `verify_w5_29.py` 真实运行落盘于本轨道目录（非 `out/`），包含统一字段 `all_pass`、`artifact_verification_pass`、`exact_engine_closed`、`samples`、`checks`、`scope`、`binary`。

---

## 9. 交付物清单（全部落盘本目录）

| 文件 | 状态 | 说明 |
|---|---|---|
| `verify_w5_29.py` | ✅ | 可独立用 `py -3.14` 运行的静态验证脚本 |
| `verification.json` | ✅ | 由脚本真实运行落盘，含全部统一字段 |
| `REPORT.md` | ✅ | 本报告，非空 |
| `out/` | — | 本轮未产生大中间文件，无需 `out/` |

---

## 10. 验证结果（验证自 `verify_w5_29.py`）

- `all_pass = false`（因 `[G]` 四项 fail-closed 未定位，诚实记录，未编造）
- `artifact_verification_pass = true`
- `exact_engine_closed = false`
- 检查通过 57 / 61；4 个失败均为 `[G]` 核心公式未定位（预期内）
- FM27 尺寸/SHA-256/ImageBase、FM24 尺寸/SHA-256/ImageBase 均匹配 TRUTH_TABLE
- 空气密度 4 常量、指令序列、ρ 重实现全部通过
- 球场几何 7 常量全部通过
- FM24 气候常量与跨代同源性通过
- FM27 21/21 RTTI 符号、FM24 7/7 字符串全部通过

> `REPORT.md` 与 `verification.json` 已非空落盘于轨道根目录 `<fm-dynamic>\wave5\w5_29_fm27_fm24_stadium_attendance_tickets_and_weather_tables/`，本轨道静态阶段收尾。
