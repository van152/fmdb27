# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\resources_modding\comp editor\comp editor\basic comps\eng.xml`
- SHA256：`44232104e4646c0fdd04310079b22c470678dc2b833f7885b94e9c31b96df5e7`
- 格式：`basic_nation_rules`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：316 条；待核实 1 条；结构错误 0 条

> 这是静态规则解释，不代表官方编辑器通过验证，也不代表实际赛季模拟结果。

## 适用边界

- 静态解释，不运行 FM24 游戏或官方编辑器验证器。
- 未显式出现的字段不等于默认 0/false 或规则不存在。
- 本解释器不复原引擎隐藏执行器、赛事动态资格/跨赛季结算。
- schema 条件依赖并非充分验证，候选约束超界只标记 review。
- spec.json 仅描述已映射字段；其 passthrough 必须一并审阅。

## 已恢复的引擎机器码规则

- **LEAGUE-REQ-BACKUP**：The engine calculates a team-count change and emits this error when the corresponding required-team row has an unset 0xFFFF sentinel in a 16-bit slot. The required-teams schema independently identifies backup_teams as Fallback Number Of Teams. The exact structure-offset-to-field mapping remains a high-confidence cross-reference, not a fully recovered struct definition.
  - 函数：sub_1408DDCC0 (0x1408DDCC0-0x1408DE313)；引用地址：0x1408DE168；错误字符串地址：0x1418DC76B
  - 证据级别：high_cross_evidence
- **STAGE-DUP-INDEX**：A negative/invalid stage index is rejected separately. For a non-negative index already in the current stage array, the engine calls an existing-stage virtual predicate at vtable offset +640 and reports a duplicate only when that predicate returns false. This is not a proven unconditional uniqueness rule; the predicate's exact meaning remains to be recovered.
  - 函数：sub_140981550 (0x140981550-0x140981F66)；引用地址：0x140981E38；错误字符串地址：0x1418D9BCC
  - 证据级别：direct_control_flow_partial_predicate
- **REQ-STAGE-GAMES-RANGE**：The engine independently checks actual maximum and actual minimum league games against the stage's expected lower/upper range, and reports invalid number of league games if the aggregate minimum exceeds the maximum. The runtime expected-range fields have not yet been mapped to exact XML field codes.
  - 函数：sub_140C68830 (0x140C68830-0x140C6921A)；引用地址：0x140C68A35；错误字符串地址：0x14192668F
  - 证据级别：direct_control_flow
- **REQ-TEAMS-RANKING**：The engine resolves each ranking-level row to a matching league stage, obtains that stage's expected team count, sums the resolved counts, and compares the sum with the actual competition team-list count. A mismatch emits this error.
  - 函数：sub_140934CF0 (0x140934CF0-0x140935C27)；引用地址：0x140934F90；错误字符串地址：0x14193D710
  - 证据级别：direct_control_flow
- **REQ-RANKING-STAGE-RESOLVE**：The ranking resolver scans the competition stage array, filters candidate stages by type and several virtual predicates, and calls a stage method to derive the expected count. If no suitable league stage resolves for a ranking-level row, it emits this error. The individual virtual predicate meanings are not yet recovered.
  - 函数：sub_14093B0C0 (0x14093B0C0-0x14093B675)；引用地址：0x14093B0C0；错误字符串地址：0x1418F642F
  - 证据级别：direct_control_flow_partial_virtual_predicates

## 输入结构

```json
{
  "nation": 765,
  "required_teams": 40,
  "league_comps": 7,
  "secondary_league_comps": 0,
  "cup_comps": 11,
  "fixture_rules": 26,
  "cup_rounds": 36,
  "facts": 316,
  "leaf_scalar_occurrences": 1401,
  "named_field_occurrences": 1478,
  "not_yet_interpreted_occurrences": 12,
  "issue_counts": {
    "error": 0,
    "review": 1,
    "warning": 0
  }
}
```

## 国家 765（basic）

- **国家级规则**：nation=765，version=3569。
  - 原字段：`/rule_group/nation`，`/rule_group/version`
- **参赛需求**：required_teams：40 条显式记录。
  - 原字段：`/rule_group/required_teams`
  - 限制：仅为 XML 条目数，不等同于引擎生效数量。
- **比赛日规则**：fixture_rules：26 条显式记录。
  - 原字段：`/rule_group/fixture_rules`
  - 限制：仅为 XML 条目数，不等同于引擎生效数量。
- **顶层联赛**：league_comps：7 条显式记录。
  - 原字段：`/rule_group/league_comps`
  - 限制：仅为 XML 条目数，不等同于引擎生效数量。
