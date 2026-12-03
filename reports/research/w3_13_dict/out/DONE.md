# W3-13 交付与验收

| 命令 | 退出码 |
|---|---:|
| `--build` | 0 |
| `--selftest` | 0 |

- 词典：`reports/fm27_field_dictionary.json`（9,419,499 字节）
- 中文文档：`docs/FM27_FIELD_DICTIONARY.md`（187,091 字符）
- 联表：79 张编号表 / 12,930 wire 字段，其中 10,708 已挂 FM27 官方英文名（82.82%）；432 条无 4CC 读取（已由 ext3 全部关闭为内部持久化字段），1,790 条有 4CC 但官方 XML 无英文名（其中 1,406 条 XML 中根本无该码、384 条有码无名）。
- XML 侧：2,229 个 4CC / 2,085 个有英文名；另有 1,697 个 XML 字段有官方名但 wire 未读取（已单独列表）。
- 人物库：54 项球员属性 + 15 个位置 + 38 项非球员内部 + 34 项教练公开；新增 schema {'player_74': 74, 'person_22': 22, 'nonplayer_18': 18}。
- 硬枚举：15 个（已知整数映射 5 个）。
- 内部偏移：36 个 distinct table offset / 432 次读取，全部标 `internal_persisted_field`，未臆造业务含义。
- 中文：0 个未译英文单词（全库中文译名 100% 覆盖）。
- 检索：`lookup <4CC|英文名|中文>`、`table <id|CLASS|中文>`，`--selftest` 已实测命中。
- 证据：官方英文名逐字来自 `fm27_schema_index.json` / `ext1_people_l3_schema.json`；中文为 FM 通用术语翻译；L4=0，未启动 editor.exe / fm.exe，外部目录只读。
