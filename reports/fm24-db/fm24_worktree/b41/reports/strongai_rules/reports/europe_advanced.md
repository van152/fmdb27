# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\reports\editor_gen\preset_specs\output\comp_eur_champions_cup_2024_1442.xml`
- SHA256：`4b5d9b0047689916e0a4fc840abbdcce44b424e5897f447d59d1523399c8112c`
- 格式：`advanced_competitions`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：100 条；待核实 0 条；结构错误 0 条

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
  "advanced_records": 1,
  "stages": 4,
  "cup_rounds": 14,
  "facts": 100,
  "leaf_scalar_occurrences": 880,
  "named_field_occurrences": 1021,
  "not_yet_interpreted_occurrences": 220,
  "issue_counts": {
    "error": 0,
    "review": 0,
    "warning": 0
  }
}
```

## Advanced competition DBID=1301394

- **赛事标识**：competition.DBID=1301394；赛事类型=club_champions_cup；branch=1442，version=1000。
  - 原字段：`/files[0]/competition`，`/files[0]/type`，`/files[0]/branch`，`/files[0]/version`
- **赛事窗口**：日期区间：jun (offset=0) 至 jun (offset=1)；base_year=2000。
  - 原字段：`/files[0]/date_range`，`/files[0]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 4 个 stages 条目。
  - 原字段：`/files[0]/stages`
- **级别席位表**：ranking_level_info 中有 13 条席位/级别映射。显式 number_teams 合计 84。
  - 原字段：`/files[0]/ranking_level_info`
  - 引擎代码：REQ-TEAMS-RANKING (sub_140934CF0 @ 0x140934F90)
  - 引擎代码：REQ-RANKING-STAGE-RESOLVE (sub_14093B0C0 @ 0x14093B0C0)
  - 限制：引擎会将各 ranking level 解析出的预期人数求和，再与赛事实际队伍数比较；此处合计只是 XML 显式 number_teams 的静态求和，运行时 helper 仍可能应用资格/动态条件。
- **奖金参考表**：typical_prize_money 含 13 条原值行。
  - 原字段：`/files[0]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（cup，index=0）

- **阶段概况**：阶段 1：类型=cup，index=0，number_teams=未配置。
  - 原字段：`/files[0]/stages[0]/type`，`/files[0]/stages[0]/index`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 6 条 rounds 记录。
  - 原字段：`/files[0]/stages[0]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 5 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[0]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（6 条）

**第 1 轮**（`/files[0]/stages[0]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=4；本轮新加入球队=4；场次=2；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/files[0]/stages[0]/rounds[0]/number_teams`，`/files[0]/stages[0]/rounds[0]/number_extra_teams`，`/files[0]/stages[0]/rounds[0]/number_matches`，`/files[0]/stages[0]/rounds[0]/number_legs`，`/files[0]/stages[0]/rounds[0]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw。
  - 原字段：`/files[0]/stages[0]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[0]/rounds[0]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **日期**：本轮显式日期 2000-jun-13。
  - 原字段：`/files[0]/stages[0]/rounds[0]/draw_date`
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[0]/rounds[0]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/files[0]/stages[0]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=2；本轮新加入球队=0；场次=1；每组对阵回合数=1；允许重赛数=0。
  - 原字段：`/files[0]/stages[0]/rounds[1]/number_teams`，`/files[0]/stages[0]/rounds[1]/number_extra_teams`，`/files[0]/stages[0]/rounds[1]/number_matches`，`/files[0]/stages[0]/rounds[1]/number_legs`，`/files[0]/stages[0]/rounds[1]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw。
  - 原字段：`/files[0]/stages[0]/rounds[1]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[1]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[0]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[0]/rounds[1]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/files[0]/stages[0]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=26；本轮新加入球队=25；场次=13；每组对阵回合数=2；允许重赛数=0。
  - 原字段：`/files[0]/stages[0]/rounds[2]/number_teams`，`/files[0]/stages[0]/rounds[2]/number_extra_teams`，`/files[0]/stages[0]/rounds[2]/number_matches`，`/files[0]/stages[0]/rounds[2]/number_legs`，`/files[0]/stages[0]/rounds[2]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw。
  - 原字段：`/files[0]/stages[0]/rounds[2]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[2]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[0]/rounds[2]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **日期**：本轮显式日期 2000-jun-20。
  - 原字段：`/files[0]/stages[0]/rounds[2]/draw_date`
