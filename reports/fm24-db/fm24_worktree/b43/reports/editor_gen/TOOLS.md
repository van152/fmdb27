# FM24 editor data XML 工具

仅处理工作区输出与用户提供的 XML；源文件、游戏目录和用户文档均只读。工具依赖 Python 3.12 标准库，不依赖第三方包。

## 1. 校验：`editor_validate.py`

```powershell
# 校验一个文件
python -I scripts/editor_validate.py "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2.xml"

# 不带输入参数时，扫描用户 editor data 目录下的全部 *.xml
python -I scripts/editor_validate.py
```

报告默认写入 `reports/editor_gen/validation/<文件名>.json`。可用 `--schema` 指定 schema、`--out-dir` 指定工作区内的报告目录；单文件时可用 `--output` 指定报告文件。工具不会把报告写回源文件目录。

可选 v2 模式保持 v1 默认行为不变：

```powershell
python -I scripts/editor_validate.py --tests db
```

该模式默认写入独立目录 `reports/editor_gen/validation_v2/`，并在 JSON 添加 `database_test_mirror`：包含 10 个 database-test XML 来源的测试分类，以及身份、stage index、显式 count/list、nation club bounds 和局部引用审计的静态子集。详情见 `reports/editor_schema/DB_TESTS.md` 与 `reports/editor_gen/VALIDATION_V2.md`。

**v3（当前版本）**：无论是否带 `--tests db`，校验器都会审计 `db_changes` 信封（`db_changes_audit`，见 `VALIDATION_V3.md`）：`property` 按 4 字符码解码并映射到 schema 字段，`allow_add=false` 列表上的新增条目报 ERROR，`debug_only=true` 目标报强 WARNING，未知操作形状报 WARNING。映射表由 `editor_property_map.py` 生成（`reports/editor_gen/property_map.json`；缺失时自动退化为纯 schema 唯一码解析）。

## 1b. property 映射表构建：`editor_property_map.py`

```powershell
python -I scripts/editor_property_map.py
```

从用户 XML 树、DBC wire 解码与 basic comps 资源收集全部 `property` 码，按大端 4cc 解码并对照 schema 生成：

- `reports/editor_gen/property_map.json`（机读全量：字段映射、表号→实体、操作码、未解清单、exe 静态证据）
- `reports/editor_gen/PROPERTY_MAP.md`（方法、覆盖率、lsop 语义观察结论）

检查范围：XML 语法/容器形状、schema 字段代码、可确定的标量类型与数值格式、可映射的 enum 值、具有 `list_item_fields` 定义的列表结构，以及可在同一 record 内求值的 `dependencies` / `hidden_dependencies`（`field`、`equals`、`not_equals`、`exists`）。未知字段按代码聚合并保留样例路径，避免超大 XML 产生重复海量诊断。

## 2. 语义 diff：`editor_diff.py`

```powershell
python -I scripts/editor_diff.py `
  "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2.xml" `
  "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2-球场修复.xml"
```

默认生成 JSON 与 Markdown 到 `reports/editor_gen/diffs/`。对齐键优先使用 `file_type + DBID/uid/large ID`，再使用顶层 database key；无身份的记录用源顺序兜底。包含 `<list id="files">` 以外的根级元数据（例如 `db_changes`），并将其作为合成的 `__document_metadata__` 记录参与比较。无身份列表项按索引匹配，因此仅重排此类列表可能表现为字段变化。

可用 `--out-dir`、`--json-out`、`--markdown-out` 覆盖输出位置，所有输出路径必须位于工作区内。完整字段变更在 JSON 中；Markdown 为避免过长最多列出前 500 条变更。

## 3. 生成/增量修改：`editor_gen.py`

增量模式保留原 XML 的其他内容，只定位一条记录并更新指定路径。示例 spec：

```json
{
  "mode": "patch",
  "operations": [
    {
      "match": {"file_type": "comp", "DBID": 131126},
      "set": {
        "base_year": 2001,
        "stages[0]/type": "league"
      }
    }
  ]
}
```

