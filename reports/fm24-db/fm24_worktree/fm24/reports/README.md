# 报告与证据目录

**[当前状态](../docs/STATUS.md)** 是当前能力和实测反馈来源；本目录保留各阶段证据，不以历史“PASS / 完整解析”标题代替现状。

| 主题 | 主要位置 |
|---|---|
| 字段字典与枚举 | `editor_schema/`；真源 `editor_schema/master.json` |
| XML 全字段 dump | `editor_data/`；解析大数据只留盘 |
| FMF / DBC 格式、解码样本 | `editor_fmf/`；`decrypted/` 是只读成员原件 |
| XML 生成、静态检查与写回研究 | `editor_gen/`；不等于生成器可靠性证明 |
| 当前国际邀请 XML 候选 | [editor_gen/invitation_v2/README.md](editor_gen/invitation_v2/README.md) |
| 官方预设 | `editor_presets/`、`rule_templates/` |
| 基础数据库表与字段 | `dbdat_decode/`；负结果和未解字段同样要保留 |
| 存档格式与写回研究 | `save_decode/`、`strongai_save/` |
| 引擎规则分析 | `strongai_rules/` |
| 静态反编译伪代码 | [reverse_engineering/README.md](reverse_engineering/README.md) |
| 质量检查、证据来源、历史调度 | `qa/` |

完整专题链接见[文档索引](../docs/INDEX.md)。根目录的总报告和一些机器索引有脚本引用，本轮不为外观整齐随意移动。

## 不要再把临时输出堆在这里

查询 dump、一次性 parse/diff/validate 批次和试验生成件统一去 `../scratch/<任务>/`。历史 `tmp_*` 已按[搬迁清单](../docs/maintenance/cleanup_20261117.moves.json)归档。

有些现有 CLI 限定输出只能在自己的 `reports/` 子树，它们保持原行为；不要直接搬走运行时依赖，也不要用全局忽略所有 JSON 的方式整理仓库。
