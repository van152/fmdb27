# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\reports\editor_gen\preset_specs\output\patch_demo_fa_cup_params.xml`
- SHA256：`5db4e638b78e5fff12f35e782430021fa2b83d0970ace6375ef4513347255c88`
- 格式：`advanced_competitions`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：252 条；待核实 3 条；结构错误 0 条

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
  "advanced_records": 6,
  "stages": 29,
  "cup_rounds": 18,
  "facts": 252,
  "leaf_scalar_occurrences": 9758,
  "named_field_occurrences": 11114,
  "not_yet_interpreted_occurrences": 5726,
  "issue_counts": {
    "error": 0,
    "review": 3,
    "warning": 0
  }
}
```

## Advanced competition DBID=1301388

- **赛事标识**：competition.DBID=1301388；赛事类型=main_continental_international_finals；branch=1436，version=999。
  - 原字段：`/files[1]/competition`，`/files[1]/type`，`/files[1]/branch`，`/files[1]/version`
- **赛事窗口**：日期区间：oct (offset=0) 至 jun (offset=1)；base_year=2000。
  - 原字段：`/files[1]/date_range`，`/files[1]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 2 个 stages 条目。
  - 原字段：`/files[1]/stages`
- **级别席位表**：ranking_level_info 中有 7 条席位/级别映射。显式 number_teams 合计 24。
  - 原字段：`/files[1]/ranking_level_info`
  - 引擎代码：REQ-TEAMS-RANKING (sub_140934CF0 @ 0x140934F90)
  - 引擎代码：REQ-RANKING-STAGE-RESOLVE (sub_14093B0C0 @ 0x14093B0C0)
  - 限制：引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。
- **奖金参考表**：typical_prize_money 含 7 条原值行。
  - 原字段：`/files[1]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（group，index=0）

- **阶段概况**：阶段 1：类型=group，index=0，number_teams=24。
  - 原字段：`/files[1]/stages[0]/type`，`/files[1]/stages[0]/index`，`/files[1]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams_from_end。
  - 原字段：`/files[1]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 6 条 group_data 记录。
  - 原字段：`/files[1]/stages[0]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=6。
  - 原字段：`/files[1]/stages[0]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[1]/stages[0]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[1]/stages[0]/priority`
- **对阵次序**：阶段对阵次序字段为 random。
  - 原字段：`/files[1]/stages[0]/fixture_order`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[1]/stages[0]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 2（cup，index=1）

- **阶段概况**：阶段 2：类型=cup，index=1，number_teams=16。
  - 原字段：`/files[1]/stages[1]/type`，`/files[1]/stages[1]/index`，`/files[1]/stages[1]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 4 条 rounds 记录。
  - 原字段：`/files[1]/stages[1]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams。
  - 原字段：`/files[1]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（4 条）

**第 1 轮**（`/files[1]/stages[1]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=16；本轮新加入球队=16；场次=8；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/files[1]/stages[1]/rounds[0]/number_teams`，`/files[1]/stages[1]/rounds[0]/number_extra_teams`，`/files[1]/stages[1]/rounds[0]/number_matches`，`/files[1]/stages[1]/rounds[0]/number_legs`，`/files[1]/stages[1]/rounds[0]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **换人规则**：本轮换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[1]/stages[1]/rounds[0]/subs_rules`
  - Schema：`advanced\cup round.xml#cprn:subs_rules`
- **抽签规则**：本轮抽签规则字段为 fixed_draw。
  - 原字段：`/files[1]/stages[1]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 international。
  - 原字段：`/files[1]/stages[1]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **偏移比赛日**：含 8 个偏移比赛日条目。
  - 原字段：`/files[1]/stages[1]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

**第 2 轮**（`/files[1]/stages[1]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=8；本轮新加入球队=0；场次=4；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/files[1]/stages[1]/rounds[1]/number_teams`，`/files[1]/stages[1]/rounds[1]/number_extra_teams`，`/files[1]/stages[1]/rounds[1]/number_matches`，`/files[1]/stages[1]/rounds[1]/number_legs`，`/files[1]/stages[1]/rounds[1]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **换人规则**：本轮换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[1]/stages[1]/rounds[1]/subs_rules`
  - Schema：`advanced\cup round.xml#cprn:subs_rules`
- **偏移比赛日**：含 4 个偏移比赛日条目。
  - 原字段：`/files[1]/stages[1]/rounds[1]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

**第 3 轮**（`/files[1]/stages[1]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=4；本轮新加入球队=0；场次=2；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/files[1]/stages[1]/rounds[2]/number_teams`，`/files[1]/stages[1]/rounds[2]/number_extra_teams`，`/files[1]/stages[1]/rounds[2]/number_matches`，`/files[1]/stages[1]/rounds[2]/number_legs`，`/files[1]/stages[1]/rounds[2]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **换人规则**：本轮换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[1]/stages[1]/rounds[2]/subs_rules`
  - Schema：`advanced\cup round.xml#cprn:subs_rules`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, clear_yellow_cards。
  - 原字段：`/files[1]/stages[1]/rounds[2]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **偏移比赛日**：含 2 个偏移比赛日条目。
  - 原字段：`/files[1]/stages[1]/rounds[2]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

