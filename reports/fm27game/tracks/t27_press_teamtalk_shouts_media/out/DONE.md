# DONE: t27_press_teamtalk_shouts_media (Track T27-08)

状态：**全部 5 个交付物已落盘，实机只读验证通过（21/21 PASS）**。

## 交付文件（全部在 `tracks/t27_press_teamtalk_shouts_media/out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 原始逻辑逆向报告：单件/虚表、训话与喊话调度、士气调节主函数、新闻发布会与媒体关系、对象池、字符串表、证据一览表、安全红线遵守 |
| `teamtalk_media_catalog.json` | 机读目录：6 个全局单件（RVA/指针/虚表/虚函数）、关键函数入口、浮点/常量表、10 个媒体/新闻发布会对象池（带实机 used/total/slot）、RTTI 类列表、字符串表证据 |
| `verify_teamtalk_media_live.py` | 只读实机验证脚本（走 `t25_live_broker.py`，严禁写内存/调试器/断点） |
| `verify_result.json` | 实机核验结果：overall PASS，21/21 检查通过 |
| `DONE.md` | 本文件 |

## 核心逆向成果（均有反汇编指令 + 实机只读交叉证据）

**全局单件（6 个，实机指针 + 虚表均匹配 static RTTI）：**
- `INTERACTION_MANAGER`：global `0x586BE58` → ptr `0xB0D27E6400`，vtable `0x4E6D2F0`
- `MORALE_MANAGER`：global `0x587C6D8` → ptr `0xB0D27A5700`，vtable `0x4F6CBB8`
- `TEAM_TALK_MANAGER`：global `0x587C608` → ptr `0xB0D27A4F40`，vtable `0x4FA5B28`
- `PRESS_CONFERENCE_MANAGER`：global `0x586FE10` → ptr `0xAFD2892320`，vtable `0x4F97560`
- `MEDIA_MANAGER`：global `0x586ED50` → ptr `0xAFD2D98280`，vtable `0x4F3F2A0`
- `simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA`：global `0x58DBF50` → ptr `0xB0D2423E30`，vtable `0x50E1720`，对象 0x398 字节，ctor `0x3ADF650`

**关键函数入口（RVA）：**
- `0x2B58450` TEAM_TALK_MANAGER：按日期窗口筛选喊话/训话条目；PRNG 乘数 `0x5C29`、模 10==5 约 10% 分支；结构标记 `0x4754494d`（"GMT "）
- `0x2511CF0` MORALE_MANAGER（0x851F 字节）：球员士气/专注度/压力/肢体语言反应主计算；浮点常量 100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2（实机全部核验）；日期衍生 PRNG `0x5556`；逐球员调用 `0x01254810`
- `0x2956500` PRESS_CONFERENCE_MANAGER：发布会时间衰减（打包日期日历常量 `0x6DB/0x11/0x64/0x89/0x147B`）
- `0x2131CC0` MEDIA_MANAGER：媒体关系分（字段 `+0xB0` 有符号、`+0xA8`）与发布会回答关系增量

**实机全局只读核验：**
- 当前日期 `0x58268E0` = `0x07EB0131` = 2027-d305
- 使能标志 `0x58791CF` = 1、`0x5879199` = 0
- 映射 DLL 中浮点常量 @ `0x4C58A78/0x4DFEE88/0x4DFA0A0/0x4C58C00/0x4DFD030/0x4DFD010/0x4DFD078` 均与静态反汇编一致
- 媒体/新闻发布会对象池（JOURNALIST、MEDIA_SOURCE、PRESS_CONFERENCE_QUESTION/ANSWERED_QUESTION、INTERACTION_COMMENT 等）used/total/slot 与 `active_pools_enriched.json` 一致

**调制因素（结构已确认，系数位于函数体内待进一步指令级还原，未编造）：**
- 球员属性：Pressure、Temperament、Professionalism、Ambition
- 主帅属性：Motivating、声望/Prestige
- 受影响：士气、专注度、压力、肢体语言（BODY_LANGUAGE / TONE）

**安全红线：** 未附加调试器、未下断点、未挂起线程、未写 fm.exe 内存、未全量 dump；实机全部通过只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` 单通道文件锁完成。

## 验证通过率
`verify_result.json`：overall `PASS`，21 项检查全部通过（6 单件 + 日期 + 2 标志 + 7 浮点常量 + 5 对象池），PID 2436，基址 `0x7FF9BBE50000`。

## 后续建议
对 `0x2511CF0`（士气主函数）与 `0x2131CC0`（媒体关系）内部全部标量/浮点运算逐条还原，可补充各属性精确加权系数；并可按 vtable `0x4C90058` / `0x4C5E648` 只读导出 `PRESS_CONFERENCE_ANSWERED_QUESTION` / `INTERACTION_COMMENT` 样本以完善 tone-ID 与喊话选项效果表。
