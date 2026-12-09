# 使用规则模板库起步架空赛事（FM24）

## 这份库是什么

模板库从编辑器自带 basic comps 中解析 **56 个国家样例**，保留国家规则组的嵌套 record/list 结构，并将字段与 `reports/editor_schema/master.json` 对齐。逐国字段、分布、骨架和字段 schema 在 [`rule_templates/templates.json`](rule_templates/templates.json)；人读模式分析在 [`rule_templates/patterns.md`](rule_templates/patterns.md)。

它是起步参考，不是可直接导入的 XML 生成器，也不是游戏规则语义的完整定义。样例来源于本机编辑器资源副本；没有执行编辑器验证。字段代码的 enum ref、schema dependencies 与歧义提示请以 JSON 为准。

## 模板目录

| ID | 类型 | 样例数 | 证据级别 |
|---|---|---:|---|
| `pure_league` | 纯联赛 / 国内联赛 | 2 国 | observed_pattern |
| `league_plus_cup` | 联赛 + 杯赛 | 54 国 | observed_pattern |
| `multi_stage_group` | 多阶段 / 分组赛 | 0 国 | schema_derived_skeleton |
| `cross_national_participants` | 跨国参赛 / 多国资格来源 | 3 个代理文件 | schema_derived_with_sample_proxy |
| `cup_knockout` | 单败 / 多轮淘汰杯赛 | 54 国 | observed_pattern |

注：跨国模板是 schema-derived skeleton；样例数只是非本地 nation 字段代理，不是确认的跨国赛事。多阶段分组骨架在样例中没有明确 group 标记。纯联赛分类按样例中是否有杯赛记录判定，不能把样例覆盖当成现实赛事分类。

## 起步步骤

1. **选骨架，不复制样例 ID。** 在 `templates.json` 选择 `pure_league`、`league_plus_cup`、`multi_stage_group`、`cross_national_participants` 或 `cup_knockout`。从编辑器新建规则组/赛事，按骨架重建。数据库对象（国家、俱乐部、比赛）ID 是本机样例的链接值，不能直接搬到新 Mod。
2. **先建国家和参赛球队。** 建立目标国家、俱乐部及 competition 数据库记录；为每一级联赛设参赛来源与队伍上下限。`required_teams` 中的 `competition`/`nation` 是链接参数，需指向有效对象；不要把 `-1` sentinel 按字面改成比赛 ID。
3. **确定联赛规模和赛程。** 改 `minimum_number_teams`、`maximum_number_teams`、`number_rounds`、日期/比赛日。轮次与队伍数须能形成有效赛程；跨自然年/非自然年赛制要单独检查日期。
4. **闭合升降级链。** 在相邻 division 中协调 `promotion_places` 与 `relegation_places`，再决定附加赛、降级保护、底级无降级、扩军和多分区晋级。字段缺省不等于规则引擎默认值；按编辑器字段条件填写。
5. **加杯赛或多阶段。** 为杯赛填赛事 ID、人数、rounds/stages、每轮比赛数、回合数、晋级人数与赛程；分组阶段要配置分组数、组赛轮次及晋级来源。杯赛 `rounds` 多条只是多轮，不自动是分组赛。
6. **设名单和比赛规则。** 修改替补规则、`match_fixture_rules`、`squad_fixture_rules`、最大名单等参数。其 `ssqs` enum 包含非欧盟/外籍球员上限和本土培养条件；但 basic comps 国家样例没有可统计的具体配置值。工作许可 schema 暴露 record 策略入口和欧盟外业余球员开关，完整嵌套结构、依赖条件及枚举需在规则组面板确认。
7. **奖金按币种重设。** `winner_prize_money` / `loser_prize_money` / `appearance_money` 是样例原值，报表未做汇率换算；`-1`/`0` 的引擎含义未在此推断。选择目标联赛币种并按 editor 可接受范围填写。
8. **验证和跨赛季测试。** 在官方赛前编辑器运行该规则组的规则验证；修复无效参赛来源、升降级数不平衡、日期冲突和未闭合阶段。随后新建测试存档至少模拟一个完整赛季及赛季切换，检查球队数量、升降级、资格赛、奖金、名单注册与赛程。规则模板静态解析本身不证明能通过验证。

## 示例：虚构的“海湾联赛”

以下数值纯属示例参数，不是官方样例或推荐配置：

- 顶级联赛：16 队，双循环，2 队直接降级；字段示例：`minimum_number_teams=16`、`maximum_number_teams=16`、`number_rounds=2`、`relegation_places=2`。
- 次级联赛：18 队，双循环，2 队直接升级；与顶级联赛的 `promotion_places`/`relegation_places` 对齐。若另设升级附加赛，按编辑器实际支持的 playoff 结构单独添加，不把晋级名额简单重复计数。
- 国内杯：32 队单场淘汰；每轮用一条 stage/round 记录，明确参赛队来源、比赛数、比赛规则和晋级数。奖金按虚构国家货币设置。
- 名单规则：例如注册名单上限 25 人、允许的本土/青训条件由 squad selection rule enum 指定；先在 schema 中沿字段 `squad_fixture_rules` 检查 enum ref 和 dependencies。不要从样例没出现的字段猜具体枚举。

## 统计和 schema 提醒

- 样例国家主类：纯联赛 2、联赛+杯赛 54、仅杯赛 0、未识别活跃赛事 0（样本总数 56）。
- 明确分组标记 0 国；required-team 非本地 nation 代理 3 个文件（fra, sgp, sin）。代理判定只依 XML 字段，不是游戏中参赛资格的确认。
- basic-comps 名单规则记录 0 条、工作许可可观察配置 0 条。缺少字段/值是“未观测”，不意味着规则不存在或默认关闭。
- `templates.json` 每个 schema 匹配包含 field code、schema 类型、出处、enum ref/值解码及 dependencies；有多个同名定义时会提示 ambiguity 并给出备选。
- Schema dependencies 是提示而不是完整验证器；用官方编辑器验证并在新存档中模拟。

## 重跑

```powershell
py -3.12 -I D:\tmp\fm24\scripts\modding_rule_templates.py
```
