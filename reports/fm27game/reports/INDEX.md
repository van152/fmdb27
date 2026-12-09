# 报告索引

本页是 FM27 游戏研究项目级报告入口。文档快照为 2026-12-05；没有重新运行游戏、动态工具或各轨道验证器。

## 按阶段进入

| 阶段 / 范围 | 入口 | 使用说明 |
|---|---|---|
| T01–T21：格式、数据库、Unity/IL2CPP 与早期静态研究 | [FM27 游戏总报告](FM27_GAME_MASTER_REPORT.md) · [轨道索引](../tracks/README.md) | 早期轨道索引的范围到 T01–T21 为止。 |
| T25–T29：早期原始游戏逻辑研究 | [T25–T29 总报告](T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md) | 已被更大的 T25–T36 总报告补充，不应单独代表当前总状态。 |
| T25–T36：87 条逻辑研究轨道 | [完整总报告](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md) · [统一回归审计 JSON](T25_T36_UNIFIED_REGRESSION_AUDIT.json) | 审计记录生成于 2026-12-04 15:09；报告记载 74/87 `verify_pass=true`、13/87 fail-closed。指标是留存记录，不是本次复跑结果。 |
| T37：后续 14 条闭合/回归轨道 | [T37 主题索引](PROJECT_GUIDE.md#t37-新增轨道) | 14 条均有 `REPORT.md`、`DONE.md`、`verify_result.json`；当前没有覆盖 T37 的统一总审计。 |
| T38：动态工具授权与用法 | [授权书](../runtime/t38/AUTHORIZATION.md) · [工具指南](../runtime/t38/README.md) | 2026-12-04 16:50 的授权书优先于更早的只读限制；授权状态不等于实际运行状态。 |

## 按主题查找

- **数据格式、Unity 资产、数据库与早期静态分析**：[T01–T21 总报告](FM27_GAME_MASTER_REPORT.md)、[轨道索引](../tracks/README.md)
- **球员、训练、比赛、战术、经济、世界生成等原始逻辑**：[T25–T36 总报告](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md)、[T25–T29 主题索引](PROJECT_GUIDE.md#t25t29-按主题查找报告)、[T37 新增轨道](PROJECT_GUIDE.md#t37-新增轨道)
- **样本身份、版本和证据边界**：[T21 PE 来源与版本说明](T21_PE_PROVENANCE.md)
- **动态运行时操作边界**：[T38 授权书](../runtime/t38/AUTHORIZATION.md)
- **仓库大小和中间产物**：[维护盘点](HOUSEKEEPING.md)（历史范围有限，阅读前确认其盘点范围）
- **阶段性交接/现场笔记**：[历史交接](../HANDOFF_T25_T26.md)、[数据笔记](../runtime/NOTES_DATA.md)、[FM 版本笔记](../runtime/NOTES_FM.md)、[编排笔记](../runtime/NOTES_ORCH.md)；这些记录有时间边界。

## reports/ 根目录文件

| 文件 | 用途 |
|---|---|
| [FM27_GAME_MASTER_REPORT.md](FM27_GAME_MASTER_REPORT.md) | T01–T21 研究汇总。 |
| [T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md](T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md) | T25–T29 阶段性汇总；由 T25–T36 完整报告扩展。 |
| [T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md) | T25–T36 全量 87 轨逻辑研究汇总。 |
| [T25_T36_UNIFIED_REGRESSION_AUDIT.json](T25_T36_UNIFIED_REGRESSION_AUDIT.json) | 上述 87 轨的机器可读文件/验证状态快照。 |
| [T21_PE_PROVENANCE.md](T21_PE_PROVENANCE.md) | 样本身份、版本差异和证据范围。 |
| [HOUSEKEEPING.md](HOUSEKEEPING.md) | 早期范围的清理/体积盘点；不是当前全仓大小清单。 |
| [PROJECT_GUIDE.md](PROJECT_GUIDE.md) | 项目总导航和 T25+ 轨道索引。 |

## 状态解释

T25–T36 报告及 JSON 反映其生成时的审计；T37 结果仍分散在各轨道目录。`DONE.md`、验证 JSON、日志与回归报告都要结合原始报告的输入版本、验收条件和边界阅读。研究覆盖广并不表示所有公式都已闭合；不要把静态证据、离线实现或 `verify_pass=true` 外推成对未覆盖运行时分支的证明。