- **次级联赛**：secondary_league_comps：0 条显式记录。
  - 原字段：`/rule_group/secondary_league_comps`
  - 限制：仅为 XML 条目数，不等同于引擎生效数量。
- **杯赛**：cup_comps：11 条显式记录。
  - 原字段：`/rule_group/cup_comps`
  - 限制：仅为 XML 条目数，不等同于引擎生效数量。

### 联赛 DBID 11

- **联赛范围**：赛事 DBID=11，level=0；参赛队规模下限=20、上限=20。
  - 原字段：`/rule_group/league_comps[0]/competition`，`/rule_group/league_comps[0]/level`，`/rule_group/league_comps[0]/minimum_number_teams`，`/rule_group/league_comps[0]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[0]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[0]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：20 队、相互比赛 2 次：理论每队 38 场、总共 380 场。
  - 原字段：`/rule_group/league_comps[0]/minimum_number_teams`，`/rule_group/league_comps[0]/maximum_number_teams`，`/rule_group/league_comps[0]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接降级名额（原字段）**：relegation_places=3。
  - 原字段：`/rule_group/league_comps[0]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[0]/number_extra_lower_teams_to_be_promoted`
- **下级联赛引用**：lower_division=12。
  - 原字段：`/rule_group/league_comps[0]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-12。
  - 原字段：`/rule_group/league_comps[0]/start_date`
- **起止日期**：end_date=2024-5-19。
  - 原字段：`/rule_group/league_comps[0]/end_date`
- **换人规则**：联赛换人规则字段为 five_from_nine_max_three_stoppages。
  - 原字段：`/rule_group/league_comps[0]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → own_match。
  - 原字段：`/rule_group/league_comps[0]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[0]/match_days`
- **国家级参赛人数约束**：固定人数约束：必须恰好 20 队。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[0]/competition`，`/rule_group/required_teams[0]/minimum_number_teams`，`/rule_group/required_teams[0]/maximum_number_teams`，`/rule_group/required_teams[0]/use_min_or_max`，`/rule_group/required_teams[0]/next_season`，`/rule_group/required_teams[0]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：由 minimum 与 maximum 相等直接得出。
- **备用球队数**：backup_teams 原值=20（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[0]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 12

- **联赛范围**：赛事 DBID=12，level=1；参赛队规模下限=24、上限=24。
  - 原字段：`/rule_group/league_comps[1]/competition`，`/rule_group/league_comps[1]/level`，`/rule_group/league_comps[1]/minimum_number_teams`，`/rule_group/league_comps[1]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[1]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[1]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：24 队、相互比赛 2 次：理论每队 46 场、总共 552 场。
  - 原字段：`/rule_group/league_comps[1]/minimum_number_teams`，`/rule_group/league_comps[1]/maximum_number_teams`，`/rule_group/league_comps[1]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接晋级名额（原字段）**：promotion_places=2。
  - 原字段：`/rule_group/league_comps[1]/promotion_places`
  - Schema：`basic league format.xml#bslf:promotion_places`
- **直接降级名额（原字段）**：relegation_places=3。
  - 原字段：`/rule_group/league_comps[1]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[1]/number_extra_lower_teams_to_be_promoted`
- **上级联赛引用**：upper_division=11。
  - 原字段：`/rule_group/league_comps[1]/upper_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **下级联赛引用**：lower_division=13。
  - 原字段：`/rule_group/league_comps[1]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[1]/start_date`
- **起止日期**：end_date=2024-5-26。
  - 原字段：`/rule_group/league_comps[1]/end_date`
- **换人规则**：联赛换人规则字段为 five_from_nine_max_three_stoppages。
  - 原字段：`/rule_group/league_comps[1]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → own_match → games_won → goals_for_away → discipline_red_3_yellow_1。
  - 原字段：`/rule_group/league_comps[1]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[1]/match_days`
- **国家级参赛人数约束**：固定人数约束：必须恰好 24 队。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[1]/competition`，`/rule_group/required_teams[1]/minimum_number_teams`，`/rule_group/required_teams[1]/maximum_number_teams`，`/rule_group/required_teams[1]/use_min_or_max`，`/rule_group/required_teams[1]/next_season`，`/rule_group/required_teams[1]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：由 minimum 与 maximum 相等直接得出。
- **备用球队数**：backup_teams 原值=24（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[1]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 13

- **联赛范围**：赛事 DBID=13，level=2；参赛队规模下限=24、上限=24。
  - 原字段：`/rule_group/league_comps[2]/competition`，`/rule_group/league_comps[2]/level`，`/rule_group/league_comps[2]/minimum_number_teams`，`/rule_group/league_comps[2]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[2]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[2]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：24 队、相互比赛 2 次：理论每队 46 场、总共 552 场。
  - 原字段：`/rule_group/league_comps[2]/minimum_number_teams`，`/rule_group/league_comps[2]/maximum_number_teams`，`/rule_group/league_comps[2]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接晋级名额（原字段）**：promotion_places=2。
  - 原字段：`/rule_group/league_comps[2]/promotion_places`
  - Schema：`basic league format.xml#bslf:promotion_places`