- **偏移比赛日**：含 3 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[0]/rounds[2]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[0]/rounds[2]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 3 轮未在 Markdown 展开，JSON 仍保留全量。

### 阶段 2（cup，index=1）

- **阶段概况**：阶段 2：类型=cup，index=1，number_teams=未配置。
  - 原字段：`/files[0]/stages[1]/type`，`/files[0]/stages[1]/index`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 3 条 rounds 记录。
  - 原字段：`/files[0]/stages[1]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 3 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams_for_comp、get_qualified_teams_for_comp。
  - 原字段：`/files[0]/stages[1]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（3 条）

**第 1 轮**（`/files[0]/stages[1]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=6；本轮新加入球队=6；场次=3；每组对阵回合数=2；允许重赛数=0。
  - 原字段：`/files[0]/stages[1]/rounds[0]/number_teams`，`/files[0]/stages[1]/rounds[0]/number_extra_teams`，`/files[0]/stages[1]/rounds[0]/number_matches`，`/files[0]/stages[1]/rounds[0]/number_legs`，`/files[0]/stages[1]/rounds[0]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw。
  - 原字段：`/files[0]/stages[1]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[1]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[1]/rounds[0]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **日期**：本轮显式日期 2000-jun-20。
  - 原字段：`/files[0]/stages[1]/rounds[0]/draw_date`
- **偏移比赛日**：含 3 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[1]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[1]/rounds[0]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/files[0]/stages[1]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=8；本轮新加入球队=5；场次=4；每组对阵回合数=2；允许重赛数=0。
  - 原字段：`/files[0]/stages[1]/rounds[1]/number_teams`，`/files[0]/stages[1]/rounds[1]/number_extra_teams`，`/files[0]/stages[1]/rounds[1]/number_matches`，`/files[0]/stages[1]/rounds[1]/number_legs`，`/files[0]/stages[1]/rounds[1]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, avoid_teams_from_same_nation, seeded_draw。
  - 原字段：`/files[0]/stages[1]/rounds[1]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[1]/rounds[1]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[1]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **偏移比赛日**：含 3 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[1]/rounds[1]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **获胜奖金**：获胜奖金原始值为 0。
  - 原字段：`/files[0]/stages[1]/rounds[1]/winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[1]/rounds[1]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/files[0]/stages[1]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=4；本轮新加入球队=0；场次=2；每组对阵回合数=2。
  - 原字段：`/files[0]/stages[1]/rounds[2]/number_teams`，`/files[0]/stages[1]/rounds[2]/number_extra_teams`，`/files[0]/stages[1]/rounds[2]/number_matches`，`/files[0]/stages[1]/rounds[2]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **偏移比赛日**：含 3 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[1]/rounds[2]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **获胜奖金**：获胜奖金原始值为 0。
  - 原字段：`/files[0]/stages[1]/rounds[2]/winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 5000000。
  - 原字段：`/files[0]/stages[1]/rounds[2]/loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **出场奖金**：出场奖金原始值为 100000。
  - 原字段：`/files[0]/stages[1]/rounds[2]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。


### 阶段 3（league，index=2）

