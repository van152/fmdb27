# 校验器规则映射对照 V2（b42）

静态证据索引；不代表编辑器运行时验收。L3=exe 静态；L4 本工作区仍为 0。

## 0. 计数和去重口径

| 项 | 数量 | 口径 |
|---|---:|---|
| 静态候选 | 59 | 35 聚合项 + 24 漏项；不是全 exe 完备规则数 |
| preflight | 9 | 当前 editor_preflight.py::RULES |
| 独立引擎规则 | 5 | ENGINE_RULES.md 五条 |
| 原始条目和 | 73 | 59+9+5 |
| 精确重复 | 3 | 引擎 #18/#19/#44 与静态候选 #18/#19/#44 |
| 严格去重后来源条目并集 | **70** | 部分重合按两条保留 |
| 59×9 成对比较 | 531 | 每对均含 verdict + 静态 VA + preflight 行号 |
| Pair verdict counts | 312 context-blocked / 3 partial / 5 related / 149 no-direct / 62 other-domain | sum=531 |

不把“相关主题”当重复项：#14 与 STAGE-DUP-INDEX 仅部分重合（引擎另有未解 vtable 谓词）；静态 #18/#19/#44 与三条引擎规则是精确同一断言；preflight 与静态候选有 #1/#29/#37 三处部分重合。70 是保守的来源条目并集，不是 editor.exe 的数学完备规则总数；59 也不是完备全集。

## 1. 59 条静态候选逐条对照

完整 531 行 pairwise 细节和证据对象在 `validator_rule_map.json`。无同一规则时仍逐 pair 标明不映射/上下文阻塞；下面每条同时给出落地可行性。