- **直接降级名额（原字段）**：relegation_places=4。
  - 原字段：`/rule_group/league_comps[2]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[2]/number_extra_lower_teams_to_be_promoted`
- **上级联赛引用**：upper_division=12。
  - 原字段：`/rule_group/league_comps[2]/upper_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **下级联赛引用**：lower_division=14。
  - 原字段：`/rule_group/league_comps[2]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[2]/start_date`
- **起止日期**：end_date=2024-5-18。
  - 原字段：`/rule_group/league_comps[2]/end_date`
- **换人规则**：联赛换人规则字段为 five_from_seven_max_three_stoppages。
  - 原字段：`/rule_group/league_comps[2]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → own_match → games_won → goals_for_away → discipline_red_3_yellow_1。
  - 原字段：`/rule_group/league_comps[2]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[2]/match_days`
- **国家级参赛人数约束**：固定人数约束：必须恰好 24 队。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[2]/competition`，`/rule_group/required_teams[2]/minimum_number_teams`，`/rule_group/required_teams[2]/maximum_number_teams`，`/rule_group/required_teams[2]/use_min_or_max`，`/rule_group/required_teams[2]/next_season`，`/rule_group/required_teams[2]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：由 minimum 与 maximum 相等直接得出。
- **备用球队数**：backup_teams 原值=24（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[2]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 14

- **联赛范围**：赛事 DBID=14，level=3；参赛队规模下限=24、上限=24。
  - 原字段：`/rule_group/league_comps[3]/competition`，`/rule_group/league_comps[3]/level`，`/rule_group/league_comps[3]/minimum_number_teams`，`/rule_group/league_comps[3]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[3]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[3]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：24 队、相互比赛 2 次：理论每队 46 场、总共 552 场。
  - 原字段：`/rule_group/league_comps[3]/minimum_number_teams`，`/rule_group/league_comps[3]/maximum_number_teams`，`/rule_group/league_comps[3]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接晋级名额（原字段）**：promotion_places=3。
  - 原字段：`/rule_group/league_comps[3]/promotion_places`
  - Schema：`basic league format.xml#bslf:promotion_places`
- **直接降级名额（原字段）**：relegation_places=2。
  - 原字段：`/rule_group/league_comps[3]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[3]/number_extra_lower_teams_to_be_promoted`
- **上级联赛引用**：upper_division=13。
  - 原字段：`/rule_group/league_comps[3]/upper_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **下级联赛引用**：lower_division=109201。
  - 原字段：`/rule_group/league_comps[3]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[3]/start_date`
- **起止日期**：end_date=2024-5-19。
  - 原字段：`/rule_group/league_comps[3]/end_date`
- **换人规则**：联赛换人规则字段为 five_from_seven_max_three_stoppages。
  - 原字段：`/rule_group/league_comps[3]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → own_match → games_won → goals_for_away → discipline_red_3_yellow_1。
  - 原字段：`/rule_group/league_comps[3]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[3]/match_days`
- **国家级参赛人数约束**：固定人数约束：必须恰好 24 队。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[3]/competition`，`/rule_group/required_teams[3]/minimum_number_teams`，`/rule_group/required_teams[3]/maximum_number_teams`，`/rule_group/required_teams[3]/use_min_or_max`，`/rule_group/required_teams[3]/next_season`，`/rule_group/required_teams[3]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：由 minimum 与 maximum 相等直接得出。
- **备用球队数**：backup_teams 原值=24（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[3]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 109201

- **联赛范围**：赛事 DBID=109201，level=4；参赛队规模下限=24、上限=24。
  - 原字段：`/rule_group/league_comps[4]/competition`，`/rule_group/league_comps[4]/level`，`/rule_group/league_comps[4]/minimum_number_teams`，`/rule_group/league_comps[4]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[4]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[4]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：24 队、相互比赛 2 次：理论每队 46 场、总共 552 场。
  - 原字段：`/rule_group/league_comps[4]/minimum_number_teams`，`/rule_group/league_comps[4]/maximum_number_teams`，`/rule_group/league_comps[4]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接晋级名额（原字段）**：promotion_places=1。
  - 原字段：`/rule_group/league_comps[4]/promotion_places`
  - Schema：`basic league format.xml#bslf:promotion_places`