- **阶段概况**：阶段 3：类型=league，index=2，number_teams=36。
  - 原字段：`/files[0]/stages[2]/type`，`/files[0]/stages[2]/index`，`/files[0]/stages[2]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **联赛循环**：number_rounds=0，schema 定义为每两队相遇次数。
  - 原字段：`/files[0]/stages[2]/number_rounds`
  - Schema：`advanced\league.xml#leag:number_rounds`
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[0]/stages[2]/number_rounds`，`/files[0]/stages[2]/schedule`
  - Schema：`advanced\league.xml#leag:number_rounds`，`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **参赛来源**：定义了 3 个 teams 来源；get_qualified_teams_for_comp、get_qualified_teams、get_qualified_teams。
  - 原字段：`/files[0]/stages[2]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **换人规则**：阶段换人规则字段为 five_from_twelve_max_three_stoppages。
  - 原字段：`/files[0]/stages[2]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[2]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **对阵次序**：阶段对阵次序字段为 reverse。
  - 原字段：`/files[0]/stages[2]/fixture_order`
  - Schema：`advanced\league.xml#leag:fixture_order`
- **排名排序**：排序字段依次为 goal_difference → goals_for → goals_for_away_not_own_match → games_won → games_won_away → discipline_red_2_yellow_1 → uefa_club_coefficient。
  - 原字段：`/files[0]/stages[2]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

### 阶段 4（cup，index=3）

- **阶段概况**：阶段 4：类型=cup，index=3，number_teams=24。
  - 原字段：`/files[0]/stages[3]/type`，`/files[0]/stages[3]/index`，`/files[0]/stages[3]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 5 条 rounds 记录。
  - 原字段：`/files[0]/stages[3]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`

#### 逐轮配置（5 条）

**第 1 轮**（`/files[0]/stages[3]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=16；场次=8；每组对阵回合数=2；允许重赛数=0。
  - 原字段：`/files[0]/stages[3]/rounds[0]/number_teams`，`/files[0]/stages[3]/rounds[0]/number_matches`，`/files[0]/stages[3]/rounds[0]/number_legs`，`/files[0]/stages[3]/rounds[0]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, allow_fixed_draw_viewing, lower_seeded_team_at_home。
  - 原字段：`/files[0]/stages[3]/rounds[0]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[3]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[3]/rounds[0]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **偏移比赛日**：含 17 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[3]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **出场奖金**：出场奖金原始值为 9600000。
  - 原字段：`/files[0]/stages[3]/rounds[0]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/files[0]/stages[3]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=16；场次=8；每组对阵回合数=2；允许重赛数=0。
  - 原字段：`/files[0]/stages[3]/rounds[1]/number_teams`，`/files[0]/stages[3]/rounds[1]/number_matches`，`/files[0]/stages[3]/rounds[1]/number_legs`，`/files[0]/stages[3]/rounds[1]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 display_seeds_during_draw, allow_fixed_draw_viewing, lower_seeded_team_at_home。
  - 原字段：`/files[0]/stages[3]/rounds[1]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_low。
  - 原字段：`/files[0]/stages[3]/rounds[1]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **场地规则**：本轮场地规则字段为 home。
  - 原字段：`/files[0]/stages[3]/rounds[1]/stadium_rules`
  - Schema：`advanced\cup round.xml#cprn:stadium_rules`，`advanced\cup round.xml#cprn.offset_dates[]:stadium_rules`
- **偏移比赛日**：含 17 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[3]/rounds[1]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **出场奖金**：出场奖金原始值为 9600000。
  - 原字段：`/files[0]/stages[3]/rounds[1]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/files[0]/stages[3]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=8；场次=4；每组对阵回合数=2。
  - 原字段：`/files[0]/stages[3]/rounds[2]/number_teams`，`/files[0]/stages[3]/rounds[2]/number_matches`，`/files[0]/stages[3]/rounds[2]/number_legs`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`，`advanced\cup round.xml#cprn.offset_dates[]:number_matches`
- **抽签规则**：本轮抽签规则字段为 allow_fixed_draw_viewing, fixed_draw。
  - 原字段：`/files[0]/stages[3]/rounds[2]/draw_rules`
  - Schema：`advanced\cup round.xml#cprn:draw_rules`
