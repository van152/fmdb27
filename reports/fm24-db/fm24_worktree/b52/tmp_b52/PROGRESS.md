# b52 进度检查点（2026-11-17）

## 工作树与安全边界

- 工作树：`<work-root>\fm24_worktree\b52`；分支 `work/b52-vtable-predicates`。
- 基线起点 `f66cd37`；检查点初始化 commit `f20390f`；本轮产物另行提交在 b52 分支。
- 所有写入在本 worktree。授权共享 IDB `ida/editor_merge_v2.i64` 只读；分析仅打开 `tmp_b52/editor_merge_v2.i64` 副本。PE `input/editor.exe` SHA-256=`b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`。
- 本轮为完整回归临时在 worktree 建立 3 个指向主树数据的只读 junction（dbc_decoded/decrypted/save samples），回归后已逐个 `os.rmdir` 删除 junction；未改主树数据。共享 IDB SHA-256 保持 `c544f79d3e4cbc047cbc7f8c479d4c685cf3113bf9ee4ad3a06b31c38f8a2658`。

## 已确认 L3 事实

- PE COL/RTTI 扫描：3,711 个有效 COL / vftable address point；122 张表有 slot 80，14 个不同 slot-80 目标。stage family 中 12 张：3 个 `VIRTUAL_*_STAGE` slot80 返回 true，另外 9 个列明 stage class 返回 false。
- `sub_140981550` 仅在既有 stage 的 `[vtable+0x280]`（+640/slot80）返回 0 时报告 duplicate-stage-index。#14 是条件性类型门控，不能写成无条件唯一性。
- ranking resolver 8 个 selector offsets `+312/+616/+624/+632/+656/+784/+808/+1064`；stage-family vtable 对应 78 个 method pointer 行；全 RTTI 1,307 行。`STAGE-NAME-MISS` #49、`STAGE-ACH-NO-STAGE` #48 及 seed 外 ranking-stage 诊断的字符串与代码引用均落盘。
- 640 个 predicate 源集合仍未定位。`.debug` 有 96/762 项、`.reloc` 有 1,605/1,650 项长 executable-address run，共 4,113 个 qword。`.debug` run A 96 项专项 triage：74 个不同 `.rdata` 目标，72 个 tail-jump wrappers；70 个 jump destinations 中 31 个可 Hex-Rays，21 个调用 `sub_1404BC020 → sub_142C455B0` floor-like numeric helper（读取低 32-bit float lane，ABI/input 类型不独立定论；signed-32-bit 转换范围内），0 个 error-helper 关联；另有两个非尾跳入口以 `cvttss2si` 将 float32 转 signed integer 后写入低 8/16 位；run A index80 候选项（`0x1417d7050`）是 `VCRUNTIME140!memcpy` 的 16-byte adapter，4/8/16-byte copy wrappers 各出现 6 次；run A 未证明为 vftable，表级用途仍未恢复。run B 的 762 项已识别为 `sub_1447E7910` 传给 CRT `_initterm` 的初始化回调数组，旁边 4 项传给 `_initterm_e`；全可执行段 scan 仅发现这两处 startup direct callsite；不是 validator。两个 `.reloc` run 没有 COL、PE unwind owner、起点/slot80-cell 直接 XREF，且 733 个 exact IDA function starts 与 error-helper owner 的交集为 0；身份仍未证实。两个 end-exclusive qword 的全可执行段 RIP-relative scan 仅发现一处 LEA 和一处 ADD memory operand；run C caller 伪代码将 qword 作混淆算术输入，run D 指令无 PE unwind owner，不据此认定数组消费。另将 62,087 个 RTTI vtable method entries 与 991 个 `sub_140809040` direct-XREF owner 相交，得到 627 occurrences / 125 unique method owners；这不是已证实的 640 predicate 集合。batch0 的 50 个 owner 已反编译，3 个 exact error-string VAs 对齐静态种子 #32/#45/#46；重复通用 owner 与 seed 外诊断仍需逐批审查。**不将任何 run/交集冒充 640 谓词。**
- 两条 ranking rule 的字段映射已升级：1,236 个 `sub_14080D1A0` 注册调用恢复 XML 字段名→metadata key；`sub_14093D3E0` 直接消费 `number_teams→ntms`、`count_teams_from_stage_1..6→cts1..cts6`、`level→levl`、`competition→comp`、`main_stage_name→mnsn`、`sub_stage_name→sbsn`、`requirements→strq`。runtime field vector stride 16、key `+0`、value wrapper `+8`；cts selectors 经 stage array / method +392 得到计数并参与 team-count 比较。固定 `rlvi` struct member offset 不适用于动态 key/value map；DB `leaf_fourcc=null` 仍保留，详见 `ENGINE_RULES_V2.md`。
- 次级 key scan 新确认 11 个直接比较点：`msn2` 在 `sub_140D3E5E0` 4 处；`sbs2` 在 `sub_140D3E5E0` 4 处、`sub_1409208F0` 1 处；`ntm2` 在 `sub_140AD8010` 2 处。`number_teams_2` 对应 cup-fate-actions schema (“Number Of Best Teams”)；`main_stage_name_2`/`sub_stage_name_2` 在现有 schema 无字段定义。只确认 metadata-key 消费，未映射完整业务规则，不增加 validator rule。