另外 1 轮未在 Markdown 展开，JSON 仍保留全量。
## Advanced competition DBID=100109

- **赛事标识**：competition.DBID=100109；赛事类型=international_qualifiers；branch=0，version=1000。
  - 原字段：`/files[2]/competition`，`/files[2]/type`，`/files[2]/branch`，`/files[2]/version`
- **赛事窗口**：日期区间：aug (offset=0) 至 dec (offset=0)；base_year=2000。
  - 原字段：`/files[2]/date_range`，`/files[2]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 2 个 stages 条目。
  - 原字段：`/files[2]/stages`

### 阶段 1（group，index=0）

- **阶段概况**：阶段 1：类型=group，index=0，number_teams=54。
  - 原字段：`/files[2]/stages[0]/type`，`/files[2]/stages[0]/index`，`/files[2]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams_from_end。
  - 原字段：`/files[2]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 10 条 group_data 记录。
  - 原字段：`/files[2]/stages[0]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=10。
  - 原字段：`/files[2]/stages[0]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **胜场积分**：胜场积分=未指定。
  - 原字段：`/files[2]/stages[0]/points_for_win`
- **平场积分**：平场积分=未指定。
  - 原字段：`/files[2]/stages[0]/points_for_draw`
- **负场积分**：负场积分=未指定。
  - 原字段：`/files[2]/stages[0]/points_for_defeat`
- **比赛日**：已配置比赛日：sat 15:00。
  - 原字段：`/files[2]/stages[0]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[2]/stages[0]/subs_rules`
- **比赛规则**：阶段比赛规则字段为 。
  - 原字段：`/files[2]/stages[0]/match_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[2]/stages[0]/priority`
- **对阵次序**：阶段对阵次序字段为 random。
  - 原字段：`/files[2]/stages[0]/fixture_order`
- **排名排序**：排序字段依次为 points → own_match → goal_difference → goals_for → goals_for_away_own_match。
  - 原字段：`/files[2]/stages[0]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 2（league，index=1）

- **阶段概况**：阶段 2：类型=league，index=1，number_teams=54。
  - 原字段：`/files[2]/stages[1]/type`，`/files[2]/stages[1]/index`，`/files[2]/stages[1]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[2]/stages[1]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams_from_end。
  - 原字段：`/files[2]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **胜场积分**：胜场积分=3。
  - 原字段：`/files[2]/stages[1]/points_for_win`
  - Schema：`advanced\league.xml#leag:points_for_win`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[2]/stages[1]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **比赛规则**：阶段比赛规则字段为 。
  - 原字段：`/files[2]/stages[1]/match_rules`
  - Schema：`advanced\league.xml#leag:match_rules`
- **赛程优先级**：阶段赛程优先级字段为 national_cup_high。
  - 原字段：`/files[2]/stages[1]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **对阵次序**：阶段对阵次序字段为 random。
  - 原字段：`/files[2]/stages[1]/fixture_order`
  - Schema：`advanced\league.xml#leag:fixture_order`
- **排名排序**：排序字段依次为 own_match → goal_difference_own_match → goals_for_own_match → goal_difference → goals_for → discipline_red_3_yellow_1。
  - 原字段：`/files[2]/stages[1]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
## Advanced competition DBID=95

- **赛事标识**：competition.DBID=95；赛事类型=main_continental_international_qualifiers；branch=1436，version=999。
  - 原字段：`/files[3]/competition`，`/files[3]/type`，`/files[3]/branch`，`/files[3]/version`
- **赛事窗口**：日期区间：mar (offset=0) 至 apr (offset=0)；base_year=2000。
  - 原字段：`/files[3]/date_range`，`/files[3]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 1 个 stages 条目。
  - 原字段：`/files[3]/stages`

### 阶段 1（cup，index=0）

- **阶段概况**：阶段 1：类型=cup，index=0，number_teams=12。
  - 原字段：`/files[3]/stages[0]/type`，`/files[3]/stages[0]/index`，`/files[3]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 2 条 rounds 记录。
  - 原字段：`/files[3]/stages[0]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams_for_comp。
  - 原字段：`/files[3]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（2 条）

**第 1 轮**（`/files[3]/stages[0]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=12；场次=6；每组对阵回合数=1。
  - 原字段：`/files[3]/stages[0]/rounds[0]/number_teams`，`/files[3]/stages[0]/rounds[0]/number_matches`，`/files[3]/stages[0]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **换人规则**：本轮换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[3]/stages[0]/rounds[0]/subs_rules`
  - Schema：`advanced\cup round.xml#cprn:subs_rules`