| # | 静态候选 | 静态 VA | 与 preflight 的关系 | Verdict / 可实现性评估 |
|---:|---|---|---|---|
| 1 | 旧值快照匹配 / 引用完整性护栏 | `0x1418d64ae` → `0x1414eb6c3`，`sub_1414E90B0` | 部分: PREFLIGHT-SSDS-ADD-FORBIDDEN; 相关非同一: PREFLIGHT-DB-CHANGE-LSOP-SHAPE | `conditional_with_base_database`：The complete base DB record and its old Ssds item snapshot; a DBC alone cannot tell whether olvl equals the current entry. |
| 2 | change-type/version 守卫 / 枚举或其它 | `0x14190e157` → `0x1414eb798`，同函数；`cmp edx,0x76c`、`and 0x1ff`、`cmp 1` | 相关非同一: PREFLIGHT-DB-CHANGE-SHAPE; 相关非同一: PREFLIGHT-DB-CHANGE-OPCODE-SHAPE | `defer_until_wire_semantics`：A recovered mapping of the vers/change-type bits to accepted DBC versions and operation classes. |
| 3 | Ssds 专用 setter 分派 / 其它 | `cmp ebx,'Ssds'` @ `0x141186f72` → case @ `0x141187a93` | 相关非同一: PREFLIGHT-SSDS-ADD-FORBIDDEN | `not_a_rejection_rule`：Nothing for a validator: this is a field-handler dispatch point, not a reject condition. |
| 4 | 最大球场容量要求 / 容量 | `0x1418d62d8` → `0x1405c29e2` | 无同一/直接映射 | `separate_rule_group_validator`：League requirement rows plus the complete competition/team/stadium database needed to calculate actual maximum capacity. |
| 5 | 最小球场容量要求 / 容量 | `0x1418d62f1` → `0x140f98d65` | 无同一/直接映射 | `separate_rule_group_validator`：League requirement rows and actual minimum capacity for all applicable stadiums. |
| 6 | B 队球场容量要求 / 容量 | `0x1418d630a` → `0x140f98dbc` | 无同一/直接映射 | `runtime_context_required`：B-team affiliation, league applicability, and the actual B-team stadium capacity. |
| 7 | 最小坐席容量 / 容量 | `0x1418d632a` → `0x140f98e4d` | 无同一/直接映射 | `runtime_context_required`：The applicable stadium's seat/capacity values and league requirement scope. |
| 8 | 坐席比例 / 容量 | `0x1418d634b` → `0x140f98e6a` | 无同一/直接映射 | `runtime_context_required`：The engine's seating-percentage denominator, seat count, and applicable league requirement. |
| 9 | 启用容量 / 容量 | `0x1418d6377` → `0x14084aa6e` | 无同一/直接映射 | `runtime_context_required`：The engine's used-capacity calculation (iuse/capc) and applicable league requirement. |
| 10 | 球场要求降级为建议 / 其它 | `0x1418e6a51` → `0x140f98d48` | 无同一/直接映射 | `separate_rule_group_validator`：The nation/league recommendation toggle and test result severity transformation. |
| 11 | 最小总容量小于最小坐席容量时忽略 / 容量 | `0x14193a284` → `0x14095fe3a` | 无同一/直接映射 | `runtime_context_required`：Host nation, stadium pool membership, capacity requirement, and final-venue allocation state. |
| 12 | League Requirements 测试入口 / 其它 | `0x14193ac05` → `0x1405f0c25`（调用方另见 `0x140046bcb`） | 无同一/直接映射 | `not_a_predicate`：This is a standard-test entrypoint, not an input invariant. |
| 13 | 联赛要求不满足时禁用规则 / 引用完整性/容量 | `0x1418e16e0` → `0x140099e3a` | 相关非同一: PREFLIGHT-DANGLING-REFERENCE | `runtime_context_required`：Complete league requirements, nation/competition/club links, actual teams, stadiums, and rule-group enablement state. |
| 14 | 同 competition stage index 不得重复 / 唯一性 | `0x1418d9bcc` → `0x140981e38` | 部分引擎重合: STAGE-DUP-INDEX | `runtime_context_required`：The candidate and existing stage arrays plus the unresolved vtable+0x280 predicate; duplicate index is not unconditional. |
| 15 | lowest ranking level ≤ highest / 范围 | `0x1419021b6` → `0x141eebbe3` | 无同一/直接映射 | `separate_rule_group_validator`：The ranking-level range values and the engine's signed/sentinel interpretation. |
| 16 | ranking priority 必须声明 low/high / 其它 | `0x1418d5f00`,`0x1418d5f45` → `0x140950e2b`,`0x140950c0b` | 无同一/直接映射 | `separate_rule_group_validator`：Ranking-priority rows and whether low/high declarations are required for the active competition type. |
| 17 | highest position 与 lowest position 顺序 / 范围 | `0x14191150b` → `0x140c08c5f` | 无同一/直接映射 | `runtime_context_required`：Resolved league-fate actions, position ranges, stage type, and actual table positions. |
| 18 | 实际 min/max 场次落入声明范围 / 容量 | `0x14192668f`,`0x1419266f7` → `0x140b0e619` 等 | 精确引擎规则: REQ-STAGE-GAMES-RANGE | `runtime_context_required`：Generated fixtures across all stages/groups and computed actual min/max games; local DBC rows do not contain this schedule. |
| 19 | 排名推导球队数一致 / 容量 | `0x14193d710` → `0x1413bb2f0` | 精确引擎规则: REQ-TEAMS-RANKING | `runtime_context_required`：Every ranking-level row, resolved stage expected counts, and the actual competition team list. |
| 20 | virtual stage 只能加在 child comp / 引用完整性 | `0x1418fea66` → `0x140936a8b` | 无同一/直接映射 | `runtime_context_required`：Parent/child competition graph and resolved stage type. |
| 21 | sub-league position/top-N 不超过组队数 / 容量 | `0x1418f4d7c`,`0x1418f4d3a` → `0x1409ddf49`,`0x14095b229` | 无同一/直接映射 | `runtime_context_required`：Group membership, sub-league table rows, and resolved team counts. |
| 22 | promotion/playoff/lower-division fate 数量一致 / 唯一性/引用完整性 | `0x1418fddb4`,`0x1418fb894`,`0x1418fb92b`,`0x1418fb9c4` → `0x140910776`,`0x14090f6b5`,`0x14090f569`,`0x14090f414` | 无同一/直接映射 | `runtime_context_required`：Promotion/playoff/lower-division fate graph and actual allocations. |
| 23 | group teams/order/max stages 合法 / 容量/枚举 | `0x1418e852a`,`0x1418f3399`,`0x1418fa31d` → `0x1410eb840`,`0x1408eae09`,`0x1409bb3f0` | 无同一/直接映射 | `separate_rule_group_validator`：The active group/stage rule configuration and applicable team counts; schema enum/range checks alone do not reproduce engine semantics. |
| 24 | 单败 away goals、首回合 decider、best-of-3 decider / 枚举/条件 | `0x1418ed56b`,`0x1418f377e`,`0x1418f37c5` → `0x140add34d`,`0x140add8d8` | 无同一/直接映射 | `runtime_context_required`：Cup round legs, match rules, decider/away-goals state, and round type. |
| 25 | 次回合必须有 deciding rule / 条件 | `0x141910a3f` → `0x140317cf0` | 无同一/直接映射 | `separate_rule_group_validator`：The second-leg configuration plus deciding match-rule selection. |
| 26 | Cup date 不得在 Xmas blackout / 日期窗口 | `0x1418eeb83` → `0x140becac0` | 无同一/直接映射 | `runtime_context_required`：Generated cup fixture dates, nation calendar/blackout behavior, and round context. |
| 27 | fixture plan preset 与 custom plan 互斥 / 唯一性 | `0x14190f570` → `0x140bd5bc4` | 无同一/直接映射 | `separate_rule_group_validator`：The same group-stage object containing both preset fixture plan and custom plan fields. |
| 28 | custom plan 要求 no-randomise / 条件 | `0x1418e12ba` → `0x140c8f11e` | 无同一/直接映射 | `separate_rule_group_validator`：The same stage's custom fixture-plan and no-randomise flags. |
| 29 | start date ≤ end date、day offset 合法 / 日期窗口 | `0x14190b13b` → `0x140b46e00`；offset 另见 `0x1418e0fb1/0x1418e0ff9` | 部分: PREFLIGHT-DATE-START-AFTER-END | `partial_existing_check`：Only decoded DBC date pairs are checked today; rule-group schedule dates and day-offset semantics need their own input adapter. |
| 30 | squad 上限 11、homegrown 要求 nation 支撑 / 容量/引用 | `0x14191099e`,`0x14190d44a` → `0x140cc1a69`,`0x140d25cec` | 无同一/直接映射 | `runtime_context_required`：Squad-selection rows, nation-rule support, player eligibility/rosters, and the active competition. |
| 31 | 加密目录只允许 encrypted DBC / 其它 | `0x141940e00` → `0x140f576cc` | 无同一/直接映射 | `separate_container_loader_check`：The actual DBC path and encrypted-directory policy; decoded-DBC JSON is already past this loader boundary. |
| 32 | format-file symbol 必须已注册 / 其它 | `0x141908c33` → `0x140105140` | 无同一/直接映射 | `separate_format_registry_check`：The editor's registered format-symbol table at load time. |
| 33 | 标准测试需先保存、选 league、已加载 DB / 其它 | `0x1418e3743`,`0x1418dce30`,`0x14190bfad` → `0x1400132c8`,`0x14004734d`,`0x14009cf3a` | 无同一/直接映射 | `not_applicable_to_archive_preflight`：UI save state, league selection, and loaded database state. |
| 34 | 编辑 XML 期间禁止同时改数据库记录/其它 | `0x1418ec77b`,`0x14191843e` → `0x14001d0d1`,`0x14030eda7`；其中一个 seed 没有 RIP ref | 无同一/直接映射 | `not_applicable_to_archive_preflight`：Live editor XML-edit/database-edit mode state. |
| 35 | 未授权联赛球员照片计数/其它 | `0x1418ea3c7` → `0x14015edfb` | 无同一/直接映射 | `runtime_context_required`：Player picture records, nation licensing flags, and the tested competition/nation scope. |
| 36 | `STAD-HOST-POOL-CAP` / 容量 | `0x1418e3db5` → `0x140bda4f8`,`0x140f9f428` (`0x140bda2f5`,`0x140f9f41a`) | 无同一/直接映射 | `runtime_context_required`：Host pool members, their capacities, and scheduled final requirements. |
| 37 | `STAD-ALT-TYPE` / 枚举 | `0x14190ded4` → `0x1414eacde`,`0x1424b4d3d`,`0x1425f253e` (`0x1414e9b3e` 等) | 部分: PREFLIGHT-ENUM-OUT-OF-RANGE | `partial_existing_check`：An exe-backed STAD-ALT-TYPE-to-club.Calt/cate field binding; preflight can only check schema enum values once the field is uniquely bound. |
| 38 | `STAD-RULE` / 其它（语义未验证） | `0x1419109d6` → `0x140b443e6`,`0x140ce776f`,`0x140e0e513` | 无同一/直接映射 | `blocked_semantics_unknown`：The rule object's identity and the meaning of the observed constants/branches. |
| 39 | `STAD-NEED-MORE` / 容量 | `0x1418e7354` → `0x140ce7ba9` (`0x140ce7958`) | 无同一/直接映射 | `runtime_context_required`：All host-stadium pool candidates and the required final count. |
| 40 | `REQ-MAX-CA` / 容量 | `0x1418d60cf` → `0x140f9baef`,`0x141c9cc04` | 无同一/直接映射 | `runtime_context_required`：The applicable league requirement and current-ability values for the full player population. |
| 41 | `REQ-MIN-CA` / 容量 | `0x1418d60e3` → `0x140f9bb0c`,`0x14152c7db`,`0x142a40cdf` | 无同一/直接映射 | `runtime_context_required`：The applicable league requirement and current-ability values for the full player population. |
| 42 | `REQ-SQUAD-ELIG` / 引用完整性 | `0x1418d606f` → `0x140f9ad91`,`0x140f9adae`,`0x14103848f` | 无同一/直接映射 | `runtime_context_required`：Squad-selection eligibility, nation-rule support, and eligible player lists. |
| 43 | `LEAGUE-REQ-CHECK` / 其它（测试入口） | `0x1418e3e2b` → `0x14002a4e3`,`0x1408dad28`,`0x140d69bd9` | 无同一/直接映射 | `not_a_predicate`：This is a Check Stage Requirements entrypoint, not an individual data constraint. |
| 44 | `LEAGUE-REQ-BACKUP` / 容量 | `0x1418dc76b` → `0x1408de16b` (`0x1408dde96`) | 精确引擎规则: LEAGUE-REQ-BACKUP | `exact_engine_rule_but_context_gated`：Whether division size actually changes in the target season and the active required_teams row; missing backup alone is not always an error. |
| 45 | `REQ-REALFIX-BEFORE` / 日期窗口 | `0x141927470` → `0x1400a2ee9` (`0x1400a2e33`) | 无同一/直接映射 | `runtime_context_required`：Imported real-life fixture dates plus the first generated scheduled fixture date (±2-day comparison). |
| 46 | `REQ-REALFIX-AFTER` / 日期窗口 | `0x1419274d3` → `0x1400a3137`,`0x140a25011` (`0x1400a2e33`,`0x140a24fd1`) | 无同一/直接映射 | `runtime_context_required`：Imported real-life fixture dates plus the last generated scheduled fixture date (±2-day comparison). |
| 47 | `STAGE-MAXGAMES-SET` / 容量 | `0x1418e14f1` → `0x1411da941`,`0x14136883b` | 无同一/直接映射 | `runtime_context_required`：Reserve child competition stage creation state and whether max_games is unset. |
| 48 | `STAGE-ACH-NO-STAGE` / 引用完整性 | `0x1418e14ba` → `0x14093e3ad` (`0x14093e245`) | 无同一/直接映射 | `runtime_context_required`：The ranking-level achievement row and resolution of its target stage reference. |
| 49 | `STAGE-NAME-MISS` / 其它 | `0x14190cb7e` → `0x140ab5a06`,`0x1411020e9` | 无同一/直接映射 | `separate_rule_group_validator`：The active stage rule object and required display/name reference. |
| 50 | `STAGE-FOUND-DUP` / 唯一性/一致性 | `0x14190cc98` → `0x140a6ef48` (`0x140a6ebcc`) | 无同一/直接映射 | `runtime_context_required`：Stage-name aliases and the resolved slot-to-name map. |
| 51 | `STAGE-SPLIT-POS` / 条件 | `0x14193f812` → 30 refs (e.g. `0x141def97e`,`0x143836390`) | 无同一/直接映射 | `runtime_context_required`：Split-stage configuration, split positions, and actual group sizes. |
| 52 | `GROUP-NOUPPER` / 引用完整性 | `0x1418e88e1` → `0x140a25b80`,`0x143f6bc12` | 无同一/直接映射 | `runtime_context_required`：Promotion target competition and an existing upper-division relation. |
| 53 | `CUP-ALLOC` / 容量 | `0x1418ee2c0` → `0x140a8c968` (`0x140a8c892`) | 无同一/直接映射 | `runtime_context_required`：Cup entrants, round allocation constraints, and the generated draw plan. |
| 54 | `FIX-SUBLEAGUE-TABLE` / 引用完整性 | `0x14190c0ef` → `0x140c67156` (`0x140c6710b`) | 无同一/直接映射 | `runtime_context_required`：Fixture stage and all sub-league table definitions for the relevant group. |
| 55 | `SQUAD-INVALID-TYPE` / 枚举 | `0x1419405f7` → `0x140d25cec`,`0x140d28d0a` | 无同一/直接映射 | `separate_rule_group_validator`：The rule-group squad-selection type field and its exact enum binding; DBC entity enum preflight does not parse rule-group XML. |
| 56 | `SQUAD-NUM` / 枚举/范围 | `0x1418f3b55` → `0x1414f46e5` (`0x1414f4358`) | 无同一/直接映射 | `separate_rule_group_validator`：Squad-number records and their team/type uniqueness constraints. |
| 57 | `RESERVE-SQUAD` / 条件 | `0x1418f7309` → `0x1408cf046` (`0x1408cee96`) | 无同一/直接映射 | `runtime_context_required`：Reserve competition type and the active domestic-division squad-selection configuration. |
| 58 | `EDT-ARRAY-OOB` / 容量（通用防护） | `0x1418ee348` → `0x14139ae97` (`0x14139ae8e`) | 无同一/直接映射 | `not_an_archive_rule`：This is a generic editor container bounds safety assertion, not a DBC/schema field predicate. |
| 59 | `EDT-NO-DB` / 其它（未验证） | string VA `0x14191186b`；无 code ref | 无同一/直接映射 | `string_only_ui_context`：Test-runner database state and a recovered call chain; the string is outside the counted 59 and has no direct code xref in the original scan. |

