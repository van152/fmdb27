# EXT-2 DONE — FM27 79 表 4CC ↔ mem_off ↔ wire_off L3 大总账

完工时间：2026-11-28（外部渠道 2 / EXT-2）

## 硬验收状态

| 验收项 | 命令 | 结果 |
| --- | --- | --- |
| 1 | `py -V:3.12 -I -B scripts/ext2_extract_4cc_l3.py --selftest` | 退出码 0（424 类，60 factory case 覆盖，2,074 4CC） |
| 2 | `py -V:3.12 -I -B scripts/ext2_big3_semantics.py --selftest` | 退出码 0（分母台账 + nation→ntc 拆分闭合） |
| 3 | `py -V:3.12 -I -B scripts/ext2_all_tables_semantics.py --selftest` | 退出码 0（74 case，15 深挖类） |
| 4 | `py -V:3.12 -I -B scripts/ext2_fm27_new_fields.py --selftest` | 退出码 0（354/2/56，Nfrp+lpnd） |
| 附加 | `scripts/ext2_census.py --selftest`、`scripts/ext2_join_wire.py --selftest`、`--join` | 全部 0 |

## 核心数字

- 422 db:: RTTI 类 + RGB_COLOUR（非 db@@ 命名空间）= 425 vtable 条目 / 1,308 个反编译函数
  （slot2/3/5/17/18/19/20/21 + 1-2 hop + 缺口/Helper 补齐）
- 4CC ↔ mem_off：2,074 distinct 4CC，2,895 resolved 条目，全部带 func_va:line_no 精确 cite
- Wire Join：79/79 表，12,930 wire 字段，**96.66% 匹配**（server/3、10、25 = 100%）
- 表身份：79/79，63/63 dedicated factory case 全覆盖（W1-01 权威 factory + 本渠道 census 双源互证）
- FM27 新字段：354 新增 + 2 异型（Nfrp/lpnd）+ 56 删除 = 412 行 100% 定级

## 交付文件

- `reports/ext2_master_l3_schema.json`（主交付：79 表 wire 字段序 + 424 类 4CC 地图）
- `reports/ext2_fm27_new_fields.json`
- `reports/ext2_l3_report.md`
- `scratch/ext2_l3_semantics/out/`：census.json、vtables.json、fm27_vtable_index.json、
  fourcc_mem_map.json、get_set_check.json、static_read_plan.json、wire_join_79of79.json、
  big3_semantics.json、big3_field_rows.json、all_tables_semantics.json
- 工作副本 `scratch/ext2_l3_semantics/fm27_editor_work.i64`（只读源已复制，源文件未被打开写）

## 关键架构结论（FM27 vs FM24）

1. slot[2] = 统一 get+set 4CC 处理器；slot[3] = 刷新派生数据（不再是 set_property）。
2. slot[17] = 归档读流主入口（78/79 表），仅 server/29 走 slot[19]；slot[20] 为共享薄桩。
3. table_9 = 502 行双容器（251 男 dbid=国家id + 251 女 dbid=2000xxxxxx 段）；NATION 行内嵌
   NTC 子对象于 this+264（slot2 包装器 0x140AC2910 → 0x140ADCEA0）。
4. TEAM_BASE 新基类承载 TEAM/NATIONAL_TEAM 行的 184..232 段字段。
