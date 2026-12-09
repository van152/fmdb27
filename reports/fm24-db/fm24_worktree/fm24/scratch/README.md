# 临时实验与归档输出

新临时工作写入 `scratch/<任务名>/`，不再散落在仓库根目录或 `reports/`。此目录数据默认只留盘，不提交 Git；结论与小型索引请写到对应 `reports/<领域>/`。

## invitation_20261117/

- `diagnostics/`：原 `reports/tmp_*`、查询/解析/比较/校验批次以及两个预设 ID provider。
- `fmf_diagnostics/`：原 `reports/editor_fmf/tmp_*` 的二进制探针输出。
- `legacy_fix/`：上一轮国际邀请/超级杯修复的 XML、生成 FMF、成员与回环报告。保留供分析，**生成 FMF 不作为可靠交付**。

这些文件没有删除或重编码。旧路径、新路径与 SHA-256 见 [搬迁清单](../docs/maintenance/cleanup_20261117.moves.json)。JSON 内记载的原始路径不伪造改写。

最新 XML 候选仍在 [reports/editor_gen/invitation_v2/](../reports/editor_gen/invitation_v2/README.md)，不要从这里挑一个旧 FMF 当最新版。