## 产物

- `scripts/b52_vtable_predicates.py` + `reports/editor_gen/vtable_predicates.json`：3,711 全量 RTTI 表状态、122 个 slot80 记录、resolver selector 及 untyped pointer 逐项负结果。
- `scripts/b52_vtable_ida.py` + `reports/editor_gen/b52_evidence/`：43 个 vtable-derived unique target + 6 个上下文 VA 共 49 项；18 项 Hex-Rays 成功，31 项无 PE unwind/IDA 函数边界，均保留 bounded negative/disassembly。
- 新增 `scripts/b52_vtable_array_batch.py` 与 `reports/editor_gen/b52_evidence/reloc_array_batch_0000.json`：两个 `.reloc` run 完整逐项记录；batch 0–14 对全部 733 个 exact IDA function starts 做 Hex-Rays 尝试，166 项成功、567 项 `decompiler_returned_none`，0 个直接 error-helper call。成功项大多是混淆字段状态更新/间接控制转移/标量结果，不能当 validator 语义映射；batch 2 命中 run C slot80 target `0x1423ef1c0`，返回 `__int16`。
- `scripts/b52_debug_pointer_table.py` + `reports/editor_gen/b52_evidence/debug96_table_triage.json`：对 96 项 `.debug` 候选的 74 个 unique targets、70 个尾跳目标及其函数边界/Hex-Rays 结果做静态 triage；21/31 个可反编译目的函数使用已识别为 floor-like 的数值转换 helper（input lane 类型不独立定论），另有两个直接 float32→signed-integer narrow-store adapters，0 个 validator error-helper 关联；index80 候选项映射为 memcpy16，不认定为谓词。结论仍是 untyped candidate，不认定为 640 谓词。
- `scripts/b52_debug_crt_initializer.py` + `reports/editor_gen/b52_evidence/debug762_crt_initializer.json`：由 IAT import name、`sub_1447E7910` 的两组调用边界和 table census 证明 run B 是 `_initterm` CRT initializer array（762 entries、589 targets、497 wrappers），非 validator；full executable-section direct-call census 仅有 startup 的两次调用；selftest 10 项。
- `scripts/b52_reloc_boundary_refs.py` + `reports/editor_gen/b52_evidence/reloc_end_boundary_refs.json`：对 `.reloc` C/D end-exclusive VA 做 PE 全可执行段 RIP scan，得到两处孤立地址/内存操作；不认定其为数组迭代或 identity；selftest 7 项。
- `scripts/b52_vtable_error_helper_batch.py` + `reports/editor_gen/b52_evidence/vtable_error_helper_batch_0000.json`：RTTI vtable method 与通用 error-helper XREF owner 的候选交集（627 occurrences/125 unique owners）；batch0 50 个函数的 Hex-Rays 结果与 exact seed VA 对齐；候选不晋升 predicate identity。
- `scripts/b52_rule_group_field_metadata.py` + `reports/editor_gen/b52_evidence/rule_group_field_metadata.json`：1,236 个 metadata 注册项与 15 个目标 rlvi 字段的名称→key→runtime-consumer 交叉表；字段语义 L3 映射，固定 member offset 不主张。
- `scripts/b52_rule_group_secondary_consumers.py` + `reports/editor_gen/b52_evidence/rule_group_secondary_consumers.json`：记录 `ntm2`/`msn2`/`sbs2` 的 11 个 L3 key compare site、PE unwind owner、当前 schema 对齐与不对齐边界。
- `reports/editor_gen/b52_evidence/rule_group_field_lookup_ida.json`：`sub_14093ED60 → sub_143886870` 对 stride-16 key/value entries 的有界查找实现。
- `reports/editor_gen/VTABLE_PREDICATES.md`、`ENGINE_RULES_V2.md`。
- `scripts/b52_validator_map.py`：`validator_rule_map.json` schema v3（59+9 条目、531 pairwise dispositions、5 条引擎规则）；`VALIDATOR_PARITY_V3.md`。
- `HANDOFF_B52.md`：本轮边界、重跑命令和剩余缺口。

