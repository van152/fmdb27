# FM24 官方 basic comps 样例：规则模式观察

- 样本：**56 个国家 XML**（`config.xml` 单独排除）；文件：`arg.xml`, `aus.xml`, `aut.xml`, `bel.xml`, `blr.xml`, `bra.xml`, `bul.xml`, `can.xml`, `chi.xml`, `chn.xml`, `col.xml`, `cro.xml`, `cze.xml`, `den.xml`, `eng.xml`, `esp.xml`, `fin.xml`, `fra.xml`, `ger.xml`, `gib.xml`, `gre.xml`, `hkg.xml`, `hun.xml`, `idn.xml`, `ind.xml`, `irl.xml`, `isl.xml`, `isr.xml`, `ita.xml`, `jpn.xml`, `kor.xml`, `lva.xml`, `mas.xml`, `mex.xml`, `ned.xml`, `nir.xml`, `nor.xml`, `per.xml`, `pol.xml`, `por.xml`, `rou.xml`, `rsa.xml`, `rus.xml`, `sco.xml`, `sgp.xml`, `sin.xml`, `srb.xml`, `sui.xml`, `svk.xml`, `svn.xml`, `swe.xml`, `tur.xml`, `ukr.xml`, `uru.xml`, `usa.xml`, `wal.xml`。
- 数据：`resources_modding/comp editor/comp editor/basic comps/*.xml`；字段解释来自 `reports/editor_schema/master.json`；XML 解析复用 `scripts/modding_editor_xml.py::parse_file()`。
- 重要边界：这是本机编辑器资源副本的静态样例，不等于完整赛事数据库或规则引擎定义。实例数与国家数分开报告；值是 XML 原值，尤其奖金没有币种统一，`-1` 等 sentinel 不做语义猜测。

## 赛制类型与分类

国家主类是按国家文件内活跃 `league_comps` / `cup_comps` 记录计算；`type=inactive` 的联赛记录不计入活跃联赛。覆盖类型可以重叠。

| 类别 | 国家数 / 样本 | 解释 |
|---|---:|---|
| 纯联赛 | 2 / 56 | 有活跃联赛记录，没有杯赛记录 |
| 联赛 + 杯赛 | 54 / 56 | 两类记录均存在 |
| 仅杯赛 | 0 / 56 | 有杯赛、没有活跃联赛 |
| 未识别活跃赛事 | 0 / 56 | 本样例规则组未找到活跃联赛/杯赛 |
| 明确分组阶段标记 | 0 / 56 | 只认 `number_groups>1` 或 round `type` 含 group；不按多轮杯赛推断 |
| 杯赛 round 列表含多于一条 | 39 / 56 | 结构上有多轮；不代表分组赛 |
| required_teams 中出现非本地 nation 代理 | 3 / 56（`fra`, `sgp`, `sin`） | nation 既非 `-1` 也非本文件 nation；是线索，不足以证明实际参赛池 |

### 骨架解读

- **纯联赛**：以 `rule_group/league_comps[*]` 为最小骨架。升降级字段并非每个层级都出现，顶级/底级、附加赛和层级链接要单独设计。
- **联赛 + 杯赛**：两个集合并列；杯赛 `rounds` 是轮次记录，不自动表示 group stage。
- **多阶段 / 分组**：basic stage schema 含 `number_groups`、`number_qualifying_teams` 等，但观察样例中是否出现由上表单独计数；骨架标为 schema-derived，不将 schema 能力误称为样例惯例。
- **跨国参赛**：使用 nation/team/competition 资格来源字段的 schema 骨架。统计只用 `required_teams` nation 字段代理，跨国规则可能以别的方式编码，未观测不能证明不存在。

## 固定惯例（严格判定）

严格条件：字段在全部国家样本都有值、每个国家的该字段只有一个 distinct value、且各国值一致。结构上同一字段可能在不同 competition 有多个值，因此即使覆盖 56 国也不会被误报成固定值。

| 字段 | 固定原值 | 覆盖 | 总实例 |
|---|---:|---:|---:|
| `ignore_minor_teams` | `false` | 56 / 56 国 | 1070 |
| `number_extra_lower_teams_to_be_promoted` | `0` | 56 / 56 国 | 201 |

