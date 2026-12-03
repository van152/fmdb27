# T08 交付状态

已交付：

- `lib/sianim_codec.py`：AMD 表解析、CAT 头解析与 pack 路径区提取。
- `scripts/t08_verify.py`：`--selftest` 和 `--write-json`。
- `amd_format_spec.json`、`cat_format_spec.json`、`sianim_inventory.json`。
- `REPORT.md`：结构证据、统计、性别路径比较及未解边界。

验证命令：`py -V:3.12 -B scripts/t08_verify.py --selftest`

结果：`T08 selftest: PASS`，**RC=0**。验证覆盖全部 8 个只读源文件。CAT 动画主体未完成解码的部分已在报告中明确标为未知，未臆造 clip 数、帧率或骨架语义。
