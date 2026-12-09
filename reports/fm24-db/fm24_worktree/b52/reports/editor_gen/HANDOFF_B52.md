# HANDOFF_B52 — vtable predicate / ranking rules

## 结论摘要

- 最高证据等级 L3（PE/RTTI/IDA 静态）；L4=0。没有启动游戏或编辑器，也没有附加进程。
- b52 找到 `sub_140981550` 的 vtable byte offset +640 / slot 80 语义：12 个 stage-family vtable 中 3 个 `VIRTUAL_*_STAGE` 恒真，9 个非虚拟 stage 恒假；duplicate-stage-index 错误只在现有 stage 的谓词返回 0 时触发。
- ranking stage resolver 已记录 8 个虚方法偏移及 78 个 stage-family method pointer；#49、#48 与一个 seed 外 ranking-stage diagnostic 有精确字符串/代码引用。
- 任务书里的 640 个 predicate 集合仍未恢复。4 个长 executable-address run 共 4,113 qword；`.debug` run B 的 762 entries 已以 L3 链确认为 CRT `_initterm` initializer array（589 unique targets、497 tail-jump wrappers）；全可执行段 scan 未发现 startup function 之外的 direct `_initterm`/`_initterm_e` 调用，不是 validator。`.debug` run A 96 entries 有 74 个 `.rdata` targets、72 个 tail-jump wrappers；31 个目的函数可 Hex-Rays，其中 21 个引用 floor-like numeric helper（input lane 类型不确定）、0 个 error-helper 关联；另有 2 个非尾跳入口可见 float32→signed-integer 后写入低 8/16 位的直接 adapter；run A index80 候选项是 `VCRUNTIME140!memcpy` 的 16-byte adapter，不是 Boolean predicate，且 run A 未证明为 vftable。表用途仍未恢复。`.reloc` 两段全部 733 个 exact IDA starts 已尝试、0 个直接 helper 调用；两处 end-exclusive XREF 仅为孤立 LEA/ADD 操作，不建立数组消费身份。另做 RTTI vtable method 与 `sub_140809040` XREF owner 的候选交叉：62,087 个 method entries 中有 627 个 occurrence / 125 个唯一函数 owner；首批 50 个 owner 解出 3 个精确 seed 字符串（#32/#45/#46）。该交叉含重复通用方法，尚非 640 predicate source，不计入验收。没有 run 可冒充 640 谓词或声称“≥300/640”达成。
- `.debug` run A 的有界 use-site scan：IDB 样本 cell XREF、全可执行段 RIP-relative 引用与 96 个 cell-VA qword literal 扫描均为 0；这不排除间接/索引访问。
- 两条 ranking 引擎规则已补到 L3 字段映射：元数据注册与 evaluator 直接对齐 `number_teams→ntms`、`count_teams_from_stage_1..6→cts1..cts6`、`main_stage_name→mnsn`、`sub_stage_name→sbsn` 等；动态 runtime vector 为 stride 16、key `+0`、value wrapper `+8`。固定 `rlvi` 成员偏移不适用；这些 metadata tags 不是 DB `PROPERTY_MAP` leaf property，故 `leaf_fourcc=null` 保留。
- 后续扫描还找到 `ntm2` 在 `sub_140AD8010` 的 2 个动态 key 比较；schema 将 `number_teams_2` 定义为 cup-fate-actions 的 “Number Of Best Teams”。`msn2`/`sbs2` 在 `sub_140D3E5E0` 被比较，`sbs2` 也在 `sub_1409208F0` 被比较，但二者没有当前 `rule_groups.json` 字段定义。只确认 key 消费，不扩展 ranking-rule mapping，也不新增 validator rule。
- validator mapping V3 完整保留 59 static + 9 preflight dispositions 和 531 个 pairwise matrix 项；5 条引擎规则均保留结论。#14 pair rationale 已依赖 slot80 条件性证据更新。

## 主要文件

