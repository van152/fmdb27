# preset spec 格式与 id-provider 契约

`editor_preset_to_spec.py` 产出的 spec JSON 是 `editor_gen.py`（skeleton 模式）可直接消费的格式，
外加若干供总装⑩使用的元数据区。本文件是格式参考；转换规则、保真率与 unknown 清单见
`../PRESET_CONVERSION.md`。

## 顶层结构

```json
{
  "mode": "skeleton",                  // editor_gen 识别的模式
  "meta": { ... },                     // 溯源 + id-provider 指向 + 预设信封元数据
  "parameters": { ... },               // 可参数化的标量（season_year / branch / version / base_year）
  "records": [ { "file_type": "comp", "fields": { ... } } ],   // editor_gen skeleton 简写
  "structured": { ... },               // 无编辑器 XML 落点的结构化数据（历史冠军、赛季分段）
  "db_references": [ ... ],            // 全部 DB 引用清单（kind / provider_key / fallback 值）
  "passthrough": { ... },              // 未映射字段的完整账本（计数 + 样本路径）
  "conversion_report": { ... }         // 保真计数、推断/部分映射说明、converter notes
}
```

editor_gen 只读 `mode` 与 `records`（或 `root`）；其余顶层键是转换层账本，随 spec 一起保存，
供人读与总装⑩二次处理。字段值统一是显式节点 spec
`{"tag": "integer|string|boolean|unsigned|unsigned_large|large|record|list", "id": <field code>, "value": ...}`
（`record`/`list` 用 `children`），不依赖 editor_gen 的类型推断。

## parameters（可参数化标量）

| 参数 | 来源 | 写入 XML 的字段 | 说明 |
|---|---|---|---|
| `season_year` | 预设 `styr`（`--season-year` 可覆盖） | comp `year` | 赛季起始年；日期记录内部的 year 分量保持 2000/2001（相对 `base_year`），与编辑器 XML 约定一致 |
| `branch` | 预设 comps.txt branch（`--branch` 可覆盖） | comp `branch` | 编辑器规则组族号；模板转换默认沿用预设自己的族号 |
| `version` | 默认 1000（`--version` 可覆盖） | comp `version` | 用户自建 comp 记录中的众数取值（999 亦见于真实文件） |
| `base_year` | 预设 `bsyr` | comp `base_year` | 相对日期基年（2000） |

## 日期语义与基准

- 具体日历记录中的 preset `mont` 与赛季窗口 `dtrn.stmn/enmn` 均用 **1-based month ID**：1=Jan…12=Dec，转换到 XML `month` / `date_range.start_month/end_month` 的人类可读拼法。两者含义不同，但本轮证据不支持 0-based season offset。
- `dyow` 是 1=Sun…7=Sat，转为 XML `day_of_week="sun"`…`"sat"`。
- 年份仍为 base-year 2000 相对模板值。独立裁决、用户 XML / editor.exe 静态证据及回归日期差异见 `../../editor_presets/DATE_BASE_VERDICT.md`。

## records[0].fields（comp 记录）

字段顺序即生成顺序：`competition`(DB 引用) → `branch`/`version` → `type`/`level`/`year`/
`year_interval`/`date_range`/`base_year` → `ranking_level_info`(rkli 席位表) → `stages`
(阶段→轮次树) → `teams`/`nation_list`/`registered_teams` → `typical_prize_money`(typz) →
`description` 等。

## structured（无编辑器落点的结构化数据）

- `history`：历年冠军（`nati` 引用 + 年份 + `Chsl`/`natl` 子表）。所有引用同时登记进
  `db_references`。
- `season_splits`：预设 `ftcl` 冬歇/分段窗口（stdt/endt + 标签）。
- 阶段级奖金变体（`lwpz`/`drpz`/`tppr`）等在 passthrough 中保值。

## db_references 与 generate_id

所有 ID 形状的值（competition DBID / uid、rkli 的 stage-name DBID、nation Nnat）都以
`{"tag": ..., "id": ..., "generate_id": "<kind>"}` 节点写出，生成期由
`editor_gen --id-provider FILE.py:function` 注入函数解析：

```
provide(kind: str, context: dict) -> str | int
```

- `kind`：`competition_uid` | `competition_dbid` | `stage_name_dbid` | `nation_nnats`。
- `context`：editor_gen 传入的遍历状态（`mode`、`parent_tag`、`parent_id`、`node_tag`、
  `node_id`）。提供方按 `(kind | parent_id | node_id)` 键、文档序第 n 次出现解析——转换器
  以同一顺序生成，因此调用序列确定。
- 生成的每预设 provider `<preset>.id_provider.py` 为 faithful 模式：返回预设自带记录值
  （官方模板对真实 DB 记录的引用，不虚构协会 ID）。`placeholder_id_provider.py` 是同接口的
  占位分配器演示（预留 3.00e9-3.01e9 区段），总装⑩接入真实 DB 时替换为自己的分配器即可。
- 注意：rkli 的复合 stage-name 引用里 `stgn`（u48）与 `DBID` 是一对；faithful provider
  保持二者一致。若 provider 重分配 DBID，需要同时重写 `stgn`（spec 的 `db_references`
  列出了全部取值对，供重写脚本使用）。

## passthrough（未映射字段账本）

每个字段码：`occurrences` + 最多 40 条样本（`path`/wire type/`v`）。值语义未证实的容器
（`dats`、`stvd`、`AfxD`、`FxSt`、`cftp`、`hlps`、`MtTv`、`fxds`…）整块保留于此，不写入
XML。总装⑩可用它做增量映射：补一条映射规则 → 重跑转换器即可，不影响已验收部分。

## 重跑

```powershell
python -I scripts/editor_preset_to_spec.py reports/editor_presets/presets_semantics/<preset>.json
python -I scripts/editor_gen.py --spec reports/editor_gen/preset_specs/<preset>.spec.json `
  --out reports/editor_gen/preset_specs/output/<preset>.xml `
  --id-provider reports/editor_gen/preset_specs/<preset>.id_provider.py:provide `
  --validation-out reports/editor_gen/preset_specs/validation/<preset>.json
```
