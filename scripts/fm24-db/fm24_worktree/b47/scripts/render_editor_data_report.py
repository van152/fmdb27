#!/usr/bin/env python3
"""Render the human report from coverage.json and enum_usage.json. Run with python -I."""
import json
import pathlib

ROOT = pathlib.Path.cwd()
D = ROOT / "reports" / "editor_data"
coverage = json.loads((D / "coverage.json").read_text(encoding="utf-8"))
enums = json.loads((D / "enum_usage.json").read_text(encoding="utf-8"))
files = coverage["files"]

def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")

def distribution(value):
    if not value:
        return "—"
    return ", ".join(f"{key}×{count}" for key, count in sorted(value.items()))

def refs_table():
    lines = ["| 文件 | fields 行数 | file_type 分布 | db_changes 记录 | schema 命中率（leaf rows） | schema 缺失 ID 数 |", "|---|---:|---|---:|---:|---:|"]
    for name, item in files.items():
        lines.append(
            f"| `{cell(name)}.xml` | {item['flattened_field_rows']:,} | {cell(distribution(item['file_type_distribution']))} | "
            f"{item['db_changes_record_count']:,} | {item['schema_coverage']['rate_flattened_leaf_rows']:.1%} | {len(item['schema_missing_ids'])} |"
        )
    return "\n".join(lines)


def class_summary_table():
    labels = [
        ("schema_editor_code", "schema 编辑器代码"),
        ("database_4char_code", "schema 数据库四字符码"),
        ("database_4char_candidate", "未定义四字符候选"),
        ("unknown", "非结构性未知"),
        ("structural", "结构性 ID"),
    ]
    lines = ["| 文件 | schema 编辑器码 | schema 数据库码 | 四字符候选 | 未知 | 结构性 |", "|---|---:|---:|---:|---:|---:|"]
    for name, item in files.items():
        c = item["id_class_occurrence_counts"]
        lines.append(f"| `{cell(name)}` | {c.get('schema_editor_code',0):,} | {c.get('database_4char_code',0):,} | {c.get('database_4char_candidate',0):,} | {c.get('unknown',0):,} | {c.get('structural',0):,} |")
    return "\n".join(lines)


def unknown_table():
    rows = []
    for item in coverage["schema_missing_id_manifest"]:
        if item["classes_observed"] == ["structural"]:
            continue
        # Use the largest source as the representative position; all files and up to 8 paths/file are in coverage.json.
        source = max(item["files"], key=lambda name: item["files"][name]["occurrences"])
        example_path = item["files"][source]["sample_paths"][0] if item["files"][source]["sample_paths"] else ""
        category = ", ".join(item["classes_observed"])
        appearances = "; ".join(f"`{cell(name)}`×{info['occurrences']}" for name, info in item["files"].items())
        path_ref = f"`reports/editor_data/{cell(source)}.tree.json` `{cell(example_path)}`"
        rows.append(f"| `{cell(item['id'])}` | {item['occurrences']:,} | {cell(category)} | {appearances} | {path_ref} | {cell(item['possible_semantics'])} |")
    return "\n".join([
        "| ID | 总出现次数 | 分类 | 出现文件及频次 | 代表位置（完整样本见 coverage.json） | 可能语义（非定义） |",
        "|---|---:|---|---|---|---|",
        *rows,
    ])


def record_table(stem):
    lines = ["| # | file_type | year | branch | competition ID 表达 | stages / division_levels |", "|---:|---|---:|---:|---|---:|"]
    for record in files[stem]["file_records"]:
        comp = record["competition"]
        if comp is None:
            comp_text = "—"
        elif comp["encoding"] == "record":
            parts = []
            if comp.get("DBID") is not None:
                parts.append(f"DBID={comp.get('DBID')}")
            if comp.get("marker_value") is not None:
                parts.append(f"id-marker={comp.get('marker_tag')}:{comp.get('marker_value')}")
            if comp.get("competition_tag") is not None:
                parts.append(f"competition={comp.get('competition_tag')}:{comp.get('competition_value')}")
            comp_text = "record(" + ", ".join(parts) + ")"
        else:
            comp_text = f"{comp.get('tag')}={comp.get('value')}"
        count = record["top_level_list_child_counts"]
        lines.append(f"| {record['record_index']} | {cell(record['file_type'])} | {cell(record['year'])} | {cell(record['branch'])} | `{cell(comp_text)}` | {count.get('stages',0)} / {count.get('division_levels',0)} |")
    return "\n".join(lines)


