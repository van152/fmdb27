# 校验器规则映射对照 V3（b52）

构建期静态参考台账；L3=exe/RTTI/Hex-Rays 静态证据，L4=0。本文不表示验证器能力进度，也不表示编辑器运行时通过。

## 完备性口径

| 来源 | 条目 | 逐项结论 | 备注 |
|---|---:|---|---|
| 静态断言候选 | 59 | 59/59 | 来源仍不是 editor.exe 全校验规则全集 |
| 当前 preflight | 9 | 9/9 | decoded DBC 输入子集 |
| 交叉映射 | 531 | 每对有 verdict/rationale/evidence VA | 59×9 |
| 独立引擎规则 | 5 | 5/5 | 两条 ranking 已映射动态字段码与语义；固定成员偏移不适用 |

Pair verdict counts: 312 context-blocked / 3 partial / 5 related / 149 no-direct / 62 other-domain。

## b52 新增 L3 映射

- `STAGE-DUP-INDEX`：`sub_140981550` 的 vtable byte offset +640 / slot 80 映射到 stage-class vftables。12 个 stage vtable address point 中 3 个 `VIRTUAL_*_STAGE` 返回 true、9 个非虚拟 stage 返回 false；只有返回 false 才走 duplicate-index 错误。#14 仍不得写成无条件 ERROR。
- `STAGE-NAME-MISS`（#49）：`CUP_STAGE` vtable +312 目标 `sub_140AB5390` 引用字符串 `0x14190cb7e`，代码引用 `0x140ab5a06`，构造调用 `0x140ab5a18`。
- `STAGE-ACH-NO-STAGE`（#48）：`sub_14093D3E0` 字符串 `0x1418e14ba` → code ref `0x14093e3ad` / helper call `0x14093e3be`。
- 新字符串候选 `0x1418f86af`（“Competition is using wrong stage for ranking level info”）在 `sub_14093D3E0`，code ref `0x14093e132`，helper call `0x14093e143`；未塞进既有 59 项，因为它不在 seed 行。
- 规则组字段注册初始化 `sub_140F968A0` 的 1,236 个 `sub_14080D1A0` 调用已恢复 XML 字段名→metadata FourCC；`sub_14093D3E0` 直接消费相关键。运行时是 16-byte 动态条目（key +0、value wrapper +8），不是固定 `rlvi` C++ 成员偏移。
- `.debug` run B 的 762-entry table 已由 IAT 与调用界限识别为 CRT `_initterm` 初始化回调数组；相邻 4-entry 范围交给 `_initterm_e`。全可执行段线性扫描仅找到这两处 direct CRT callsite，均在 startup function 中；该 run 不是 validator predicates。

## 五条引擎规则字段审计

| Rule | v3 结论 | 严格 leaf FourCC |
|---|---|---|
| `LEAGUE-REQ-BACKUP` | `high_confidence_cross_reference_not_proven_at_offset` | `null` |
| `STAGE-DUP-INDEX` | `l3_conditional_virtual_predicate_mapped_leaf_fourcc_not_applicable` | `null` |
| `REQ-STAGE-GAMES-RANGE` | `blocked_expected_range_xml_binding_not_recovered` | `null` |
| `REQ-TEAMS-RANKING` | `l3_dynamic_rule_field_codes_and_semantics_mapped_fixed_member_offset_not_applicable` | `null` |
| `REQ-RANKING-STAGE-RESOLVE` | `l3_dynamic_stage_field_codes_mapped_fixed_member_offset_not_applicable` | `null` |

### 两条 ranking 规则的字段映射与剩余边界

- `REQ-TEAMS-RANKING`：`number_teams→ntms`，`count_teams_from_stage_1..6→cts1..cts6`。`sub_14093D3E0` 按这些键取值；ctsN wrapper `+64` 选 stage array 项，再调用 stage `+392` 取得 count 并累加，外层与 actual team vector `[a3+1976,a3+1984)` 比较。动态 entry 结构为 stride 16、key `+0`、value wrapper `+8`。
- `REQ-RANKING-STAGE-RESOLVE`：`level→levl`、`competition→comp`、`main_stage_name→mnsn`、`sub_stage_name→sbsn`、`requirements→strq`；`sub_14093D3E0` 直接消费对应键并解析主/子 stage 名。stage array `[a1+448,a1+456)` 与 8 个 virtual selector census 仍是独立补充证据。
- 现在已映射动态字段键、字段语义及运行时查找结构；固定 `rlvi` 成员偏移不适用于这种 key/value vector。这些 metadata FourCC 不是 DB `PROPERTY_MAP` 叶属性码，因此严格 `leaf_fourcc=null` 保留；L4=0。

## 640 计数的 source mismatch

PE RTTI 扫描得到 3711 个 COL-backed vftable address point；122 个存在 slot 80，其中 12 个为 stage-family。任务书预期的 640 个 predicate 集合未在证据源中识别。
另有 4 个 executable-address runs（96/762 个 .debug qword，1605/1650 个 .reloc qword，共 4113 项）。96 项 .debug run 仍是无 validator identity 的 field-transform/callback 候选；21/31 个反编译 destination 使用 floor-like numeric helper（低 32-bit float lane，ABI/input 类型不独立定论），0 项直接调用 error helper；全 96 个 cell VA 的 qword literal scan 命中 0 次；run A 另有两个直接 `cvttss2si` adapter（float32→signed integer 后写入低 8/16 位）；index 80 是 `memcpy`-16 adapter。run 本身仍未证明是 vftable 或目标 predicate 集合。762 项 run B 已 L3 确认为 CRT `_initterm` initializer array（589 targets、497 tail-jump wrappers），排除 validator。两段 .reloc 候选有 733 个 exact IDA function starts；batch0 50 项中 15 项可反编译、0 项直接调用 error helper。两处 end-exclusive qword 的全可执行段 RIP-relative scan 只有一处 LEA 与一处 ADD memory operand，不能据此认定数组消费或身份。以上仍未识别任务书的 640 predicate 集合，不能冒充目标达成。

重放：`py -V:3.12 -I scripts/b52_validator_map.py --selftest`。L4=0。
