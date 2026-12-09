# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\reports\editor_gen\preset_specs\output\comp_eng_fa_cup_1436.xml`
- SHA256：`c8dddb7630d0fc5a1adc4c309fb9fe038830b47d24873752fbed298e5e2b3cc1`
- 格式：`advanced_competitions`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：64 条；待核实 0 条；结构错误 0 条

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
  "stages": 1,
  "cup_rounds": 11,
  "facts": 64,
  "leaf_scalar_occurrences": 512,
  "named_field_occurrences": 597,
  "not_yet_interpreted_occurrences": 98,
  "issue_counts": {
    "error": 0,
    "review": 0,
    "warning": 0
  }
}
```

## Advanced competition DBID=1301426

- **赛事标识**：competition.DBID=1301426；赛事类型=main_cup；branch=1436，version=1000。
  - 原字段：`/files[0]/competition`，`/files[0]/type`，`/files[0]/branch`，`/files[0]/version`
- **赛事窗口**：日期区间：sep (offset=0) 至 jun (offset=1)；base_year=2000。
  - 原字段：`/files[0]/date_range`，`/files[0]/base_year`
  - 限制：月份与年份偏移按原值描述；不能等同于比赛真实开始/结束日。
- **阶段数量**：共有 1 个 stages 条目。
  - 原字段：`/files[0]/stages`
- **奖金参考表**：typical_prize_money 含 12 条原值行。
  - 原字段：`/files[0]/typical_prize_money`
  - 限制：未处理币种和 -1/0 sentinel。

### 阶段 1（cup，index=0）

- **阶段概况**：阶段 1：类型=cup，index=0，number_teams=276。
  - 原字段：`/files[0]/stages[0]/type`，`/files[0]/stages[0]/index`，`/files[0]/stages[0]/number_teams`
  - Schema：`advanced\stage.xml#stag:type`，`advanced\group.xml#grou.child_region_limits_new[]:type`，`advanced\group.xml#grou.valid_rules[]:type`，`advanced\stage.xml#stag:index`，`advanced\stage.xml#stag.add_virtual_stage[]:index`
  - 限制：未指定人数不自动视为零；来源/默认值由引擎决定。
- **杯赛轮次**：包含 11 条 rounds 记录。
  - 原字段：`/files[0]/stages[0]/rounds`
  - Schema：`advanced\stage.xml#stag:rounds`
- **参赛来源**：定义了 10 个 teams 来源；get_division_teams、get_division_teams、get_division_teams、get_division_teams、get_division_teams、get_best_division_teams、get_best_division_teams、get_best_division_teams……。
  - 原字段：`/files[0]/stages[0]/teams`
  - Schema：`advanced\stage.xml#stag:teams`
  - 限制：这只是取队指令，不证明最终参赛名单已成功解析。

#### 逐轮配置（11 条）

**第 1 轮**（`/files[0]/stages[0]/rounds[0]`）

- **轮次参数**：第 1 轮：参赛队=160；本轮新加入球队=160；场次=80；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/files[0]/stages[0]/rounds[0]/number_teams`，`/files[0]/stages[0]/rounds[0]/number_extra_teams`，`/files[0]/stages[0]/rounds[0]/number_matches`，`/files[0]/stages[0]/rounds[0]/number_legs`，`/files[0]/stages[0]/rounds[0]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **赛程优先级**：本轮赛程优先级字段为 national_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[0]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **日期**：本轮显式日期 2000-sep-11。
  - 原字段：`/files[0]/stages[0]/rounds[0]/draw_date`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[0]/rounds[0]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **获胜奖金**：获胜奖金原始值为 3375。
  - 原字段：`/files[0]/stages[0]/rounds[0]/winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1125。
  - 原字段：`/files[0]/stages[0]/rounds[0]/loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 2 轮**（`/files[0]/stages[0]/rounds[1]`）

- **轮次参数**：第 2 轮：参赛队=80；本轮新加入球队=0；场次=40；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/files[0]/stages[0]/rounds[1]/number_teams`，`/files[0]/stages[0]/rounds[1]/number_extra_teams`，`/files[0]/stages[0]/rounds[1]/number_matches`，`/files[0]/stages[0]/rounds[1]/number_legs`，`/files[0]/stages[0]/rounds[1]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **赛程优先级**：本轮赛程优先级字段为 national_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[1]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[0]/rounds[1]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **获胜奖金**：获胜奖金原始值为 5625。
  - 原字段：`/files[0]/stages[0]/rounds[1]/winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 1875。
  - 原字段：`/files[0]/stages[0]/rounds[1]/loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

**第 3 轮**（`/files[0]/stages[0]/rounds[2]`）

