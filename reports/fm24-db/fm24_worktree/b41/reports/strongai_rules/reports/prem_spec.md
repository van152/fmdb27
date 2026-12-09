# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\reports\editor_gen\preset_specs\comp_eng_prem_1435.spec.json`
- SHA256：`12e55f7c59806f11842679990fb144959fb2ca14184b6530863b309399141bcd`
- 格式：`advanced_competitions`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：15 条；待核实 1 条；结构错误 0 条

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

## 源预设未转换部分

保留在 spec 的 passthrough：86 种字段、616 次 occurrence。不能当作规则已丢失或已执行。

- `id`：81
- `year`：48
- `dyom`：45
- `mont`：45
- `dyow`：37
- `id_1`：30
- `comp`：29
- `id_2`：28
- `time`：21
- `strl`：18
- `in_1`：17
- `stgn`：13

## 输入结构

```json
{
  "advanced_records": 1,
  "stages": 1,
  "cup_rounds": 0,
  "facts": 15,
  "leaf_scalar_occurrences": 225,
  "named_field_occurrences": 250,
  "not_yet_interpreted_occurrences": 43,
  "issue_counts": {
    "error": 0,
    "review": 1,
    "warning": 0
  }
}
```

## Advanced competition DBID=待 ID-provider 解析：competition_dbid

- **赛事标识**：competition.DBID=待 ID-provider 解析：competition_dbid；赛事类型=division；branch=1435，version=1000。
  - 原字段：`/files[0]/competition`，`/files[0]/type`，`/files[0]/branch`，`/files[0]/version`
- **赛事窗口**：日期区间：jul (offset=0) 至 may (offset=1)；base_year=2000。
  - 原字段：`/files[0]/date_range`，`/files[0]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 1 个 stages 条目。
  - 原字段：`/files[0]/stages`
- **奖金参考表**：typical_prize_money 含 20 条原值行。
  - 原字段：`/files[0]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（league，index=0）

- **阶段概况**：阶段 1：类型=league，index=0，number_teams=20。
  - 原字段：`/files[0]/stages[0]/type`，`/files[0]/stages[0]/index`，`/files[0]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`，`advanced\stage.xml#stag:number_teams`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **联赛循环**：number_rounds=2，schema 定义为每两队相遇次数。
  - 原字段：`/files[0]/stages[0]/number_rounds`
  - Schema：`advanced\league.xml#leag:number_rounds`
- **引擎场次范围校验**：引擎会计算该阶段实际最少/最多联赛场次，并分别检查是否落在预期范围内；聚合后的最小场次大于最大场次时还会报 invalid number of league games。
  - 原字段：`/files[0]/stages[0]/number_rounds`，`/files[0]/stages[0]/schedule`
  - Schema：`advanced\league.xml#leag:number_rounds`，`advanced\stage.xml#stag:schedule`
  - 引擎代码：REQ-STAGE-GAMES-RANGE (sub_140C68830 @ 0x140C68A35)
  - 限制：已恢复执行检查与错误分支；运行时 expected-range 字段尚未映射到确定的 XML 字段码。
- **理论双循环场次**（计算推导）：20 队、相遇 2 次时，标准完整循环赛每队 38 场、总计 380 场。
  - 原字段：`/files[0]/stages[0]/number_teams`，`/files[0]/stages[0]/number_rounds`
  - Schema：`advanced\stage.xml#stag:number_teams`，`advanced\league.xml#leag:number_rounds`
  - 限制：仅为完整循环赛算术推导；分组、拆分、指定赛程及跳过比赛可能改变实际值。
- **参赛来源**：定义了 1 个 teams 来源；get_division_teams。
  - 原字段：`/files[0]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。
- **比赛日**：已配置比赛日：sat 15:00, tue, wed。
  - 原字段：`/files[0]/stages[0]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
- **电视转播档期**：赛程里有 8 条 TV date 配置。
  - 原字段：`/files[0]/stages[0]/schedule`
  - Schema：`advanced\stage.xml#stag:schedule`
  - 限制：条数不代表最终转播场次；需编辑器/引擎计算。
- **换人规则**：阶段换人规则字段为 five_from_nine_max_three_stoppages。
  - 原字段：`/files[0]/stages[0]/subs_rules`
  - Schema：`advanced\league.xml#leag:subs_rules`
- **赛程优先级**：阶段赛程优先级字段为 league_low。
  - 原字段：`/files[0]/stages[0]/priority`
  - Schema：`advanced\league.xml#leag:priority`