- **赛程优先级**：本轮赛程优先级字段为 international。
  - 原字段：`/files[3]/stages[0]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **日期**：本轮显式日期 1999-nov-26。
  - 原字段：`/files[3]/stages[0]/rounds[0]/draw_date`

**第 2 轮**（`/files[3]/stages[0]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=6；场次=3；每组对阵回合数=1。
  - 原字段：`/files[3]/stages[0]/rounds[1]/number_teams`，`/files[3]/stages[0]/rounds[1]/number_matches`，`/files[3]/stages[0]/rounds[1]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **换人规则**：本轮换人规则字段为 five_from_twelve_max_three_stoppages_and_extra_time_sub。
  - 原字段：`/files[3]/stages[0]/rounds[1]/subs_rules`
  - Schema：`advanced\cup round.xml#cprn:subs_rules`
- **赛程优先级**：本轮赛程优先级字段为 international。
  - 原字段：`/files[3]/stages[0]/rounds[1]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`

## Advanced competition competition=90

- **赛事标识**：competition.competition=90；赛事类型=other_international_comp；branch=1437，version=999。
  - 原字段：`/files[4]/competition`，`/files[4]/type`，`/files[4]/branch`，`/files[4]/version`
- **赛事窗口**：日期区间：jun (offset=0) 至 mar (offset=2)；base_year=2000。
  - 原字段：`/files[4]/date_range`，`/files[4]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 8 个 stages 条目。
  - 原字段：`/files[4]/stages`
- **级别席位表**：ranking_level_info 中有 1 条席位/级别映射。显式 number_teams 合计 55。
  - 原字段：`/files[4]/ranking_level_info`
  - 引擎代码：REQ-TEAMS-RANKING (sub_140934CF0 @ 0x140934F90)
  - 引擎代码：REQ-RANKING-STAGE-RESOLVE (sub_14093B0C0 @ 0x14093B0C0)
  - 限制：引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。
- **奖金参考表**：typical_prize_money 含 1 条原值行。
  - 原字段：`/files[4]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（group，index=0）

- **阶段概况**：阶段 1：类型=group，index=0，number_teams=16。
  - 原字段：`/files[4]/stages[0]/type`，`/files[4]/stages[0]/index`，`/files[4]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 2 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[4]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[4]/stages[0]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[4]/stages[0]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[0]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[0]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[4]/stages[0]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 2（group，index=1）

- **阶段概况**：阶段 2：类型=group，index=1，number_teams=16。
  - 原字段：`/files[4]/stages[1]/type`，`/files[4]/stages[1]/index`，`/files[4]/stages[1]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 3 个 teams 来源；get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[4]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[4]/stages[1]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[4]/stages[1]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[1]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[1]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[4]/stages[1]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 3（group，index=2）

- **阶段概况**：阶段 3：类型=group，index=2，number_teams=16。
  - 原字段：`/files[4]/stages[2]/type`，`/files[4]/stages[2]/index`，`/files[4]/stages[2]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 4 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[4]/stages[2]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[4]/stages[2]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[4]/stages[2]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[2]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[2]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[4]/stages[2]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 4（group，index=3）

- **阶段概况**：阶段 4：类型=group，index=3，number_teams=7。
  - 原字段：`/files[4]/stages[3]/type`，`/files[4]/stages[3]/index`，`/files[4]/stages[3]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 5 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[4]/stages[3]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 2 条 group_data 记录。
  - 原字段：`/files[4]/stages[3]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=2。
  - 原字段：`/files[4]/stages[3]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[3]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[3]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[4]/stages[3]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 5（cup，index=4）

- **阶段概况**：阶段 5：类型=cup，index=4，number_teams=4。
  - 原字段：`/files[4]/stages[4]/type`，`/files[4]/stages[4]/index`，`/files[4]/stages[4]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 3 条 rounds 记录。
  - 原字段：`/files[4]/stages[4]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams。
  - 原字段：`/files[4]/stages[4]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（3 条）

**第 1 轮**（`/files[4]/stages[4]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=1。
  - 原字段：`/files[4]/stages[4]/rounds[0]/number_teams`，`/files[4]/stages[4]/rounds[0]/number_matches`，`/files[4]/stages[4]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[4]/stages[4]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **日期**：本轮显式日期 2000-dec-4。
  - 原字段：`/files[4]/stages[4]/rounds[0]/draw_date`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[4]/stages[4]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

**第 2 轮**（`/files[4]/stages[4]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=2；本轮新加入球队=0；场次=1；每组对阵回合数=1。
  - 原字段：`/files[4]/stages[4]/rounds[1]/number_teams`，`/files[4]/stages[4]/rounds[1]/number_extra_teams`，`/files[4]/stages[4]/rounds[1]/number_matches`，`/files[4]/stages[4]/rounds[1]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[4]/stages[4]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`