- **直接降级名额（原字段）**：relegation_places=4。
  - 原字段：`/rule_group/league_comps[4]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[4]/number_extra_lower_teams_to_be_promoted`
- **上级联赛引用**：upper_division=14。
  - 原字段：`/rule_group/league_comps[4]/upper_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **下级联赛引用**：lower_division=150990。
  - 原字段：`/rule_group/league_comps[4]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[4]/start_date`
- **起止日期**：end_date=2024-5-4。
  - 原字段：`/rule_group/league_comps[4]/end_date`
- **换人规则**：联赛换人规则字段为 three_from_five。
  - 原字段：`/rule_group/league_comps[4]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → games_won → own_match。
  - 原字段：`/rule_group/league_comps[4]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[4]/match_days`
- **国家级参赛人数约束**：固定人数约束：必须恰好 24 队。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[4]/competition`，`/rule_group/required_teams[4]/minimum_number_teams`，`/rule_group/required_teams[4]/maximum_number_teams`，`/rule_group/required_teams[4]/use_min_or_max`，`/rule_group/required_teams[4]/next_season`，`/rule_group/required_teams[4]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：由 minimum 与 maximum 相等直接得出。
- **备用球队数**：backup_teams 原值=24（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[4]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 150990

- **联赛范围**：赛事 DBID=150990，level=5；参赛队规模下限=24、上限=24。
  - 原字段：`/rule_group/league_comps[5]/competition`，`/rule_group/league_comps[5]/level`，`/rule_group/league_comps[5]/minimum_number_teams`，`/rule_group/league_comps[5]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=active_comp。
  - 原字段：`/rule_group/league_comps[5]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **循环次数**：number_rounds=2：schema 释义为每两队相遇的次数。
  - 原字段：`/rule_group/league_comps[5]/number_rounds`
  - Schema：`basic league format.xml#bslf:number_rounds`
- **理论循环赛场次**（计算推导）：24 队、相互比赛 2 次：理论每队 46 场、总共 552 场。
  - 原字段：`/rule_group/league_comps[5]/minimum_number_teams`，`/rule_group/league_comps[5]/maximum_number_teams`，`/rule_group/league_comps[5]/number_rounds`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`，`basic league format.xml#bslf:number_rounds`
  - 限制：按标准完整循环赛计算；并非实际赛程保证。
- **直接晋级名额（原字段）**：promotion_places=2。
  - 原字段：`/rule_group/league_comps[5]/promotion_places`
  - Schema：`basic league format.xml#bslf:promotion_places`
- **直接降级名额（原字段）**：relegation_places=8。
  - 原字段：`/rule_group/league_comps[5]/relegation_places`
  - Schema：`basic league format.xml#bslf:relegation_places`
- **额外低级别升级队数**：number_extra_lower_teams_to_be_promoted=0。
  - 原字段：`/rule_group/league_comps[5]/number_extra_lower_teams_to_be_promoted`
- **上级联赛引用**：upper_division=109201。
  - 原字段：`/rule_group/league_comps[5]/upper_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **下级联赛引用**：lower_division=158186。
  - 原字段：`/rule_group/league_comps[5]/lower_division`
  - 限制：引用值不意味着对应赛事已存在；名额可能叠加附加赛或跨组规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[5]/start_date`
- **起止日期**：end_date=2024-5-5。
  - 原字段：`/rule_group/league_comps[5]/end_date`
- **换人规则**：联赛换人规则字段为 three_from_five。
  - 原字段：`/rule_group/league_comps[5]/subs_rules`
- **排名排序**：排序字段依次为 goal_difference → goals_for → games_won → own_match。
  - 原字段：`/rule_group/league_comps[5]/sort_rules`
  - Schema：`basic league format.xml#bslf:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/rule_group/league_comps[5]/match_days`
- **国家级参赛人数约束**：minimum=-1，maximum 原始值=-1。官方 Schema 对“只设置 minimum”的定义是必须达到该最小值；样本中的 -1 按候选未设置上限哨兵保留，不作普通数值上限。 next_season=false。 ignore_minor_teams=false。
  - 原字段：`/rule_group/required_teams[5]/competition`，`/rule_group/required_teams[5]/minimum_number_teams`，`/rule_group/required_teams[5]/maximum_number_teams`，`/rule_group/required_teams[5]/use_min_or_max`，`/rule_group/required_teams[5]/next_season`，`/rule_group/required_teams[5]/ignore_minor_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:competition`，`advanced\required teams.xml#rqtm.required_teams[]:minimum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:maximum_number_teams`，`advanced\required teams.xml#rqtm.required_teams[]:use_min_or_max`，`advanced\required teams.xml#rqtm.required_teams[]:next_season`
  - 限制：min-only 语义来自 advanced required-teams Schema；basic XML 的 -1 到运行时字段的精确映射仍待单独验证。
