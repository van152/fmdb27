# FM24 竞赛规则静态解释报告

- 输入：`D:\tmp\fm24\reports\editor_gen\preset_specs\patch_demo_fa_cup_params.spec.json`
- SHA256：`cb9c0940843b8014619e4d275eb68b1770b467726feeb1817e250419ffc55fa3`
- 格式：`patch_operations`
- Schema：`D:\tmp\fm24\reports\editor_schema\rule_groups.json`
- 解释事实：6 条；待核实 0 条；结构错误 0 条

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
  "patch_operations": 1,
  "patch_field_assignments": 5,
  "cup_rounds": 0,
  "facts": 6,
  "leaf_scalar_occurrences": 0,
  "named_field_occurrences": 0,
  "not_yet_interpreted_occurrences": 0,
  "issue_counts": {
    "error": 0,
    "review": 0,
    "warning": 0
  }
}
```

## Generator patch（未应用）


### 操作 1

- **补丁匹配条件**：operation[0] 仅声明匹配目标 file_type=comp, DBID=1301388。
  - 限制：该 spec 不附带基础档案，无法证明匹配成功。
- **补丁设值**：修改意图：将 year 设为 2024。
  - 原字段：`/operations[0]/set/year`
  - 限制：只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。
- **补丁设值**：修改意图：将 base_year 设为 2000。
  - 原字段：`/operations[0]/set/base_year`
  - 限制：只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。
- **补丁设值**：修改意图：将 date_range/start_month 设为 oct。
  - 原字段：`/operations[0]/set/date_range/start_month`
  - 限制：只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。
- **补丁设值**：修改意图：将 date_range/end_month 设为 jun。
  - 原字段：`/operations[0]/set/date_range/end_month`
  - 限制：只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。
- **补丁设值**：修改意图：将 date_range/end_year_offset 设为 1。
  - 原字段：`/operations[0]/set/date_range/end_year_offset`
  - 限制：只解释补丁操作，不推断覆盖前数值、冲突合并或实际引擎行为。

## 结构自检与待复核

未发现当前已实现静态检查能够识别的异常（不等于通过编辑器验证）。