| 路径 | 内容 |
|---|---|
| `scripts/b52_vtable_predicates.py` | 可复跑 PE COL/RTTI/vftable 与 slot80 census；支持 `--selftest`、`--dump`、`--json` |
| `reports/editor_gen/vtable_predicates.json` | 3,711 RTTI 表、122 个 slot80、8-selector census、untyped pointer runs 的逐项负结果 |
| `scripts/b52_vtable_ida.py` | IDALIB/Hex-Rays 尝试；只打开 worktree-local IDB，不打开共享 junction |
| `scripts/b52_vtable_array_batch.py` | 盘点两个未类型化 `.reloc` pointer run，并按 50 个 exact IDA function start 分批反编译；不假定它们是 validator/vtable |
| `scripts/b52_debug_pointer_table.py` | 对 96 项 `.debug` 指针候选做有界 tail-jump/IDA triage；映射 floor-like helper、float32→narrow-integer adapters 与 index80 memcpy16；selftest 19 项 |
| `scripts/b52_debug_crt_initializer.py` | 证明 `.debug` run B 通过 CRT `_initterm` 调用，是 762 项 dynamic initializer array；全 PE direct-call census；selftest 10 项 |
| `scripts/b52_reloc_boundary_refs.py` | 审计两个 `.reloc` run 的 end-exclusive qword 全 PE RIP-relative 引用；仅两处孤立指令，不认定数组身份 |
| `scripts/b52_vtable_error_helper_batch.py` | 按 50 个唯一 vtable method owner 分批反编译通用 error-helper XREF 交集；候选统计不晋升 predicate identity |
| `reports/editor_gen/b52_evidence/debug762_crt_initializer.json` | `_initterm`/`_initterm_e` IAT、全 PE direct-call census、调用 bounds 与 762-entry census 的 L3 证据；排除 validator identity |
| `reports/editor_gen/b52_evidence/reloc_end_boundary_refs.json` | 两段 `.reloc` end-exclusive qword 的 bounded direct-reference census；不证明数组用途或 validator identity |
| `reports/editor_gen/b52_evidence/vtable_error_helper_batch_0000.json` | helper-owner/vtable-method 候选交集；batch0 50 个 owner 的 Hex-Rays 与 exact seed string 对齐记录 |
| `reports/editor_gen/b52_evidence/` | IDA 反编译结果、slot80 thunk/disasm、ranking functions、`.reloc` pointer array 全量负候选和 batch 0–14 |
| `reports/editor_gen/VTABLE_PREDICATES.md` | slot80 真假类表、计数边界、640 source mismatch |
| `reports/editor_gen/b52_evidence/debug96_table_triage.json` | 96 项 `.debug` run 的 74 targets、tail-jump destination、floor-like helper、index80 memcpy16 与 bounded Hex-Rays census |
| `scripts/b52_rule_group_field_metadata.py` | 从 1,236 个 metadata registration calls、PE 字符串和 runtime evaluator 重建 rule-field key/code crosswalk；selftest 8 项 |
| `reports/editor_gen/b52_evidence/rule_group_field_metadata.json` | L3 XML member→metadata key→runtime consumer crosswalk；不声称固定 C++ member offset |
| `scripts/b52_rule_group_secondary_consumers.py` / `reports/editor_gen/b52_evidence/rule_group_secondary_consumers.json` | `ntm2`/`msn2`/`sbs2` 的额外 key compare、PE unwind owner 与 schema 边界；不提升为新 validator rule |
| `reports/editor_gen/b52_evidence/rule_group_field_lookup_ida.json` | `sub_14093ED60 → sub_143886870` 动态 16-byte key/value lookup 实现 |
| `reports/editor_gen/ENGINE_RULES_V2.md` | 两条 ranking rule 的直接 metadata-key/语义映射及固定偏移/FourCC 边界 |
| `scripts/b52_validator_map.py` | 从 b42 builder 输入重建 map 并生成 V3，可重复运行 |
| `reports/editor_gen/validator_rule_map.json` | schema_version=3；59+9、531 pairs、5 engine rules |
| `reports/editor_gen/VALIDATOR_PARITY_V3.md` | V3 人读摘要 |

