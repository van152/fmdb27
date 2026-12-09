# 引擎规则字段映射 V2（b52）

**范围与证据：L3 静态；L4=0。** 本文更新 b42 留下的两条 ranking 引擎规则：本轮恢复了规则组 metadata field-code 与 evaluator 的直接映射，同时明确仍不适用/未恢复的固定成员偏移与 DB property FourCC 边界；不声称整个 editor.exe 已全量恢复。

## 1. 严格映射口径

目标格式是 `runtime offset → FourCC → master.json 语义`。但 ranking/stage 配置属于 `master.json#/rule_groups`，不是 DBC entity properties：`rlvi`/`stag` 是根 record ID；`number_teams`、`main_stage_name`、`index` 等 XML 叶字段不是四字符数据库 property。`PROPERTY_MAP.md` 的 FourCC 规则只适用于数据库字段码，不能把根 ID 或长 XML key 改写成叶 FourCC。

因此以下以 **`leaf_fourcc: null`** 如实记录。根 record ID 仅作 root identity，不冒充字段码。本轮动态 field metadata key 映射已补足名称、运行时消费与语义；固定 `rlvi` 成员偏移不适用，且 metadata key 不是 DBC `PROPERTY_MAP` 叶属性码。因此仍保留 `leaf_fourcc: null`，不再把“未映射”描述为本轮结论。

## 2. `REQ-TEAMS-RANKING`

| 项 | L3 结论 |
|---|---|
| 引擎执行链 | `sub_140934CF0`（VA `0x140934cf0`）从 actual team vector `[a3+1976, a3+1984)` 得到实际队数 `v9`；遍历 ranking levels，对 `sub_14093AE60`（`0x14093ae60` thunk）→ `sub_143881DE0`（`0x143881de0`）返回的每项数量 `v115` 求和为 `v13`，最终比较 `v13 == v9`。 |
| 直接错误诊断 | 字符串 VA `0x14193d710`：`Number of teams in competition ([%number#1]) doesn't match expected number of teams from rankings ([%number#2])`；RIP 引用 `0x140934f90` 属主 `sub_140934CF0`。 |
| 相关 stage 方法 | selected stage vtable +312（slot 39）用于生成 ranking-level result。CUP_STAGE 的实现 `sub_140AB5390` 同时发出 #49 `STAGE-NAME-MISS`；该关联是具体 stage method 与 error string 的静态证据，不是 `rlvi` 序列化绑定。 |
| 字段码与语义 | `number_teams→ntms`；`count_teams_from_stage_1..6→cts1..cts6`。元数据初始化器注册这些键，`sub_14093D3E0` 按相同 code 查找。 |
| 三件套结论 | 运行时动态 vector entry 为 stride 16、key `+0`、value wrapper `+8`；`ntms` 为显式数量候选，`ctsN` selectors 取 stage array 项并经 stage method `+392` 得到 count 后累加，再与 actual team vector count 比较。固定 `rlvi` struct member offset 不适用；DB leaf FourCC 仍 null。 |
| 剩余边界 | XML 长字段名、metadata code 与 evaluator 使用已 L3 对齐；runtime 是按 key 查找的动态字段表，不存在可声称的固定成员偏移。metadata `ntms`/`ctsN` 不是 DBC `PROPERTY_MAP` 叶属性码，故 `leaf_fourcc=null` 保留。 |

关键反编译证据：`reports/editor_gen/b42_evidence/engine_decomp_140934cf0.c:136-176,617`；新增 `reports/editor_gen/b52_evidence/engine_decomp_143881de0.c`、`engine_decomp_14093d3e0.c:599-677,1051-1316`；字段码注册表 `b52_evidence/rule_group_field_metadata.json` 与 lookup 实现 `rule_group_field_lookup_ida.json#/records/0x143886870`；`vtable_predicates.json` selector 台账。`sub_140934CF0` 在 `0x140934f90` 引用 mismatch 文本，并将 actual vector count `v112`、ranking count sum `v111` 格式化进诊断。`sub_143881DE0` 还比较结果结构 byte `+19` 与输入 ranking level，inline 产生 `ranking level is wrong`；这些是可见的运行时计算/输出字段，不证明 XML 输入成员偏移。

## 3. `REQ-RANKING-STAGE-RESOLVE`