**第 3 轮**（`/files[4]/stages[4]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=2；场次=1；每组对阵回合数=1。
  - 原字段：`/files[4]/stages[4]/rounds[2]/number_teams`，`/files[4]/stages[4]/rounds[2]/number_matches`，`/files[4]/stages[4]/rounds[2]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[4]/stages[4]/rounds[2]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`


### 阶段 6（cup，index=5）

- **阶段概况**：阶段 6：类型=cup，index=5，number_teams=4。
  - 原字段：`/files[4]/stages[5]/type`，`/files[4]/stages[5]/index`，`/files[4]/stages[5]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 1 条 rounds 记录。
  - 原字段：`/files[4]/stages[5]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 7 个 teams 来源；get_cup_round_teams、get_cup_round_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[4]/stages[5]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（1 条）

**第 1 轮**（`/files[4]/stages[5]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=2。
  - 原字段：`/files[4]/stages[5]/rounds[0]/number_teams`，`/files[4]/stages[5]/rounds[0]/number_matches`，`/files[4]/stages[5]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[4]/stages[5]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`


### 阶段 7（league，index=6）

- **阶段概况**：阶段 7：类型=league，index=6，number_teams=4。
  - 原字段：`/files[4]/stages[6]/type`，`/files[4]/stages[6]/index`，`/files[4]/stages[6]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[4]/stages[6]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[4]/stages[6]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[6]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[6]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[4]/stages[6]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 8（league，index=6）

- **阶段概况**：阶段 8：类型=league，index=6，number_teams=2。
  - 原字段：`/files[4]/stages[7]/type`，`/files[4]/stages[7]/index`，`/files[4]/stages[7]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[4]/stages[7]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[4]/stages[7]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 three_from_twelve。
  - 原字段：`/files[4]/stages[7]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[4]/stages[7]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[4]/stages[7]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
## Advanced competition competition=90

- **赛事标识**：competition.competition=90；赛事类型=other_international_comp；branch=1437，version=999。
  - 原字段：`/files[5]/competition`，`/files[5]/type`，`/files[5]/branch`，`/files[5]/version`
- **赛事窗口**：日期区间：jun (offset=0) 至 mar (offset=2)；base_year=2000。
  - 原字段：`/files[5]/date_range`，`/files[5]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 8 个 stages 条目。
  - 原字段：`/files[5]/stages`
- **级别席位表**：ranking_level_info 中有 1 条席位/级别映射。显式 number_teams 合计 55。
  - 原字段：`/files[5]/ranking_level_info`
  - 引擎代码：REQ-TEAMS-RANKING (sub_140934CF0 @ 0x140934F90)
  - 引擎代码：REQ-RANKING-STAGE-RESOLVE (sub_14093B0C0 @ 0x14093B0C0)
  - 限制：引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。
- **奖金参考表**：typical_prize_money 含 1 条原值行。
  - 原字段：`/files[5]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（group，index=0）

- **阶段概况**：阶段 1：类型=group，index=0，number_teams=16。
  - 原字段：`/files[5]/stages[0]/type`，`/files[5]/stages[0]/index`，`/files[5]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 2 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[5]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[5]/stages[0]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[5]/stages[0]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[0]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[0]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[5]/stages[0]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 2（group，index=1）

- **阶段概况**：阶段 2：类型=group，index=1，number_teams=16。
  - 原字段：`/files[5]/stages[1]/type`，`/files[5]/stages[1]/index`，`/files[5]/stages[1]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 3 个 teams 来源；get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[5]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[5]/stages[1]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[5]/stages[1]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[1]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[1]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[5]/stages[1]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 3（group，index=2）

- **阶段概况**：阶段 3：类型=group，index=2，number_teams=16。
  - 原字段：`/files[5]/stages[2]/type`，`/files[5]/stages[2]/index`，`/files[5]/stages[2]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 4 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[5]/stages[2]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[5]/stages[2]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[5]/stages[2]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[2]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[2]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[5]/stages[2]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 4（group，index=3）

- **阶段概况**：阶段 4：类型=group，index=3，number_teams=7。
  - 原字段：`/files[5]/stages[3]/type`，`/files[5]/stages[3]/index`，`/files[5]/stages[3]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 5 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[5]/stages[3]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 2 条 group_data 记录。
  - 原字段：`/files[5]/stages[3]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=2。
  - 原字段：`/files[5]/stages[3]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[3]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[3]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[5]/stages[3]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 5（cup，index=4）

- **阶段概况**：阶段 5：类型=cup，index=4，number_teams=4。
  - 原字段：`/files[5]/stages[4]/type`，`/files[5]/stages[4]/index`，`/files[5]/stages[4]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 3 条 rounds 记录。
  - 原字段：`/files[5]/stages[4]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams。
  - 原字段：`/files[5]/stages[4]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（3 条）

**第 1 轮**（`/files[5]/stages[4]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=1。
  - 原字段：`/files[5]/stages[4]/rounds[0]/number_teams`，`/files[5]/stages[4]/rounds[0]/number_matches`，`/files[5]/stages[4]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[5]/stages[4]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **日期**：本轮显式日期 2000-dec-4。
  - 原字段：`/files[5]/stages[4]/rounds[0]/draw_date`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[5]/stages[4]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

