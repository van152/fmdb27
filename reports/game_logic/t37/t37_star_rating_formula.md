# T37-05：星级评定与球探误差公式还原

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 状态：未闭环（fail-closed）

本阶段先复用 T31/T26 已有证据，不把既有的 UI/widget、球探类结构或星级筛选器误报为评分公式。当前没有经证实的 CA/PA→星级映射、联赛/球队相对声望尺度、球探知识度误差分布，也没有满足要求的带真实 CA/PA 与球探星级标签的实机样本集。因此本轨道**不声称完成公式还原、不声称实机回测**；`verify_result.json` 明确 `all_pass=false`。

## 已有可复核事实（前序轨道）

- `tracks/t31_il2cpp_star_rating_and_scouting_error/out/REPORT.md`：正确识别 `FM.UI.FMStarRatingSettings` TypeDef 2273 / token `0x020008E1`；widget 相关映射包括 `TryDisplayWidget` RVA `0x98B9D0`、`ComputeLayout` RVA `0x98B9E7`、`GetFullAndHalfValues` RVA `0x98B9F0`。该方法映射相邻/重叠，窗口反汇编不是完整独立函数边界。
- widget 路径在 `0x98B9F6` 一带读取 `+0x308/+0x30C` 显示状态，基于奇偶性校正后执行有符号除 2；`0x98BF90` 之后有 10 档布局边界处理。证据仅支持 UI 布局/半步处理，不表示 CA 或 PA 阈值。
- `tracks/t26_scouting_stars_reputation/out/REPORT.md`：球员 CA/PA 字段偏移为 `+0x264/+0x266`，球员声望字段 `+0x25E/+0x260/+0x262`，球队声望 `+0xA8`；球探 JPA/JPP 为 staff `+0x2C/+0x2D`。这些是字段锚点，不是映射/误差算法。
- T26 已定位若干声望过滤器和 CA 派生候选，但报告判定其不是星级生成路径。`NON_PLAYER_STAR_RATING_FILTER_RULE` 的比较函数与 `PLAYER_RECOMMENDATION_FILTER_RULE` 也不能证明星级计算。
- T31 名称搜索和 USYM census 未闭合目标逻辑。托管 widget/settings 的存在不证明评分在托管层；T26 原生候选也未找到确切映射。

## 本轮交付与限制

`reimpl_star_rating_formula.py` 仅实现可由既有汇编证据支持的有符号除 2 基元；CA 星、PA 星和球探估值 API 会抛出 `FormulaNotResolved`。没有用示意公式填充缺口。

未执行实时 broker 读取，原因是当前已有报告/产物里没有可供本轮直接计算的逐球员星级标签、球探知识度/误差原始配对记录；仅凭 CA/PA 和声望分布不能求 MAE、最大误差或命中率。不能把现有 1,500 球员字段统计称为星级回测，也不能将池 used/capacity 当球探知识百分比。

## 要闭环所缺证据

1. 在只读安全约束下确认星级实际消费函数及调用链（至少 3 层），获取分段阈值/查表常量，包含 league/team reputation 相对尺度和青年/非青年分支。
2. 追踪报告生成及 knowledge/JPA/JPP 输入到输出的随机误差路径，确认分布、截断、知识收敛/缺失值分支。
3. 通过允许的实机只读接口采集球员身份关联的 CA/PA、报告星级（含半星/不确定星）、联赛/球队声望以及球探属性/知识度。没有可观测标签时不能声称 5,000 样本回测。
4. 用实机原始观测核验实现，汇报 MAE、最大绝对误差、命中率及样本数；当前这些指标均为 `null`，样本数为 0。

## 结论

**公式未闭环。** 当前仅能准确复述数据字段、UI 布局行为与前序候选边界。CA/PA 星级映射、相对声望缩放、球探知识度与误差公式，以及要求的实机误差指标均未获得证据支持。
