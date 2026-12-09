# QA 冒烟验证报告（QA 分支，2026-11-15）

独立质量保障分支对已交付工具的全量冒烟复跑。**未修改任何 `scripts/` 工具代码**；除本文件与 `reports/qa/` 外无其他写入（复跑会按工具自身逻辑重写其交付路径，已逐一验证输出与交付前**字节一致**，详见"净写入对账"）。

- 环境：系统 Python 3.12.10，全部命令 `python -I`；未启动游戏/编辑器；游戏目录与用户 Documents 只读。
- 方法：先对将被复跑工具覆盖的交付文件做基线快照（`reports/qa/baseline/`，68 MB / 138 文件 + resources_modding 12,422 文件哈希清单），再复跑并对字节比对。

## 一、结论总表

| # | 工具 | 结论 | 复跑命令（均在 `cd D:\tmp\fm24` 下） |
|---|---|---|---|
| 1 | `modding_read_fmf.py` | **PASS** | `python -I scripts\modding_read_fmf.py --extract-small` |
| 2 | `modding_editor_fmf.py` / `modding_editor_fmf_crypto.py` | **PASS** | `python -I scripts\modding_editor_fmf.py --extract` |
| 3 | `modding_editor_schema.py` | **PASS** | `python -I scripts\modding_editor_schema.py` |
| 4 | `merge_enum_extras.py` | **PASS** | `python -I scripts\merge_enum_extras.py` |
| 5 | `modding_editor_schema_doc.py` | **PASS** | `python -I scripts\modding_editor_schema_doc.py` |
| 6 | `modding_editor_xml.py` | **PASS**（注意点 B2） | `python -I scripts\modding_editor_xml.py` |
| 7 | `editor_validate.py` | **PASS** | `python -I scripts\editor_validate.py --out-dir reports\qa\validation` |
| 8 | `editor_diff.py` | **PASS** | `python -I scripts\editor_diff.py "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2.xml" "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2-球场修复.xml" --json-out reports\qa\diffs\0.3.2_vs_fix.json --markdown-out reports\qa\diffs\0.3.2_vs_fix.md` |
| 9 | `editor_gen.py` | **PASS** | skeleton/patch 示例见下文 §3 |
| 10 | `modding_rule_templates.py` | **PASS** | `python -I scripts\modding_rule_templates.py` |
| 11 | `modding_editor_presets.py` | **PASS**（注意点 B1） | `python -I scripts\modding_editor_presets.py --no-extract --out D:\tmp\fm24\reports\qa\outputs\editor_presets` |
| 12 | `modding_translation_index.py` | **PASS**（注意点 B1） | `python -I scripts\modding_translation_index.py --out D:\tmp\fm24\reports\qa\outputs\translation_index.json` |
| 13 | `modding_decode_jsb.py` | **PASS** | `python -I scripts\modding_decode_jsb.py` |

全部 13 项 PASS，无 FAIL；3 个注意点（B1–B3）与 1 个 v2 待办，见 §4/§5。

## 二、逐项核对结果

### 1. modding_read_fmf.py — PASS
- 36 个 `.fmf` 全部解析，exit 0；34 个读取成功，2 个按设计报错（`ads.fmf`、`Stadium improvements.fmf`：`unsupported FMF signature/compression variant`，与交付索引一致）。
- `--extract-small` 重解包 28 个小包后 `resources_modding/` 12,422 个文件哈希前后**零变化**（幂等）；`reports/modding_resource_index.json` 与基线**字节一致**。
- 日志：`reports/qa/logs/modding_read_fmf.log`

### 2. modding_editor_fmf.py + modding_editor_fmf_crypto.py — PASS
- 12 个用户 `afe.` 容器全部 `[ok]`，exit 0；compat 入口 `modding_editor_fmf.py` 验证可用。
- `reports/editor_fmf/decrypted/` 共 **36 个成员**（12 存档 × 3：dbc/jpg/aom），复跑后与基线**字节一致**；`index.json` 字节一致；36 条目均带 `decrypted_sha256`。
- JPEG 抽查 3 个：`ff d8` 开头 + Pillow 完整加载通过（358×358）；实际全部 12 个 jpg 均为 `ffd8`。
- 日志：`reports/qa/logs/modding_editor_fmf_extract.log`

