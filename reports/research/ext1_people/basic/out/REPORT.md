# FM27 basic_people_db 验收报告

- 实际解析 **701,095 行 + 9 字节 footer**；类型 1/2/3/4/5 = 171,034/517,459/4,041/6,917/1,644。
- 输入 12,541,437 B；解压 payload **58,444,216 B**。行链 5..58444207，footer @58444207，覆盖缺口 0。
- 逐字段重新序列化并拼接 header/rows/footer；重建 **58,444,216 B**，与原 payload **diff=0**。
- payload/重建 SHA-256：`67595fb9c254cb75aa50d9ca72929a64129613ddbd87fcaea7e4c8fb4c04c13c`。
- 证据：**L1** 全量闭合/重建/JSONL 行数/哈希自检；**L2** FM24 t115/t123 与 FM27 schema 属性名；**L3** editor.exe Hex-Rays 静态快照及精确 VA；**L4=0**（未启动游戏或编辑器）。
- 未知项保持 unknown：第四引用、mem+72/+76、PPlS 位标签、PLag 用途、完整 DOB、性别、姓名索引；footer 的 u8/u32 角色亦未猜测。
- 自检：`py -V:3.12 -B scripts/ext1_basic_people.py --selftest`，退出 0。

产物：`basic/out/basic_people_records.jsonl`、`basic_people_schema.json`、`basic_people_summary.json`、`basic_people_rebuilt.bin`；L3：`basic/l3/evidence_manifest.json`。