- **备用球队数**：backup_teams 原值=48（Schema 名称：Fallback Number Of Teams）。
  - 原字段：`/rule_group/required_teams[5]/backup_teams`
  - Schema：`advanced\required teams.xml#rqtm.required_teams[]:backup_teams`
  - 引擎代码：LEAGUE-REQ-BACKUP (sub_1408DDCC0 @ 0x1408DE168)
  - 限制：引擎会在联赛规模实际发生变化且该备用值未设置时报告错误；仅凭区间可变不等于已经触发错误。

### 联赛 DBID 158186

- **联赛范围**：赛事 DBID=158186，level=未指定；参赛队规模下限=21、上限=22。
  - 原字段：`/rule_group/league_comps[6]/competition`，`/rule_group/league_comps[6]/minimum_number_teams`，`/rule_group/league_comps[6]/maximum_number_teams`
  - Schema：`basic league format.xml#bslf:minimum_number_teams`，`basic league format.xml#bslf:maximum_number_teams`
- **规则启用配置**：use_game_rules=lower_division。
  - 原字段：`/rule_group/league_comps[6]/use_game_rules`
  - 限制：编辑器字段值，不等于引擎已接受或运行此规则。
- **起止日期**：start_date=2023-8-5。
  - 原字段：`/rule_group/league_comps[6]/start_date`
- **起止日期**：end_date=2024-6-1。
  - 原字段：`/rule_group/league_comps[6]/end_date`

### 杯赛 DBID 1301426

- **杯赛配置**：赛事 DBID=1301426，类型=main_cup，format=cup，number_teams=276。
  - 原字段：`/rule_group/cup_comps[0]/competition`，`/rule_group/cup_comps[0]/type`，`/rule_group/cup_comps[0]/format`，`/rule_group/cup_comps[0]/number_teams`
- **换人规则**：杯赛换人规则字段为 three_from_seven_max_three_stoppages_plus_one_et_sub。
  - 原字段：`/rule_group/cup_comps[0]/subs_rules`
- **比赛规则**：杯赛比赛规则字段为 extra_time, pen, 10_yards_for_dissent。
  - 原字段：`/rule_group/cup_comps[0]/match_rules`
- **轮次记录**：显式定义了 11 轮；不能将轮次记录直接视为分组阶段。
  - 原字段：`/rule_group/cup_comps[0]/rounds`

#### 逐轮配置（11 条）

**第 1 轮**（`/rule_group/cup_comps[0]/rounds[0]`）

- **轮次参数**：第 1 轮：本轮新加入球队=160；场次=80；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[0]/number_extra_teams`，`/rule_group/cup_comps[0]/rounds[0]/number_matches`，`/rule_group/cup_comps[0]/rounds[0]/number_legs`，`/rule_group/cup_comps[0]/rounds[0]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-sep-16。
  - 原字段：`/rule_group/cup_comps[0]/rounds[0]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 3375。
  - 原字段：`/rule_group/cup_comps[0]/rounds[0]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1125。
  - 原字段：`/rule_group/cup_comps[0]/rounds[0]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[0]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/rule_group/cup_comps[0]/rounds[1]`）

- **轮次参数**：第 2 轮：本轮新加入球队=0；场次=40；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[1]/number_extra_teams`，`/rule_group/cup_comps[0]/rounds[1]/number_matches`，`/rule_group/cup_comps[0]/rounds[1]/number_legs`，`/rule_group/cup_comps[0]/rounds[1]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-sep-30。
  - 原字段：`/rule_group/cup_comps[0]/rounds[1]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 5625。
  - 原字段：`/rule_group/cup_comps[0]/rounds[1]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1875。
  - 原字段：`/rule_group/cup_comps[0]/rounds[1]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[1]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/rule_group/cup_comps[0]/rounds[2]`）