### 跨国同值集合（结构线索）

字段在 56 国的 distinct-value 集合相同（各国集合可含多个值）；这不是单项字段值恒定：

| 字段 | 覆盖 | 每国共同值集合（最多 12 项） |
|---|---:|---|
| `ignore_minor_teams` | 56 / 56 | `false` |
| `number_extra_lower_teams_to_be_promoted` | 56 / 56 | `0` |

## 设计自由度与取值分布

以下为按 XML 字段实例统计的原始值；国家数表示至少出现该值的国家数。分布不是推荐值或规则边界。

| 字段 | 国家覆盖 | 实例 | 常见原值（国家数 / 实例数） |
|---|---:|---:|---|
| `number_rounds` | 56 / 56 | 201 | `2`（42 国 / 148 条）, `1`（7 国 / 29 条）, `3`（8 国 / 10 条）, `4`（7 国 / 10 条）, `0`（2 国 / 4 条） |
| `minimum_number_teams` | 56 / 56 | 1310 | `10`（32 国 / 142 条）, `16`（29 国 / 113 条）, `12`（32 国 / 111 条）, `2`（7 国 / 111 条）, `14`（22 国 / 101 条）, `8`（18 国 / 81 条）, `0`（21 国 / 69 条）, `4`（12 国 / 69 条） |
| `maximum_number_teams` | 56 / 56 | 1310 | `-1`（54 国 / 606 条）, `16`（29 国 / 112 条）, `18`（22 国 / 83 条）, `10`（16 国 / 80 条）, `20`（19 国 / 79 条）, `14`（18 国 / 78 条）, `12`（21 国 / 72 条）, `0`（6 国 / 22 条） |
| `promotion_places` | 35 / 56 | 91 | `1`（23 国 / 55 条）, `2`（20 国 / 29 条）, `4`（3 国 / 3 条）, `3`（2 国 / 2 条）, `6`（2 国 / 2 条） |
| `relegation_places` | 48 / 56 | 197 | `2`（34 国 / 77 条）, `1`（21 国 / 40 条）, `3`（18 国 / 40 条）, `4`（11 国 / 17 条）, `5`（2 国 / 8 条）, `6`（4 国 / 4 条）, `8`（4 国 / 4 条）, `12`（2 国 / 2 条） |
| `number_extra_lower_teams_to_be_promoted` | 56 / 56 | 201 | `0`（56 国 / 201 条） |
| `number_teams` | 54 / 56 | 195 | `0`（29 国 / 51 条）, `2`（29 国 / 30 条）, `10`（2 国 / 10 条）, `12`（4 国 / 10 条）, `8`（3 国 / 9 条）, `64`（8 国 / 8 条）, `32`（6 国 / 6 条）, `16`（4 国 / 5 条） |
| `subs_rules` | 56 / 56 | 295 | `five_from_nine_max_three_stoppages`（27 国 / 76 条）, `five_from_twelve_max_three_stoppages`（14 国 / 59 条）, `five_from_seven_max_three_stoppages`（17 国 / 47 条）, `three_from_seven`（5 国 / 16 条）, `five_from_nine_max_three_stoppages_and_extra_time_sub`（13 国 / 15 条）, `five_from_ten_max_three_stoppages`（5 国 / 13 条）, `five_from_seven`（4 国 / 10 条）, `five_from_seven_max_three_stoppages_and_extra_time_sub`（8 国 / 10 条） |
| `winner_prize_money` | 39 / 56 | 888 | `-1`（34 国 / 570 条）, `0`（6 国 / 30 条）, `10000`（4 国 / 20 条）, `9823`（1 国 / 14 条）, `15000`（2 国 / 8 条）, `30000`（3 国 / 8 条）, `450`（1 国 / 8 条）, `5000`（4 国 / 8 条） |
| `loser_prize_money` | 39 / 56 | 888 | `-1`（37 国 / 604 条）, `0`（7 国 / 70 条）, `3125`（1 国 / 14 条）, `30000`（3 国 / 8 条）, `6000`（2 国 / 8 条）, `80000`（1 国 / 8 条）, `1500`（3 国 / 6 条）, `112360`（1 国 / 4 条） |
| `appearance_money` | 39 / 56 | 888 | `-1`（35 国 / 746 条）, `0`（6 国 / 40 条）, `8575`（2 国 / 8 条）, `8000`（2 国 / 6 条）, `10290`（1 国 / 4 条）, `1447848`（1 国 / 4 条）, `1457690`（1 国 / 4 条）, `2407761`（1 国 / 4 条） |