## 重放命令

```powershell
py -V:3.12 -I scripts/b52_vtable_predicates.py --selftest --json
py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --selftest --json
py -V:3.12 -I scripts/b52_rule_group_secondary_consumers.py --selftest --json
py -V:3.12 -I scripts/b52_validator_map.py --selftest --json --report
$env:IDADIR = '<ida-root> Professional 9.4'
$env:PYTHONPATH = '<ida-root> Professional 9.4\idalib\python'
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x14093ae60 --extra-va 0x143881de0 --extra-va 0x14093d3e0 --extra-va 0x140cc37e0 --extra-va 0x141758bc0 --extra-va 0x1447e7910 --selftest --json
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x14080d1a0 --selftest --json reports/editor_gen/b52_evidence/rule_group_meta_builder_ida.json
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x140f968a0 --extra-va 0x141eb9080 --extra-va 0x1436fe630 --selftest --json reports/editor_gen/b52_evidence/rule_group_meta_builder_impls_ida.json
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x14093ed60 --extra-va 0x143886870 --selftest --json reports/editor_gen/b52_evidence/rule_group_field_lookup_ida.json
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x140d3e5e0 --extra-va 0x1409208f0 --extra-va 0x140ad8010 --json tmp_b52/secondary_consumers_ida.json
py -V:3.12 scripts/b52_vtable_array_batch.py --batch-index 0 --batch-size 50 --selftest --json
py -V:3.12 scripts/b52_vtable_error_helper_batch.py --batch-index 0 --batch-size 50 --selftest --json
py -V:3.12 scripts/b52_debug_pointer_table.py --selftest --json
py -V:3.12 -I scripts/b52_debug_crt_initializer.py --selftest --json
py -V:3.12 -I scripts/b52_reloc_boundary_refs.py --selftest --json
py -V:3.12 -I scripts/run_regression.py
```

运行完整回归所需的大数据在主树只读源中；本轮仅临时在 worktree 创建 `dbc_decoded`、`decrypted`、`save samples` junction，回归后已逐个只删 junction。本地回归结果：**12/12 PASS, 0 FAIL, 0 SKIP**；临时生成的索引与 QA baseline 已从 worktree restore，回归输出未加入任务 diff。

## 保护与遗留

- 共享 `ida/editor_merge_v2.i64` junction 原件未打开、未改；SHA-256 基准 `c544f79d3e4cbc047cbc7f8c479d4c685cf3113bf9ee4ad3a06b31c38f8a2658`。所有新 IDA 分析仍只在忽略目录 `tmp_b52/editor_merge_v2.i64` 打开并保持 Saved。
- 新 `.reloc` batch 0–14：两段 run 中全部 733 个 exact IDA function starts 均已尝试；166 项 Hex-Rays 成功、567 项返回 none，15 批全无直接 `sub_140809040` 调用。可反编译项仍是混淆状态更新/间接控制/派生值形状，没有证明这些数组属于谓词集合。batch 2 反编译 run C slot80 target `0x1423ef1c0` 为 `__int16` 结果。
- 输出结论最高 L3。目标 1 的 640 列表仍未知；run B 已排除为 CRT initializer，run A 与 `.reloc` 两段身份仍未恢复。两条 ranking 规则字段的动态 code/语义已映射；次级 `ntm2`/`msn2`/`sbs2` 消费点仅有 key-use 证据，业务角色边界见 `rule_group_secondary_consumers.json`。固定 struct offset 不适用、DB leaf FourCC 不适用；L4=0。下一步优先给 run A 做更深的 use-site/registry XREF，或继续寻找任务书所指 640-predicate source，不再把 CRT initializer 或未知 pointer runs 冒充谓词。
- 分支 `work/b52-vtable-predicates`；不自动合并、不 push。
