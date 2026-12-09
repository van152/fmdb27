# Track T33-02: 跨 30 天每日快照差分（训练成长、传帮带速率、伤病恢复与 AI 转会状态机）

## 目标
使用只读快照工具（`t25_live_broker.py`）先保存基准日 `T0` 的全库关键球员/俱乐部/伤病/转会池快照，然后通过 CUA 在 `fm.exe` 中推进 30 天（例如使用 Go on Holiday 度假 30 天，不覆盖保存原存档），在 `T+7`、`T+15`、`T+30`（或每日）抓取只读快照做差分：
1. **训练属性与 CA 浮点累加实测**：统计 30 天内 `PLAYER_PROGRESS_OBSERVATION`、球员属性变化与 CA 增量，验证训练成长公式与年龄段成长速度。
2. **传帮带（Mentoring）实测**：跟踪被指导年轻球员的 8 项隐藏性格（`player+0x2F8`）、Determination 与 PPM（`player+0x348`）变化速率。
3. **体能/长期疲劳/伤病恢复实测**：验证 `jadedness (0x25A)`、`condition (0x25C)` 与伤病剩余天数的每日真实衰减。
4. **AI 转会报价与挂牌动态**：统计 30 天内 `TRANSFER_MANAGER` 报价/租借/身价变化的真实分布。

## 必须产出的文件（写入 `<fm27game>\tracks\t33_multi_day_training_mentoring_transfer_diff\out\`）
1. `REPORT.md`
2. `multi_day_diff_catalog.json`
3. `verify_multi_day_diff.py`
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
