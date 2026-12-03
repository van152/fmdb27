## T24E — 独立复核 basic_people.plain 解析

- 做了什么：独立实现 T24E marker-0x11 周期性宽度发现（off+2..off+400 找全部 0x11，取连续命中最多者作为下一条起点），全量解析 `runtime/db/basic_people.plain`，以 ordinal 0..N-1 全局单调递增作终极校验；未读 T24A 任何代码，只读磁盘文件。
- 结论：701,095 条记录 = header row_count，ordinal 0–701094 完全连续 (bad=0)，尾部 9 B padding。宽度表：ptype 1/2/3 → 84 B (ordinal+72, CA+48/PA+50)，ptype 4 → 34 B (ordinal+22)，ptype 5 → 22 B (ordinal+10)。CA 0–192，PA 0–65535(0xFFFF=unset)，CA/PA 仅存在于 84 B 记录。
- 置信度：高（ordinal 全连续校验通过，selftest rc=0）。
- 未解：ptype 4/5 无 CA/PA 字段；ptype 字段业务语义；9 B 尾部含义。
- 对比：`tracks/t24a_basic_people/out/` 为空，无 T24A 产出可对比；T24E 独立产出。