- **赛程优先级**：本轮赛程优先级字段为 continental_cup_high。
  - 原字段：`/files[0]/stages[3]/rounds[2]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **偏移比赛日**：含 7 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[3]/rounds[2]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **出场奖金**：出场奖金原始值为 10600000。
  - 原字段：`/files[0]/stages[3]/rounds[2]/appearance_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 2 轮未在 Markdown 展开，JSON 仍保留全量。

## 结构自检与待复核

未发现当前已实现静态检查能够识别的异常（不等于通过编辑器验证）。

## 尚未单独解释的字段（频次前 30）

这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。

- `day_offset`：59 次；status=ambiguous；候选：Day Offset (advanced\cup match.xml#cpmt.offset_dates[]:day_offset) / Day Offset (advanced\cup round.xml#cprn.tv_dates[]:day_offset)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/offset_dates[0]/day_offset`，`/files[0]/stages[0]/rounds[2]/date/offset_dates[0]/day_offset`，`/files[0]/stages[0]/rounds[2]/date/offset_dates[2]/day_offset`
- `team`：36 次；status=ambiguous；候选：Team (advanced\conditional situational tests.xml#nsts.ETtw[]:team) / Team (advanced\cup fate actions.xml#cpfa:team)
  - 原字段示例：`/files[0]/stages[2]/ranking_levels[0]/team`，`/files[0]/stages[2]/ranking_levels[1]/team`，`/files[0]/stages[2]/ranking_levels[2]/team`
- `stgn`：30 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[0]/ranking_level_info[0]/main_stage_name/stgn`，`/files[0]/ranking_level_info[1]/main_stage_name/stgn`，`/files[0]/ranking_level_info[2]/main_stage_name/stgn`
- `valid_rules`：13 次；status=ambiguous；候选：Valid Cup Draw Rules (advanced\cup round.xml#cprn:valid_rules) / Valid Group Rules (advanced\group.xml#grou:valid_rules)
  - 原字段示例：`/files[0]/stages[0]/rounds[1]/valid_rules`，`/files[0]/stages[0]/rounds[2]/valid_rules`，`/files[0]/stages[0]/rounds[3]/valid_rules`
- `cup_tie_mappings`：12 次；status=unambiguous；候选：Cup Tie Mappings (advanced\cup round.xml#cprn:cup_tie_mappings)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/cup_tie_mappings`，`/files[0]/stages[0]/rounds[1]/cup_tie_mappings`，`/files[0]/stages[0]/rounds[2]/cup_tie_mappings`
- `draw_environment_size`：10 次；status=ambiguous；候选：Cup Draw Environment Size (advanced\default cup round.xml#dfrn:draw_environment_size) / Cup Draw Environment Size (advanced\league.xml#leag:draw_environment_size)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/draw_environment_size`，`/files[0]/stages[0]/rounds[1]/draw_environment_size`，`/files[0]/stages[0]/rounds[2]/draw_environment_size`
- `count_teams_from_stage_1`：6 次；status=unambiguous；候选：Count Number Of Teams From Stage (1) (advanced\ranking level info.xml#rlvi.ranking_level_info[]:count_teams_from_stage_1)
  - 原字段示例：`/files[0]/ranking_level_info[7]/count_teams_from_stage_1`，`/files[0]/ranking_level_info[8]/count_teams_from_stage_1`，`/files[0]/ranking_level_info[9]/count_teams_from_stage_1`
- `count_teams_from_stage_2`：6 次；status=unambiguous；候选：Count Number Of Teams From Stage (2) (advanced\ranking level info.xml#rlvi.ranking_level_info[]:count_teams_from_stage_2)
  - 原字段示例：`/files[0]/ranking_level_info[7]/count_teams_from_stage_2`，`/files[0]/ranking_level_info[8]/count_teams_from_stage_2`，`/files[0]/ranking_level_info[9]/count_teams_from_stage_2`
- `stage`：6 次；status=ambiguous；候选：Stage[COMP stage type for menu] (advanced\cup fate actions.xml#cpfa:stage) / Next Stage - Stage Index (advanced\cup fate actions.xml#cpfa:stage)
  - 原字段示例：`/files[0]/stages[2]/requirements[0]/stage`，`/files[0]/stages[2]/requirements[1]/stage`，`/files[0]/stages[2]/teams[1]/stage`
- `cup_tie_index`：6 次；status=ambiguous；候选：Tie Index (0 = first) (advanced\cup round.xml#cprn.cup_tie_mappings[]:cup_tie_index) / Cup Tie Index (If Previous Stage Is A Cup Round) (advanced\stage.xml#stag.cup_team_league_links[]:cup_tie_index)
  - 原字段示例：`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[0]/cup_tie_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[1]/cup_tie_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[2]/cup_tie_index`
- `home_team_index`：6 次；status=ambiguous；候选：Home Team Index (advanced\cup round.xml#cprn.cup_tie_mappings[]:home_team_index) / Home Team Type (advanced\nation.xml#natn.regular_friendlies[]:home_team_index)
  - 原字段示例：`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[0]/home_team_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[1]/home_team_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[2]/home_team_index`
- `home_last_cup_tie`：6 次；status=unambiguous；候选：Home Team Last Round Tie Index (advanced\cup round.xml#cprn.cup_tie_mappings[]:home_last_cup_tie)
  - 原字段示例：`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[0]/home_last_cup_tie`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[1]/home_last_cup_tie`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[2]/home_last_cup_tie`
- `away_team_index`：6 次；status=ambiguous；候选：Away Team Index (advanced\cup round.xml#cprn.cup_tie_mappings[]:away_team_index) / Away Team Type (advanced\nation.xml#natn.regular_friendlies[]:away_team_index)
  - 原字段示例：`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[0]/away_team_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[1]/away_team_index`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[2]/away_team_index`
- `away_last_cup_tie`：6 次；status=unambiguous；候选：Away Team Last Round Tie Index (advanced\cup round.xml#cprn.cup_tie_mappings[]:away_last_cup_tie)
  - 原字段示例：`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[0]/away_last_cup_tie`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[1]/away_last_cup_tie`，`/files[0]/stages[3]/rounds[2]/cup_tie_mappings[2]/away_last_cup_tie`
- `process_early_finish`：4 次；status=ambiguous；候选：Process Early Finish (advanced\league.xml#leag:process_early_finish) / Check For Early Finish (advanced\stage.xml#stag.requirements[]:process_early_finish)
  - 原字段示例：`/files[0]/stages[2]/requirements[0]/process_early_finish`，`/files[0]/stages[2]/requirements[1]/process_early_finish`，`/files[0]/stages[3]/requirements[0]/process_early_finish`
- `seeding_1`：3 次；status=unambiguous；候选：Seeding 1 (advanced\cup round.xml#cprn.valid_rules[]:seeding_1)
  - 原字段示例：`/files[0]/stages[3]/rounds[0]/valid_rules[0]/seeding_1`，`/files[0]/stages[3]/rounds[0]/valid_rules[1]/seeding_1`，`/files[0]/stages[3]/rounds[1]/valid_rules[0]/seeding_1`
- `seeding_2`：3 次；status=unambiguous；候选：Seeding 2 (advanced\cup round.xml#cprn.valid_rules[]:seeding_2)
  - 原字段示例：`/files[0]/stages[3]/rounds[0]/valid_rules[0]/seeding_2`，`/files[0]/stages[3]/rounds[0]/valid_rules[1]/seeding_2`，`/files[0]/stages[3]/rounds[1]/valid_rules[0]/seeding_2`
- `files`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files`
- `number_check_days`：1 次；status=unambiguous；候选：Clash Days (advanced\default cup round.xml#dfrn:number_check_days)
  - 原字段示例：`/files[0]/stages[3]/rounds[3]/number_check_days`