### 按语义集合分开的分布

以下区分国家级联赛记录、杯赛记录与杯赛轮次；某字段的同名记录可能在不同模板上下文含义不同。

#### `league_comps`

| 字段 | 国家覆盖 | 实例 | 常见原值 |
|---|---:|---:|---|
| `minimum_number_teams` | 56 / 56 | 166 | `16`（19 国 / 34 条）, `18`（16 国 / 24 条）, `12`（15 国 / 23 条）, `20`（13 国 / 18 条）, `14`（12 国 / 13 条）, `10`（9 国 / 13 条）, `24`（2 国 / 6 条）, `9`（5 国 / 5 条） |
| `maximum_number_teams` | 56 / 56 | 166 | `16`（20 国 / 36 条）, `18`（16 国 / 25 条）, `12`（15 国 / 22 条）, `20`（15 国 / 21 条）, `14`（10 国 / 14 条）, `10`（9 国 / 12 条）, `24`（2 国 / 6 条）, `15`（3 国 / 3 条） |
| `number_rounds` | 56 / 56 | 128 | `2`（42 国 / 97 条）, `1`（7 国 / 10 条）, `4`（7 国 / 10 条）, `3`（8 国 / 10 条）, `0`（1 国 / 1 条） |
| `promotion_places` | 35 / 56 | 55 | `2`（20 国 / 29 条）, `1`（16 国 / 19 条）, `4`（3 国 / 3 条）, `3`（2 国 / 2 条）, `6`（2 国 / 2 条） |
| `relegation_places` | 48 / 56 | 112 | `2`（32 国 / 44 条）, `1`（17 国 / 24 条）, `3`（13 国 / 16 条）, `4`（10 国 / 13 条）, `8`（4 国 / 4 条）, `6`（4 国 / 4 条）, `18`（2 国 / 2 条）, `10`（1 国 / 1 条） |
| `number_extra_lower_teams_to_be_promoted` | 56 / 56 | 128 | `0`（56 国 / 128 条） |
| `subs_rules` | 56 / 56 | 128 | `five_from_nine_max_three_stoppages`（26 国 / 50 条）, `five_from_seven_max_three_stoppages`（16 国 / 29 条）, `five_from_twelve_max_three_stoppages`（13 国 / 22 条）, `five_from_ten_max_three_stoppages`（5 国 / 9 条）, `five_from_seven`（3 国 / 3 条）, `five_from_eleven_max_three_stoppages`（2 国 / 3 条）, `three_from_five`（1 国 / 2 条）, `five_from_five`（1 国 / 2 条） |

#### `cup_comps`

| 字段 | 国家覆盖 | 实例 | 常见原值 |
|---|---:|---:|---|
| `number_teams` | 54 / 56 | 165 | `0`（29 国 / 48 条）, `2`（29 国 / 30 条）, `64`（8 国 / 8 条）, `32`（6 国 / 6 条）, `12`（3 国 / 4 条）, `16`（3 国 / 4 条）, `4`（3 国 / 3 条）, `40`（3 国 / 3 条） |
| `winner_prize_money` | 0 / 56 | 0 | 未观测 |
| `loser_prize_money` | 0 / 56 | 0 | 未观测 |
| `appearance_money` | 0 / 56 | 0 | 未观测 |
| `subs_rules` | 49 / 56 | 94 | `five_from_nine_max_three_stoppages`（12 国 / 18 条）, `five_from_nine_max_three_stoppages_and_extra_time_sub`（13 国 / 15 条）, `five_from_seven_max_three_stoppages_and_extra_time_sub`（8 国 / 9 条）, `five_from_seven_max_three_stoppages`（5 国 / 9 条）, `five_from_twelve_max_three_stoppages`（6 国 / 8 条）, `three_from_five_and_extra_time_sub`（3 国 / 5 条）, `five_from_twelve_max_three_stoppages_and_extra_time_sub`（4 国 / 4 条）, `three_from_seven`（4 国 / 4 条） |

