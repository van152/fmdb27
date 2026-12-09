# Track T33-03: 跨赛季交替快照差分（青训日生成、声望重算、财务年结/FFP 与高龄衰退实测）

## 目标
先保存当前日期基准快照，再通过 CUA 在 `fm.exe` 中度假跨越青训日与赛季交替（例如推进至次年 7 月 10 日，注意不要覆盖用户的原始存档文件），抓取赛季交替前后的只读快照做全库差分：
1. **青训日（Youth Intake）实测**：定位新生成的全部 15–16 岁随机人，核对 PA 分布、CA 分布、属性模板分布，与 `t28_newgen_template_560_and_dynamic_rep` 的 560 模板实证比对。
2. **高龄衰退实测**：统计 30–38 岁球员跨季身体/技术/精神属性及 CA 实际下降幅度，核验 `0x0166BF10` 衰退模型。
3. **声望与 UEFA 系数滚动**：对比跨季前后球员/俱乐部/联赛声望与 `UEFA_TEAM_COEFFICIENT` 滚动变化。
4. **财务年结与预算分配**：对比跨季前后俱乐部余额、新赛季转会/薪资预算与赞助结算，核验 `0x1475350` 预算公式。

## 必须产出的文件（写入 `<fm27game>\tracks\t33_season_rollover_youth_finance_diff\out\`）
1. `REPORT.md`
2. `season_rollover_diff_catalog.json`
3. `verify_season_rollover_diff.py`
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
