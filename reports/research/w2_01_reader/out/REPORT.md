# W2-01 · FM27 编号表 Python reader

## 验收结果

针对 FM27 `2700_fm`、payload 版本 `0x0fa0`、归档上下文 `0x0ea9/9`：**79/79 张表（server 59 + client 20）、3,301,147 行全量通过**。每张表均从 13B header 开始，逐行检查 flag、ordinal 和 `uid == dbid`，并从实际解析游标读取 9B footer：`rows_decoded == rows_declared`、`footer_closed == true`、`diff == 0`。其中 47 张定长、28 张变长、4 张空表。Footer 的前五字节匹配 `00 00 00 00 01`，最后一个 `u32` 原样记录、不推断语义。

| 验收项 | 结果 |
|---|---|
| `--verify-all` | 退出 0；8.042 s（含读取、解压、SHA-256 与逐行验收） |
| `--selftest` | 退出 0；重新全量验收，并核对 W1 归档哈希、RTTI 和 13,820 条机器码轨迹，破坏性内存样例均按预期拒绝 |
| `--list` | 列出 79 个成员 |
| `--dump server 3 --limit 1` | 输出可用 JSON 行 |
| API `decode_fields=True` 全库迭代 | 独立跑完 3,301,147 行，68.435 s（含所有字段字典物化，不缓存行） |

单表验收：`server/3` 100,432 行 / 0.547 s；`server/24` 100,930 行 / 0.225 s；`server/49` 1,038,650 行 / 1.515 s；`server/71` 581,205 行 / 4.030 s。逐表结果、payload SHA-256、读器精确 VA、实际结束游标与 footer 在 `reader_79of79_closure.json`。

## 解析与证据

- **L1**：固定表的 W1 wire 宽度经 RTTI 核对后编译为 `struct.Struct` 布局，`iter_unpack` 遍历每一行；不只验证长度方程。变长表将字符串长度、向量元素计数、版本限定的 tag 和分支编译为 Python 游标函数。合并定宽读取和定宽向量的步长，不从 identity 反推边界、不扫标记、不跳过失败行。独立的字段解码路径可按需返回所有列的值。
- **L2**：参考 FM24 `t112_fm24_reader.py` / `t133_fm24_reader_v2.py` 的归档、行程序与结构组织；FM27 的大小、门控和分支以当前版本的 C 和 W1 为准，而非沿用 FM24 结构。
- **L3**：`editor.exe` SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`。工厂 `0x1406fcab0`，归档调用 `0x1406e5374`；W1 RTTI 与 trace 联合确定读器。变长表实现及子函数 VA 见 `scripts/w2_01_grammar.py` 和逐表 JSON。开发取证用工作副本反编译，未打开原始只读 IDA 库。
- **L3 补证**：`client/3` 在行 70,170 命中 flag 12，`0x140f8b760` 包装 `0x1408c9f00` 前仅消费一个 `u32`；单行 Oracle 从已按行文法计算出的 `5746761` 开始，到 `5746815`。`server/71` 行 299 的 `0x141529f20` 嵌套向量，单行 Oracle 从 `33521` 走到 `33878`；首计数之后的分隔字节属于其后各元素的读取/flush，不是额外的表级长度。
- **`server/29` 特例**：沿用 W1 的 slot-19 `0x140f74f30` 布局（而非其未闭合的 slot-17 尝试）。三次 4B 尾读 `0x140f74f99`、`0x140f74fb8`、`0x140f74fef` 虽在 trace 中不是一次 12B object read，但其物理顺序和 11,796 行 identity 全部通过独立校验。
- **L4 = 0**：未启动游戏或编辑器，不把静态分析或 Unicorn 单行 Oracle 当真机验收。

## API 与范围

运行库为 `scripts/w2_01_fm27_reader.py`、`scripts/w2_01_grammar.py`、`scripts/w2_01_layouts.py` 和 `fm27_config`，仅依赖 Python 标准库及 `zstandard`。`w2_01_build_layouts.py` 用 W1 证据生成紧凑布局；普通运行不加载大型轨迹。`--selftest` 额外使用 W1 JSON（仍不依赖 Unicorn 或 IDA）。

`FM27Archive(arch)` 可复用；`iter_rows(arch, tid, decode_fields=True)` 接受归档名或实例，耗尽迭代器才验证 footer。行记录含 `offset`、`end_offset`、`flag`、`ordinal`、`dbid`、`uid` 和可选 `fields`。可用 `FM27Archive(arch, field_names={(arch, tid, row0_off): name})` 叠加 4CC 名称；未映射字段保留 `col_<off>`，未拆分的 wire 字节组返回十六进制。变长字段按文法路径将第零行绑定传播给后续同形字段，而不是将变化后的字节偏移误当作原字段。

本结果限定于上述 FM27 档案，不声称覆盖任意修改过的输入。对本档案未触发且未实现的分支（例如 `CLUB_FINANCE` subtype 1、COMP history / points deductions、NTC 若干非空辅助容器）保留明确拒绝路径；这些路径在验收中均未触发。未完成 L3 4CC 命名处不赋予语义。
