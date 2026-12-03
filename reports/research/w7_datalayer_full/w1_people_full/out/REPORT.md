# W1 — FM27 人物数据层全量解析结果

目标版本：FM27 v27.0.1，DB version `0x0FA0`（4000）。原始游戏档案只读；未启动或挂载游戏/编辑器进程。所有此任务汇总文件位于本目录。

## 验证结论

| 数据集 | 结果 | 证据 |
|---|---|---|
| `people_db.dat` | 701,095/701,095 行解析；尾部闭合 `diff=0`，总 payload 445,113,621 B；type 1–5 全覆盖 | L1 解码闭合；Oracle 5,000 行、0 mismatch |
| `basic_people_db.dat` | 701,095 行；重建字节差异 0；ordinal 与行号 0 mismatch；UID 无重复 | L1 自检成功 |
| 历史档案 | `pl_hist` / `non_pl_hist` 全档链闭合，偏移错位及链错误均为 0；6 档往返逐字节相同 | L1 + FM24 布局对照 L2；25/25 checks PASS |
| 语言档案 | `lang_db.dat` + `lang_db_general.dat` 自检 800/800 成员、diff=0、容器重建完全相同；3 项补丁验证成功 | L1；selftest PASS |
| 人物属性 | 54/54 球员核心属性验证；非球员属性证据详见属性 JSON；20 球星卡、其中 6 女足，18 教练卡 | editor.exe 静态证据/仿真 L3；未声称 L4 |

人物类型计数（与 basic 表一致）：type 1 非球员 171,034；type 2 球员 517,459；type 3 兼任 4,041；type 4 官方/裁判 6,917；type 5 退役姓名 1,644。总计 701,095。全字段基础表 wire row 宽度：84 B（types 1–3）、34 B（type 4）、22 B（type 5）。

## 产物

- `people_full.json`：全量 people reader 的计数、类型分布、边界闭合、footer 与 Oracle 结果。
- `people_records.jsonl`（及 `basic/` 下副本）：701,095 行 BASIC_PERSON 解析记录。
- `basic/basic_people_schema.json`：基础表字段及线格式 schema；未知语义明确标记 unknown。
- `basic/basic_people_summary.json`：输入哈希、完整性及解析统计。
- `people_unicorn_oracle.json`：L3 reader Oracle 样本。
- `attributes/attributes_fields.json`、`attributes_map.json`、`attributes_validation.json`：属性映射、覆盖及验真卡片。
- `history/history_closure.json`、`history/REPORT.md`：两组历史表闭合及样例履历。
- `lang/lang_db_closure.json`、`lang/REPORT.md`：800 个语言成员结构闭合及容器级回写结果。

## 限制与未完成项

这是可复跑的全量解析和闭合汇总，不等于完整的人物数据库仓储产品：`people_records.jsonl` 是 BASIC_PERSON 记录，不包含 people_db 中的所有变长字段；未输出把全部 701,095 人的姓名字符串和 54 项球员属性展平合并的 SQLite/CSV。姓名与 name-pool 的完整全量 uid↔name↔ordinal 合并因此未在本次产物中声称完成。历史表提供全档闭合与样例人物履历关联；并未导出所有关联历史的逐人宽表。属性层的原有验真报告记录有 37/38 个非球员内部属性 GET/SET 验证（38 项中 1 项无 SET），公开教练属性另按该报告描述；未将缺失分支猜测补齐。

Oracle 仅覆盖首 5,000 行，使用受限 allocator/table/name-pool stub；全文件结构依靠解析器精确边界和 EOF closure 独立验证。L4 真机加载未执行。详见对应 JSON 与 `../` 中 EXT-1 报告。

## 复跑

项目环境：`py -V:3.12 -B`。基础复跑命令：

```text
py -V:3.12 -B scripts/ext1_people_pure_py.py --verify-full
py -V:3.12 -B scripts/ext1_basic_people.py --selftest
py -V:3.12 -B scripts/w1_04_history_db.py --selftest --out <work-local-out>/history
py -V:3.12 -B scripts/w1_05_lang_db.py --selftest
```

历史与语言脚本的历史构建器采用其标准 work-local scratch 输出；本汇总目录包含复制出的闭合与报告摘要。所有解析器均读取 `fm27_config` 提供的只读档案路径。