def enum_usage_table():
    fields = ["subs_rules", "type", "stadium_rules", "seeding_method", "priority", "special_date", "repu", "fate", "qualified_type"]
    lines = ["| 字段 ID | enum_ref | 用户文件观察数 / 不同值 | basic comps 观察数 / 不同值 | 观察值样例 |", "|---|---|---:|---:|---|"]
    for code in fields:
        item = enums["enum_fields"].get(code)
        if not item:
            continue
        u = item["observed_user_data"]
        b = item["observed_basic_comps"]
        refs = ", ".join(item["enum_refs"]) or "—"
        vals = []
        for bucket in (u["values"], b["values"]):
            for value in bucket:
                if value["value"] is not None and value["value"] not in vals:
                    vals.append(value["value"])
                if len(vals) >= 5:
                    break
            if len(vals) >= 5:
                break
        lines.append(f"| `{code}` | `{cell(refs)}` | {u['count']:,} / {len(u['values'])} | {b['count']:,} / {len(b['values'])} | `{cell(', '.join(map(str,vals)))}` |")
    return "\n".join(lines)


def enum_ref_fields(ref):
    fields = [x["field_id"] for x in enums["unresolved_enum_tables"][ref]["related_enum_fields"]]
    if ref == "mdjc":
        return "RJ00–RJ48、RJ64（共 50 个 Expected Job 字段）"
    if len(fields) > 6:
        return ", ".join(fields[:5]) + f" …（共 {len(fields)} 个）"
    return ", ".join(fields) if fields else "—"


def unresolved_table():
    lines = ["| 任务指定 enum_ref | 关联字段 ID | 用户数据观察（非定义） | basic comps 观察（非定义） | 当前 master enum 表 |", "|---|---|---|---|---|"]
    for ref, item in enums["unresolved_enum_tables"].items():
        u = item["observed"]["user_data"]
        b = item["observed"]["basic_comps"]
        uvals = ", ".join(str(x["value"]) for x in u["observations"][:8]) or "无"
        bvals = ", ".join(str(x["value"]) for x in b["observations"][:8]) or "无"
        if len(u["observations"]) > 8:
            uvals += f" …（{len(u['observations'])} 种）"
        if len(b["observations"]) > 8:
            bvals += f" …（{len(b['observations'])} 种）"
        count = item["current_master_enum_value_count"]
        status = f"当前有 {count} 项" if count else "当前表无值/未解析"
        lines.append(f"| `{ref}` | `{cell(enum_ref_fields(ref))}` | {u['count']} 次；{cell(uvals)} | {b['count']} 次；{cell(bvals)} | {status} |")
    return "\n".join(lines)


def unresolved_subs_values():
    item = enums["unresolved_enum_tables"]["subs"]
    values = set()
    for dataset in ("user_data", "basic_comps"):
        values.update(x["value"] for x in item["observed"][dataset]["observations"] if x["value"] is not None)
    return "、".join(sorted(values))

world = files["世界0.3.2"]
repair = files["世界0.3.2-球场修复"]
china = files["中国入欧洲"]
world_old = files["世界0.26.1"]
comp_world = world["competition_id_forms"]
comp_china = china["competition_id_forms"]
source_files_table = refs_table()
class_table = class_summary_table()
unknowns = unknown_table()
old_verf_paths = ", ".join(f"`{path}`" for path in world_old["empty_verf_list_paths"])
china_verf_paths = ", ".join(f"`{path}`" for path in china["empty_verf_list_paths"])
duplicate_info = world["exact_duplicate_list_entries"][0]
duplicate_info_paths = "、".join(f"`{path}`" for path in duplicate_info["entry_paths"])
pair_1002872 = next(x for x in comp_world["DBID_to_large_pairs"] if x["DBID"] == "1002872")
pair_1002872_path = pair_1002872["sample_paths"][0]
world_records = record_table("世界0.3.2")
china_records = record_table("中国入欧洲")
enum_table = enum_usage_table()
unresolved = unresolved_table()

