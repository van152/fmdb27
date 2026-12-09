# Track T27-14: FM27 每日/每周/每月/赛季切换模拟调度循环（Daily Tick / Event Loop）与存档系统架构逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，彻底打通 FM27 模拟世界的“总心脏”——**日期推进（`current_date 0x58268E0`）、每日/每周/每月/赛季切换事件调度器、以及 `SAVE_SYSTEM`（`0x586B6D0`）核心架构**：

## 已有精确锚点
- **全局日期**：`0x58268E0`（实机 `0x07EB0131` = `2027-d305`，`year<<16 | doy`）
- **核心管理器单件**：
  - `game_plugin::APPLICATION`: `0x586B4D0`
  - `SAVE_SYSTEM`: `0x586B6D0` (`vt=0x4E1CA70`)
  - `GAME_UI`: `0x586B680` / `0x587C470` (`vt=0x4C3ED08`)
  - 以及已标定的 301 个单件（`<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`）

## 核心任务清单
1. **追踪 `current_date`（`0x58268E0`）的写入者与日期推进主循环**：
   - 使用 `t25_re_toolkit.py xref-data 0x58268e0` 定位所有修改/递增 `current_date` 的函数 RVA（特别是每天推进 1 天、闰年跨年处理与“Continue”事件循环主调度器）。
   - 反汇编日期推进核心函数，梳理每日/每周/每月/季末触发哪些管理器回调（训练、财务结算、士气/体能恢复、伤病检查、转会窗开关、新星产出、退役、奖项评选）。
2. **解析事件队列与定时事件系统（Event / Calendar / Scheduled Event）**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `EVENT`、`CALENDAR`、`DATE`、`SCHEDULE`、`DAILY`、`MONTHLY`、`SEASON_UPDATE` 相关类与活跃池。
3. **解析 `SAVE_SYSTEM`（`0x586B6D0`, `vt=0x4E1CA70`）与 `REMOVED_RECORD` 池（`0x587A230`, 77,418 条）**：
   - 反汇编 `SAVE_SYSTEM` 虚函数表，梳理存读档主流程（版本校验、压缩/块头、对象池序列化顺序）。
4. **实机只读验证脚本**：
   - 编写 `verify_event_loop_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `0x58268E0`、`SAVE_SYSTEM`、`APPLICATION`、`REMOVED_RECORD` 池及日期推进写入指令字节一致性，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有 RVA、调度顺序、常量、结构偏移必须来自真实反汇编指令与实机核验，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_daily_tick_calendar_event_loop\out\`）
1. `REPORT.md`
2. `event_loop_catalog.json`
3. `verify_event_loop_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
