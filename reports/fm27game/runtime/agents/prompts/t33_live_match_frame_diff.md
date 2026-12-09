# Track T33-01: 动态实机比赛多帧差分（临场换人阈值、体能/士气逐分钟曲线与场边喊话实测）

## 目标
通过 CUA 操作 `fm.exe` 推进到一场正式比赛并进入比赛进程（或开一场友谊赛/下一轮联赛），在比赛进行中每隔数秒/每 5 分钟用只读内存通道录制球队与场上 22 名球员的实时状态快照，彻底闭合静态反汇编无法独自确定的动态逻辑：
1. **AI 临场换人精确阈值**：记录 AI 主帅（及本方/对方）每次换人发生时的比赛分钟、比分、被换下球员的 `condition (0x25C)`、评分、黄牌状态、伤病标记，归纳并对照反汇编确认精确触发条件。
2. **场上体能与士气逐分钟曲线**：记录 0'→45'→半场恢复→90' 的实时 `condition`、`match_sharpness`、`jadedness`、`morale` 变化曲线，验证不同位置/跑动强度与半场休息恢复比例。
3. **场边喊话（Touchline Shouts）实测**：在比赛中触发不同场边喊话，对比喊话前后球员士气/状态数值变化及持续分钟数，与 `t27_touchline_shouts_0x58dbf50_decomp` 的静态表交叉验证。

## 必须产出的文件（写入 `<fm27game>\tracks\t33_live_match_frame_diff\out\`）
1. `REPORT.md`
2. `live_match_diff_catalog.json`
3. `verify_live_match_diff.py`
4. `verify_result.json`
5. `DONE.md`

## 环境与 CUA 动态实机实验室说明
- 项目根目录：`<fm27game>`
- 已有 T25–T29 总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`
- 实机进程：`fm.exe`（启动前请先检查当前 PID，或通过 `t25_live_broker.py` 自动发现 `fm.exe`）
- 你可以**通过 CUA / 截屏 / 桌面窗口交互操作运行中的 `fm.exe`**（例如推进日期、度假、进入比赛、查看画面），并在关键时间点用 `t25_live_broker.py`（严格只读内存）抓取前后对比快照做差分分析！
- **安全红线**：严禁调试器/断点/写内存/全进程 dump；**如需推进存档日期，请先在游戏内另存或确保不覆盖用户重要存档（或仅前进而不保存覆盖原存档）**；所有内存读取仅限只读通道。
- **只做游戏原始逻辑解析**，不做数据层格式研究，不做应用层 UI 封装。
- **统一验证结果 schema**：`verify_result.json` 顶层必须包含 `"all_pass": true/false`、`"checks": [...]`、`"summary": {"total": N, "passed": P, "failed": F}`。