### 3. schema 三件套 — PASS
- `modding_editor_schema.py`：`entities=32 rule_files=79 enums=289 field_codes=3009 errors=0`。
- `merge_enum_extras.py`：`added=15 replaced=0 total_enums=304 unresolved=[]`。
- 合并后 `master.json`：`meta.enum_tables=304`、`distinct_field_codes=3009`，**与任务声称一致**；且与基线 master.json **字节一致**（完整确定性）。
- `modding_editor_schema_doc.py`：`EDITOR_SCHEMA_FIELDS.md` 11,170 行，与基线字节一致。
- 注意点 B3：`reports/EDITOR_SCHEMA.md`（schema 工具自身重新生成的摘要）仍写"枚举表：289 个"，与 master.json 的 304 口径不一致——该差异已在 `reports/EDITOR_TOOLS_REPORT.md` 被原作者声明，属已知文档滞后，非本轮新发现。
- 日志：`reports/qa/logs/modding_editor_schema.log`、`merge_enum_extras.log`、`modding_editor_schema_doc.log`

### 4. modding_editor_xml.py — PASS
- 单文件重跑（中国入欧洲.xml）：9,597 字段 / 深度 13 / 190 个 id，tree/fields JSON 与基线**字节一致**。
- 补做全量默认跑（8 个 XML）：15+20+39+1+71,366+73,521+73,521+9,597 = **228,080 字段，0 失败**，与校验报告口径一致；`index.json` 恢复为 8 条目。
- 注意点 B2：单文件重跑会把 `reports/editor_data/index.json` 覆盖成只含该文件的索引（本轮触发并已用全量跑恢复）；对单文件诊断时建议输出到副本目录。
- 日志：`reports/qa/logs/modding_editor_xml.log`、`modding_editor_xml_full.log`

### 5. editor_validate.py — PASS
- 8 个用户 XML：**0 ERROR / 538 WARNING / 228,080 个字段元素**，逐文件（E/W/字段数）与交付的 `reports/editor_gen/validation/*.json` **全部一致**。
- 本轮测试的是 ⑧ 分支 QA 窗口内正在演进的版本（`editor_validate.py` mtime 00:54:45），行为与交付结果仍一致；未测 `--tests db` v2 模式（属 ⑧ 在写，不在本轮声称范围）。
- 机读结果：`reports/qa/validation/*.json`（8 份）；日志：`reports/qa/logs/editor_validate.log`

### 6. editor_diff.py — PASS
- `世界0.3.2.xml` vs `世界0.3.2-球场修复.xml`：**0 增 / 0 删 / 1 变化记录 / 384 字段差异**，与交付 diff 的 JSON 内容（除两个源文件绝对路径外）**完全一致**。
- 差异全部位于合成身份 `__document_metadata__` 的 `db_changes`：旧版把看台变更写成平铺 `value/capc|exis|index|seat`，修复版改为嵌套 `value/new_value/*` + `value/odvl/indx`（13 条顶层数据记录无变化）。
- 日志：`reports/qa/logs/editor_diff.log`

### 7. editor_gen.py — PASS
- `--help` 正常；skeleton 最小 spec（nation=110）生成 `reports/qa/gen/skeleton_nation.xml`，自动校验 **PASS（0E/0W）**。
- patch 模式对生成物改 nation→111：`reports/qa/gen/patched_nation.xml` 第 6 行生效，校验 **PASS（0E/0W）**；spec/日志在 `reports/qa/gen/`、`reports/qa/logs/editor_gen_*.log`。

### 8. modding_rule_templates.py — PASS
- 56 国样例全部解析（末尾 wal.xml 691 字段），exit 0；`rule_templates/templates.json`、`patterns.md`、`RULE_TEMPLATES.md` 与基线**字节一致**（meta：5 竞赛类型模板 / 29 参数 / 8 模式 / 173 schema 定义）。

