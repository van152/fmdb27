# T27-16 DONE — FM27 每日体能恢复 / 长期疲劳 / 比赛锐度 机器码反汇编

## 状态
**全部 5 个交付物已落盘，实机只读验证通过。**

## 交付文件（`tracks/t27_condition_jadedness_daily_recovery_decomp/out/`）

| 文件 | 状态 | 说明 |
|------|------|------|
| `REPORT.md` | ✅ | 全量逆向报告：核心函数定位/逐行反汇编证据/还原公式/证据等级/实机验证/边界 |
| `recovery_formulas_catalog.json` | ✅ | 结构化目录：偏移、主函数 RVA/体积、公式表、常量、实机验证结果、未证实假说 |
| `verify_recovery_formulas_live.py` | ✅ | 只读实机验证脚本（t25_live_broker，PID 2436） |
| `verify_result.json` | ✅ | 实机验证结果，`all_checks_passed = true` |
| `DONE.md` | ✅ | 本文 |

辅助证据（同目录）：`scan_result.json`（disp32 扫描原始结果）、`func_38667c0.asm`（主函数完整反汇编）。

---

## 实机核验结论（PID 2436，fm.exe，game_plugin.dll 基址 0x7FF9BBE50000）

- 存档日期 `2027-d305`；球员 32,881 / 俱乐部 19,064 / 职员 20,719（与前序基线一致）。
- 主每日更新函数入口 `0x38667c0` 入口字节 `55 41 57 41 56 41 55 41 54 56 57 53 48 81 EC 38` (`push rbp` …)，只读可读。
- `.text` 内联浮点常量实机核验全部匹配：
  - `0x04E51EC8` = `f32 20000.0`（锐度除数）✅
  - `0x04C594D0` = `f32 0.75`（锐度下限）✅
  - `0x04C58A74` = `f32 1.0`（锐度上限）✅
- 长期疲劳月份衰减表基址 `0x050AB964` 可读，首项 `100 / 100 / 100 / 100 / 100 / 50 / …` ✅
- **字段偏移在全部 32,881 名球员上逐名只读确认**：
  - `match_sharpness = 0x258` (u16)，值域 2700–10000，全部在 0–10000。
  - `jadedness = 0x25A` (i16)，值域 −500–510，**下限 −500 确认**（32,881/32,881 ≥ −500），上限 1000 也全部满足。
  - `condition = 0x25C` (u16)，值域 1400–10000，全部在 0–10000。
  - 此外 `natural_fitness 0x191`、`stamina 0x184`、`determination 0x192`、`morale 0x26C`、`CA 0x264`、`PA 0x266` 均确认。

`all_checks_passed = true`；远超要求的 1,500+ 球员（实际 32,881）。

---

## 核心结论（指令级确认）

主每日更新函数 RVA `0x38667c0`（体积 0x3B9A，`.xtext`），同时读写 `0x258`/`0x25A`/`0x25C`。

| 项目 | 结论 | 证据 |
|------|------|------|
| Jadedness 钳位 | `clamp(v, -500, +1000)` | `0xFE0C/0xFFFFFE0C` (-500)、`0x3E8` (1000)，`cmovge/cmovl` |
| Jadedness 休赛期衰减 | `(table[month] - jadedness) * min(rate,4) / 4` | 表基址 `0x050AB964`，`imul`、`shr 2` (/4)、符号感知舍入 |
| Condition 自然体能基线 | `(nf * 26215 + 52430) >> 17` | `imul *0x6667`，`add 0xCCCE`，`sar 0x11`，读 `0x191` |
| Condition 恢复增量 | `value * 50 + {6250\|7500\|7550\|8750}` | `imul *0x32`，常数 `0x186A/0x1D4C/0x1D7E/0x222E` |
| Condition 上限 | `min(condition, 10000)` | `mov [rsi+0x25c], 0x2710` |
| Sharpness 每日因子 | `clamp(acc / 20000.0, 0.75, 1.0)` | `divss /20000.0`，`maxss 0.75`，`minss 1.0` |
| Sharpness 钳位 | `clamp(sharpness, 1, 10000)` | `0x2710` (10000) |
| Condition 高体能阈值 | `condition > 8749` 分支 | `cmp eax, 0x222D` |

> 边界：主函数约 15 KB，分支极多。上表仅囊括直接读到的指令与常数；完整系数表（年龄、医疗设施、训练强度四级乘数、比赛出场增幅、未出场衰减率）属重建假说，未作已证实结论。

---

## 安全红线（全部遵守）

未附加调试器、未下断点、未挂起线程、未写 fm.exe 内存、未全进程 dump；全部实机访问通过 `t25_live_broker` 只读单通道（`PROCESS_VM_READ \| PROCESS_QUERY_INFORMATION`，单 `FileLock`）。

---

