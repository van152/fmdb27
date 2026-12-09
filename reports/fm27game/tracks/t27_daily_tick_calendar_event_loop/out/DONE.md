# T27-14 — FM27 每日/每周/每月/赛季切换模拟调度循环与存档系统逆向 — 完成标志

## 状态
**全部 5 个交付物已落盘，实机只读验证通过（PID 2436）。**

交付目录：`<fm27game>\tracks\t27_daily_tick_calendar_event_loop\out\`

## 交付物清单（均已写入磁盘）

| # | 文件 | 状态 | 说明 |
|---|---|---|---|
| 1 | `REPORT.md` | ✅ | 完整逆向分析报告（锚点、写入站点、事件/日历类、SAVE_SYSTEM 架构、红线声明） |
| 2 | `event_loop_catalog.json` | ✅ | 完整调度循环目录：单件、写入站点、日历/事件类、周期推断、SAVE_SYSTEM 主流程、实机验证摘要 |
| 3 | `verify_event_loop_live.py` | ✅ | 实机只读验证脚本（PID 2436，OpenProcess 只读，file lock，RAM 看门狗） |
| 4 | `verify_result.json` | ✅ | 实机核验结果，**14/14 PASS，overall = PASS** |
| 5 | `DONE.md` | ✅ | 本完成标志 |

## 核心结论（证据级）

1. **`current_date` (`0x58268E0`)**：实机 PID 2436 只读回 `0x07EB0131` = `2027-d305`（year=2027, doy=305），与提示锚点**精确一致**。
2. **日期推进写入站点**：静态反汇编定位 6 处对 `0x58268E0` 的 `[rip+disp32]` 写入（RVA：`0x39DB03`, `0xAA7BEB`, `0xAB560A`, `0xC271BA`, `0xC30522`, `0x1897A78`），实机读指令字节 + disp32 反推，**全部确认指向 `0x58268E0`**。
3. **调度核心单件**：`sicore::EVENT_MANAGER` (`0x586B738`, vt `0x4ddf900`)、`GAME_RULE_GROUP_MANAGER` (`0x586B6B0`)、`PLAY_FIXTURE_MANAGER` (`0x586B528`)、`game_plugin::APPLICATION` (`0x586B4D0`)、`game_plugin::GAME_UI` (`0x586B680`/`0x587C470`)，全部实机只读可读。
4. **`SAVE_SYSTEM` (`0x586B6D0`)**：实机对象指针 `0xb0cfa4e290`，**vtable 读回 RVA `0x4E1CA70`，与标定值精确匹配**。`REMOVED_RECORD` 池 `0x587A230`（77,418 条）可读。
5. **日历/事件类**：`MONTHLY_FINANCIAL_UPDATE_NEWS_UI`、`SEASON_SUMMARY_NEWS_ITEM_UI`、`CLUB_END_OF_SEASON_AWARDS_NEWS_UI`、`START_OF_SEASON_EXPECTATION_RESPONSE_NEWS_UI`、`SCOUTING_COMPETITION_CALENDAR_NEWS_ITEM_UI` 等 RTTI 类均已定位并归档到 `event_loop_catalog.json`。

## 实机验证摘要（verify_result.json）

- PID: 2436 (`fm.exe`)
- Module: `game_plugin.dll` base `0x7ff9bbe50000`, size `0x1849a000`
- Free RAM: 35.69 GB（看门狗未触发）
- Checks: **14 passed / 0 failed / 14 total → overall PASS**
- `current_date` = `0x07eb0131` = `2027-d305` ✅
- `SAVE_SYSTEM` vtable = `0x4E1CA70` ✅
- `GAME_UI` vtable = `0x4C3ED08` ✅
- 6/6 date write sites refer to `0x58268E0` ✅

## 安全红线遵从（已全部遵守）

- ❌ 未 attach 调试器
- ❌ 未下断点
- ❌ 未挂起线程
- ❌ 未写 `fm.exe` 内存
- ❌ 未全进程 dump
- ✅ 仅 `OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION)` 只读通道
- ✅ 进程级 file lock 单通道
- ✅ RAM 看门狗（<6 GB 中止）

## 后续建议（可选延伸）

- 对 6 处日期写入站点所在函数（0x39DA50、0xAA6330、0xAB5350、0xC26660、0xC2CD90、0x1897880）做完整反汇编，精确恢复“每天 +1、闰年跨年、Continue 跳天”分支。
- 反汇编 `sicore::EVENT_MANAGER` 及各单件 vtable 全部条目，得到 DAILY/WEEKLY/MONTHLY/SEASON 回调精确调用链。
- 反推 `REMOVED_RECORD` 池记录结构，完成读档墓碑回放逻辑。
- 文档化 `SAVE_SYSTEM` vtable 全部条目与块头/压缩格式，构建可复现存档解析器。

---
**验证通过时间**：2026-12-04 04:07:44（实机 PID 2436）
**执行 agent**：T27 FM27 资深逆向工程师（Pi 编程代理环境）