| 项 | L3 结论 |
|---|---|
| stage array | `sub_14093B0C0`（VA `0x14093b0c0`）遍历 `[a1+448,a1+456)`。 |
| selector 方法 | 可证虚调用 byte offsets：`+312,+616,+624,+632,+656,+784,+808,+1064`。PE RTTI 中 12 个 stage-family vtable 对这些 selector 给出 78 条 method pointer 记录；全 RTTI 同数值 slot 观察另列为未关联 type 的候选。 |
| branch 语义 | `+656` 返回值与 6 比较；+1064 返回值参与 stage 候选标记；+632 非零门控和 +624/+632 选择分支；+784/+808 形成嵌套 stage/子对象访问；+616 非零分支可短路返回；`+312` 输出 ranking-level 结果。以上仍是未命名虚方法的代码形状；具体 XML 字段映射由下方 metadata key / evaluator 链独立证明，不把这些 vtable slots 直接冒充叶字段偏移。 |
| 新诊断 | `sub_14093D3E0` 字符串 VA `0x1418f86af`：`Competition is using wrong stage for ranking level info`，code ref `0x14093e132`，helper 调用 `0x14093e143`。同函数另有 #48 `0x1418e14ba`（stage achievement type ranking level with no stage set）。`sub_14093B0C0` 内联文本为 `no league stage found for league ranking level info`。 |
| 字段码与语义 | `level→levl`、`competition→comp`、`main_stage_name→mnsn`、`sub_stage_name→sbsn`、`requirements→strq`；`sub_14093D3E0` 直接消费这些键。主/子 stage 名经 `sub_140FE7960`、`sub_140FFAA00` 路径解析。 |
| 三件套结论 | XML 成员→metadata key→evaluator 消费及 stage-name 解析已 L3 对齐；vector entry key/value offsets 为 `+0/+8`，stride 16。stage array / 虚方法 selector census 仍独立成立；固定 `rlvi` member offset 不适用，DB leaf FourCC=null。 |
| 剩余边界 | 字段码消费已不再只是错误文本推测；但这些是 rule-group metadata tags 而非 DBC `PROPERTY_MAP` 字段码，且运行时是动态 key/value vector，没有固定 `rlvi` C++ 成员偏移。因此严格 DB `leaf_fourcc` 保持 null，不把 stage class vtable slot 当作叶 FourCC。 |

主要证据：`reports/editor_gen/b42_evidence/engine_decomp_14093b0c0.c:44-130`；新增 `b52_evidence/engine_decomp_14093d3e0.c:599-855,927-954`、`engine_decomp_143881de0.c`、`rule_group_field_metadata.json`；`rule_group_meta_builder_ida.json` 与 `rule_group_field_lookup_ida.json`；`vtable_predicates.json#/evidence/ranking_stage_resolver_selector_rows`；`b52_evidence/virtual_method_thunks.txt`。

## 4. 与 b52 新映射的关系

- `STAGE-DUP-INDEX` 的 slot 80 已映射为 stage-family 虚拟类型谓词：3 个 `VIRTUAL_*_STAGE` 返回 true，9 个列明的非虚拟 stage 返回 false；`sub_140981550` 只在 false 时发 duplicate-index 错误。这把“重复 index”从无条件规则纠正为 conditional，不改变其叶字段 `stag.index` 的 schema 候选边界。
- `STAGE-NAME-MISS` #49 的 error string `0x14190cb7e` 与 `CUP_STAGE` vtable +312 method `sub_140AB5390` 精确对齐；它属于静态候选 #49，不证明 `rlvi` row schema。
- `Competition is using wrong stage for ranking level info` 是本轮新恢复的 L3 string/code-ref 事实，但不在已有 59 条种子表中；V3 map 单独列为 seed 外候选，不改写 59 项完整性口径。

### 补充：其他 metadata key 消费点（不并入两条 ranking 规则）

全 PE code-immediate scan + bounded Hex-Rays review 找到次级 key compare：`main_stage_name_2→msn2` 在 `sub_140D3E5E0` 4 处；`sub_stage_name_2→sbs2` 在该函数 4 处、并在 `sub_1409208F0` 1 处；`number_teams_2→ntm2` 在 `sub_140AD8010` 2 处。均为运行时 16-byte entry 的 DWORD key 比较，函数有 PE unwind owner。当前 schema 仅为 `number_teams_2` 提供字段定义（cup fate actions，“Number Of Best Teams”）；`main_stage_name_2` / `sub_stage_name_2` 在当前 `rule_groups.json` 无字段定义。`sub_1409208F0` 含通用错误文本 `could not find value for string`，但没有证据把该诊断归因到 `sbs2` 分支。

这只证明额外 metadata key 的直接消费，不恢复这些函数的完整业务角色，不把它们并入 `REQ-TEAMS-RANKING` / `REQ-RANKING-STAGE-RESOLVE`，也不新增 validator rule。机读证据 `b52_evidence/rule_group_secondary_consumers.json` 记录全部 11 个精确 `cmp dword ptr [reg], key` sites、所属 `.pdata` range 与 schema 边界。

## 5. 结论

两条规则现已获得实质性 L3 字段映射：注册函数给出 XML 字段名→metadata key，`sub_14093D3E0` 按相同 key 直接读取，并可对应到 team-count / stage-name 语义；运行时容器是 16-byte 动态 key/value vector（key `+0`、value wrapper `+8`），不是固定结构成员。剩余限制是固定 `rlvi` 成员偏移不适用，以及这些 metadata tags 不属于 DBC `PROPERTY_MAP` 叶属性码。因此不得把 `ntms`/`ctsN`/`mnsn` 写成 DB property FourCC；机读 v3 的 `leaf_fourcc` 仍为 null，但字段语义映射状态已升级。

字段码重放证据：`reports/editor_gen/b52_evidence/rule_group_field_metadata.json`（1,236 个注册项、L3 rlvi crosswalk）；原始 Hex-Rays 来源为 `rule_group_meta_builder_ida.json`、`rule_group_meta_builder_impls_ida.json`、`rule_group_field_lookup_ida.json`，消费点见 `engine_decomp_14093d3e0.c:599-1316`。

重跑：

```powershell
py -V:3.12 -I scripts/b52_vtable_predicates.py --selftest --json
py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --selftest --json
py -V:3.12 -I scripts/b52_rule_group_secondary_consumers.py --selftest --json
py -V:3.12 -I scripts/b52_validator_map.py --selftest --json --report
```

全部新增证据最高 L3；没有启动/附加游戏或编辑器，L4=0。