## 2. 9 条 preflight 规则的来源和双向差集

当前 preflight 输入范围是 decoded DBC `db_changes`；不含 rule-group XML、生成赛程、完整基础 DB 或编辑器 UI 状态。

| preflight ID | stage / 等级 | 对应静态行 | VA / editor_preflight.py 行 | 来源与边界 |
|---|---|---|---|---|
| `PREFLIGHT-DUPLICATE-CHANGE` | load / L1 | 59 行均无同一断言 | `0x141919356` / L447-469 | Preflight's exact repeated-payload warning is a conservative tool heuristic. VA 0x141919356 has a string and an xref in the b39 census, but no recovered call chain tying that message to this exact tuple identity; the string-only candidate was explicitly outside the 59-row seed index. |
| `PREFLIGHT-DANGLING-REFERENCE` | load-conditional / L1 | #13 related_not_same | `0x141927101` / L509-544 | Conditional schema-reference check; requires a caller-supplied complete ID index. The missing-competition string 0x141927101 is outside the 59 rows and does not prove the generic index policy. |
| `PREFLIGHT-DATE-START-AFTER-END` | apply / L3 | #29 partial_overlap | `0x14190b13b, 0x140b46e00` / L319-351; L544-590 | Direct fixture-manager date-order diagnostic; implemented only when both date values exist as sortable decoded DBC changes. No opaque date decoding or schedule generation. |
| `PREFLIGHT-ENUM-OUT-OF-RANGE` | apply / L3 | #37 partial_overlap | `0x14190ded4, 0x1414eacde` / L473-501 | Schema enum membership check over changed database fields. Alternative-stadium type is a candidate overlap, but static type-to-Calt/cate binding remains cautious. |
| `PREFLIGHT-SSDS-ADD-FORBIDDEN` | apply / L3 | #1 partial_overlap, #3 related_not_same | `0x1414eb6c3, 0x141186f72` / L592-610 | Schema allow_add=false + decoded full-new-item shape. Related to the Ssds apply guard; old-snapshot matching remains a separate invariant. |
| `PREFLIGHT-DB-CHANGE-SHAPE` | apply / L3 | #2 related_not_same | `0x1443318b4` / L368-379 | Decoded DBC envelope/corpus contract with an IDA call-site; no one of the 59 rows states this same six-key structural check. |
| `PREFLIGHT-DB-CHANGE-LSOP-SHAPE` | apply / L3 | #1 related_not_same | `0x141430d30, 0x141430fbf, 0x141430fd6, 0x141430fd8, 0x141430fec, 0x14143101c, 0x141431048, 0x1414310d0, 0x1414310f8` / L368-446 | LSOP executor branch semantics plus payload-shape policy. b39's 0..5 switch is static; several branches have no corpus examples, and it is not a rule-group assertion row. |
| `PREFLIGHT-DB-CHANGE-OPCODE-SHAPE` | apply / L3 | #2 related_not_same | `0x140e47052, 0x140e47514, 0x140fe27a2, 0x140fe403a, 0x140fe48ec` / L379-410 | ADDR/COPY/DELE handler payload policy. Static handler sites are direct, but no matching single candidate row among the 59 expresses these decoded envelope checks. |
| `PREFLIGHT-SCHEMA-VALUE-RANGE` | schema / L1 | 59 行均无同一断言 | `reports/editor_gen/VALIDATION_V4.md §2 #4-#9` / L473-507 | Tool-side master.json range policy; no independent editor.exe assertion VA. It is not the stadium league-requirement comparisons in rows 4-9. |

