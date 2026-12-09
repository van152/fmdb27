# VALIDATION_V3.md — db_changes property 审计（校验器 v3）

分支：校验增强（property→字段映射 + 违规拦截）。日期：2026-11-15。
前提：不启动游戏/编辑器；游戏目录与用户文档只读；输出只写工作区。工具仍为 Python 3.12 标准库（`editor_property_map.py` 的 exe 证据扫描另用工作区已有的 numpy，属可选增强，缺失时自动跳过）。

## 0. 结论总览

| 项 | 结果 |
|---|---|
| property→字段映射 | `reports/editor_gen/property_map.json`：108 个 observed 码 = **105 schema 字段 + 3 编辑器操作码（ADDR/COPY/DELE），0 未解**（12 万+ 条 db_changes 记录） |
| 回归 fixture `ssds_corner_add.xml` | v2 `PASS_WITH_WARNINGS` → **v3 `FAIL`（1 ERROR：`db_change_add_to_no_add_list`）**，默认模式与 `--tests db` 均成立 |
| 用户 8 文件重跑 | **0 新增 ERROR**；新增 WARNING 仅每文件 1 条 `db_change_targets_debug_only_field`（Ssds 聚合）；`中国入欧洲`/`config`/`_debug_Csti_alias` 与 v2 完全一致 |
| exe 静态证据 | editor.exe .rdata 存有 db_changes 信封字段码（反序：`yttd/inud/ytrp/lvwn/posl`）；108 个 property 值中 94 个以小端 dword 出现 |

## 1. 方法：property 码 = 4 字符字段码（大端）

`db_changes` 记录的 `property` 是 32-bit unsigned 值。**把它按大端解释为 4 个 ASCII 字符即得被改字段的 4 字符代码**：

- `1400071283 = 0x53736473 = "Ssds"`（Stadium Sides，schema `entities/stadium.xml`）
- 用户 XML 与 DBC wire 交叉验证：同一条变更在 `dbc_decoded/*.json` 中记作字段 `ytrp`（= `prty` 反序）值 `1315861616` = `"Nntp"`（Nation Transfer Preferences），XML 里同记录 `property=1315861616`。
- exe 静态证据：editor.exe `.rdata` 中存在反序信封码表 `yttd/duni/ytrp/lvwn/posl`（即 `dtty/duni/prty/nwvl/lsop`），且 108 个观察值中 94 个以小端 dword 命中（未命中 14 个多为 `Neu1..9`/`Pfq0/1`/`Pob0/1` 等编号变体字段，见 property_map.json `exe_static_evidence`）。这证明 4cc 解释是编辑器自身的编码约定。

实体归属：数值 `database_table_type` 经 schema 枚举 `dbts`（`format.xml` 的 Database Table 列：21=Stadium、25=Competition、9=Nation 等）+ "schema 位置唯一字段码"投票复核（详表见 `PROPERTY_MAP.md` §3）。表号 10 未在 dbts 枚举中出现，但 `Nntp/Necf/Nrgi/Ne*` 等 nation.xml 独有字段全部落表 10 且与表 9 变更共用同一 `db_unique_id`，故 9/10 都指向 nation；表号 55 仅被 `ADDR`（新增记录操作）使用。

## 2. lsop 操作语义（观察结论，全部证据见 PROPERTY_MAP.md §7）

| lsop | 形状（120,355 条记录观察） | 语义 |
|---|---|---|
| `0` | A) `value` 直接含 item 字段（0.3.2/0.26.1 时代）；B) `value{new_value{item}, odvl{old}}`（球场修复时代）；C) 无 payload | 设置 item 内容 / list 级重置；均修改**既有**条目 |
| `1` | `new_value/id` = item 字段 4cc（NTRv→`valu`、crgt→`Ttea`、chst→`pla1`、Nntp→`sckn/rati`、Ntxr→`perc`、Nnfr→`endt`），`value` = 新字段值，`olvl` = 旧 item 快照 | **item 单字段更新**（137/137 满足 id∈list_item_fields 且 olvl 存在） |
| `3` | 无 payload（ctms/Cafl/Crdl/Nagr/Nefr） | 移除/清空类（语义未定，弱处理） |

**关键负证据**：`lsop=1 + id=nwvl + value{new_value{整条 item}} + 无 olvl`（QA fixture 第 2 条的形状）在全部编辑器写出的数据中**不存在**；所有用户 lsop=1 记录都是 item 字段更新。因此该形状被归类为"插入新条目"。

## 3. 新增检查（`scripts/editor_change_checks.py`）

| issue code | 级别 | 条件 | 分级依据 |
|---|---|---|---|
| `db_change_add_to_no_add_list` | **ERROR** | 映射字段为 list/database_record_list 且 `allow_add=false`，操作为插入新条目（`insert_new_item`/`insert_or_replace_without_old`） | schema 显式声明列表不可新增（编辑器 UI 无"添加"入口）；此类记录不可能由编辑器产生，只能来自手写 XML，且 QA 已确认编辑器应用变更时拒绝（前提），故 XML 层即 ERROR |
| `db_change_targets_debug_only_field` | 强 WARNING | `debug_only=true`（按 table+property 聚合） | `debug_only` 字段仅在 debug 编辑器会话可编辑；但编辑器**确实写出并回读**此类变更（用户 3 个文件共 384 条 Ssds 记录），合法但依赖模式 → 不判 ERROR |
| `db_change_remove_on_no_remove_list` | WARNING | `allow_remove=false` 且 lsop=3 | lsop=3 的移除语义是推断，未获可执行证据钉死 → 仅提示；用户数据从未在 allow_remove=false 列表上出现 lsop=3 |
| `db_change_unknown_list_op_shape` | WARNING | list 字段上出现观察数据中不存在的操作形状 | 静态材料无法确认编辑器接受 |
| `db_change_property_unresolved` / `db_change_property_not_decodable_4cc` / `db_change_property_not_numeric` | WARNING/ERROR | 码不在 schema / 不可解码 / 非整数 | 映射缺失时如实报告，不猜测 |
| `db_change_lsop_on_non_list_field` | WARNING | 非列表字段带 lsop | 用户数据未出现，防御性检查 |
| `db_change_add_flag_ambiguous` | WARNING | 多处 schema 定义 allow_add 不一致 | 无法唯一判定 → 不判 ERROR |