### 9. modding_editor_presets.py — PASS（注意点 B1）
- `comps.dbc`：DBC v4/mode2，1,219 成员全索引；`--no-extract` 版索引与交付 `comps_fmf_index.json` 除 `extracted/output` 字段外 JSON 等价；完整解包版除 1,219 条 `output` 路径指向本次 `--out` 外**内容全等**（source sha256 一致）。
- 注意点 B1：`--out` 传**相对路径**会以 `ValueError: ... is not in the subpath of 'D:\tmp\fm24'` 崩溃（脚本后半段用未 resolve 的相对路径做 `relative_to`）；传绝对路径可正常工作。归属 ⑨ 预设分支，未修。

### 10. modding_translation_index.py — PASS（注意点 B1）
- 8,159 个 translation id / 8,136 个 LTF 键匹配 / 13,563 处编辑器格式引用；`--out` 指到 `reports/qa/outputs/translation_index.json` 后与交付 JSON **JSON 等价（逐键一致）**。
- 同样存在 B1 相对路径崩溃（同源写法）。

### 11. modding_decode_jsb.py — PASS
- 71 个样本：**67 完整解码，4 个明确报错**（`game_debug_settings/models/renderer/player_ratings_data`，未支持类型 0x1），与 `MODDING_FEASIBILITY.md` 声称完全一致；67 个解码 JSON 与索引均与基线**字节一致**。

## 三、Ssds 回归用例（v1 现状 + v2 待办）

- fixture：`reports/qa/fixtures/ssds_corner_add.xml`（本分支新增）。头部复用用户 `_debug_Ssds_*.xml` 形制；两条 db_changes 均复用 `世界0.3.2-球场修复.xml` 的看台写法（`database_table_type=21`、`property=1400071283`、`new_value/value/new_value` + `value/odvl`、stadium uid 1853322860、corner 侧 `indx=7` 改 capc 600）；第二条为 **Ssds 列表新增条目**（`lsop=1`、`indx=2`、全套侧字段，无 odvl）。
- 校验器判定（v1 现状）：`python -I scripts\editor_validate.py reports\qa\fixtures\ssds_corner_add.xml --output reports\qa\validation\ssds_corner_add.json` → **PASS_WITH_WARNINGS，0 ERROR，1 WARNING（`files_list_missing`）**。即：**"向 allow_add=false / debug_only=true 的列表添加条目"在 v1 下不被标记**——db_changes 元数据段未映射到实体 schema，策略标志未被校验器消费。
- schema 侧标志确认在位：`reports/editor_schema/master.json` → `entities/stadium.xml[0]/fields[58]`（field `Ssds`，"Stadium Sides"）含 `allow_add="false"`、`allow_remove="false"`、`allow_move="false"`、`debug_only="true"`。核对命令：`python -I -c "import json; f=json.load(open(r'D:\tmp\fm24\reports\editor_schema\master.json',encoding='utf-8'))['entities']['stadium.xml'][0]['fields'][58]; print({k:f[k] for k in ('allow_add','allow_remove','allow_move','debug_only')})"`
- **v2 待办（归属 ⑧ 校验器分支，本轮只记录不改码）**：当 db_changes 操作（如 `lsop=1` 新增）的目标列表在 schema 中带 `allow_add=false` 或 `debug_only=true` 时，应给出 ERROR（或至少专项 WARNING）。实现前提是 property→字段映射（`property=1400071283` ↔ `stadium.xml#Ssds`），该映射目前 schema 中没有现成表，需 ⑥/⑧ 协作补充；建议以本 fixture 作为该规则的回归用例。

## 四、发现的问题（未修码，交组长分发）