### Preflight-only 来源

- `DUPLICATE-CHANGE`: exact-payload warning 是工具侧保守启发；VA `0x141919356` 有字符串/xref census，但未恢复调用链证明编辑器以该 tuple identity 拒绝；该 string-only 种子原本不在 59 行中。
- `DANGLING-REFERENCE`: 只有 caller 声明完整目标 ID 集才启用；missing-competition 字符串不等于通用 FK 策略。
- `DB-CHANGE-SHAPE` / `LSOP-SHAPE` / `OPCODE-SHAPE`: DBC envelope 与执行器静态结构策略；相关 VA/调用点在 b39 文档/LSOP 报告，59 个规则候选里没有同一条业务断言。
- `SCHEMA-VALUE-RANGE`: master.json 值域工具策略，无独立 editor.exe 拒绝 VA；不可把它等同 stadium league requirement 的 4–9 行。
- 已核实的 entity 叶绑定（完整定义在 JSON `entity_fourcc_preflight_bindings`）：`club.Calt/cate` enum、`club.Calt/stdt` + `endt` date、`stad.Ssds` list（`allow_add=false`）。这些 schema/工具绑定不自动证明任何静态 candidate 使用相同字段语义。

## 3. 五条引擎规则字段映射审计

规则组 XML 与 DB entity 字段是两套 schema。规则组根记录有 4 字符 record id（rqtm/rlvi/stag），叶字段是 backup_teams/index/number_teams 等长 XML key；master.json 未给这些叶字段 DB-property FourCC。本报告将 leaf_fourcc 留空，不造码。