- **轮次参数**：第 3 轮：本轮新加入球队=24；场次=32；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[2]/number_extra_teams`，`/rule_group/cup_comps[0]/rounds[2]/number_matches`，`/rule_group/cup_comps[0]/rounds[2]/number_legs`，`/rule_group/cup_comps[0]/rounds[2]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-oct-14。
  - 原字段：`/rule_group/cup_comps[0]/rounds[2]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 9375。
  - 原字段：`/rule_group/cup_comps[0]/rounds[2]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 3125。
  - 原字段：`/rule_group/cup_comps[0]/rounds[2]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[0]/rounds[2]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 8 轮未在 Markdown 展开，JSON 仍保留全量。

### 杯赛 DBID 1301427

- **杯赛配置**：赛事 DBID=1301427，类型=cup，format=cup，number_teams=92。
  - 原字段：`/rule_group/cup_comps[1]/competition`，`/rule_group/cup_comps[1]/type`，`/rule_group/cup_comps[1]/format`，`/rule_group/cup_comps[1]/number_teams`
- **换人规则**：杯赛换人规则字段为 five_from_nine_max_three_stoppages。
  - 原字段：`/rule_group/cup_comps[1]/subs_rules`
- **比赛规则**：杯赛比赛规则字段为 pen, 10_yards_for_dissent。
  - 原字段：`/rule_group/cup_comps[1]/match_rules`
- **轮次记录**：显式定义了 7 轮；不能将轮次记录直接视为分组阶段。
  - 原字段：`/rule_group/cup_comps[1]/rounds`

#### 逐轮配置（7 条）

**第 1 轮**（`/rule_group/cup_comps[1]/rounds[0]`）

- **轮次参数**：第 1 轮：本轮新加入球队=72；场次=36；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[1]/rounds[0]/number_extra_teams`，`/rule_group/cup_comps[1]/rounds[0]/number_matches`，`/rule_group/cup_comps[1]/rounds[0]/number_legs`，`/rule_group/cup_comps[1]/rounds[0]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-aug-8。
  - 原字段：`/rule_group/cup_comps[1]/rounds[0]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 5000。
  - 原字段：`/rule_group/cup_comps[1]/rounds[0]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[0]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[0]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/rule_group/cup_comps[1]/rounds[1]`）

- **轮次参数**：第 2 轮：本轮新加入球队=12；场次=24；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[1]/rounds[1]/number_extra_teams`，`/rule_group/cup_comps[1]/rounds[1]/number_matches`，`/rule_group/cup_comps[1]/rounds[1]/number_legs`，`/rule_group/cup_comps[1]/rounds[1]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-aug-29。
  - 原字段：`/rule_group/cup_comps[1]/rounds[1]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 7000。
  - 原字段：`/rule_group/cup_comps[1]/rounds[1]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[1]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[1]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/rule_group/cup_comps[1]/rounds[2]`）

- **轮次参数**：第 3 轮：本轮新加入球队=8；场次=16；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[1]/rounds[2]/number_extra_teams`，`/rule_group/cup_comps[1]/rounds[2]/number_matches`，`/rule_group/cup_comps[1]/rounds[2]/number_legs`，`/rule_group/cup_comps[1]/rounds[2]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-sep-26。
  - 原字段：`/rule_group/cup_comps[1]/rounds[2]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 10000。
  - 原字段：`/rule_group/cup_comps[1]/rounds[2]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[2]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[1]/rounds[2]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 4 轮未在 Markdown 展开，JSON 仍保留全量。

### 杯赛 DBID 1301428

- **杯赛配置**：赛事 DBID=1301428，类型=super_cup，format=cup，number_teams=2。
  - 原字段：`/rule_group/cup_comps[2]/competition`，`/rule_group/cup_comps[2]/type`，`/rule_group/cup_comps[2]/format`，`/rule_group/cup_comps[2]/number_teams`
- **换人规则**：杯赛换人规则字段为 six_from_nine。
  - 原字段：`/rule_group/cup_comps[2]/subs_rules`
- **比赛规则**：杯赛比赛规则字段为 pen, 10_yards_for_dissent。
  - 原字段：`/rule_group/cup_comps[2]/match_rules`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 1301429

- **杯赛配置**：赛事 DBID=1301429，类型=cup，format=cup，number_teams=64。
  - 原字段：`/rule_group/cup_comps[3]/competition`，`/rule_group/cup_comps[3]/type`，`/rule_group/cup_comps[3]/format`，`/rule_group/cup_comps[3]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 109202

- **杯赛配置**：赛事 DBID=109202，类型=cup，format=cup，number_teams=104。
  - 原字段：`/rule_group/cup_comps[4]/competition`，`/rule_group/cup_comps[4]/type`，`/rule_group/cup_comps[4]/format`，`/rule_group/cup_comps[4]/number_teams`
- **换人规则**：杯赛换人规则字段为 three_from_five_and_extra_time_sub。
  - 原字段：`/rule_group/cup_comps[4]/subs_rules`
- **比赛规则**：杯赛比赛规则字段为 pen, 10_yards_for_dissent。
  - 原字段：`/rule_group/cup_comps[4]/match_rules`
- **轮次记录**：显式定义了 7 轮；不能将轮次记录直接视为分组阶段。
  - 原字段：`/rule_group/cup_comps[4]/rounds`

#### 逐轮配置（7 条）

**第 1 轮**（`/rule_group/cup_comps[4]/rounds[0]`）

