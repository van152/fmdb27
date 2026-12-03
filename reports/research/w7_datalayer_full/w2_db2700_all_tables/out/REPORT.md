# FM27 v27.0.1 — 2700_fm 全库全表语义汇总

- 范围：13 个 `.dat` 档案；FM27 DB version 4000。
- 字典：`fm27_db2700_all_tables_dictionary.json`；包含 79 个编号表完整字段条目、FK 图、闭合元数据、附加成员及 summary 结构。
- 编号表：79 个表实例；warehouse 中行数合计 3,301,147（双侧重复计算，不能视为唯一行数）。
- 词典字段统计：XML named 10,708 / 总字段槽 12,930；其余字段仍按原词典状态标注，不能将未定名项推断为语义闭合。
- FK：直接收录 W3-01 `fk_graph_79tables.json` 完整审计，含边、命中/悬空值及置信级别；特殊历史表对照见 warehouse `fk_audit.json`。
- `summary.dat`：32 bodies；W2-05 已报告完整重组 SHA-256 恒等、diff=0；5,235,575 B opaque/held 原样保留。
- 语言档：lang_db + lang_db_general 合计 800 成员，逐成员与整档重建 diff=0；25 语种 × 16 类型。
- 历史档：W1-04 已闭合 pl/non-pl index/id/dt；closure diff=0。
- `server/client` extra：已保留 6 个 simple_vars/table_extra_3/table_extra_9 的原始 payload 指纹；解释以既有 W2/W3 L3 输出为准。
- 版本差异：本次目标固定为 2700_fm；历史文件级差分未直接执行逐版本散列比较。已验证的版本/布局结论见历史闭合证据（特别是 CLUB 语言表布局、FM27 语言数与历史壳）。不宣称 2300–2600 全成员逐表零差分。
- 证据边界：L4=0；外部游戏/editor/FM24/早期库均只读，未启动进程。

## 重要语义闸门

CLUB(3)、NTC(9)、NATION(10)、STADIUM(21)、TEAM(24)、COMP(25) 的已定名字段直接沿用 `reports/fm27_field_dictionary.json` 与 W6 静态证据；剩余 `held`/internal 字段不做猜测。`server_extra` / `client_extra` 与 `summary.dat` 中无充分证据部分继续标 unknown/held。

## 复现

`py -V:3.12 -B scripts/w7_db2700_all_tables.py --selftest`
`py -V:3.12 -B scripts/w7_db2700_all_tables.py --build`