- **对阵次序**：阶段对阵次序字段为 very_random。
  - 原字段：`/files[0]/stages[0]/fixture_order`
  - Schema：`advanced\league.xml#leag:fixture_order`
- **排名排序**：排序字段依次为 goal_difference → goals_for → own_match。
  - 原字段：`/files[0]/stages[0]/sort_rules`
  - Schema：`advanced\league.xml#leag:sort_rules`
  - 限制：次序为显式列表顺序；未据此推断隐藏的并列淘汰/附加赛规则。

## 结构自检与待复核

- **review / SPEC-PASSTHROUGH**：源 spec 存在 616 个尚未映射的字段 occurrence，跨 86 个字段标识；解释仅覆盖导出的已映射形状。
  - 原字段：源转换账本

## 尚未单独解释的字段（频次前 30）

这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。

- `position`：20 次；status=unambiguous；候选：Position (advanced\league.xml#leag.prize_money[]:position)
  - 原字段示例：`/files[0]/stages[0]/prize_money[0]/position`，`/files[0]/stages[0]/prize_money[1]/position`，`/files[0]/stages[0]/prize_money[2]/position`
- `matches_type`：8 次；status=ambiguous；候选：Match Type (advanced\cup round.xml#cprn.tv_dates[]:matches_type) / Match Type (advanced\league schedule.xml#lgsh.tv_dates[]:matches_type)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/tv_dates[0]/matches_type`，`/files[0]/stages[0]/schedule[0]/tv_dates[1]/matches_type`，`/files[0]/stages[0]/schedule[0]/tv_dates[2]/matches_type`
- `id_1`：2 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/start_date_fixture_date/id_1`，`/files[0]/stages[0]/schedule[0]/break_periods[0]/end_date_fixture_date/id_1`
- `id_2`：2 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/start_date_fixture_date/id_2`，`/files[0]/stages[0]/schedule[0]/break_periods[0]/end_date_fixture_date/id_2`
- `files`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files`
- `break_periods`：1 次；status=ambiguous；候选：Break Periods (advanced\league schedule.xml#lgsh:break_periods) / Break Periods (advanced\reserves.xml#rsrl.reserve_leagues[]:break_periods)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods`
- `start_date_fixture_date`：1 次；status=ambiguous；候选：Start Date (from Fixture Dates list) (advanced\league schedule.xml#lgsh.break_periods[]:start_date_fixture_date) / Announcement Date - Set Using Fixture Date (advanced\league.xml#leag.tv_decision_dates[]:start_date_fixture_date)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/start_date_fixture_date`
- `end_date_fixture_date`：1 次；status=unambiguous；候选：End Date (from Fixture Dates list) (advanced\league schedule.xml#lgsh.break_periods[]:end_date_fixture_date)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/end_date_fixture_date`
- `block_postponed_matches`：1 次；status=unambiguous；候选：Block Postponements (advanced\league schedule.xml#lgsh.break_periods[]:block_postponed_matches)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/block_postponed_matches`
- `allow_specified_date`：1 次；status=unambiguous；候选：Allow Specified Dates (advanced\league schedule.xml#lgsh.break_periods[]:allow_specified_date)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[0]/allow_specified_date`
- `end_year`：1 次；status=ambiguous；候选：End Year (advanced\comp.xml#acmp.helpers[]:end_year) / End Year (advanced\cup fate actions.xml#cpfa:end_year)
  - 原字段示例：`/files[0]/stages[0]/schedule[0]/break_periods[1]/end_year`
- `number_places`：1 次；status=unambiguous；候选：Number Of Places (advanced\group.xml#grou.extra_fate_places[]:number_places)
  - 原字段示例：`/files[0]/stages[0]/relegation/number_places`
- `tv_decision_dates`：1 次；status=unambiguous；候选：TV Decision Dates (advanced\league.xml#leag:tv_decision_dates)
  - 原字段示例：`/files[0]/stages[0]/tv_decision_dates`
- `days_to_look_ahead`：1 次；status=unambiguous；候选：Days To Look Ahead For Matches (advanced\league.xml#leag.tv_decision_dates[]:days_to_look_ahead)
  - 原字段示例：`/files[0]/stages[0]/tv_decision_dates[0]/days_to_look_ahead`
- `tv_decision_period`：1 次；status=unambiguous；候选：Repeating Period (Days) (advanced\league.xml#leag.tv_decision_dates[]:tv_decision_period)
  - 原字段示例：`/files[0]/stages[0]/tv_decision_dates[0]/tv_decision_period`