report = f"""# FM24 编辑器数据交叉分析与改进建议

> **结论先行：**「世界」系列不是仅有比赛规则的 XML，而是由 1 个 nation、11 个 competition、1 个 parent_comp 记录以及约 1 万条 `db_changes` 数据库补丁共同组成；「中国入欧洲」则有 1 个 international、6 个 competition 和 217 条数据库变更。用户 XML 中确实混用 schema 字段、四字符数据库字段、结构标识与 schema 未定义的序列化字段。竞争赛 ID 可观察到 `DBID ↔ large` 的稳定配对，但没有证据支持通用算术换算。版本顺序以源文件修改时间为准：**世界0.26.1 → 世界0.3.2 → 世界0.3.2-球场修复**。最需要跨赛季回归的是赛程日期/轮数/索引和依赖条件字段；空 `verf`、重复 `info` 条目及不同 competition 引用写法都应纳入自动检查。

## 范围、口径与主要发现

- 先按 `README.md` 的只读约束工作；输入仅使用 `reports/editor_data/index.json`、对应 tree/fields、`reports/editor_schema/master.json`、57 个官方 `basic comps/*.xml` 样例以及源 XML 文件的修改时间元数据。没有启动游戏或编辑器，也没有修改用户 XML/游戏目录。当前 index 仅含 8 个 XML，未包含用户提到的 `工农杯` 文件，因此本报告不对该 Mod 作推断。
- `master.json` 的 `field_codes` 有 **{coverage['meta']['schema_field_code_count']:,}** 个 ID；任务输入指定 15 个未解析 enum_ref。**当前工作区 schema 产物已更新：**`master.json` 的 `meta.enum_refs_unresolved` 现为 {len(coverage['meta']['unresolved_enum_refs_in_current_master'])} 项，`meta.enum_extras_merged.added` 保留任务指定的 15 项，`enum_tables` 为 {coverage['meta']['current_enum_table_count']}。`master.json` 本次读取的修改时间为 {coverage['meta']['schema_file_mtime_local']}，`enum_extras.json` 为 {coverage['meta']['enum_extras_file_mtime_local']}；本报告将 15 项保留为观察目标，并把当前 master enum 表值与用户/basic comps 观察值分开。枚举使用范围合并全局 `field_codes` 中 `type=enum` 与实体/规则组中的 `type=enum` 定义，共 **{enums['meta']['schema_enum_field_id_count']} 个字段 ID**。字段观察按 ID 对齐；诸如 `type` 这种跨上下文复用的 ID 必须结合上下文看。
- `fields.json` 的 `field_rows` 是扁平字段行；空 `list`、`record` 容器需从 `tree.json` 判断。下文路径格式与解析器一致，`#N` 是同一父节点下同 tag 的第 N 个子节点。
- `schema 命中率`同时按扁平叶行、ID 节点统计，定义见 `coverage.json#/meta/classification_policy`。低命中不代表数据无效：世界文件的 `db_changes` 中数据库元数据/属性载荷大量不属于 `field_codes` 的编辑器界面字段。

## 1. 字段 ID 覆盖与 schema 缺失项

### 每个文件的 ID 分类和覆盖率

`schema 编辑器代码` 是 `master.field_codes` 中非数据库实体码；`schema 数据库四字符码` 指 schema location 位于 `database/database/*` 的 4 字符字段；`四字符候选` 是严格按长度/字符形状识别、但 schema 未定义的候选，**不能据此断言它们就是正式数据库码**；结构性 ID 按任务要求优先归为 `files/verf/competition` 等容器/引用标志。

{class_table}

{source_files_table}

表中 `schema 命中率`为扁平叶行的 ID 命中率；字段类型/ID 分类计数是全 tree 节点出现次数，分母不同。

- 叶行 schema 命中率范围为世界三个文件 **22.3%–22.6%**、中国入欧洲 **78.5%**；世界数据被数万条 `db_changes` 的元数据字段拉低。举例：`Ttea` 在 schema 数据库实体中有定义且世界0.3.2 出现 562 次（`reports/editor_data/世界0.3.2.tree.json`：`/list[db_changes]#8/record#13/list[stages]/record/list[teams]#3/record#8/record[team]/large[Ttea]`）；相反，`DBID` 共有 1,586 次，但不在 `master.field_codes`（`reports/editor_data/世界0.3.2.tree.json`：`/list[files]/record/list[division_levels]/record#2/record[competition]/integer[DBID]`）。schema 的 `Cnam`、`NDBC` 存在于 `master.json#/field_codes`，但本批 XML 未观察到这两个 ID。
- `files`、`verf`、`db_changes` 和 `file_type` 是 XML 结构/头部标识，不宜当成缺失的比赛规则字段；`competition` 在 `field_codes` 有规则组定义，但在本 Mod 数据里也承担数据库引用/包装结构角色。例：`/list[files]`、`/list[files]/record/string[file_type]`、`/list[db_changes]#8`、`/list[files]/record/list[division_levels]/record#2/record[competition]`（见相应 `*.tree.json`）。
- 以下表逐个列出 **{sum(any(c != 'structural' for c in x['classes_observed']) for x in coverage['schema_missing_id_manifest'])} 个非纯结构性、未被 `field_codes` 定义的 ID**。每行给出频次、文件、代表 path 和谨慎的语义判断；跨文件完整频次及每文件最多 8 个路径样本见 `reports/editor_data/coverage.json#/schema_missing_id_manifest`。其中很多是底层变更封套/原始数据库字段，名称解释仅是观察或推测。

{unknowns}

## 2. 记录类型与每个数据文件内容

`file_type` 的取值分布是：三个世界文件各为 `nation×1, comp×11, parent_comp×1`；中国入欧洲为 `international×1, comp×6`。其余 `_debug_*`/`config.xml` 没有顶层 `file_type`。记录详情（每条 record 的年份、branch、competition 编码和 stages 数）也存于 `coverage.json#/files/*/file_records`。

### 世界0.3.2.xml（代表性 13 条顶层记录）

{world_records}

### 中国入欧洲.xml（7 条顶层记录）

{china_records}

- `世界0.26.1.xml` 与 `世界0.3.2-球场修复.xml` 采用相同的 13 条顶层记录类别；0.3.2 与修复版的 `files` 区域叶字段路径比较完全一致。三个世界文件根部 `description` 都是 `Nongcha v0.26 - 32 new esports clubs; fictional two-job staff; seven-round League Cup schedule fix`（例如 `世界0.3.2.fields.json:/string[description]#7`），故描述文本也不是版本顺序证据。主文件分别含 10,053 / 10,309 条 `db_changes` 记录；中国入欧洲为 217 条。对应记录数及各条 `file_type` 见 `coverage.json`。
- `_debug_Csti_alias.xml`、`_debug_Ssds_exchange_test.xml`、`_debug_Ssds_nested_full.xml` 各有 1 条 `db_changes`，是编码/别名实验样例，不是完整赛事 Mod；`config.xml` 只有 `boolean[dont_scan]=true`（`reports/editor_data/config.fields.json`：`/boolean[dont_scan]`）。

## 3. competition ID 体系：共现事实与有限推断

### 可观察的写法

- 世界0.3.2 有 **117 个** `<record id="competition">` 包装；117 个形状均为 `unsigned[id] + large[competition] + integer[DBID]`。共有 **21 个**不同的 `(DBID, large)` 配对，配对两侧均无多值冲突。标记值为 `1668246896`；其十六进制是 `0x636f6d70`（ASCII `comp`），因此“这是 competition 表类型标记”是**推断**，证据是包装内重复出现的 `unsigned[id]` 与 `competition` 上下文，不是 schema 对该整数的定义。
- 世界0.3.2 的标量 `competition` 字段共 `large×319、integer×4、unsigned×2`；其中包装内的 large 也计入 scalar 计数。21 个 DBID-large 映射在本文件内重复出现；例如 `DBID=131126 → large=563181881786422`（13 次，`/list[files]/record/list[division_levels]/record#2/record[competition]`），`DBID=1002872 → large=4307302443076984`（`{pair_1002872_path}`）。
- 中国入欧洲有 **137 个** competition record 包装，4 种子字段形状分别为 `integer[id]+integer[competition]` 68 个、`unsigned[id]+integer[competition]` 28 个、`large[competition]+integer[DBID]` 21 个、以及 `unsigned[id]+large[competition]+integer[DBID]` 20 个；总共只观察到 6 个完整 DBID-large 配对，且没有冲突。标量 `competition` 观察为 `integer×96、large×44`。
- 中国入欧洲中，6 个包装 DBID（`90, 93, 94, 95, 100109, 1301388`）均在别处以 `integer[competition]` 观察到；例如包装 `DBID=90 → large=386547056730` 位于 `reports/editor_data/中国入欧洲.tree.json`：`/list[files]#2/record/list[competitions]/record/record[competition]`，integer 形式出现在阶段资格/fate 关联中（`/list[files]#2/record#5/list[stages]/record/list[fate_actions]/record/record[competition]/integer[competition]`）。世界文件中 integer competition 值与 DBID 的交集仅观察到 `130931`。

### 推断边界

**推断：**同一文件中 `DBID` 与 64 位 `large[competition]` 像是两种数据库引用身份表达；世界样例的 21 组无冲突配对、中国样例的 6 组配对支持这种“查表式对应”。世界样例中至少 7 个配对 large 值还在包装外的标量引用中重用；中国样例中至少 2 个 large 值在包装外重用。证据仅限同文件重复共现；**没有证据证明 64 位 large 可由 DBID/unsigned 通过同一公式算出**，也不能把所有 large 直接视作竞争赛主键。保留 `large` 为整数，切勿先转浮点数。完整配对清单及 path 在 `coverage.json#/files/世界0.3.2/competition_id_forms/DBID_to_large_pairs` 与中国对应位置。

## 4. schema enum 字段观察值与任务指定的 enum_ref

- `master.json` 全局 `field_codes` 中 `type=enum` 有 **319** 个代码；加上实体/规则组中定义但不在该集合的 enum field ID，本次观察总表为 **338** 个。用户数据按 ID 共观察到 **{sum(x['observed_user_data']['count'] for x in enums['enum_fields'].values()):,}** 次、官方 basic comps 共 **{sum(x['observed_basic_comps']['count'] for x in enums['enum_fields'].values()):,}** 次（同一 Mod 的版本副本分别计数，不等于独立取值）；`enum_usage.json#/enum_fields` 含每字段值频次及上下文 path。

{enum_table}

- `type` 等字段在不同规则组里复用，表中计数是按 ID 汇总的观察；不能直接把跨上下文值合并成一个正式枚举。`enum_usage.json` 保留 `enum_ref`、来源文件和示例路径，且不把观察值当 schema 定义。
- 下表覆盖任务指定的 15 个 enum_ref 及关联字段。**用户/basic comps 观察不到值不代表值域为空**；只表示本批 XML 未出现关联字段值。当前 `master.enums` 已为其中 14 个表收录 enum_extras 值（另有 `crrp` 表但值未解析）；表中的用户/basic comps 栏仍是单独观察值，绝不把观察当定义。完整值、上下文与当前 schema 表值分栏见 `enum_usage.json#/unresolved_enum_tables`。

{unresolved}

`subs` 是观察样本最多的目标表：关联字段 `subs_rules` 共观察 102 次用户数据（3 个世界版本重复计入 + 中国入欧洲）和 295 次 basic comps，合并观察到 35 种字符串。观察值（不是正式定义）为：`{unresolved_subs_values()}`。例如用户数据 `ten_from_eleven` 位于 `reports/editor_data/世界0.26.1.fields.json`：`/list[files]/record#2/list[stages]/record/string[subs_rules]#6`；官方样例 `five_from_nine_max_three_stoppages` 位于 `resources_modding/comp editor/comp editor/basic comps/arg.xml`：`/record/record[rule_group]/list[league_comps]#5/record#2/string[subs_rules]#3`。

`crrp` 仍是当前 schema 的未解析值表：`master.enums.crrp.values` 为空，provenance 也注明值 ID 未恢复。关联字段 `repu` 在中国入欧洲的数据库变更子树出现 7 次，观察整数为 `14–19`（其中 15 出现 2 次）；例 `reports/editor_data/中国入欧洲.fields.json`：`/list[db_changes]#3/record#106/record[new_value]/record[olvl]/integer[repu]#2`。其他 13 项在本批用户/basic comps 数据中没有关联字段观察值；当前 master 的 enum_extras 表值是另一类证据。

## 5. 版本演进与差异摘要

### 用原 XML 修改时间确认顺序

源文件位于用户目录 `<home>\\Documents\\Sports Interactive\\Football Manager 2024\\editor data\\`。本机文件修改时间（本地时区）为：

| 原 XML | 修改时间 | 判断 |
|---|---|---|
| `世界0.26.1.xml` | `{world_old['source_xml_mtime_local']}` | 较早 |
| `世界0.3.2.xml` | `{world['source_xml_mtime_local']}` | 较新 |
| `世界0.3.2-球场修复.xml` | `{repair['source_xml_mtime_local']}` | 最新 |

因此本次的演进方向是 **世界0.26.1 → 世界0.3.2 → 世界0.3.2-球场修复**，不能按文件名里的 `0.26.1` / `0.3.2` 做语义版本比较。三个 XML 的描述字符串仍是 `Nongcha v0.26 - 32 new esports clubs; fictional two-job staff; seven-round League Cup schedule fix`，也不足以确认真实版本顺序。时间值同时见 `coverage.json#/meta/source_modification_times_local`；顶层 XML `description` 在对应 fields JSON 中。

### 世界0.26.1 → 世界0.3.2

- 扁平行数 **71,366 → 73,521**（净增 2,155）；`db_changes` **10,053 → 10,309**（增加 256 条记录）。path 分区计数为 `db_changes` 叶行 68,688→70,976；`files` 叶行 2,615→2,481。路径差异里列表项发生移动/重排会造成 `#N` 路径新增、删除，不能把 path diff 数直接当语义增删；`coverage.json#/version_diff_path_summaries/0` 保留原始对比。
- 两文件顶层 `file_type` 分布和 13 个顶层记录身份相同；nation 的 division-level `verf` 从空变为 `24.3.0`，root `verf` 也从空变为一个 `24.3.0` 项。旧文件四个空列表的精确位置见 `世界0.26.1.tree.json`：{old_verf_paths}；新版没有空 `verf`。
- 赛程时间有明确变化：DBID `1002872` 的赛程时间从旧文件 `1000` 变为新版 `1930`。旧 path：`世界0.26.1.fields.json:/list[files]/record#3/list[stages]/record/list[schedule]#2/record/record[start_date]/integer[time]#3`；新 path：`世界0.3.2.fields.json:/list[files]/record#5/list[stages]/record/list[schedule]#2/record/record[start_date]/integer[time]#3`。另 `competition=5628191` 的 schedule `number_dates` 从 2 变 3：`世界0.26.1.fields.json:/list[files]/record#12/list[stages]/record/list[schedule]#2/record/integer[number_dates]` → 同 path 的 `世界0.3.2.fields.json` 值 3；多条 match-day/round 时间也同步到 19:30。扁平路径同位置比较得到 81 个 `time` 值变更，谨慎看待受列表重排影响的计数。
- 头部元数据 `XSvC` 从 74 变 109，保存日期字段 `EdDt` 的时间从 17:30 变 20:45；规则组版本仍是 1536。nation competitions 的引用项有重排，所以字段 path 大量错位，不代表新增 694 个规则字段。

### 世界0.3.2 → 世界0.3.2-球场修复

- `files` 区域字段行 **2,481→2,481，新增/删除/同 path 值变更均为 0**；差异集中在 `db_changes`（两侧均 10,309 条记录）。path 比较看到 640 个新增、640 个删除及 32 个同 path `property` 值变更；新增/删除主要是 128 组序列化子树字段别名变化：`id/index/exists` 与 `indx/exis`（以及对应 `capc/seat` 节点结构）。
- 32 个 `property` 值从 `1416852585`（hex `0x54737469`，ASCII `Tsti`）变到 `1131639913`（hex `0x43737469`，ASCII `Csti`），例 `世界0.3.2.fields.json:/list[db_changes]#8/record#218/unsigned[property]` → 修复版同 path。**观察到的是数据库变更属性码/序列化差异，不足以证明球场数据本体发生了 32 项修复**；`_debug_Csti_alias` 也单独出现 `property=1131639913`，只能作为别名实验的旁证。

## 6. 数据质量风险与应当告警的情况

1. **空 `verf` 列表。** 世界0.26.1 有 4 个空列表：{old_verf_paths}；中国入欧洲有一个 root 空列表 {china_verf_paths}。0.3.2 与修复版无空列表。它们可能是可选校验标记，不单凭静态证据判为错误；建议保存后确认编辑器是否自动补版本标记。
2. **完全相同的列表记录。** 世界0.3.2 与修复版均在 `{duplicate_info['list_path']}` 中，重复项为 {duplicate_info_paths}，内容都是 `string[type]=teams_relegated_from`（详见两个 tree JSON）。这是明确的重复序列化项，需确认是重复约束还是误复制。
3. **同一比赛引用有多种编码。** 中国入欧洲同一引用 ID 同时观察到 integer 值与 DBID/large 包装配对；世界数据既有 `large[competition]=130931` 标量，也有包装形式。映射有样本支持但不完整，编辑时不要直接将 `integer`、`DBID`、`large` 互换。
4. **0 / -1 是候选 sentinel，不是普遍错误。** 按数值解析统计，世界0.3.2 有 681 个数值 0、4 个 -1；中国入欧洲有 393 个 0、30 个 -1。样例：`中国入欧洲.fields.json:/list[files]#2/record#5/list[stages]#3/record#5/list[rounds]#4/record#2/integer[next_round_for_winner]#5=-1` 与 `next_round_for_loser=-1`；`last_day_of_season_stage_index=-1` 亦见 record#2/record#5。按名称这些可能表示“无后续轮次/未设置”，但 schema 未定义，改动前要核对索引基准和其他引用。
5. **大整数主要是引用值，仍有精度风险。** 超过 `2^53` 的值在世界0.3.2 观察到 10,925 个，绝大多数是 `large[db_unique_id]`、`large[Ttea]`、`large[competition]` 等；例 `8591399182143243348` 位于 `世界0.3.2.fields.json:/list[files]/record/list[competitions]#2/record#11/record[competition]/large[competition]`。它们不是仅因“大”就可判坏值；处理工具必须用 64 位/任意精度整数，避免 JavaScript Number / 浮点舍入。

## 7. 跨赛季验证建议与尚未使用的 schema 字段

### 高风险改动：逐组验证依赖条件

| 风险组 | schema 依赖证据 | 用户数据证据 | 建议 |
|---|---|---|---|
| 赛程日期、轮数、日期数量 | `master.json#/rule_groups/advanced\\stage.xml/0/fields/17`：`schedule` 依赖 `type=league`；`.../fields/23`：`rounds` 依赖 `type=cup`。`advanced\\league schedule.xml` 的 start/end date、fixture_dates 存在互斥依赖。 | 0.26.1→0.3.2 改动 `time`，且 `5628191` 的 `number_dates` 2→3；前述 fields path。 | 每季检查 `number_dates` 与 schedule 日期项数量、rounds、首末日期、日期偏移和时间一致；改 type 时重新核对相应 schedule/rounds 列表是否仍适用。 |
| hidden/条件字段 | `master.json#/rule_groups/basic league fixture rules.xml/0/fields/0`：`subs_rules` 依赖 `type != inactive`，且 `hidden_dependencies: use_game_rules=active_comp`；`basic league format.xml/0/fields/12` 的 priority 也有 hidden dependency。 | `subs_rules` 在各赛季/子比赛中反复出现；已观察值含 `ten_from_eleven`、`five_from_twelve_max_three_stoppages`。 | 对 `use_game_rules`、`type` 改动前后分别检查隐藏字段值；不能只看 XML 中存在就认为该条件下编辑器/游戏会使用它。隐藏依赖是 schema 中的 UI 条件证据，不等价于已证明游戏运行时行为。 |
| 晋级、降级、跨赛事衔接 | `master.json#/rule_groups/advanced\\cup fate actions.xml` 中 `new_fate`、`next_division`、`stage` 的依赖按 `type`/`new_fate` 切换；`advanced\\stage teams.xml` 中 team source 字段也依赖 `id`。 | 中国入欧洲大量使用 `fate_actions`、`promotion/relegation`、`next_round_for_winner/loser`；并出现 -1 索引候选。 | 每个晋级/降级分支至少验证一个赛季完整闭环：名额数、落位、目标 competition/stage、获胜/失败下一轮；避免只改某一个 index。 |
| 子联赛与父级分配 | `master.json#/rule_groups/basic league settings.xml/0/fields/0`：`child_competitions` 依赖 `has_sub_divisions=true`；`advanced\\comp.xml` 的 `stages` 还受 `file_type`/其他标志约束。 | 世界文件含 `parent_comp`、`child_competitions` 和区域分配选项。 | 调整 `has_sub_divisions`、parent/child 或 `file_type` 时，同步核对 child 数、division level、parent 引用与球队分配；保留子级赛事 ID 映射表。 |
| 年份循环和索引 | entity/rule-group schema 中 `year/year_interval/base_year/start_year_offset/end_year_offset` 及 fixture date 相关条件依赖成组出现；`fixture_rules_index`、`discipline_index` 是显式索引型字段。 | 世界文件同时含 2000 与 2022 年份记录；中国文件含 2015/2016/2018 等年份和多个 branch。 | 至少做连续两个赛季的日期/球队晋级回归；字段列表重排后重查 `fixture_rules_index`、`discipline_index`、stage/round 索引，不要以当前赛季能载入作为结论。 |

### 当前 XML 未用、但值得考虑的 schema 能力

以下字段在 8 个用户 XML 的 ID 集中未观察到；路径均是 `master.json#/rule_groups/...` 的定义位置，不代表一定适合当前 Mod：

- **国际赛晋级/系数**：`number_qualifying_teams`、`coefficient_points_for_win`、`coefficient_points_for_draw`、`coefficient_points_for_stage_achievement`（`basic stage.xml`）；适合检查“中国队加入欧洲体系”后资格名额与系数是否需要自定义。
- **联赛拆分和禁升**：`teams_not_for_promotion`（`basic league format.xml`）；`split_date`、`break_periods`、`matches_type`（`basic league dates.xml`）。如果联赛要分段、冬歇或限制预备队升级，可先对照官方样例。
- **比赛阶段控制**：`time_2`、`number_qualifying_teams` 和 coefficient 字段（`basic stage.xml`）；适用于两回合第二场时间、下一阶段名额与系数积分。
- **资金/历史/处理链**：`gate_money_pooled`、`tv_money_pooled`、`fixture_plan`、`process_results_into_stage`、`store_league_history_add_table_stats_from_stage`、`store_league_history_position_offset`、`store_league_history_start_team_index` 等尚未观察到（`advanced\\league.xml`；`store_league_history` 本身在用户数据中出现，不列为未使用）；适合评估跨阶段资金池、统计/历史继承。
- **跨赛事复用**：`joint_competition`、`team_pool`（`advanced\\stage.xml`）尚未出现；如果要让多个杯赛共享球队池或联合抽签，可阅读它们的 dependencies 后再试。

## 8. 交付文件与复核

- 本报告：`reports/EDITOR_DATA_ANALYSIS.md`
- ID 分类、逐文件频次、schema 命中率、所有 schema 缺失 ID 位置/语义、competition 配对、空列表/重复/数值风险与版本 path diff：`reports/editor_data/coverage.json`
- enum 字段实际观察值、来源上下文、15 个 unresolved enum_ref 的关联字段及观察值：`reports/editor_data/enum_usage.json`
- 可复跑分析脚本：`python -I scripts/editor_data_analysis.py`；可单独重渲染报告：`python -I scripts/render_editor_data_report.py`。

**限制：**静态分析只说明本机解析产物和官方样例中观察到什么；未运行编辑器/游戏，因此没有验证 Mod 实际载入、赛季推进或字段运行时语义。未解析 enum_ref 的观察值不等于其完整允许值，DBID-large 对应关系也只在本批同文件反复配对内成立。
"""

out = ROOT / "reports" / "EDITOR_DATA_ANALYSIS.md"
out.write_text(report, encoding="utf-8")
print("WROTE", out, out.stat().st_size)
