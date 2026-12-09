# T32-06 交付状态

已写入本目录：

- `REPORT.md`：技术报告，记录静态与实机只读证据、公式、常量、调用关系及限制。
- `var_offside_stoppage_catalog.json`：结构化 RVA、字段、规则、公式及未闭合项。
- `reimpl_var_offside_stoppage.py`：仅实现已恢复的公式片段；不声称 1:1 全引擎。
- `verify_var_offside_live.py`：可重复运行的静态锚点与只读 live 验证。
- `verify_result.json`：本次实机只读验证结果，含 `all_pass`、`checks`、`summary.total/passed/failed`。

验证由 `python tracks/t32_var_offside_stoppage_time/out/verify_var_offside_live.py` 执行。当前运行结果 `all_pass=false`：24 项检查通过，4 项因为证据边界未闭合而失败。该失败是有意的 fail-closed：VAR 核心触发/改判逻辑、越位几何和容差、点球判罚概率、四个累加器 increment 的事件语义尚未还原。**不能将本交付称为 VAR/越位/点球机制的完整 1:1 复现或核心判罚公式已解。**

已验证范围包括：规则字段注册和 VAR 规则选择器、`daylight_offside_rule` 读取、比赛 builder 的规则装配、MATCH_STATS 若干字段公式、`match+0x154EC` 累加器直接写入点，以及 PID 29412 上的只读 broker 读取。未找到可用 active match 对象及其实时规则值。