**第 2 轮**（`/files[5]/stages[4]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=2；本轮新加入球队=0；场次=1；每组对阵回合数=1。
  - 原字段：`/files[5]/stages[4]/rounds[1]/number_teams`，`/files[5]/stages[4]/rounds[1]/number_extra_teams`，`/files[5]/stages[4]/rounds[1]/number_matches`，`/files[5]/stages[4]/rounds[1]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[5]/stages[4]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`

**第 3 轮**（`/files[5]/stages[4]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=2；场次=1；每组对阵回合数=1。
  - 原字段：`/files[5]/stages[4]/rounds[2]/number_teams`，`/files[5]/stages[4]/rounds[2]/number_matches`，`/files[5]/stages[4]/rounds[2]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[5]/stages[4]/rounds[2]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`


### 阶段 6（cup，index=5）

- **阶段概况**：阶段 6：类型=cup，index=5，number_teams=4。
  - 原字段：`/files[5]/stages[5]/type`，`/files[5]/stages[5]/index`，`/files[5]/stages[5]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 1 条 rounds 记录。
  - 原字段：`/files[5]/stages[5]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 7 个 teams 来源；get_cup_round_teams、get_cup_round_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[5]/stages[5]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（1 条）

**第 1 轮**（`/files[5]/stages[5]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=2。
  - 原字段：`/files[5]/stages[5]/rounds[0]/number_teams`，`/files[5]/stages[5]/rounds[0]/number_matches`，`/files[5]/stages[5]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[5]/stages[5]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`


### 阶段 7（league，index=6）

- **阶段概况**：阶段 7：类型=league，index=6，number_teams=4。
  - 原字段：`/files[5]/stages[6]/type`，`/files[5]/stages[6]/index`，`/files[5]/stages[6]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[5]/stages[6]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[5]/stages[6]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[6]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[6]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[5]/stages[6]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 8（league，index=6）

- **阶段概况**：阶段 8：类型=league，index=6，number_teams=2。
  - 原字段：`/files[5]/stages[7]/type`，`/files[5]/stages[7]/index`，`/files[5]/stages[7]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[5]/stages[7]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[5]/stages[7]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[5]/stages[7]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[5]/stages[7]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[5]/stages[7]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。
## Advanced competition competition=90

- **赛事标识**：competition.competition=90；赛事类型=other_international_comp；branch=1437，version=999。
  - 原字段：`/files[6]/competition`，`/files[6]/type`，`/files[6]/branch`，`/files[6]/version`
- **赛事窗口**：日期区间：jun (offset=0) 至 mar (offset=2)；base_year=2000。
  - 原字段：`/files[6]/date_range`，`/files[6]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 8 个 stages 条目。
  - 原字段：`/files[6]/stages`
- **级别席位表**：ranking_level_info 中有 1 条席位/级别映射。显式 number_teams 合计 55。
  - 原字段：`/files[6]/ranking_level_info`
  - 引擎代码：REQ-TEAMS-RANKING (sub_140934CF0 @ 0x140934F90)
  - 引擎代码：REQ-RANKING-STAGE-RESOLVE (sub_14093B0C0 @ 0x14093B0C0)
  - 限制：引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。
- **奖金参考表**：typical_prize_money 含 1 条原值行。
  - 原字段：`/files[6]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（group，index=0）

- **阶段概况**：阶段 1：类型=group，index=0，number_teams=16。
  - 原字段：`/files[6]/stages[0]/type`，`/files[6]/stages[0]/index`，`/files[6]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 2 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[6]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[6]/stages[0]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[6]/stages[0]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[0]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[0]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[6]/stages[0]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 2（group，index=1）

- **阶段概况**：阶段 2：类型=group，index=1，number_teams=16。
  - 原字段：`/files[6]/stages[1]/type`，`/files[6]/stages[1]/index`，`/files[6]/stages[1]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 3 个 teams 来源；get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[6]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[6]/stages[1]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[6]/stages[1]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[1]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[1]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[6]/stages[1]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 3（group，index=2）

- **阶段概况**：阶段 3：类型=group，index=2，number_teams=16。
  - 原字段：`/files[6]/stages[2]/type`，`/files[6]/stages[2]/index`，`/files[6]/stages[2]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 4 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[6]/stages[2]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 4 条 group_data 记录。
  - 原字段：`/files[6]/stages[2]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=4。
  - 原字段：`/files[6]/stages[2]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[2]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[2]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[6]/stages[2]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 4（group，index=3）

- **阶段概况**：阶段 4：类型=group，index=3，number_teams=7。
  - 原字段：`/files[6]/stages[3]/type`，`/files[6]/stages[3]/index`，`/files[6]/stages[3]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **参赛来源**：定义了 5 个 teams 来源；get_league_stage_teams、get_league_stage_teams、get_league_stage_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[6]/stages[3]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **分组配置**：包含 2 条 group_data 记录。
  - 原字段：`/files[6]/stages[3]/group_data`
  - 限制：不能仅凭 group_data 条数确定正式赛制。
- **分组数量**：分组数量=2。
  - 原字段：`/files[6]/stages[3]/number_groups`
  - Schema：`advanced\group.xml#grou:number_groups`
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[3]/subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[3]/priority`
- **排名排序**：排序字段依次为 own_match → goal_difference → goals_for。
  - 原字段：`/files[6]/stages[3]/sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 5（cup，index=4）