ERROR 只在"插入新条目 × 显式 allow_add=false"这一组合出现；`allow_add` 属性缺省按编辑器默认（允许）处理，不产生噪音。

## 4. 回归验证结果

### 4.1 fixture（reports/qa/fixtures/ssds_corner_add.xml）

| 模式 | v2 | v3 |
|---|---|---|
| 默认 | `PASS_WITH_WARNINGS`（0E/1W） | **`FAIL`（1E/2W）**：ERROR `db_change_add_to_no_add_list` @ `/list[db_changes]/record#2`；WARNING = files_list_missing（原有）+ debug_only 聚合 |
| `--tests db` | `PASS_WITH_WARNINGS` | **`FAIL`（1E/2W）**，`database_test_mirror.static_check_summary.errors=1`，审计列为 `DBS-DBCHANGES-PROPERTY-AUDIT` |

报告：`reports/editor_gen/validation_v3_ssds_fixture.json`、`reports/editor_gen/validation_v3_ssds_fixture_db.json`。

### 4.2 用户 8 文件（默认模式 + --tests db）

| 文件 | v2 → v3 默认模式 | 新增 issue |
|---|---|---|
| 世界0.26.1 / 0.3.2 / 0.3.2-球场修复 | 118-119 → 119-120 W，**0 E** | 仅 1×debug_only（Ssds 聚合） |
| 中国入欧洲 | 179 → 179，**0 E** | 无 |
| config / _debug_Csti_alias | 1 → 1 | 无 |
| _debug_Ssds_exchange_test / _debug_Ssds_nested_full | 1 → 2，**0 E** | 1×debug_only |

对照基线 `reports/qa/validation/*.json`；v3 全量输出在 `reports/editor_gen/validation_v3/`（默认）与 `reports/editor_gen/validation_v3_db/`（db 模式）。初版曾对 Nntp/Ntxr/NTRv 等 lsop=1 字段更新误报 unknown shape，修正为"olvl 快照可在 new_value 内"后归零——修正过程本身即验证了 §2 形状结论。

### 4.3 边界 fixture（reports/editor_gen/fixtures/edge_cases_v3.xml）

- `Nagr`（allow_add 缺省）插入新 item → 无 ERROR/WARNING（编辑器允许新增的列表）
- `NTRv`（allow_remove=false）lsop=3 → WARNING `db_change_remove_on_no_remove_list`
- `Ntxr` lsop=9 → WARNING `db_change_unknown_list_op_shape`
- `Cnam` 标量 set（table 3→club 消歧）→ 干净通过
- `Ssds` 带 odvl 的 lsop=0 交换 → 干净通过（仅 debug_only 聚合提示）

## 5. 实现与兼容性

- 新模块 `scripts/editor_change_checks.py`：审计入口 `run_db_change_checks(root, schema_index, issue)`；映射表读 `reports/editor_gen/property_map.json`，**缺失时自动退化为纯 schema 解析**（唯一码仍可判 ERROR——已实测 fixture 在无映射表时仍 FAIL）。
- `scripts/editor_db_tests.py`：`run_database_test_mirror(..., db_changes_audit=None)` 增加可选参数（旧调用签名不变），审计作为 `DBS-DBCHANGES-PROPERTY-AUDIT` 计入 static_checks 与 summary.errors。
- `scripts/editor_validate.py`：所有模式运行审计；结果 JSON 新增 `db_changes_audit`，`validator_version=3`；CLI/输出目录约定不变（默认 `validation/`，db 模式 `validation_v2/` 名称保留以兼容既有文档）。
- `scripts/editor_property_map.py`：重建映射表（含 exe 证据扫描）。
- 与并行分支无路径交叠：新增文件集中在 `reports/editor_gen/`（property_map.json、PROPERTY_MAP.md、VALIDATION_V3.md、fixtures/、validation_v3*/）与上述三个既有校验脚本 + 一个新脚本；未改动 master.json、DBC 解码产物、QA 基线。

## 6. 已知边界

1. lsop=3 与 `insert_or_replace_without_old` 的语义由观察推断，未在可执行层钉死（前者弱 WARNING，后者仅在 allow_add=false 时 ERROR）。
2. Shape A（`value` 直接含 item 字段、无 odvl）无法在 XML 层区分"改既有条目"与"插入重复键条目"，因此不判 ERROR——只能依赖 allow_add=false × 插入形状（lsop=1/nwvl）这一可判定特征。
3. `ADDR/COPY/DELE` 操作信封不做 allow_add 校验（记录级操作的 schema 语义未解）；仅统计与透传。
4. 表号 9/10 的实体细分、表号 55（ADDR 暂存）语义未解，见 PROPERTY_MAP.md §3。