#### `cup_rounds`

| 字段 | 国家覆盖 | 实例 | 常见原值 |
|---|---:|---:|---|
| `type` | 0 / 56 | 0 | 未观测 |
| `number_matches` | 39 / 56 | 403 | `8`（38 国 / 70 条）, `4`（39 国 / 69 条）, `1`（39 国 / 66 条）, `2`（39 国 / 64 条）, `16`（36 国 / 55 条）, `32`（14 国 / 18 条）, `20`（6 国 / 8 条）, `40`（4 国 / 7 条） |
| `number_legs` | 39 / 56 | 403 | `1`（38 国 / 362 条）, `2`（17 国 / 41 条） |
| `number_replays` | 39 / 56 | 403 | `0`（39 国 / 392 条）, `1`（2 国 / 11 条） |
| `number_qualifying_teams` | 0 / 56 | 0 | 未观测 |
| `winner_prize_money` | 39 / 56 | 403 | `-1`（34 国 / 261 条）, `0`（6 国 / 13 条）, `10000`（4 国 / 9 条）, `9823`（1 国 / 5 条）, `5000`（4 国 / 4 条）, `450`（1 国 / 4 条）, `15000`（2 国 / 3 条）, `30000`（3 国 / 3 条） |
| `loser_prize_money` | 39 / 56 | 403 | `-1`（37 国 / 276 条）, `0`（7 国 / 28 条）, `3125`（1 国 / 7 条）, `6000`（2 国 / 4 条）, `1500`（3 国 / 3 条）, `30000`（3 国 / 3 条）, `80000`（1 国 / 3 条）, `4288`（2 国 / 2 条） |
| `appearance_money` | 39 / 56 | 403 | `-1`（35 国 / 341 条）, `0`（6 国 / 17 条）, `8575`（2 国 / 4 条）, `8000`（2 国 / 3 条）, `2407761`（1 国 / 2 条）, `858`（1 国 / 1 条）, `3001`（1 国 / 1 条）, `18007`（1 国 / 1 条） |
- `winner_prize_money` 正值尺度（n=129）：最小 450，中位数 11,000.0，最大 11,261,043；未按币种/汇率归一，不是推荐奖金。
- `loser_prize_money` 正值尺度（n=99）：最小 596，中位数 14,000.0，最大 4,826,161；未按币种/汇率归一，不是推荐奖金。
- `appearance_money` 正值尺度（n=45）：最小 858，中位数 10,000.0，最大 2,407,761；未按币种/汇率归一，不是推荐奖金。

### 名单、外籍与工作许可

- 在此 basic-comps 样例集合中，`squad_fixture_rules` 的非空配置记录：0 条（涉及 0 国）；permit 相关字段/开关可观察值：0 条（涉及 0 国）。
- `fixture_rules` 列表本身出现在 56 / 56 国；其空 record 占位共 942 条，不能据此断言已设置具体限制。
- Schema 的 `squad_fixture_rules` 列表项 enum `ssqs` 包含非欧盟/外籍球员上限及本土培养条件；但样例没有具体配置值，因此**不能给出这些限制的国家分布或典型数值**。工作许可 schema 暴露了若干 record 型策略入口和一个欧盟外业余球员开关；record 内部未在 master.json 此定义中展开，需在编辑器检查。

## Schema 对齐与验证警告

- 每个国家字段保留 `xml_tag`、原值/类型化值、schema 字段代码、类型、出处、enum ref/解析值以及 dependencies/hidden_dependencies（如 schema 有提供）。
- 同一字段代码可能在多个规则组定义中重用：输出记录 `contextual_match_ambiguous`、首选出处与备选出处；不将上下文启发式伪装成唯一映射。
- 某些 enum 字段的规则组定义未提供 `enum_ref`。此时保留原值并附警告，不从值名称猜枚举表。
- schema dependencies 仅转录静态字段依赖，不等于已运行编辑器验证；实际约束需在官方编辑器检查并通过赛季模拟验证。
- 全样例字段分布见 `templates.json` 的 `patterns.field_profiles`；结构化逐国记录见 `country_samples`。

## 重跑

```powershell
py -3.12 -I D:\tmp\fm24\scripts\modding_rule_templates.py
```