- **轮次参数**：第 1 轮：本轮新加入球队=80；场次=40；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[4]/rounds[0]/number_extra_teams`，`/rule_group/cup_comps[4]/rounds[0]/number_matches`，`/rule_group/cup_comps[4]/rounds[0]/number_legs`，`/rule_group/cup_comps[4]/rounds[0]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-nov-18。
  - 原字段：`/rule_group/cup_comps[4]/rounds[0]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 3750。
  - 原字段：`/rule_group/cup_comps[4]/rounds[0]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1000。
  - 原字段：`/rule_group/cup_comps[4]/rounds[0]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[4]/rounds[0]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/rule_group/cup_comps[4]/rounds[1]`）

- **轮次参数**：第 2 轮：本轮新加入球队=24；场次=32；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[4]/rounds[1]/number_extra_teams`，`/rule_group/cup_comps[4]/rounds[1]/number_matches`，`/rule_group/cup_comps[4]/rounds[1]/number_legs`，`/rule_group/cup_comps[4]/rounds[1]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-dec-9。
  - 原字段：`/rule_group/cup_comps[4]/rounds[1]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 4500。
  - 原字段：`/rule_group/cup_comps[4]/rounds[1]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1250。
  - 原字段：`/rule_group/cup_comps[4]/rounds[1]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[4]/rounds[1]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/rule_group/cup_comps[4]/rounds[2]`）

- **轮次参数**：第 3 轮：本轮新加入球队=0；场次=16；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[4]/rounds[2]/number_extra_teams`，`/rule_group/cup_comps[4]/rounds[2]/number_matches`，`/rule_group/cup_comps[4]/rounds[2]/number_legs`，`/rule_group/cup_comps[4]/rounds[2]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2024-jan-13。
  - 原字段：`/rule_group/cup_comps[4]/rounds[2]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 5250。
  - 原字段：`/rule_group/cup_comps[4]/rounds[2]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1500。
  - 原字段：`/rule_group/cup_comps[4]/rounds[2]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[4]/rounds[2]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 4 轮未在 Markdown 展开，JSON 仍保留全量。

### 杯赛 DBID 2000217713

- **杯赛配置**：赛事 DBID=2000217713，类型=cup，format=cup，number_teams=32。
  - 原字段：`/rule_group/cup_comps[5]/competition`，`/rule_group/cup_comps[5]/type`，`/rule_group/cup_comps[5]/format`，`/rule_group/cup_comps[5]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 2000217716

- **杯赛配置**：赛事 DBID=2000217716，类型=cup，format=cup，number_teams=0。
  - 原字段：`/rule_group/cup_comps[6]/competition`，`/rule_group/cup_comps[6]/type`，`/rule_group/cup_comps[6]/format`，`/rule_group/cup_comps[6]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 219715

- **杯赛配置**：赛事 DBID=219715，类型=cup，format=cup，number_teams=0。
  - 原字段：`/rule_group/cup_comps[7]/competition`，`/rule_group/cup_comps[7]/type`，`/rule_group/cup_comps[7]/format`，`/rule_group/cup_comps[7]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 95041312

- **杯赛配置**：赛事 DBID=95041312，类型=cup，format=cup，number_teams=0。
  - 原字段：`/rule_group/cup_comps[8]/competition`，`/rule_group/cup_comps[8]/type`，`/rule_group/cup_comps[8]/format`，`/rule_group/cup_comps[8]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

### 杯赛 DBID 95041317

- **杯赛配置**：赛事 DBID=95041317，类型=cup，format=cup，number_teams=339。
  - 原字段：`/rule_group/cup_comps[9]/competition`，`/rule_group/cup_comps[9]/type`，`/rule_group/cup_comps[9]/format`，`/rule_group/cup_comps[9]/number_teams`
- **换人规则**：杯赛换人规则字段为 three_from_seven_and_extra_time_sub。
  - 原字段：`/rule_group/cup_comps[9]/subs_rules`
- **比赛规则**：杯赛比赛规则字段为 extra_time, pen。
  - 原字段：`/rule_group/cup_comps[9]/match_rules`
- **轮次记录**：显式定义了 11 轮；不能将轮次记录直接视为分组阶段。
  - 原字段：`/rule_group/cup_comps[9]/rounds`

#### 逐轮配置（11 条）

**第 1 轮**（`/rule_group/cup_comps[9]/rounds[0]`）

- **轮次参数**：第 1 轮：本轮新加入球队=226；场次=113；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[9]/rounds[0]/number_extra_teams`，`/rule_group/cup_comps[9]/rounds[0]/number_matches`，`/rule_group/cup_comps[9]/rounds[0]/number_legs`，`/rule_group/cup_comps[9]/rounds[0]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-sep-18。
  - 原字段：`/rule_group/cup_comps[9]/rounds[0]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[0]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[0]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[0]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/rule_group/cup_comps[9]/rounds[1]`）

- **轮次参数**：第 2 轮：本轮新加入球队=23；场次=68；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[9]/rounds[1]/number_extra_teams`，`/rule_group/cup_comps[9]/rounds[1]/number_matches`，`/rule_group/cup_comps[9]/rounds[1]/number_legs`，`/rule_group/cup_comps[9]/rounds[1]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-oct-2。
  - 原字段：`/rule_group/cup_comps[9]/rounds[1]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[1]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[1]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[1]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/rule_group/cup_comps[9]/rounds[2]`）

- **轮次参数**：第 3 轮：本轮新加入球队=0；场次=34；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/rule_group/cup_comps[9]/rounds[2]/number_extra_teams`，`/rule_group/cup_comps[9]/rounds[2]/number_matches`，`/rule_group/cup_comps[9]/rounds[2]/number_legs`，`/rule_group/cup_comps[9]/rounds[2]/number_replays`
  - Schema：`basic stage.xml#csst:number_extra_teams`，`basic stage.xml#csst:number_matches`，`basic stage.xml#csst:number_legs`，`basic stage.xml#csst:number_replays`