`match` 必须唯一；`DBID` / `uid` 结合 `file_type` 时按该顶层记录自身身份匹配，不会因其他记录引用同一 DBID 而误选。`set` 的键为 `/` 分隔的字段 ID 路径；`list_id[索引]/field_id` 用来选列表记录。更新已有标量时保留 XML tag；新增普通标量可显式写 `{"tag":"integer","value":123}`。ID-shaped 字段必须显式提供 tag/节点，生成器不会猜测其 integer/unsigned/large 写法。容器字段可提供完整节点，例如 `{"tag":"list","children":[...]}`。

```powershell
python -I scripts/editor_gen.py `
  --base "<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.2.xml" `
  --spec reports/editor_gen/my_patch.json `
  --out reports/editor_gen/output/世界-修改版.xml
```

新建模式可用简写 `records`，或直接提供 XML 树：

```json
{
  "mode": "skeleton",
  "records": [
    {"file_type": "nation", "fields": {"nation": {"tag": "integer", "value": 110}}}
  ]
}
```

```powershell
python -I scripts/editor_gen.py `
  --spec reports/editor_gen/new_world.json `
  --out reports/editor_gen/output/new_world.xml
```

生成器每次都会调用 `editor_validate.py`。有 ERROR 时返回非零；当前 gate 是 0 ERROR，WARNING 不阻止生成但会原样保留在 validation JSON 中，作为明确的 schema/依赖豁免，不会被隐瞒。`--validation-out` 可指定工作区内的校验报告路径。

### ID 假设与接口

增量修改沿用 base XML 中同一对象原有的 ID 表达；本轮**不推导、不自动分配** large ID、unsigned ID 或 DBID。骨架节点可用 `{"tag":"large","id":"competition","generate_id":"competition"}` 显式请求 ID。调用方可通过 `--id-provider FILE.py:function` 注入函数，签名为 `function(kind: str, context: dict) -> str | int`；未提供 provider 时该请求会明确失败。具体 ID 体系仍待并行分支③的结论校准。

## 校验分级

- **ERROR**：XML 不可解析/根结构损坏；整数、布尔等值格式错误；在 schema 类型/enum 可唯一确定时出现不匹配；可映射的 `list_item_fields` 结构违反定义。生成器遇到 ERROR 会失败。
- **WARNING**：字段代码不在当前抽取 schema、同一代码跨实体/规则组存在多种序列化、enum 表无法唯一映射、依赖条件未满足、或输入是没有 `files` 列表的 config/debug 片段。WARNING 表示“静态材料无法确定”，不自动等同于坏文件。
- **PASS**：无 ERROR/WARNING；**PASS_WITH_WARNINGS**：无 ERROR，但存在上述未确定项；**FAIL**：至少一个 ERROR。

依赖检查只在同一 record 有足够字段值时做保守求值；无法由 XML 层面判断的条件不会猜测。schema 覆盖缺口和规则组布局复用会使一部分 type/enum 检查降级为 WARNING。`--tests db` 的静态镜像只对明确约束产生额外 ERROR；fallback identity 冲突仅附加 review 元数据，overlay 外部引用不当作坏引用；stage index 不做连续性/唯一性推断。游戏规则测试中阶段衔接、晋降级平衡、ORDB 对照及完整赛季/赛程结果仍属 exe_only/runtime_only。

## 边界与限制

1. **官方导入尚未验证**：生成 XML 是否能被官方赛前编辑器导入尚未实测。工具只承诺按可提取 schema 的范围生成并通过本校验器，不承诺游戏/编辑器接受或运行效果正确。
2. **schema 覆盖声明**：`master.json` 来自 `comp editor.fmx` 资源，可能遗漏编辑器 UI 或运行时中的字段。README/schema 报告摘要为 289 张枚举表；当前 `master.json` 的 `meta.enum_tables` 计数为 304（包含后续合并/索引口径），工具使用文件当前内容，不人为裁剪。
3. **容器限制**：`afe.` 的 `.fmf` 二进制加密/混淆尚未破解（另一分支处理中）。本工具产物是 XML，不是 `.fmf`；不启动游戏/editor、不写 `.fmf`。