- **阶段概况**：阶段 5：类型=cup，index=4，number_teams=4。
  - 原字段：`/files[6]/stages[4]/type`，`/files[6]/stages[4]/index`，`/files[6]/stages[4]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 3 条 rounds 记录。
  - 原字段：`/files[6]/stages[4]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 1 个 teams 来源；get_qualified_teams。
  - 原字段：`/files[6]/stages[4]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（3 条）

**第 1 轮**（`/files[6]/stages[4]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=1。
  - 原字段：`/files[6]/stages[4]/rounds[0]/number_teams`，`/files[6]/stages[4]/rounds[0]/number_matches`，`/files[6]/stages[4]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[6]/stages[4]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **日期**：本轮显式日期 2000-dec-4。
  - 原字段：`/files[6]/stages[4]/rounds[0]/draw_date`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[6]/stages[4]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`

**第 2 轮**（`/files[6]/stages[4]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=2；本轮新加入球队=0；场次=1；每组对阵回合数=1。
  - 原字段：`/files[6]/stages[4]/rounds[1]/number_teams`，`/files[6]/stages[4]/rounds[1]/number_extra_teams`，`/files[6]/stages[4]/rounds[1]/number_matches`，`/files[6]/stages[4]/rounds[1]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[6]/stages[4]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`

**第 3 轮**（`/files[6]/stages[4]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=2；场次=1；每组对阵回合数=1。
  - 原字段：`/files[6]/stages[4]/rounds[2]/number_teams`，`/files[6]/stages[4]/rounds[2]/number_matches`，`/files[6]/stages[4]/rounds[2]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[6]/stages[4]/rounds[2]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`


### 阶段 6（cup，index=5）

- **阶段概况**：阶段 6：类型=cup，index=5，number_teams=4。
  - 原字段：`/files[6]/stages[5]/type`，`/files[6]/stages[5]/index`，`/files[6]/stages[5]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 1 条 rounds 记录。
  - 原字段：`/files[6]/stages[5]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 7 个 teams 来源；get_cup_round_teams、get_cup_round_teams、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[6]/stages[5]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（1 条）

**第 1 轮**（`/files[6]/stages[5]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；场次=2；每组对阵回合数=2。
  - 原字段：`/files[6]/stages[5]/rounds[0]/number_teams`，`/files[6]/stages[5]/rounds[0]/number_matches`，`/files[6]/stages[5]/rounds[0]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 fixed_draw, higher_seeded_team_at_home。
  - 原字段：`/files[6]/stages[5]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`


### 阶段 7（league，index=6）