- **日期**：本轮显式日期 2023-oct-16。
  - 原字段：`/rule_group/cup_comps[9]/rounds[2]/date`
  - Schema：`basic stage.xml#csst:date`，`basic stage.xml#csst.dates[]:date`
- **获胜奖金**：获胜奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[2]/winner_prize_money`
  - Schema：`basic stage.xml#csst:winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[2]/loser_prize_money`
  - Schema：`basic stage.xml#csst:loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 -1。
  - 原字段：`/rule_group/cup_comps[9]/rounds[2]/appearance_money`
  - Schema：`basic stage.xml#csst:appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 8 轮未在 Markdown 展开，JSON 仍保留全量。

### 杯赛 DBID 2000221253

- **杯赛配置**：赛事 DBID=2000221253，类型=cup，format=cup，number_teams=15。
  - 原字段：`/rule_group/cup_comps[10]/competition`，`/rule_group/cup_comps[10]/type`，`/rule_group/cup_comps[10]/format`，`/rule_group/cup_comps[10]/number_teams`
- **轮次记录**：显式定义了 0 轮；不能将轮次记录直接视为分组阶段。

## 结构自检与待复核

- **review / REQUIRED-TEAMS-SENTINEL**：required_teams 中有 22 条负数上限（常见 -1）；未证实其引擎语义，故不进行数值上下限或联赛一致性裁决。
  - 原字段：`/rule_group/required_teams[5]/maximum_number_teams`, `/rule_group/required_teams[8]/maximum_number_teams`, `/rule_group/required_teams[9]/maximum_number_teams`, `/rule_group/required_teams[10]/maximum_number_teams`, `/rule_group/required_teams[11]/maximum_number_teams`

## 尚未单独解释的字段（频次前 30）

这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。

- `reserve_leagues`：2 次；status=ambiguous；候选：Reserve Leagues (advanced\reserves.xml#rsrl:reserve_leagues) / Division Format (basic reserve rules.xml#bsrl:reserve_leagues)
  - 原字段示例：`/rule_group/reserve_type_1/reserve_leagues`，`/rule_group/reserve_type_2/reserve_leagues`
- `child_competitions`：2 次；status=unambiguous；候选：Sub Divisions (basic league settings.xml#bslg:child_competitions)
  - 原字段示例：`/rule_group/league_comps[5]/child_competitions`，`/rule_group/league_comps[6]/child_competitions`
- `has_sub_divisions`：2 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/rule_group/league_comps[5]/has_sub_divisions`，`/rule_group/league_comps[6]/has_sub_divisions`
- `rule_group`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/rule_group`
- `reserve_type_1`：1 次；status=ambiguous；候选：Team Type (advanced\conditional situational tests.xml#nsts.ETtw[]:reserve_type_1) / Team Type (advanced\cup fate actions.xml#cpfa:reserve_type_1)
  - 原字段示例：`/rule_group/reserve_type_1`
- `reserve_type_2`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/rule_group/reserve_type_2`
- `transfer_windows`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/rule_group/transfer_windows`
- `odsl`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/rule_group/odsl`
- `time_2`：1 次；status=ambiguous；候选：Time Of Second Leg (basic international stage.xml#bist:time_2) / Time Of Second Leg (basic stage.xml#csst:time_2)
  - 原字段示例：`/rule_group/cup_comps[1]/rounds[5]/time_2`
