# T36 状态更新

已完成本轮直接 RTTI 搜索、vtable 解析和定点反汇编，并更新报告、证据 JSON、参考接口和验证脚本。

本轮新增确认：四种 OI advice RTTI 类及对应 vtable；所检查的特化函数是建议对象分配/复制路径。assistant OI tactic-change / opponent-specific tactic-change 相关函数为事件字段序列化路径。它们都没有给出比赛引擎乘数。`AI_MANAGER`/`MATCH_PLAN`/`COUNTER` 搜索也没有定位到 AI 反制决策实现。

**目标未完成：** 比赛引擎 OI consumer、OI/PI/TI 精确公式、犯规/牌/空间代价、AI 赛前决策链和实机对照验证仍未闭合。`verify_result.json` 的 `all_pass` 保持 `false`，不声称 1:1 还原或 AI 反制结论。