- **阶段概况**：阶段 7：类型=league，index=6，number_teams=4。
  - 原字段：`/files[6]/stages[6]/type`，`/files[6]/stages[6]/index`，`/files[6]/stages[6]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[6]/stages[6]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[6]/stages[6]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[6]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[6]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[6]/stages[6]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 8（league，index=6）

- **阶段概况**：阶段 8：类型=league，index=6，number_teams=2。
  - 原字段：`/files[6]/stages[7]/type`，`/files[6]/stages[7]/index`，`/files[6]/stages[7]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[6]/stages[7]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams。
  - 原字段：`/files[6]/stages[7]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[6]/stages[7]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 international。
  - 原字段：`/files[6]/stages[7]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **排名排序**：排序字段依次为 空列表。
  - 原字段：`/files[6]/stages[7]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

## 结构自检与待复核

- **review / DUPLICATE-STAGE-INDEX**：同一赛事多个阶段共用显式 index。反编译代码表明，编辑器还会调用既有阶段的兼容性谓词后才决定是否报错；该谓词语义尚未恢复，因此这里只提示复核。
  - 原字段：`/files[4]/stages[0]/index`, `/files[4]/stages[1]/index`, `/files[4]/stages[2]/index`, `/files[4]/stages[3]/index`, `/files[4]/stages[4]/index`, `/files[4]/stages[5]/index`, `/files[4]/stages[6]/index`, `/files[4]/stages[7]/index`
- **review / DUPLICATE-STAGE-INDEX**：同一赛事多个阶段共用显式 index。反编译代码表明，编辑器还会调用既有阶段的兼容性谓词后才决定是否报错；该谓词语义尚未恢复，因此这里只提示复核。
  - 原字段：`/files[5]/stages[0]/index`, `/files[5]/stages[1]/index`, `/files[5]/stages[2]/index`, `/files[5]/stages[3]/index`, `/files[5]/stages[4]/index`, `/files[5]/stages[5]/index`, `/files[5]/stages[6]/index`, `/files[5]/stages[7]/index`
- **review / DUPLICATE-STAGE-INDEX**：同一赛事多个阶段共用显式 index。反编译代码表明，编辑器还会调用既有阶段的兼容性谓词后才决定是否报错；该谓词语义尚未恢复，因此这里只提示复核。
  - 原字段：`/files[6]/stages[0]/index`, `/files[6]/stages[1]/index`, `/files[6]/stages[2]/index`, `/files[6]/stages[3]/index`, `/files[6]/stages[4]/index`, `/files[6]/stages[5]/index`, `/files[6]/stages[6]/index`, `/files[6]/stages[7]/index`

## 尚未单独解释的字段（频次前 30）

这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。

- `info_2`：532 次；status=ambiguous；候选：Division 2 (advanced\cup round.xml#cprn.valid_rules[]:info_2) / Nation 2 (advanced\cup round.xml#cprn.valid_rules[]:info_2)
  - 原字段示例：`/files[1]/stages[0]/group_data[0]/schedule[0]/dates[0]/info_2`，`/files[1]/stages[0]/group_data[0]/schedule[0]/dates[0]/offset_dates[0]/info_2`，`/files[1]/stages[0]/group_data[0]/schedule[0]/dates[0]/offset_dates[1]/info_2`
- `Ttea`：347 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[2]/teams[0]/team/Ttea`，`/files[4]/registered_teams[0]/Ttea`，`/files[4]/registered_teams[0]/Ttea/Ttea`
- `contents`：320 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[2]/teams[2]/continent/contents`，`/files[4]/teams[0]/continent/contents`，`/files[4]/teams[1]/continent/contents`
- `info`：242 次；status=ambiguous；候选：Number Of Clubs Used (advanced\database test\nation test.xml#ntts.EDdu[]:info) / All Registered Teams Which Match Info (advanced\group.xml#grou.group_teams[]:info)
  - 原字段示例：`/files[4]/teams[0]/info`，`/files[4]/teams[1]/info`，`/files[4]/teams[2]/info`
- `database_table_type`：217 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/database_table_type`，`/db_changes[1]/database_table_type`，`/db_changes[2]/database_table_type`
- `db_unique_id`：217 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/db_unique_id`，`/db_changes[1]/db_unique_id`，`/db_changes[2]/db_unique_id`
- `property`：217 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/property`，`/db_changes[1]/property`，`/db_changes[2]/property`
- `new_value`：217 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/new_value`，`/db_changes[1]/new_value`，`/db_changes[2]/new_value`
- `db_random_id`：217 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/db_random_id`，`/db_changes[1]/db_random_id`，`/db_changes[2]/db_random_id`
- `odvl`：183 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/odvl`，`/db_changes[1]/odvl`，`/db_changes[2]/odvl`
- `seeding`：168 次；status=ambiguous；候选：Continental Cup Seeding (advanced\cup fate actions.xml#cpfa:seeding) / Seeding (advanced\cup fate actions.xml#cpfa:seeding)
  - 原字段示例：`/files[1]/teams[0]/seeding`，`/files[1]/teams[1]/seeding`，`/files[1]/teams[2]/seeding`
- `is_client_field`：152 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/db_changes[0]/is_client_field`，`/db_changes[2]/is_client_field`，`/db_changes[3]/is_client_field`
- `special_date`：124 次；status=ambiguous；候选：Special Date (advanced\fixture dates.xml#fxds.fixture_dates[]:special_date) / Special Date (advanced\league schedule.xml#lgsh.dates[]:special_date)
  - 原字段示例：`/files[2]/fixture_dates[0]/special_date`，`/files[2]/fixture_dates[1]/special_date`，`/files[2]/fixture_dates[2]/special_date`
- `special_date_offset`：124 次；status=ambiguous；候选：Special Date Day Offset (advanced\fixture dates.xml#fxds.fixture_dates[]:special_date_offset) / Special Date Day Offset (advanced\league schedule.xml#lgsh.dates[]:special_date_offset)
  - 原字段示例：`/files[2]/fixture_dates[0]/special_date_offset`，`/files[2]/fixture_dates[1]/special_date_offset`，`/files[2]/fixture_dates[2]/special_date_offset`
- `stgn`：114 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[1]/stages[0]/stage_name/stgn`，`/files[1]/stages[0]/qualification[0]/next_stage_main_stage_name/stgn`，`/files[1]/stages[1]/teams[0]/next_stage_main_stage_name/stgn`
- `stage`：107 次；status=ambiguous；候选：Stage[COMP stage type for menu] (advanced\cup fate actions.xml#cpfa:stage) / Next Stage - Stage Index (advanced\cup fate actions.xml#cpfa:stage)
  - 原字段示例：`/files[1]/stages[0]/qualification[0]/stage`，`/files[1]/stages[1]/requirements[0]/stage`，`/files[1]/stages[1]/teams[0]/stage`
- `seeding_method`：99 次；status=ambiguous；候选：Seeding Method (advanced\stage teams.xml#Stea:seeding_method) / Seeding Method (advanced\stage teams.xml#Stea:seeding_method)
  - 原字段示例：`/files[1]/teams[0]/seeding_method`，`/files[1]/teams[1]/seeding_method`，`/files[1]/teams[2]/seeding_method`
- `team`：93 次；status=ambiguous；候选：Team (advanced\conditional situational tests.xml#nsts.ETtw[]:team) / Team (advanced\cup fate actions.xml#cpfa:team)
  - 原字段示例：`/files[1]/stages[0]/ranking_levels[0]/team`，`/files[1]/stages[0]/ranking_levels[1]/team`，`/files[1]/stages[0]/ranking_levels[2]/team`
- `sort_teams`：93 次；status=ambiguous；候选：Sort teams (advanced\cup fate actions.xml#cpfa:sort_teams) / Sort teams (advanced\cup fate actions.xml#cpfa:sort_teams)
  - 原字段示例：`/files[4]/stages[0]/teams[1]/sort_teams`，`/files[4]/stages[1]/teams[2]/sort_teams`，`/files[4]/stages[2]/teams[3]/sort_teams`
- `highest_division_level`：79 次；status=ambiguous；候选：Highest Division Level (advanced\fixture dates.xml#fxds.fixture_dates[]:highest_division_level) / Highest Division Level (advanced\fixture rules.xml#fxrl:highest_division_level)
  - 原字段示例：`/files[1]/alternative_fixture_dates[0]/fixture_dates[36]/highest_division_level`，`/files[1]/alternative_fixture_dates[0]/fixture_dates[37]/highest_division_level`，`/files[1]/alternative_fixture_dates[0]/fixture_dates[38]/highest_division_level`
- `continent`：70 次；status=ambiguous；候选：Continent (advanced\group.xml#grou.valid_rules[]:continent) / Continent (advanced\stage teams.xml#Stea:continent)
  - 原字段示例：`/files[2]/teams[2]/continent`，`/files[4]/teams[0]/continent`，`/files[4]/teams[1]/continent`
- `group_index`：58 次；status=ambiguous；候选：Group (advanced\database test\imported team rules.xml#imTR.tems[]:group_index) / Group Index (advanced\group data.xml#grdt:group_index)
  - 原字段示例：`/files[1]/stages[0]/group_data[0]/group_index`，`/files[1]/stages[0]/group_data[1]/group_index`，`/files[1]/stages[0]/group_data[2]/group_index`
- `Nnat`：58 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[1]/host_nations[0]/nation/Nnat`，`/files[1]/nation_list[0]/Nnat`，`/files[1]/nation_list[1]/Nnat`
- `fate`：58 次；status=ambiguous；候选：League Fate (advanced\group.xml#grou.sub_league_table[]:fate) / League Fate (advanced\stage teams.xml#Stea:fate)
  - 原字段示例：`/files[2]/stages[0]/fate_actions[0]/fate`，`/files[4]/stages[0]/fate_actions[0]/fate`，`/files[4]/stages[0]/fate_actions[1]/fate`
- `qualified_type`：53 次；status=unambiguous；候选：Qualification Type (advanced\cup fate actions.xml#cpfa:qualified_type)
  - 原字段示例：`/files[2]/stages[0]/fate_actions[0]/qualified_type`，`/files[3]/stages[0]/fate_actions[0]/qualified_type`，`/files[4]/stages[0]/fate_actions[0]/qualified_type`
- `for_this_year`：53 次；status=ambiguous；候选：For This Year (advanced\cup fate actions.xml#cpfa:for_this_year) / For This Year (advanced\stage teams.xml#Stea:for_this_year)
  - 原字段示例：`/files[3]/stages[0]/fate_actions[0]/for_this_year`，`/files[3]/teams[0]/for_this_year`，`/files[4]/stages[0]/fate_actions[0]/for_this_year`
- `dates`：49 次；status=ambiguous；候选：Dates (advanced\league schedule.xml#lgsh:dates) / Dates (basic international stage.xml#bist:dates)
  - 原字段示例：`/files[1]/stages[0]/group_data[0]/schedule[0]/dates`，`/files[1]/stages[0]/group_data[1]/schedule[0]/dates`，`/files[1]/stages[0]/group_data[2]/schedule[0]/dates`
- `id_2`：49 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[2]/stages[0]/schedule[0]/dates[0]/id_2`，`/files[2]/stages[0]/schedule[0]/dates[1]/id_2`，`/files[2]/stages[0]/schedule[0]/dates[2]/id_2`
- `lowest_division_level`：49 次；status=ambiguous；候选：Lowest Division Level (advanced\fixture dates.xml#fxds.fixture_dates[]:lowest_division_level) / Lowest Division Level (advanced\fixture rules.xml#fxrl:lowest_division_level)
  - 原字段示例：`/files[4]/alternative_fixture_dates[0]/fixture_dates[18]/lowest_division_level`，`/files[4]/alternative_fixture_dates[0]/fixture_dates[19]/lowest_division_level`，`/files[4]/alternative_fixture_dates[0]/fixture_dates[20]/lowest_division_level`
- `qualified_teams_seeding`：48 次；status=unambiguous；候选：Seeding Of Qualified Teams (advanced\stage teams.xml#Stea:qualified_teams_seeding)
  - 原字段示例：`/files[4]/stages[0]/teams[0]/qualified_teams_seeding`，`/files[4]/stages[1]/teams[1]/qualified_teams_seeding`，`/files[4]/stages[2]/teams[2]/qualified_teams_seeding`
