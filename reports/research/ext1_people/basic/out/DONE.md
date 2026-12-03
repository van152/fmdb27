# BASIC_PERSON DONE

- [x] 使用 `fm27_config.dat_path('basic_people_db.dat')`，无输入绝对路径硬编码。
- [x] 全量 701,095 行；Zstd frame eof=true，unused_data 为空。
- [x] header + 每条记录 + footer 连续覆盖；uncovered=0，multiply_covered=0。
- [x] 字段级重建 58,444,216 B；diff=0；SHA-256 与原 payload 一致。
- [x] JSONL 行数、ordinal=row_index、UID 唯一性通过。
- [x] 84/34/22 B 逐偏移 schema；未知语义明确标注。
- [x] L3 快照、editor SHA-256、vtable+136 reader 校验通过；L4=0。
- [x] `--help`、`--limit`、`--selftest` 已测；selftest 退出 0。
