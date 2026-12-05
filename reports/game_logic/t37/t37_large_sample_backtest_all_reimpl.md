# T37-13 — 全部 reimpl 模块大样本实机回测

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 执行结论（fail-closed）

已从 T31–T36 整理并复制 **33 个**既有 `reimpl_*.py` 到本目录；模块清单见 `BACKTEST_MATRIX.json`。没有编造实机样本或误差指标：本轮只读采集尝试由 `scripts/t25_live_broker.py snapshot --out tracks/t37_large_sample_backtest_all_reimpl/out/live_snapshot --players 5000 --clubs 5000` 发起，但 broker 返回 **`fm.exe is not running`**。因此当前无可用实机样本，33 项 MAE、最大误差及命中率均为 `null`，均未完成所要求的 >=5000 样本（或全量）回测。

不能据此修正 reimpl，也不能宣称任何模块经 T37 误差复测合格。矩阵中的 grade 仅是既有报告的暂定分级提示，不代表本轨道验证通过；回测状态对所有模块均标记为 `BLOCKED_NO_RUNNING_GAME`。先前轨道的 verify 结果仅作来源元数据，不能等同本次实机对照。

## 样本与指标

| 指标 | 本轮结果 |
|---|---|
| 收集的 reimpl | 33 |
| 当前实机可用 | 0（`fm.exe` 未运行）|
| 达到 5000 样本 | 0/33 |
| 本轮 MAE / 最大误差 / 命中率 | 未测量（null）|
| 本轮已修复并复测 | 0 |

安全边界：仅尝试 broker 的只读 snapshot；没有调试器、断点、内存写入、全进程 dump，也未触碰用户存档。

## 恢复步骤

在目标游戏进程运行并由 broker 可发现后，重试该只读 snapshot；随后必须针对每个模块辨识可比较的只读原始字段，按 >=5000 或可用全量样本计算误差，离群点复查后再更新矩阵与分级。不可直接将历史离线单元测试或静态推断填成 MAE/命中率。