| 引擎规则 | runtime 访问 | master.json 候选 | leaf FourCC | 结论 |
|---|---|---|---|---|
| `LEAGUE-REQ-BACKUP` | `sub_1408DDCC0`; {"array_stride": 64, "field_offset": 50, "width_bits": 16, "condition": "word == 0xffff", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_1408ddcc0.c:222-226"} | `rqtm.required_teams.backup_teams` | — | `high_confidence_cross_reference_not_proven_at_offset`：The function's error text and condition agree with the master definition 'Fallback Number Of Teams'. The old engine report explicitly says the exact runtime-structure-offset-to-field mapping is not recovered. Preserve that limit; do not claim +0x32 is proven to be backup_teams. |
| `STAGE-DUP-INDEX` | `sub_140981550`; {"candidate_stage_index_offset": 76, "array_slot": "stage_list[v47]", "predicate_vtable_offset": 640, "error_condition": "existing stage non-null and virtual predicate returns 0", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140981550.c:339-371"} | `stag.index` | — | `strong_l3_semantic_link_leaf_offset_not_serialization_proven`：The runtime value is explicitly used as a stage-array index and the branch reports 'stage already found at index'; master defines advanced/stage.xml#stag.index (integer 0..30). The root record id stag is a FourCC; the leaf field is the XML key index, not a four-character database property. The +0x4c structure-to-XML-member link is semantic cross-evidence, not a recovered serializer map. |
| `REQ-STAGE-GAMES-RANGE` | `sub_140C68830`; {"runtime_range_object_offsets": [7, 8], "checks": "computed actual min/max games against per-stage byte range; emits two date-independent errors", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140c68830.c:121-128,138,269"} | `未定.advanced\reserves.xml[0]/fields[10]/list_item_fields[41]/list_item_fields[1] (minimum_matches), advanced\reserves.xml[0]/fields[10]/list_item_fields[41]/list_item_fields[2] (maximum_matches)` | — | `blocked_expected_range_xml_binding_not_recovered`：master has Minimum/Maximum Games only under reserve_league_extra_league_games; there is no expected_minimum_games/expected_maximum_games field definition or code evidence binding those reserve fields to this LEAGUE_STAGE calculation. Do not substitute them. No FourCC leaf mapping exists in the rule-group schema. |
| `REQ-TEAMS-RANKING` | `sub_140934CF0`; {"actual_team_vector_offsets": [1976, 1984], "ranking_resolver": "sub_14093B0C0 and sub_14093AE60 thunk -> 0x143881de0", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_140934cf0.c:136-176,617"} | `rlvi.ranking_level_info.number_teams, count_teams_from_stage_1, count_teams_from_stage_2, count_teams_from_stage_3, count_teams_from_stage_4, count_teams_from_stage_5, count_teams_from_stage_6, main_stage_name, sub_stage_name` | — | `partial_schema_candidate_runtime_member_not_pinned`：master exposes a ranking_level_info row with No. Teams and stage-name/count fields; code proves ranking-row resolution and comparison with the actual competition team vector. It does not prove which row member/byte offset supplies the expected count. The 0x14093AE60 wrapper jumps into .reloc (0x143881de0), whose virtual filters are still opaque. Root id rlvi is a FourCC; leaf fields are long XML keys, not FourCC properties. |
| `REQ-RANKING-STAGE-RESOLVE` | `sub_14093B0C0`; {"stage_array_offsets": [448, 456], "candidate_virtual_predicates": [312, 616, 624, 632, 656, 784, 808, 1064], "error_string_va": "0x1418f642f", "source_lines": "reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:44-130"} | `rlvi.ranking_level_info.main_stage_name, sub_stage_name, competition, requirements, level` | — | `blocked_virtual_filters_and_row_member_selection`：The resolver scans stage objects and reaches a no-stage error. The master fields are plausible selectors but the function's row-member-to-XML binding and per-stage virtual predicates are not recovered. No FourCC leaf mapping can be asserted. |

L3 映射层级：3/5 条的 runtime 字段语义直接由反汇编钉住——LEAGUE-REQ-BACKUP 的 +0x32 16-bit fallback sentinel、STAGE-DUP-INDEX 的 +0x4c stage index、REQ-STAGE-GAMES-RANGE 的 +7/+8 声明 min/max games；其中 backup_teams 与 stag.index 有对应 master 候选，games-range 的 XML leaf 仍未恢复。其余两条已钉住 runtime vector/stage-array 访问，但 ranking row member 与 virtual selector 未恢复。严格的“runtime offset → XML leaf FourCC”口径 0/5：master 的规则组叶字段不是 FourCC，不能虚构映射。

## 4. 指定字段/规则边界

- **REQ-REALFIX-BEFORE/AFTER（静态 #45/#46，±2 天）**：`sub_1400A2E20` 比较导入 real-life fixture 与首/末生成日程日期；见 `b42_evidence/validator_clusters_disassembly.txt` 和 `reports/reverse_engineering/decompiled/function_1400a2e20.c`。master 有 Basic Stage dates / League first/last fixture date 等候选，但 VA 没把 runtime vector 绑定到某个 leaf；需要完整 real-life fixture list + generated schedule window。
- **Cup Xmas（静态 #26）**：`sub_140BEC1E0` / error string `0x1418eeb83` 在运行时按 fixture date 判定；cup-round schema 提供轮次和 offset dates，不等于生成后的绝对 fixture date；缺 nation calendar + round/schedule context。
- **Stage/Fate**：#14 候选 `advanced/stage.xml#stag.index`；#17 可见 schema 候选为 `advanced/stage teams.xml#Stea` 的 fate/top_position/bottom_position；vtable predicate 与 runtime item binding 未解。
- **Squad**：#30/#55 指向 `advanced/fixture rules.xml#fxrl` / `squad selection rules.xml#sqsr` 长 XML 字段；不是 DBC FourCC。max-11/homegrown 还需完整 squad/roster/nation context。

## 5. GUI standard tests 分派链

```text
sub_1400128A0 (UI command/event dispatch)
  └─ call sub_14009CF00 @ 0x140013914
       └─ DB-loaded gate: string 0x14190bfad / ref 0x14009cf3a
sub_1400464A0 (standard-test setup)
  ├─ no-leagues gate: 0x1418dce30 / 0x14004734a
  ├─ 'Testing league requirements...': 0x14193ac05 / 0x140046bcb
  └─ call sub_1400415A0 @ 0x140046bfb
       └─ generic executor; downstream checks use subsystem functions/virtual callbacks
```

调用点/字符串链可静态定位，但不是一个覆盖全部 rule groups 的万能 Validator。没有恢复集中 rule-function pointer table；`Validating database` 精确字符串未找到。断言簇到子系统可定位，逐条从 `sub_1400415A0` 到业务断言的动态/虚调用边仍未闭合：

| 簇 | 锚点 | 源码/子系统归属 | GUI reachability |
|---|---|---|---|
| Stadium / League Requirements | `0x1405c291c`, `0x140f98d00`, `0x14084aa47` | `comps_rule_groups` / stadium capacity | 测试家族已定位，单规则 edge 未恢复 |
| Stage / games | `sub_140981550`, `sub_140c68830` | `code\comp` stage / league_stage | runtime rule path，未证明逐条直达 |
| Ranking / stage resolver | `sub_140934cf0`, `sub_14093b0c0` | `code\comp\actual_comp.cpp` | 多个 vtable predicates；无集中表 |
| Cup / Xmas | `sub_140add34d`, `sub_140bec1e0` | `code\comp\cup_stage.cpp` / fixture setup | subsystem 定位，GUI edge 未证 |
| Real-life fixture windows | `sub_1400a2e20` | `game_rule_group_manager` | 生成赛程上下文 |
| Squad selection | `sub_140cc11d0`, `sub_1400ac12c` | squad / game rule manager | static cluster，统一 dispatch 未证 |

`EDITOR_EXE_MAP.md` 的独立字符串/RTTI 统计提供 subsystem 归类（2,935 RTTI descriptors、243 `sicomps` 类型、55 条 competition/rule source-path records）；归属证据不等于 GUI 调用链。

## 6. vtable+640（slot 80）负结果

`sub_140981550` 在重复 index 分支经 `[vtable+0x280]` 调现有 stage 对象谓词；只有返回 0 才报错（字符串引用位于 `0x140981e38`，字符串 VA `0x1418d9bcc`）。因此重复 index 不是无条件唯一规则。
已排除/未恢复路径：saved IDB 94,586 functions、7,042 names，名字扫描 `??_7`/vftable/vtable 命中 0；目标函数只有间接 virtual call，现有 direct xrefs 不能指到 slot 80 实现；未恢复类层级/vftable slot map。语义结论留空，不推断“虚拟阶段”等含义。

## 7. b44 preflight 扩展建议

| 优先级 | 建议 | 门槛/边界 |
|---|---|---|
| P0 | 当前不新增 DBC-only hard rules | 9 条覆盖现有可判定形状；未发现可安全新增的独立引擎 predicate |
| P1 | base snapshot mismatch review | #1；须有 complete base DB + old snapshot |
| P1 | dynamic required-teams backup review | #44；须先算跨季人数变化，缺 backup 单独不足以拒绝 |
| P2 | 单独 rule-group XML cross-field validator | #15/#16/#27/#28/#47/#49/#55；不是现有 preflight 输入 |
| P2 | generated schedule checks | #18/#26/#45/#46；需完整赛程、nation blackout、stage context |
| P3 | stage duplicate index 只做 review | #14；vtable+640 未解，禁设 unconditional ERROR |
| P3 | vers/opcode 细化 | #2；先还原版本位域/调用顺序，勿把 handler failure 推成编辑器校验 |

结论：当前没有新的规则能在不扩充输入模型的情况下安全加入 decoded-DBC preflight；后续优先扩充数据适配器，不为数量升级 L1 heuristic。

## 8. 重放

```powershell
py -V:3.12 -I scripts/b42_validator_map.py --help
py -V:3.12 -I scripts/b42_validator_map.py
py -V:3.12 -I scripts/editor_pe_disasm.py --pe input/editor.exe func 0x1408DDCC0 0x140981550 0x140C68830 0x140934CF0 0x14093B0C0
```
IDA pseudocode was generated from the saved IDB's worktree-local copy `tmp_b42/editor_merge_v2.i64`; replay details and output VA register are in `reports/qa/IDA_PROVENANCE.md §7`. No game/editor launch or process attach. L4=0.