| 编号 | 严重度 | 现象 | 归属 | 复现 |
|---|---|---|---|---|
| B1 | 低 | `modding_editor_presets.py` / `modding_translation_index.py` 的 `--out` 接受相对路径但内部未 resolve，抛 `ValueError` 崩溃；绝对路径正常 | ⑨ 预设/翻译分支 | `python -I scripts\modding_editor_presets.py --no-extract --out reports\qa\outputs\x` |
| B2 | 低 | `modding_editor_xml.py` 带参数（单文件）重跑会把 `reports/editor_data/index.json` 覆盖为仅含该文件的索引，丢失其余 7 条；全量默认跑可恢复（本轮已恢复为 8 条目并验证） | XML 解析分支 | `python -I scripts\modding_editor_xml.py <单文件>` 后查看 `reports\editor_data\index.json` |
| B3 | 低（文档） | `README.md` 与 `reports/EDITOR_SCHEMA.md` 的枚举表数（289）落后于 `master.json meta.enum_tables=304`；原作者已在 `EDITOR_TOOLS_REPORT.md` 声明该口径差，属文档滞后 | schema 分支 | `grep -n "289" README.md reports\EDITOR_SCHEMA.md` |
| V2-1 | 待办 | 校验器未消费列表策略标志（allow_add=false / debug_only=true 的 Ssds 新增不报） | ⑧ 校验器分支 | 见 §3 fixture 与复跑命令 |

已按设计复现、不属缺陷的"已知失败"：`ads.fmf` / `Stadium improvements.fmf`（fmf 变体不支持）、4 个 jsb 未支持类型解码失败——均与交付文档一致。

## 五、QA 窗口内的并行活动观察（时间线归因）

QA 期间多分支在同一工作区并行写入（均为他人交付行为，本分支未动）：
- ⑧ 校验分支：00:53–00:55 更新 `scripts/editor_validate.py`、`editor_db_tests.py`、`reports/editor_schema/DB_TESTS.md`、`reports/editor_gen/VALIDATION_V2.md`、`TOOLS.md` 并生成 `validation_v2/*.json`；00:56 更新 `EDITOR_TOOLS_REPORT.md`。
- ⑥ DBC/fmf 写入分支：00:48–00:57 更新 `modding_editor_fmf_write.py`、`repacked/世界0.26.2-repacked.fmf`、`DBC_FORMAT.md`、`AFE_FORMAT.md`、`dbc_decoded/*.json`。
- ⑨ 预设/翻译分支：00:40–00:48 更新 `modding_editor_presets.py`、`modding_translation_index.py`、`comps_fmf_index.json`、`translation_index.json`、成员文件与 `EDITOR_PRESETS_REPORT.md`。
- ⑦ dbdat 分支：00:45–00:51 更新 `modding_read_dbdat.py` 与 `dbdat_decode/*.json`、`DBDAT_FORMAT.md`。
- schema 分支：00:27 有 `modding_editor_schema.py` 改动记录。

**净写入对账**：本轮复跑覆盖过的交付文件（`modding_resource_index.json`、`editor_fmf/index.json`+`decrypted/**`、`editor_schema/**`、`EDITOR_SCHEMA*.md`、`editor_data/中国入欧洲.*`、`rule_templates/**`、`RULE_TEMPLATES.md`、`modding_decoded/**`、`modding_jsb_decode_index.json`、`resources_modding/**`）除 `editor_data/index.json`（B2，已恢复）外均与基线**字节一致**；`DB_TESTS.md` 的变化来自 ⑧ 并行写入（00:54:53，早于本轮 schema 三件套，且该文件非 schema 工具产物）。`reports/qa/` 之外本分支新增文件：无。

## 六、QA 产物索引（均在 reports/qa/）

- `baseline/`：复跑前基线快照（138 文件 + resources_modding 哈希清单）
- `logs/`：13 个工具的运行日志
- `validation/`：校验器 8 份用户文件结果 + `ssds_corner_add.json`
- `diffs/`：重跑 diff JSON/MD；`gen/`：skeleton/patch spec、产物 XML 与校验 JSON
- `outputs/`：presets（no-extract 与 full）与 translation 重跑输出
- `fixtures/`：`ssds_corner_add.xml` Ssds 回归用例
