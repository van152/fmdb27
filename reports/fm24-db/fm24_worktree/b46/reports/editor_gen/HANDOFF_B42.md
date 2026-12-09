# HANDOFF_B42 — 校验器规则映射战役

工作树：`<work-root>\fm24_worktree\b42`；分支：`work/b42-validator`；本阶段起点：`f4f95e0`。未切分支、未合并、未 push。

**证据口径：** L1=工具/自家回环，L2=独立参照，L3=exe 静态，L4=真机加载。本任务新增引擎/UI 结论最高 L3；L4=0，不声称运行时验收通过。

## 1. 交付物

| 路径 | 内容 |
|---|---|
| `scripts/b42_validator_map.py` | 可重跑生成器；读取现有 59 候选、9 条 preflight、master.json 与代码行引用，写机器 JSON 和 Markdown。`py -V:3.12 -I scripts/b42_validator_map.py --help` 可用。 |
| `reports/editor_gen/validator_rule_map.json` | 59×9 全部 **531** pair verdict/rationale/evidence_refs；9 条 preflight 来源/代码行/schema entity 绑定；5 条引擎规则运行时偏移与 rule-group 候选。 |
| `reports/editor_gen/VALIDATOR_PARITY_V2.md` | 59 条逐条对照表、9 条来源差集、5 条引擎字段审计、GUI standard-test 分派链、vtable+640 负结果、b44 建议。 |
| `reports/editor_gen/b42_evidence/` | 8 份 IDA 伪代码、3 份 IDB-free 反汇编、vtable/xref census JSON。重放信息登记在 `reports/qa/IDA_PROVENANCE.md §7`。 |
| `tmp_b42/PROGRESS.md` | 阶段 0 与本阶段记录。 |

## 2. 映射数字与去重

- 静态候选 59（35 聚合项 + 24 漏项）；preflight 9；独立引擎规则 5。原始来源条目和 **73**。
- 531 pair verdict：runtime context 阻塞 **312**，partial **3**，related-not-same **5**，no-direct **149**，other-domain/not-a-rule **62**。
- 仅静态 #18/#19/#44 与 `REQ-STAGE-GAMES-RANGE` / `REQ-TEAMS-RANKING` / `LEAGUE-REQ-BACKUP` 是精确重复；严格来源条目并集 **70**。静态 #14 与 `STAGE-DUP-INDEX` 仅部分重合；静态—preflight #1/#29/#37 部分重合。
- “79 条量级”不等于已经找到 79 条完备断言：本轮覆盖是指定的 59+9+5 来源集合，结论数按上面严格去重口径报告。

## 3. 五条引擎规则字段结论

| 规则 | L3 runtime 字段/逻辑 | master.json 绑定状态 |
|---|---|---|
| `LEAGUE-REQ-BACKUP` | 64-byte row 中 `+0x32` 的 16-bit `0xffff` fallback sentinel；错误串语义与 fallback team 数相符 | `rqtm.required_teams.backup_teams` 是强语义候选；未证明 `+0x32` 到 XML member/序列化槽的对应关系 |
| `STAGE-DUP-INDEX` | candidate stage `+0x4c` 作为 stage-array index；已有 stage 仅在 vtable+`0x280` predicate 返回 0 时才报错 | `stag.index` 强 L3 语义映射；未恢复 serializer/member table；不是无条件唯一性 |
| `REQ-STAGE-GAMES-RANGE` | runtime row `+7/+8` 是声明 min/max games byte，并与计算所得 actual min/max 比较 | expected range 的 rule-group XML leaf 未恢复；`reserves.xml` 的 `minimum_matches/maximum_matches` 只是不同语境候选，不能替代 |
| `REQ-TEAMS-RANKING` | 实际 team vector、ranking resolver 与预期计数比较路径已见 | `rlvi.ranking_level_info` row 候选存在；哪个 member 提供 expected count 未钉死 |
| `REQ-RANKING-STAGE-RESOLVE` | 遍历 stage array，并用多个 virtual predicate 过滤/解析 | `main_stage_name/sub_stage_name/competition/requirements/level` 只是候选；selector 与 XML member 未钉死 |

按 runtime field **语义**口径，前三条有直接 L3 字段角色；按“runtime offset → XML leaf FourCC”严格口径是 0/5，因为 rule-group XML 叶字段不是 DB property FourCC。不要把候选写成已经完成的序列化字段映射。

## 4. GUI、vtable 与 preflight 建议

- Standard-test UI 入口静态链：`sub_1400128A0` → `sub_14009CF00`（数据库加载门槛）→ `sub_1400464A0`（no-leagues / “Testing league requirements”）→ `sub_1400415A0`（通用执行器）。字符串与 code xref 支持入口链；各业务断言到执行器的逐项 virtual/callback edge 仍未闭合，没有恢复覆盖所有 rule groups 的集中函数指针表。
- Stage duplicate 使用 vtable `+640`（slot 80）谓词；库名扫描没有命中命名 vftable，目标只有间接调用，direct xref 不指向 slot 实现。负结论仅是“本轮路线未定位”，不是谓词不存在。禁止将 #14 变成 unconditional ERROR。
- 给 b44 的建议：当前不向 decoded-DBC-only preflight 加新 hard rule。base-snapshot、dynamic required-teams、rule-group XML cross-field、generated schedule 检查各自需要扩展输入；完整清单和优先级见 V2 报告 §7。本轮没有改 `scripts/editor_preflight.py`。

## 5. 验收与重放

- 已跑本 worktree 的 `py -V:3.12 -I scripts/run_regression.py`：**12/12 PASS、FAIL 0、SKIP 0**（192.4 秒）。该脚本更新的 corpus/baseline/self-test 产物已恢复至运行前状态。
- 重新生成映射：`py -V:3.12 -I scripts/b42_validator_map.py`。
- 伪代码/反汇编重放参数与 IDB 安全边界：`reports/qa/IDA_PROVENANCE.md §7`。使用 `tmp_b42/editor_merge_v2.i64` 本地副本；共享 `ida/editor_merge_v2.i64` SHA-256 前后不变；没有启动或附加游戏/编辑器。
- 静态候选原始定义：`reports/editor_schema/EDITOR_VALIDATION_FULL.md §2–3`；preflight 定义：`reports/editor_gen/validator_parity/RULE_PARITY.json` 与 `scripts/editor_preflight.py`；引擎规则基线：`reports/strongai_rules/reports/ENGINE_RULES.md`。

## 6. 未闭合项

1. #14 的 vtable+640 谓词实现/类型语义。
2. #18 expected min/max games 的 rule-group XML 绑定。
3. #19 与 `REQ-RANKING-STAGE-RESOLVE` 的 ranking row member/virtual selectors。
4. LEAGUE-REQ-BACKUP `+0x32` 到 `backup_teams` 的序列化结构证明。
5. UI generic executor 到每一条业务 assertion 的完整分派边。
6. 59 条是现有候选索引，不是 editor.exe 全程序校验规则完备穷举；不以 70 或 79 冒充完备总数。
