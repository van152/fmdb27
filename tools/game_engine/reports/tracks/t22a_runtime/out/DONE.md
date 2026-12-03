# T22A 完成（coordinator收口）

- 全量内存快照已落盘：`runtime/dump/`，**3,005 区域 / 2,692.9 MB**（private 2,299.7 / image 275.4 / mapped 117.8），105 个模块。
- 锚点已固化：`runtime/anchors.json`（属性名表 `0x141D412F5`、国家池 `0x300238C`、4 个球员名命中、名字库 `0x28308630–0x28308D30` 56 条）。
- 现场自检全绿：`py -V:3.12 -B scripts/t22a_runtime.py --selftest` → `[DONE] task=T22A rc=0`。
- 关键否定结论：球员名是 16 B 内联 SSO 串，**无 64 位指针引用**（`find_pointers` 全空），名字附近无属性数组。
- 留白：person 记录本体（T22B2 接手）、写内存验证（为避免扰动活进程未做）。
