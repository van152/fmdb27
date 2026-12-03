# W3-01 · FM27 编号表回写及外键审计

## 验收

| 命令（`py -V:3.12 -B`） | 退出码 | 实测 |
|---|---:|---|
| `scripts/w3_01_table_roundtrip.py --build` | 0 | 79/79 位精确表；9 表 15 个实改用例；152.28 s |
| `scripts/w3_01_table_roundtrip.py --selftest` | 0 | 重跑两阶段，验证负例并与 build JSON 逐项对照；169.31 s |
| `scripts/w3_01_fk_graph.py --build` | 0 | 79 表、44 条直接边、20 对同 ID 表；32.76 s |
| `scripts/w3_01_fk_graph.py --selftest` | 0 | 重跑全审计、验证负例及 build JSON；31.36 s |

## L1 · 回写

59 个 server + 20 个 client 编号成员全部重编码，覆盖 **3,301,147 行**。每个解压 payload 的原始和重编码 SHA-256 相同，另做完整字节比较，**79/79 `diff == 0`**。未以原始行 blob 代替编码：固定字段使用 W2 `struct` 布局，变长字段按文法路径重放控制字段、分支和向量，字符串由 UTF-8 `surrogateescape` 值重新计算字节长度，未拆分字段按已确定宽度编码。`decode_table` 返回 `(header, rows, footer)`；行流耗尽时完成边界校验。`encode_table(arch, tid, header, rows, footer)` 不依赖行记录中的旧偏移；调用者改变向量元素或分支时须同步维护计数、选择器及路径字段。未覆盖分支拒绝。范围是解压后的编号成员，不重打包 FMF。

## L3 · 实改后机器码回读

`editor.exe` SHA-256：`20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`。使用 W1 的真实工厂 `0x1406fcab0` 与 `slot[17]`，Unicorn 运行时依旧使用 W1 的流、字符串读辅助函数、分配及运行时桩；不是无桩完整运行。每例重新编码整张表，核对编辑行之外字节不变；以完整修改后 payload 回读指定行，独立检查连续读取、精确结束位置、对象 identity 和每个修改值的回读内存。精确调用点、对象偏移、编辑前后值与新 SHA-256 见 `table_roundtrip_79of79.json`。

| 表 | 编辑 | `slot[17]` VA |
|---|---|---|
| `server/3` CLUB | 整数 + 字符串改短/改长 | `0x1408c9f00` |
| `server/9` NTC | 整数 + 字符串改短/改长 | `0x140ad46f0` |
| `server/10` NATION | 整数 + 字符串改短/改长 | `0x140abd160` |
| `server/24` TEAM | 整数 + 字符串改短/改长 | `0x140a999b0` |
| `server/25` COMP | 整数；原盘未触发名称分支，另改选择器激活并写入两条新字符串 | `0x140811a00` |
| `server/71` PAST | 行 299，计算并回读非空嵌套转会/租借路径；无字符串字段，修改整数 | `0x140fae700` |
| `server/2` CITY | 定长整数 | `0x140eebdc0` |
| `server/21` STADIUM | 定长整数 | `0x140ec4910` |
| `client/3` CLUB | 整数 + 字符串改短/改长 | `0x1408c9f00` |

L4 = 0：未启动、附加游戏或编辑器，未写入原盘。

## 外键图谱

`fk_graph_79tables.json` 包含 79 表的 UID/dbid 集合摘要和 UID 跨域交集计数；另以 `basic_people_db.dat` 的 701,095 条记录提供 PERSON 目标域。扫描 858 个路径（含控制字和分开的 u64 候选半字），共 25,854,778 个出现值。不对未拆分字段作滑窗扫描；两个 u64 半字逐值相同时保留列证据，但只统计一条边。

- **44 条直接边**：23 条有机器码、跨版本字段绑定、关系联接或投影一致性佐证；21 条为统计推断。稠密 UID 区间、低特异性关系及冲突目标不升格；仅视 `0xffffffff` 为通用空值。结论不等同于全部未知字段获得语义。
- 核心关系：CLUB → CITY/NATION/STADIUM；COMP → NATION/CONTINENT；TEAM（flag 10）→ CLUB，TEAM（flag 11）→ NTC → NATION；NTC → NATION；STADIUM → CITY；PAST_TRANSFER → CLUB/PERSON。联接的独立统计见 `relationship_checks`。例如，502 个 NTC 对应 251 个国家，每国恰好两个容器；PAST 转会相邻、同人且非空的去向与来源有 188,197/220,916 次相同。
- **原盘超界引用**：`server/71` 的来源俱乐部出现 34 次、去向俱乐部出现 382 次超出 CLUB ordinal 域，例如 `100432`，而有效范围是 `0..100431`。这 416 次按字段出现计，不是不同记录数，也不推断真机如何处理。另有 127 次统计边未命中，单列为候选，不作为已证实业务悬空数。JSON 保留各未命中值及其完整频数。
- **20/20 对**同 ID 表的 server/client UID 集合一致，且 ordinal → UID 的顺序映射也全部一致。每对保留交集、差集计数及摘要。
