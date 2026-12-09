# 国际邀请 XML 候选 v2

## 文件

- `世界0.3.6-invitation-v2.xml`：工作区候选，只留盘。
- `xml-audit.json`：原 XML 与候选 SHA-256、完整两处变更和静态校验结果。
- `validation/`、`diff/`：静态校验与规则 diff 批次，只留盘；规则 diff 不覆盖所有 db_changes，因此另做了全 XML 逐节点核对。

用户要求的 XML 已复制到原 `editor data` 目录，名称为 `世界0.3.6-国际邀请修复-v2.xml`。本次仓库整理不再读写该目录，没有使用 FMF 生成器。

## 变更及其边界

赛事 DBID `23359921` / UID `100330096755503537`：

| 字段 | 原值 | 候选 |
|---|---|---|
| 数据库类型 `dbty` | 13（Friendly） | 4（Domestic Cup） |
| 高级规则 `type` | `friendly_comp` | `cup` |

其他节点属性与结构不变，参赛队、层级、赛程不变。此修改改变友谊赛事分类，不能宣称只是无语义影响的显示修正。静态校验 0 error / 124 warning，并非游戏规则完整验收。

用户最新报告赛事已在游戏出现，但使用的是此版还是更早版本尚待确认。**不据此证明唯一根因或 FMF 生成器可靠**。持续状态见 [docs/STATUS.md](../../../docs/STATUS.md#国际邀请赛事反馈)。

旧生成候选已归档到 `scratch/invitation_20261117/legacy_fix/`，不作为推荐交付。
