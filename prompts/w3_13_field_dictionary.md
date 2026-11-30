# W3-13 — FM27 全库中英文字段含义总词典（`scripts/w3_13_field_dictionary.py` + `docs/FM27_FIELD_DICTIONARY.md`）

> **目标**：彻底解决用户“4CC 代码（如 `TCrp` / `Cprs` / `Cyfn` / `PDfn`）看不懂人话含义”的痛点！
> 将 FM27 官方 Pre-Game Editor XML 词典（`<fm27 worktree>/fm27main\reports\fm27_schema_index.json`）与本仓库已验收的 `reports/ext2_master_l3_schema.json`、`reports/ext3_master_l3_schema_v2.json`、`reports/ext1_people_l3_schema.json`、`reports/ext3_hard_enums_l3.json`、`scripts/w3_03_named_export.py` 联表合并，生成一份**全库可检索的中英文字段含义总词典（JSON + Markdown + CLI 查询器）**！

## 0. 严格边界

1. **所有外部目录严格只读**：`<game root>/...`、`<fm27 worktree>/fm27main`、`<fm24 worktree>`。
2. **禁止启动 `editor.exe` / `fm.exe`**（L4=0）。
3. **禁止触碰其他任务文件**（仅新增 `scripts/w3_13_field_dictionary.py`、`reports/fm27_field_dictionary.json`、`docs/FM27_FIELD_DICTIONARY.md` 与 `scratch/w3_13_dict/`）。
4. **诚实原则**：
   - 官方英文名必须直接来自 `<fm27 worktree>/fm27main\reports\fm27_schema_index.json` 或 `reports/ext1_people_l3_schema.json`（保留精确来源 XML 文件名与字段 ID）；
   - 中文业务译名基于官方英文名 + FM 通用中文术语规范翻译（未在 XML 中出现的纯内部偏移必须诚实标 `internal_no_xml_name`，绝不臆造业务含义！）。

---

## 1. 核心功能与产出

### 1.1 自动联表构建（`--build`）
1. 解析 `<fm27 worktree>/fm27main\reports\fm27_schema_index.json`，提取所有 XML 实体文件的 `4CC (db_id) -> official_english_name / type / enum_ref / xml_file`。
2. 关联：
   - **79 张编号表全部 12,930 个 wire 字段**（来自 `reports/ext2_master_l3_schema.json` + `reports/ext3_master_l3_schema_v2.json`）：给每条已匹配 4CC 的字段挂上 `official_english_name`、`xml_file`、`chinese_name`、`c_type`、`mem_off`、`getter_cite`；给 31 个游戏内部持久化偏移明确标注 `internal_persisted_field（编辑器无 4CC 命名）`。
   - **人物库核心属性**（来自 `reports/ext1_people_l3_schema.json`）：54 项球员 `PDxx` 属性 + 15 位置 + 38 项非球员 `NDxx` + 34 项教练公开属性 + 74/22/18 项 FM27 新增 schema 字段，全部配齐中英文名与偏移。
   - **15 个 FM27 硬枚举**（来自 `reports/ext3_hard_enums_l3.json`）：中英文说明 + 已知整数映射（`foms=0, pfms=0, sfms=1, afms=2, dfms=3`）。
   - **重点实体速查表**：重点展开 **CLUB（表 3）、NATION（表 10）、NATIONAL_TEAM_CONTAINER（表 9）、COMP（表 25）、TEAM（表 24）、STADIUM（表 21）、CITY（表 2）、PERSON/PLAYER（`people_db`）** 的高频人话中英文对照表！
3. 输出文件：
   - `reports/fm27_field_dictionary.json`（全量机读词典 + 覆盖率统计）
   - `docs/FM27_FIELD_DICTIONARY.md`（结构清晰、带目录和重点实体速查表的中文总词典文档）
   - `scratch/w3_13_dict/out/DONE.md`

### 1.2 CLI 检索命令（`scripts/w3_13_field_dictionary.py`）
- `--help`：中文帮助，退出码 `0`。
- `--build`：构建 JSON + Markdown + DONE.md。
- `lookup <keyword>`：支持按 **4CC 码**（如 `TCrp`、`Cyfn`、`PDfn`）、**英文名**（如 `Reputation`、`Finishing`）、或 **中文关键词**（如 `声望`、`射门`、`成立`）瞬间查出所属表、字节偏移、C 类型、官方英文名、中文含义与反编译引用 VA！
- `table <table_id_or_name>`：列出指定编号表（如 `3` / `CLUB`）的所有具名字段中英文清单。
- `--selftest`：验证 JSON 完整性、覆盖率统计与上游一致、并实测 `lookup TCrp` / `lookup Finishing` / `lookup 声望` / `table 3` 全部命中且退出码 `0`。

---

## 2. 验证命令

```powershell
py -V:3.12 -B scripts/w3_13_field_dictionary.py --build
py -V:3.12 -B scripts/w3_13_field_dictionary.py --selftest
```