## 验收状态

- `b52_vtable_predicates.py --selftest --json`：PASS；3711 COL/vtable，122 slot80，stage 9 false/3 true；4,113 个 `.debug/.reloc` 未类型化 pointer entries 全有逐项负理由。
- `b52_vtable_array_batch.py --batch-index 0..14 --batch-size 50 --selftest --json`：15 批各 8 项 selftest PASS；两段 `.reloc` run 1,605/1,650 项、733 个 exact IDA function starts 全部尝试；166 项 Hex-Rays 成功、567 项返回 none，累计 0 项直接 error-helper call；local IDB Saved。
- `b52_debug_pointer_table.py --selftest --json`：19 项全 PASS，96 entries/74 targets；2 个直接 `cvttss2si` adapters 分别写低 8/16 bits，no RIP/literal reference hits，all 96 cell-VA qword scans zero，31 destination decompilations、21 floor-like numeric conversion helper references（input lane 类型不独立定论）、4/8/16-byte memcpy wrappers 各 6 次，index80=`memcpy16`，0 error-helper calls；IDB local copy Saved。
- `b52_debug_crt_initializer.py --selftest --json`：10 项全 PASS；
- `b52_reloc_boundary_refs.py --selftest --json`：7 项全 PASS；两条 end-exclusive 引用均未晋升为数组身份证据；
- `b52_vtable_error_helper_batch.py --batch-index 0 --batch-size 50 --selftest --json`：9 项全 PASS；batch0 50/50 decompiled，exact static seed matches #32/#45/#46；没有 predicate identity promotion；`_initterm`/`_initterm_e` imports 与 call bounds 对齐，run B 762/589/497 census，明确排除 validator；L4=0。
- `b52_vtable_ida.py --selftest --json`：PASS；共享 junction 未打开，worktree-local IDB 已安全保存。
- `b52_rule_group_field_metadata.py --selftest --json`：8 项全 PASS；1,236 注册项、15 个 rlvi 字段、动态 vector +0/+8/stride16、L4=0。
- `b52_rule_group_secondary_consumers.py --selftest --json`：10 项全 PASS；11 个 key compare sites、`number_teams_2` schema mapping、`msn2`/`sbs2` schema 负边界、无规则晋升、L4=0。
- `b52_validator_map.py --selftest --json --report`：20 项全 PASS；59+9+531+5 均有 disposition，#14 pairwise rationale 更新为条件性谓词证据，两条 ranking 规则含直接 metadata-key/语义映射，debug762 CRT initializer 与 `.reloc` end-boundary triage 均交叉入账。
- 全量回归 `py -V:3.12 -I scripts/run_regression.py`：12/12 PASS，0 FAIL / 0 SKIP。回归产物 index/QA 基线已 restore，未把生成物作为任务修改提交。

## 未满足/不得夸大

1. 目标“≥300/640 predicate 已映射/形状识别”未满足：确认 122 张带 slot80 的 RTTI 表；另有 4,113 个未类型化指针负记录，两个 `.reloc` 候选含 733 个 exact IDA function starts。首批 50 项中只有 15 项能 Hex-Rays，且没有 validator identity；640 项集合身份仍无法确认。
2. 两条 ranking 规则字段的动态 metadata key、runtime entry offsets 与语义已 L3 映射；固定 struct member offset 不适用，DB `leaf_fourcc` 不适用/保留 null。次级 `ntm2` key 映射到 cup-fate-actions schema，但完整业务消费者语义仍有限；`msn2`/`sbs2` 直接消费者已定位，schema 绑定仍缺。无 L4 结论。
3. L4=0；没有启动游戏/编辑器或附加进程。

下一步：`.reloc` 两段的 733 个 exact IDA function starts 已尝试完，`.debug` run B 已排除为 CRT initializer。先完成 error-helper/vtable candidate 的 batch1–2（剩余 75 unique owners），按 error-string/code-shape 将其分成 seed exact match、seed 外诊断、通用 UI/helper；不把 627 occurrences 当 640 目标。继续对 run A 做更深的 use-site/registry XREF（已知其 index80 候选是 memcpy16，但表级身份未证），继续 `.reloc` run C/D 的身份调查（end-exclusive xrefs 仅为孤立 LEA/ADD，仍无消费链），或直接沿任务书起点寻找 vtable+640 的 640-predicate source identity；`ntm2`/`msn2`/`sbs2` 已有直接 key-use 证据，但未完全恢复其业务角色或 schema 绑定。run A/C/D 仍不冒充 640 谓词。不切分支、不合并、不 push。
