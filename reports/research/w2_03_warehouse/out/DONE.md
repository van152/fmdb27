# W2-03 DONE

- [x] `--build` 成功：`integrity_check=ok`，
      89 表 / 11,981,853 行。
- [x] 79 个编号表全量落库（wire_rows 3,301,147 行），
      curated 列式表按“全行共有字段”展开。
- [x] basic_people / 姓名池 / lang_db（25 语种）/ summary / 历史聚合全部入库。
- [x] 索引 + 查询延迟基准写入 `warehouse_report.json`。
- [x] 跨库 FK 与悬空 UID 审计写入 `fk_audit.json`（含 w3 图 44 条边）。
- [x] 所有路径由 `fm27_config` 派生；只读目录与他任务目录零写入；L4=0。
- [x] `--selftest` 覆盖库完整性、行数锚点、Kane 能力值、中文名与产物存在性。
