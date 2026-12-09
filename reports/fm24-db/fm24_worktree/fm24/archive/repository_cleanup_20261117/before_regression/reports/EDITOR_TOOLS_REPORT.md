# Editor data XML 工具链交付报告

## 交付物

- `scripts/editor_validate.py`：schema-aware XML 校验，支持类型/数值格式、enum、列表项结构与依赖条件的保守检查。
- `scripts/editor_diff.py`：按 `file_type + DBID/uid/large ID` 对齐，输出增删改字段路径；根级 `db_changes` 等也纳入语义 diff。
- `scripts/editor_gen.py`：JSON spec 增量修改和骨架新建；输出后自动调用校验器。
- `scripts/editor_data_common.py`：三个 CLI 共用的 schema/XML/身份解析辅助模块。
- `scripts/editor_db_tests.py`：v2 database-test schema 目录与静态镜像实现（由校验器 `--tests db` 调用）。
- `reports/editor_gen/TOOLS.md`：命令、spec 格式、告警等级、ID 假设和已知限制。
- `reports/editor_schema/DB_TESTS.md`：10 个 database-test 资源 XML 的结构、测试分级与失败等级证据。
- `reports/editor_gen/validation/*.json` 与 `validation_v2/*.json`：8 个 XML 的 v1/v2 机读校验结果。
- `reports/editor_gen/VALIDATION_V2.md`：v2 重跑摘要、静态检查结论与未模拟边界。
- 示例 diff：`reports/editor_gen/diffs/世界0.3.2_vs_世界0.3.2-球场修复.json` 和 `.md`。

全部脚本已用系统 Python 3.12 的 `-I` 模式运行并提供 `--help`。增量修改与骨架新建均做过工作区内 smoke test，输出均为 0 ERROR 并通过校验；测试文件已清理。

## 校验摘要

8 个源 XML 共检查 **228,080 个标量字段元素**：**0 ERROR**；合计 **538 WARNING**。`PASS_WITH_WARNINGS` 不代表编辑器已验证，只表示当前静态检查没有可确定的错误。`config.xml` 和 3 个 `_debug_*.xml` 没有标准 `<list id="files">`，因此各有 1 条“片段/config”提示。

| 用户文件 | 字段元素 | ERROR | WARNING | 未知 schema 字段代码数 | 文件类型（若有） |
|---|---:|---:|---:|---:|---|
| `_debug_Csti_alias.xml` | 15 | 0 | 1 | 0 | 无标准 files 列表 |
| `_debug_Ssds_exchange_test.xml` | 20 | 0 | 1 | 0 | 无标准 files 列表 |
| `_debug_Ssds_nested_full.xml` | 39 | 0 | 1 | 0 | 无标准 files 列表 |
| `config.xml` | 1 | 0 | 1 | 0 | 无标准 files 列表 |
| `世界0.26.1.xml` | 71,366 | 0 | 118 | 44 | comp 11、nation 1、parent_comp 1 |
| `世界0.3.2-球场修复.xml` | 73,521 | 0 | 118 | 46 | comp 11、nation 1、parent_comp 1 |
| `世界0.3.2.xml` | 73,521 | 0 | 119 | 47 | comp 11、nation 1、parent_comp 1 |
| `中国入欧洲.xml` | 9,597 | 0 | 179 | 56 | comp 6、international 1 |

4 个世界/规则数据文件中共有 **14,652 个字段出现位置**的代码无法在当前抽取 schema 中找到（每份文件按出现次数聚合在其 JSON 的 `unknown_fields` 中）。此外还有 enum 表缺失/字段代码复用导致的无法确认项，以及 schema dependencies 与 XML 值表面的不一致告警；这些均记录为 WARNING，不伪装成确定错误。JSON 报告含每类告警计数、样例路径和可机读摘要。

### v2 database-test 镜像

保持 v1 默认接口不变，`python -I scripts/editor_validate.py --tests db` 对同一批 8 文件重跑后仍为 **0 ERROR / 538 WARNING**。显式 DBID 冲突、stage index 0..30、测试快照 count/list 与 nation club bounds 等静态检查没有新增错误；可适用的身份/index检查通过。中国文件有 3 条 comp fallback identity 相同但年份/文件不同，及 3 个条件 stage index 重号列表，均作为 review 元数据保留而非误判失败。完整测试目录分类、overlay 局部引用审计和 exe_only/runtime_only 限制见 `reports/editor_gen/VALIDATION_V2.md` 与 `reports/editor_schema/DB_TESTS.md`。

## Diff 实测摘要

对比 `世界0.3.2.xml` 与 `世界0.3.2-球场修复.xml`：0 条 record 新增、0 条删除、1 条变化记录、384 个字段路径差异。差异位于根级编辑元数据（合成身份 `__document_metadata__`，包含 `db_changes`）；13 条 `<list id="files">` 顶层数据记录本身在该身份策略下未见变化。

## 校验分级与结论边界

- ERROR 仅用于 XML 解析/基本结构错误、标量值格式错误、能唯一映射时的类型/enum 违规，以及可唯一对应 `list_item_fields` 的结构违规。
- WARNING 用于 schema 未收录字段、schema 多处复用导致的类型/enum 解释歧义、不可映射的 enum 表、依赖条件不满足以及非标准 config/debug 片段等。用户文件的 0 ERROR 不能解释为“所有字段均经 schema 完整证明有效”。
- 当前 `reports/EDITOR_SCHEMA.md` 摘要为 289 张枚举表；`master.json` 的 `meta.enum_tables` 计数为 304。工具按当前 `master.json` 索引工作，未对枚举口径作静默裁剪。

## 已知限制 / 诚实边界

1. **官方导入未验证**：生成 XML 是否能被官方赛前编辑器导入，仍需用户在编辑器中实测。工具只保证按可提取 schema 范围生成、并通过本校验器；不保证编辑器接受、规则运行正确或新档效果符合预期。
2. **schema 覆盖不完整**：schema 来源为 `comp editor.fmx`，UI/运行时中可能存在资源里未暴露的字段。用户样本已有大量规则字段不在当前 schema 中。
3. **ID 体系是假设**：增量修改沿用同一对象已有 XML 的 ID 写法；不推导、不自动生成 large ID、unsigned ID 或 DBID。新 ID 需要显式 `--id-provider`，待并行分支③结论校准。
4. **不是 `.fmf` 工具**：`afe.` 容器加密/混淆未破解，仍由另一分支处理。本分支只产出 XML；没有启动游戏/editor，没有写入用户文档、游戏目录或 `.fmf`。