- **轮次参数**：第 3 轮：参赛队=64；本轮新加入球队=24；场次=32；每组对阵回合数=1；允许重赛数=1。
  - 原字段：`/files[0]/stages[0]/rounds[2]/number_teams`，`/files[0]/stages[0]/rounds[2]/number_extra_teams`，`/files[0]/stages[0]/rounds[2]/number_matches`，`/files[0]/stages[0]/rounds[2]/number_legs`，`/files[0]/stages[0]/rounds[2]/number_replays`
  - Schema：`advanced\cup round.xml#cprn:number_teams`，`advanced\cup round.xml#cprn.child_region_limits[]:number_teams`，`advanced\cup round.xml#cprn:number_extra_teams`，`advanced\cup round.xml#cprn:number_matches`，`advanced\cup round.xml#cprn.tv_dates[]:number_matches`
- **赛程优先级**：本轮赛程优先级字段为 national_cup_low。
  - 原字段：`/files[0]/stages[0]/rounds[2]/priority`
  - Schema：`advanced\cup round.xml#cprn:priority`
- **偏移比赛日**：含 1 个偏移比赛日条目。
  - 原字段：`/files[0]/stages[0]/rounds[2]/date/offset_dates`
  - Schema：`advanced\cup round.xml#cprn:offset_dates`
- **获胜奖金**：获胜奖金原始值为 9375。
  - 原字段：`/files[0]/stages[0]/rounds[2]/winner_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。
- **失利奖金**：失利奖金原始值为 3125。
  - 原字段：`/files[0]/stages[0]/rounds[2]/loser_prize_money`
  - 限制：未转换币种；-1/0 可能为特殊含义，不能直接解释为已支付金额。

另外 8 轮未在 Markdown 展开，JSON 仍保留全量。

## 结构自检与待复核

未发现当前已实现静态检查能够识别的异常（不等于通过编辑器验证）。

## 尚未单独解释的字段（频次前 30）

这里只统计不在解释词表内的字段，不代表 schema 缺失或格式未解。

- `matches_type`：33 次；status=ambiguous；候选：Match Type (advanced\cup round.xml#cprn.tv_dates[]:matches_type) / Match Type (advanced\league schedule.xml#lgsh.tv_dates[]:matches_type)
  - 原字段示例：`/files[0]/stages[0]/rounds[2]/tv_dates[0]/matches_type`，`/files[0]/stages[0]/rounds[3]/tv_dates[0]/matches_type`，`/files[0]/stages[0]/rounds[3]/tv_dates[1]/matches_type`
- `stgn`：11 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/stage_name/stgn`，`/files[0]/stages[0]/rounds[1]/stage_name/stgn`，`/files[0]/stages[0]/rounds[2]/stage_name/stgn`
- `day_offset`：11 次；status=ambiguous；候选：Day Offset (advanced\cup match.xml#cpmt.offset_dates[]:day_offset) / Day Offset (advanced\cup round.xml#cprn.tv_dates[]:day_offset)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/date/offset_dates[0]/day_offset`，`/files[0]/stages[0]/rounds[1]/date/offset_dates[0]/day_offset`，`/files[0]/stages[0]/rounds[2]/date/offset_dates[0]/day_offset`
- `cup_tie_mappings`：11 次；status=unambiguous；候选：Cup Tie Mappings (advanced\cup round.xml#cprn:cup_tie_mappings)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/cup_tie_mappings`，`/files[0]/stages[0]/rounds[1]/cup_tie_mappings`，`/files[0]/stages[0]/rounds[2]/cup_tie_mappings`
- `valid_rules`：11 次；status=ambiguous；候选：Valid Cup Draw Rules (advanced\cup round.xml#cprn:valid_rules) / Valid Group Rules (advanced\group.xml#grou:valid_rules)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/valid_rules`，`/files[0]/stages[0]/rounds[1]/valid_rules`，`/files[0]/stages[0]/rounds[2]/valid_rules`
- `televise_replay`：8 次；status=unambiguous；候选：Televise Replay (advanced\cup round.xml#cprn.tv_dates[]:televise_replay)
  - 原字段示例：`/files[0]/stages[0]/rounds[3]/tv_dates[5]/televise_replay`，`/files[0]/stages[0]/rounds[3]/tv_dates[6]/televise_replay`，`/files[0]/stages[0]/rounds[3]/tv_dates[7]/televise_replay`
- `seeding_1`：6 次；status=unambiguous；候选：Seeding 1 (advanced\cup round.xml#cprn.valid_rules[]:seeding_1)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/valid_rules[0]/seeding_1`，`/files[0]/stages[0]/rounds[0]/valid_rules[1]/seeding_1`，`/files[0]/stages[0]/rounds[1]/valid_rules[0]/seeding_1`
- `seeding_2`：6 次；status=unambiguous；候选：Seeding 2 (advanced\cup round.xml#cprn.valid_rules[]:seeding_2)
  - 原字段示例：`/files[0]/stages[0]/rounds[0]/valid_rules[0]/seeding_2`，`/files[0]/stages[0]/rounds[0]/valid_rules[1]/seeding_2`，`/files[0]/stages[0]/rounds[1]/valid_rules[0]/seeding_2`
- `files`：1 次；status=not_in_schema；无规则组 schema 候选
  - 原字段示例：`/files`
