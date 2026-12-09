# T27-18 交付完成标记

**轨道**：`tracks/t27_work_permit_naturalization_coefficients`  
**完成时间**：2026-12-04  
**实机**：`fm.exe` PID 2436，`game_plugin.dll` 基址 `0x7FF9BBE50000`

## 五个交付物状态（全部落盘 `out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 原始逻辑逆向报告：池锚点、RTTI 类名、DAYS_AT_CLUB_OR_NATION 16 字节槽布局、代码完整性、未确认项 honest 标注 |
| `wp_coeff_catalog.json` | ✅ | 机读型目录：全局单件、实体数组、对象池（RVA/slot_size/sample_fn）、RTTI 命中、slot 布局、live scan 统计、不可编造项清单 |
| `verify_wp_coeff_live.py` | ✅ | 实机只读验证脚本（OpenProcess VM_READ|QUERY_INFORMATION，无调试器/断点/写内存/dump，RAM 看门狗、文件锁单通道） |
| `verify_result.json` | ✅ | 12/12 检查通过，`all_checks_passed: true` |
| `DONE.md` | ✅ | 本文件 |

## 核心已确认证据（带反汇编出处）

- `DAYS_AT_CLUB_OR_NATION` 池 RVA `0x588F600`，控制块 `+0x00` chunk_base、`+0x08` chunk_size(0x1000)、`+0x38` packed(slot_size=0x10, capacity=0x8000)，计数器 `0x588F650`。
- 数据槽 16 字节（由 `0x366E920` 解码）：`[0x00] u64 ptr` / `[0x08] u16 days(钳位[1,0x7530]=30000)` / `[0x0A] u8` / `[0x0B] u8` 标志位；钳位指令 `0x366EC24: cmp r8d,0x7530`。
- 实机扫描 500 槽：85 条合法天数槽，`days` ∈ [64, 29008]，全部 ≤ 30000，印证钳位常量。
- 代码完整性：实机映射代码字节与 on-disk DLL 在 `0x366B4A0` / `0x366EC24` 处逐字节一致。
- `NATION`(0x587A8C8, slot 512)、`NATIONAL_TEAM`(0x587B640, slot 264)、`UEFA_TEAM_COEFFICIENT`(0x587F9C0, slot 76) 均只读可读。

## 未完全反汇编（诚实标注，未编造）

- 劳工证积分计算 / 通过阈值 / ESC 上限具体 RVA 与公式
- UEFA 系数加分（胜2/平1、晋级、5年滚动窗口）与 FIFA Elo 常量
- 归化 1095 天（15–21岁满3年）/ 青训资格判定函数 RVA
- `GBE` / `BREXIT` / `POINTS_BASED` 明确类名

下一步应以 `WORK_PERMIT_EXEMPTION_INFO`(0x58850C0)、`UEFA_TEAM_COEFFICIENT`(0x587F9C0)、`sample_fn` 及 `xref-data` 定点突破上述未确认项。

## 安全

全部实机访问为只读，未附加调试器、未下断点、未挂起线程、未写内存、未全量 dump。验证已通过 RAM 看门狗（≥6GB 空闲）与单通道文件锁。
