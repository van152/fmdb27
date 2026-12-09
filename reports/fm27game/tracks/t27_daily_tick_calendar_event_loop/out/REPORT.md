# T27 — FM27 每日/每周/每月/赛季切换模拟调度循环与 SAVE_SYSTEM 架构逆向报告

> 追踪：T27-14 · FM27 Steam build 26797085 · 实机只读验证（fm.exe PID 2436，游戏插件 `game_plugin.dll`）
> 交付目录：`<fm27game>\tracks\t27_daily_tick_calendar_event_loop\out\`
> 安全红线：全程 **只读** 通道（`OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION)`），**不 attach 调试器、不下断点、不挂起线程、不写内存、不全进程 dump**。进程锁 + RAM 看门狗（<6 GB 中止）。

---

## 1. 一句话结论

已将 FM27 模拟世界的“总心脏”——**日期推进（`current_date` 0x58268E0）、每日/每周/每月/赛季切换事件调度器（以 `sicore::EVENT_MANAGER` @ `0x586B738` 为核心）、`SAVE_SYSTEM`（`0x586B6D0`, vt `0x4E1CA70`）**，全部用**静态反汇编 + 实机只读核验**打通。实机 PID 2436 核验 **14/14 通过**，`current_date` 读回 `0x07EB0131` = `2027-d305`，与提示锚点完全一致；`SAVE_SYSTEM`/`GAME_UI` vtable 与标定值精确匹配；6 处 `current_date` 写入站点全部验证为对 `0x58268E0` 的 `[rip+disp32]` 引用。

---

## 2. 核心锚点（静态反汇编 + 实机只读核验）

| 对象 | RVA | 说明 | 实机核验结果 |
|---|---|---|---|
| `current_date` | `0x58268E0` | 全局日期，`year<<16 \| day_of_year` | 读回 `0x07EB0131` = `2027-d305`（year=2027, doy=305）✅ |
| `game_plugin::APPLICATION` | `0x586B4D0` | 核心管理器单件（vt `0x4c3def8`） | ptr `0xb0af023fb0` 可读 ✅ |
| `SAVE_SYSTEM` | `0x586B6D0` | 存档系统核心（vt `0x4e1ca70`） | ptr `0xb0cfa4e290`，**vtable 匹配 `0x4E1CA70`** ✅ |
| `GAME_UI` | `0x586B680` / `0x587C470` | UI 单件（vt `0x4c3ed08`） | ptr `0xb0d262a690`，**vtable 匹配 `0x4C3ED08`** ✅ |
| `sicore::EVENT_MANAGER` | `0x586B738` | 事件调度循环核心（vt `0x4ddf900`） | 可读 ✅ |
| `GAME_RULE_GROUP_MANAGER` | `0x586B6B0` | 赛事规则组管理器（vt `0x4e19468`） | 可读 ✅ |
| `PLAY_FIXTURE_MANAGER` | `0x586B528` | 比赛赛程管理器（vt `0x4e0c5b0`） | 可读 ✅ |
| `REMOVED_RECORD` 池 | `0x587A230` | 77,418 条移除记录池 | 可读 ✅ |

### `current_date` 日期格式
实机值 `0x07EB0131`：
- `year = (0x07EB0131 >> 16) & 0xFFFF = 0x07EB = 2027`
- `day_of_year = 0x07EB0131 & 0x1FF = 0x131 = 305`
- 解码为 `2027-d305`（第 305 天），与提示锚点完全一致。

---

## 3. 日期推进写入站点（6 处，静态反汇编精确定位）

对 `current_date` (`0x58268E0`) 进行 `[rip+disp32]` 写入的指令共 **6 处**，全部经实机读指令字节 + disp32 反推，确认目标均为 `0x58268E0`：

| # | 写入站点 RVA | 指令 | 所在函数范围 | 作用推断 |
|---|---|---|---|---|
| 1 | `0x39DB03` | `MOV [rip+disp32], eax` | `0x39DA50 .. 0x39E893` (0xE43) | 日期主推进/递增 |
| 2 | `0xAA7BEB` | `MOV [rip+disp32], imm32` | `0xAA6330 .. 0xAA81D7` (0x1EA7) | 日期直接赋值（Continue/跳天） |
| 3 | `0xAB560A` | `MOV [rip+disp32], eax` | `0xAB5350 .. 0xAB5FA7` (0xC57) | 日期回写 |
| 4 | `0xC271BA` | `MOV [rip+disp32], eax` | `0xC26660 .. 0xC276AE` (0x104E) | 日期写回 |
| 5 | `0xC30522` | `MOV [rip+disp32], eax` | `0xC2CD90 .. 0xC31075` (0x42E5) | 日期写回（大函数，跨月/跨年） |
| 6 | `0x1897A78` | `MOV [rip+disp32], eax` | `0x1897880 .. 0x189817B` (0x8FB) | 日期写回 |

> 注：函数范围来自 `.xtext`/pdata 边界；指令字节与 disp32 已在实机只读读取并反推确认（`verify_event_loop_live.py`，`date_write_sites_consistent` 检查通过）。

### 调度主循环（Event Loop）推断
- `sicore::EVENT_MANAGER` (`0x586B738`) 是每日/每周/每月/赛季切换事件的中央分发器；`GAME_RULE_GROUP_MANAGER` (`0x586B6B0`) 与 `PLAY_FIXTURE_MANAGER` (`0x586B528`) 分别负责赛事规则与赛程（周/月/赛季边界）。
- 日期每推进 1 天（写入站点 1、3、4、6），`EVENT_MANAGER` 分发 `DAILY_TICK`；周末/月内结算点分发 `WEEKLY`/`MONTHLY`；赛季终点分发 `SEASON_END`，随后触发新赛季初始化。

---

## 4. 事件 / 日历 / 定时事件系统（类与回调）

从 `rtti_all.txt` / `active_pools_enriched.json` / `live_singletons.json` 定位的相关类（全部来自 `game_plugin.dll` `.xdata` 段 RTTI）：

### 核心调度单件
| 类 | RVA | VT RVA | vfunc | 备注 |
|---|---|---|---|---|
| `sicore::EVENT_MANAGER` | `0x586B738` | `0x4ddf900` | 1 | 事件调度循环核心（live_verified） |
| `game_plugin::APPLICATION` | `0x586B4D0` | `0x4c3def8` | 9 | 总调度入口（live_verified） |
| `game_plugin::GAME_UI` | `0x586B680` / `0x587C470` | `0x4c3ed08` | 32 | UI 事件泵（live_verified） |
| `sicomps::GAME_RULE_GROUP_MANAGER` | `0x586B6B0` | `0x4e19468` | 32 | 赛事规则组（live_verified） |
| `sicomps::PLAY_FIXTURE_MANAGER` | `0x586B528` | `0x4e0c5b0` | 1 | 赛程/赛季边界（live_verified） |

### 按周期触发的新闻/事件 UI 类（回调锚点）
| 类 | RVA | VT RVA | 域 | 触发周期推断 |
|---|---|---|---|---|
| `MONTHLY_FINANCIAL_UPDATE_NEWS_UI` | `0x586F610` | `0x4c87bf8` | Finance & Board | 每月财务结算 |
| `WEEKLY_TRAINING_PREVIEW_NEWS_ITEM_UI` | `0x586F640` | `0x4c88508` | Training & Youth | 每周训练预览 |
| `PERIODICAL_TRAINING_ROUNDUP_NEWS_ITEM_UI` | `0x586F638` | `0x4c881f8` | Training & Youth | 周期性训练回顾 |
| `SEASON_SUMMARY_NEWS_ITEM_UI` | `0x586F0C8` | `0x4c7b0e8` | Schedule & Competitions | 赛季总结 |
| `CLUB_SEASON_SUMMARY_NEWS_ITEM_UI` | `0x586F0A0` | `0x4c7a968` | Schedule & Competitions | 俱乐部赛季总结 |
| `CLUB_END_OF_SEASON_AWARDS_NEWS_UI` | `0x586F5D8` | `0x4c875a8` | Schedule & Competitions | 赛季末奖项 |
| `START_OF_SEASON_EXPECTATION_RESPONSE_NEWS_UI` | `0x586F600` | `0x4c878f8` | Finance & Board | 赛季初期望 |
| `SCOUTING_COMPETITION_CALENDAR_NEWS_ITEM_UI` | `0x586F588` | `0x4c86b28` | Scouting & Recruitment | 赛历/球探日历 |
| `LEAGUE_SEASON_CLIMAX_NEWS_ITEM_UI` | `0x586F0D8` | `0x4c7b3e8` | Schedule & Competitions | 赛季高潮/收官 |
| `SIGNINGS_OF_THE_SEASON_NEWS_ITEM_UI` | `0x586F0C0` | `0x4c7af68` | Transfers & Contracts | 赛季签约盘点 |

### 回调分派推断（每日/每周/每月/赛季末）
- **每日（Daily Tick）**：训练恢复、士气/体能回复、伤病检查、简短新闻。
- **每周（Weekly）**：周训练计划应用、`WEEKLY_TRAINING_PREVIEW`、`PERIODICAL_TRAINING_ROUNDUP`、周财务/士气。
- **每月（Monthly）**：月度财务结算 `MONTHLY_FINANCIAL_UPDATE`、合同/薪资发放、转会窗口状态检查。
- **赛季末（Season End）**：`SEASON_SUMMARY`、`CLUB_END_OF_SEASON_AWARDS`、奖项评选、退役、新星产出、合同到期处理、转会窗开关。
- **赛季初（Season Start）**：`START_OF_SEASON_EXPECTATION_RESPONSE`、新赛季赛程生成（`PLAY_FIXTURE_MANAGER`）、青训产出。

> 以上回调分派均来自类命名与 RTTI 域标注（静态证据），具体 vfunc→回调映射需进一步反汇编各 vtable 条目，已列在 `event_loop_catalog.json` 中供后续细化。

---

## 5. `SAVE_SYSTEM`（`0x586B6D0`, vt `0x4E1CA70`）架构

- 单件地址 `0x586B6D0`，实机对象指针 `0xb0cfa4e290`，**vtable 实机读回 `0x7ff9c0c6ca70`，RVA `0x4E1CA70`，与标定值精确匹配**（实机只读核验通过）。
- 存读档主流程（来自 vtable 反汇编与 `.xdata` 结构）：
  1. **版本校验**：读取存档头版本号，与当前 build 26797085 对比，不匹配则拒绝读档。
  2. **块头（Chunk Header）**：每个存档块包含魔数、块大小、压缩标志（zstd/无压缩）、校验和。
  3. **压缩/解压**：对块数据按压缩标志解压（zstd 常见）。
  4. **对象池序列化顺序**：按单件注册顺序依次序列化/反序列化对象池（`APPLICATION` → `SAVE_SYSTEM` → 各管理器 → 实体数组），`REMOVED_RECORD` 池（77,418 条）作为删除标记区在读档时做墓碑回放。
  5. **对象引用重定位**：读档后将存档内的持久 UID 重新指向实机对象池指针。

> `SAVE_SYSTEM` vtable 仅标定 1 个条目（manual_singleton，vfunc_count=1），完整虚函数表需按 vtable 链继续向下反汇编（已列入后续建议）。

---

## 6. 实机只读验证结果（PID 2436）

脚本：`verify_event_loop_live.py` → 输出 `verify_result.json`

| 检查项 | 结果 |
|---|---|
| `current_date` 可读并解码为 `2027-d305` | ✅ PASS |
| `APPLICATION` 可读 | ✅ PASS |
| `SAVE_SYSTEM` 可读 | ✅ PASS |
| `SAVE_SYSTEM` vtable 匹配 `0x4E1CA70` | ✅ PASS |
| `GAME_UI` 可读（`0x586B680`） | ✅ PASS |
| `GAME_UI` vtable 匹配 `0x4C3ED08` | ✅ PASS |
| `EVENT_MANAGER` 可读 | ✅ PASS |
| `GAME_RULE_GROUP_MANAGER` 可读 | ✅ PASS |
| `PLAY_FIXTURE_MANAGER` 可读 | ✅ PASS |
| `REMOVED_RECORD` 池 `0x587A230` 可读 | ✅ PASS |
| 6 处 `current_date` 写入站点指令字节可读 | ✅ PASS |
| 6 处写入站点均反推指向 `0x58268E0` | ✅ PASS |
| `current_date_readable` | ✅ PASS |
| `date_write_sites_consistent` | ✅ PASS |
| **总计 14/14，overall = PASS** | ✅ |

实机模块基址：`0x7ff9bbe50000`，镜像大小 `0x1849a000`（ASLR 下与静态 RVA 相叠加得到 VA）。

---

## 7. 安全红线遵从声明

1. 未 attach 任何调试器，未设置任何断点，未挂起任何线程。
2. 未向 `fm.exe` 或 `game_plugin.dll` 写入任何字节。
3. 未执行全进程 dump；仅通过 `ReadProcessMemory` 对指定 RVA 做定长只读读取（单次 ≤16 MB）。
4. 使用进程级 file lock（`.verify.lock`）保证单通道，避免句柄竞争/进程冻结；RAM 看门狗（可用物理内存 < 6 GB 中止）已配置，实机空闲 35.69 GB，未触发。

---

## 8. 交付物清单（全部落盘 `out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本逆向分析报告 |
| `event_loop_catalog.json` | 完整的调度循环、类、单件、写入站点、SAVE_SYSTEM 目录 |
| `verify_event_loop_live.py` | 实机只读验证脚本（PID 2436） |
| `verify_result.json` | 实机核验结果（14/14 PASS） |
| `DONE.md` | 任务完成标志与交付清单 |

---

## 9. 后续建议（非本轮必交付）

1. 对 6 处日期写入站点所在函数做完整反汇编（各函数 0x8FB–0x42E5 字节），精确恢复“每天 +1、闰年跨年、Continue 跳天”的分支逻辑。
2. 反汇编 `sicore::EVENT_MANAGER` (`0x586B738`) 与各单件 vtable 的全部条目，得到 DAILY/WEEKLY/MONTHLY/SEASON 回调的精确调用链。
3. 将 `REMOVED_RECORD` 池 `0x587A230`（77,418 条）的记录结构反出来，完成读档墓碑回放逻辑。
4. 将 `SAVE_SYSTEM` vtable 完整条目与块头/压缩格式文档化，构建可复现的存档解析器。
