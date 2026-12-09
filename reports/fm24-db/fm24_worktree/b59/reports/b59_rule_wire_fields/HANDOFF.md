# b59 rule/wire fields — HANDOFF

更新：2026-11-17 14:45 +08:00

本文件只记录**实际执行过**的命令、退出码和结论。所有结论的证据等级见条目；本包整体是 **L2**
（离线对照官方 Editor 导出 XML 与主树只读目录），**不是**游戏内 L4，也不证明 FMF 生成器可用。

## 1. 已交付物

| 文件 | 作用 |
|---|---|
| `scripts/b59_xml_typed_diff.py` | 保序、保类型、保重复 ID 的 XML 语义差分；四个分层等式 |
| `scripts/b59_field_coverage.py` | XML id → master/codec 覆盖索引 + unknown 队列 + typed 标签关系分类 |
| `scripts/b59_coverage_rollup.py` | 三轴覆盖汇总，显式拒绝单一完成率 |
| `scripts/b59_enum_coverage.py` | 枚举字段 → schema enum_ref 解析、观测值逐项命中/未命中、unknown 队列 |
| `scripts/b59_property_space.py` | db_changes.property FourCC 分类（schema 字段 / 编辑伪操作 / 未匹配）与值封装形态 |
| `reports/b59_rule_wire_fields/invitation_v2_input_vs_verified/` | 首包核心对照产物 |
| `reports/b59_rule_wire_fields/verified_vs_reopened/` | 官方重开字节稳定性参照 |
| `reports/b59_rule_wire_fields/baseline_official_vs_import/` | 空档导入链的元数据/顺序差异 |
| `reports/b59_rule_wire_fields/coverage_official_samples/` | 5 份官方样本的覆盖索引与 unknown 队列 |
| `reports/b59_rule_wire_fields/enum_coverage_official_samples/` | 枚举字段覆盖、观测值域、enum unknown 队列 |
| `reports/b59_rule_wire_fields/property_space_official_samples/` | db_changes property 空间分类与值封装形态 |
| `reports/b59_rule_wire_fields/property_space_input/` | 仅输入文件，用于证明官方保存补了 152 个类型标签 |
| `reports/b59_rule_wire_fields/FIELD_SEMANTICS_COVERAGE.json` | 四段轴汇总 |

## 2. 命令与真实退出码

```
py -V:3.12 -I scripts/b59_xml_typed_diff.py --help                                  # rc 0
py -V:3.12 -I scripts/b59_xml_typed_diff.py --selftest                              # rc 0, {"selftest":"ok"}
py -V:3.12 -I scripts/b59_xml_typed_diff.py \
    --input  <work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-input-1352.xml \
    --official <work-root>/fm24_worktree/b56/scratch/b56_cua/b56-invitation-v2-verified-1356.xml \
    --out reports/b59_rule_wire_fields/invitation_v2_input_vs_verified                # rc 0
py -V:3.12 -I scripts/b59_xml_typed_diff.py \
    --input  .../b56-invitation-v2-verified-1356.xml \
    --official .../b56-invitation-v2-reopened-1403.xml \
    --out reports/b59_rule_wire_fields/verified_vs_reopened                          # rc 0
py -V:3.12 -I scripts/b59_xml_typed_diff.py \
    --input  .../b56-baseline-official-1349.xml \
    --official .../b56-baseline-import-1350.xml \
    --out reports/b59_rule_wire_fields/baseline_official_vs_import                   # rc 0
py -V:3.12 -I scripts/b59_field_coverage.py --selftest --out scratch/b59_rule_wire_fields/selftest_coverage  # rc 0
py -V:3.12 -I scripts/b59_field_coverage.py --source-root <work-root>/fm24 \
    --input .../b56-invitation-v2-input-1352.xml --input .../b56-invitation-v2-verified-1356.xml \
    --input .../b56-invitation-v2-reopened-1403.xml --input .../b56-oracle-eu-shortname-1407.xml \
    --input .../b56-baseline-import-1350.xml \
    --out reports/b59_rule_wire_fields/coverage_official_samples                      # rc 0
py -V:3.12 -I scripts/b59_coverage_rollup.py --selftest --out scratch/b59_rule_wire_fields/selftest_rollup    # rc 0
py -V:3.12 -I scripts/b59_coverage_rollup.py \
    --coverage-dir reports/b59_rule_wire_fields/coverage_official_samples \
    --diff-dir reports/b59_rule_wire_fields/invitation_v2_input_vs_verified \
    --enum-dir reports/b59_rule_wire_fields/enum_coverage_official_samples \
    --out reports/b59_rule_wire_fields                                               # rc 0
py -V:3.12 -I scripts/b59_enum_coverage.py --selftest --out scratch/b59_rule_wire_fields/selftest_enum      # rc 0
py -V:3.12 -I scripts/b59_enum_coverage.py --source-root <work-root>/fm24 \
    --input .../b56-invitation-v2-input-1352.xml --input .../b56-invitation-v2-verified-1356.xml \
    --input .../b56-oracle-eu-shortname-1407.xml --input .../b56-baseline-import-1350.xml \
    --out reports/b59_rule_wire_fields/enum_coverage_official_samples                  # rc 0
py -V:3.12 -I scripts/b59_property_space.py --selftest --out scratch/b59_rule_wire_fields/selftest_property # rc 0
py -V:3.12 -I scripts/b59_property_space.py --source-root <work-root>/fm24 \
    --input .../b56-invitation-v2-input-1352.xml --input .../b56-invitation-v2-verified-1356.xml \
    --input .../b56-oracle-eu-shortname-1407.xml \
    --out reports/b59_rule_wire_fields/property_space_official_samples                 # rc 0
py -V:3.12 -I scripts/b59_property_space.py --source-root <work-root>/fm24 \
    --input .../b56-invitation-v2-input-1352.xml \
    --out reports/b59_rule_wire_fields/property_space_input                            # rc 0
py -V:3.12 -I scripts/b59_coverage_rollup.py \
    --coverage-dir ... --diff-dir ... --enum-dir ... --property-dir ... --out reports/b59_rule_wire_fields  # rc 0
```

所有脚本均在 `--help` 有完整用法；`--selftest` 不需要 `--out`（写临时目录）。
退出码约定：0 成功 / 1 自检未过 / 2 用法或致命错误。

## 3. 首包核心结论（L2）

### 3.1 官方"验证 + 保存"到底改了什么

`b56-invitation-v2-input-1352.xml` (sha256 `9307732f…`) → `b56-invitation-v2-verified-1356.xml`
(sha256 `a0f78794…`)，共 **320 个 typed 事件**：

| 层 | 事件数 | 具体内容 |
|---|---|---|
| metadata | 2 | `XSvC` 126→131；`EdDt` 2026-11-16T13:30→2026-11-17T13:45 |
| verify | 1 类 / 4 实例 | 4 个 `<list id="verf"/>` 由空变 `<string value="24.3.0"/>`（3 个在 `division_levels` 内，1 个在 root） |
| business | 317 | **全部**是官方保存时补写的合成 `<unsigned id="id">` 类型标签，无一个业务取值变化 |

分层等式（机器可读，见 `typed_diff_summary.json → layered_equality`）：

- tier0 字节：**不等**（字节差异来自上面的合成标签和元数据，不等于损坏）
- tier1 去掉合成 id 标签：**不等**（还剩 verf 和时间戳）
- tier2 再去掉 verf：**不等**（还剩 XSvC / EdDt）
- tier3 再去掉 root 元数据：**完全相等**

即：**官方验证没有改动任何业务字段值**，只添加了验证戳、会话计数/时间戳、以及保存时补写的合成类型标签。

### 3.2 合成类型标签的编码规则（新证据，可作为候选映射依据）

`<record id="...">` 下的 `<unsigned id="id" value="N"/>` 中，`N` 是**该 record 语义类型名的 4 字节
BigEndian 编码**。

- 短名（≤4 字符）1475 处全部精确匹配，0 例外。
- `codec_tables.json` 里的 CLI code 是同一串字节的 **little-endian 显示序**（如 `cash` ↔ `hsac`），
  两者是字节序差异，**不是冲突**。
- 关系分类（`field_coverage.json → typed_tag_relations`，共 53 个 typed pair）：
  - `reverse_wire_code` 39：标签 = 自身 CLI code 的字节反转，即 record 就是该字段。
  - `polymorphic_wrapper` 11：同一 record id 出现多种标签（如 `new_value` 有 `nwvl/exis/capc/seat/Ttea/…`），
    标签命名的是**负载**的类型，不是 record 自身的类型。这类不能按 record id 硬编码一个 code。
  - `names_other_field_code` 1：`loser_prize_money` 的标签是 `cash`，跨字段引用，只能作参考。
  - `local_abbreviation` 2：`rule_group→rlgr`、`work_permit_rules→wkpm` 既不等于字节反转、
    也不在任何已知 code 空间 → **保留在 unknown，不猜**。

### 3.3 官方重开稳定性

`verified-1356.xml` vs `reopened-1403.xml`：typed diff **0 事件**，`tier1` 即相等
（两份 SHA-256 也相同 `a0f78794…`，与 b56 L4_RESULTS 的 `cmp rc0` 一致）。
说明在编辑器内重载并再次导出，序列化结果稳定；**这不是游戏内行为证据**。

### 3.4 空档导入链（基线）

`b56-baseline-official-1349.xml` → `b56-baseline-import-1350.xml`：7 个事件，全部 metadata/顺序层：

- `XSvC` 1→2
- `db_changes` 从第 4 位移动到末尾（报告中标记为 `node_moved`，不再计为 remove+add）
- 新增空 `files`、`description`、`author`、`EDvb=1`、`EDfb`

这说明官方 Editor 在"导入→另存→导出"过程中会补齐容器/元数据字段，且会重排 root 子节点顺序。
**任何按字节比较的流程都会误判为损坏，必须用分层语义比较。**

### 3.5 AGsn / 单变量 oracle（已发 b58）

`b56-oracle-eu-shortname-1407.xml`（GUI 只改 European Union 的 Short Name `EU`→`B56EU`）：

```
database_table_type=56, db_unique_id=4294967297, property=1095201646,
odvl="EU", new_value="B56EU", is_client_field=true, is_language_field=true
```

`1095201646` → 4 字节 BigEndian → `AGsn`，对应 `master.json field_codes["AGsn"] =
{name: "Short Name", type: "string", locations: ["database/database/agreement.xml#agrm"]}`。
这是"一个字段、一次修改、官方产物"的确定性对照，已通过
`b59/requests/b59-to-b58-20261117T1435-agreement-shortname-oracle.json` 交给 b58 只读引用。
仅此一字段，不外推到其他 property code 或其他表。

## 4. 覆盖索引（不按单一比率汇报）

5 份官方样本合计 **302 个不同 id**、231 命中 `master.json` field_codes、300 命中 codec wire 表、
0 个完全未知 id（除 28 个结构性容器）。三轴见 `FIELD_SEMANTICS_COVERAGE.json`：

- axis1 catalogue：302 观测 id / 3009 schema codes / 420 wire rows —— **三个不同全集**。
- axis2 mapping：53 个 typed pair 中 51 个可解释，2 个留 unknown（`rlgr`、`wkpm`）。
- axis2 enum：20 个枚举字段、620 次观测；372 次在 schema 枚举表中命中 token，248 次未命中。
  逐字段状态：fully_resolved 10 / no_enum_ref 9 / no_value_matched_ref 1。
- axis2 property：21995 条 db_changes；20731 条 property 代码字面命中 schema 字段，1264 条是编辑伪操作，0 条未匹配。
- axis3 behaviour：默认值、枚举运行含义、游戏内行为的**有证据字段数显式为 0**。

> 明确声明：3009 与 420 口径不同，本包**没有**也未试图计算任何"完成率"。
> 官方 Editor 的 3/3 division level 验证是**编辑器内的验证事件**（b56 L4 记录），
> 不是逐字段语义，也不是游戏赛程证据。

### 4.1 枚举证据的具体含义与边界

`enum_coverage.json` 的三态必须分开读：

| 状态 | 数量 | 含义 |
|---|---|---|
| `fully_resolved` | 10 字段 / 372 次 | 观测值**存在于** schema 为该字段声明的枚举表里 |
| `no_enum_ref` | 9 字段 / 134 次 | schema 没给这个字段任何 enum_ref（`sckn`、`ppty`、`txty`、`group_name_type`、`sequence`、`period`、`compare_type`、`use_higher_team_type`、`info`） |
| `no_value_matched_ref` | 1 字段 / 114 次 | `type` 声明 `rsty`，但观测到的 `cup/league/division/all_teams/...` 均不在 `rsty` 中 |

`type` 这一项是**明确的负结果**，不能算作解析成功：`type` 在 schema 中出现于 9 个不同父记录
（`bsrl` 有 `rsty`，其余 8 个无 ref），XML 里它同时表示赛制阶段类型（`cup/league/division`）
和 fate/转会/累积方式分支（`set_league_fate/foreign/yellow_cards`）。同一个字段代码承载多个
枚举域，`rsty` 只覆盖「reserve rules」那一种，其余应保持 unknown 而不是强行套表。

多候选表时采用**一致同意**规则：`stadium_rules`（`nstr`/`strl`）与 `seeding_method`
（`SeMd`/`SeMe`）两个候选表对同一 token 名称一致才判定命中，否则进 unknown 并标注
`candidate_tables_disagree`。这条已在 `--selftest` 中用合成分歧用例覆盖。

### 4.2 db_changes.property 的编码事实（新证据）

**property 的字节序与合成类型标签相反地"不需要反转"**，这是本包最容易被搞错的一点：

| 位置 | 编码 | 例 |
|---|---|---|
| `db_changes.property` | schema 字段代码的 4 字节 BigEndian | 1095201646 → `AGsn` |
| `<unsigned id="id">`（record 类型标签） | record 类型名的 4 字节 BigEndian | 1853322860 → `nwvl` |
| `codec_tables` CLI 列 | 同一 FourCC 的字节反转显示序 | `cash` ↔ `hsac` |

把 db_changes.property 按 codec 的显示序反转会得到错误字段名。这条已在 `--selftest` 中
用断言锁住（反转结果 `nsGA` 不得出现）。

分类结果（input + verified + oracle 三份，21995 条 db_changes 记录）：

| 类别 | 记录数 | 不同代码数 | 说明 |
|---|---|---|---|
| `schema_exact` | 20731 | 89 | property 代码**字面等于** master.json 字段代码 |
| `pseudo_operation` | 1264 | 3 | `ADDR` 1178、`COPY` 84、`DELE` 2 —— Editor 编辑操作，不是数据库字段 |
| `unmatched` | 0 | 0 | 本样本集没有无法归类的 property |

三个伪操作的值封装形态是确定的：

- `ADDR` → `new_value` 是 typed record，负载 `{database_table_type, [dcty], db_unique_id}`，即"新增/关联子记录"
- `COPY` → 同上形态，即"复制记录"
- `DELE` → `new_value` 是 `<boolean value="true"/>`，即"删除记录"

**必须把这三个从字段映射里排除**，否则会把编辑操作误当字段。

### 4.3 官方保存补类型标签的定量证据

`new_value` / `odvl` 有两种承载形态：内联标量（`integer/string/boolean/date/float/null`）
或带类型标签的 `record`。对比同一份文件保存前后：

| 文件 | typed `new_value` 有类型标签 | 无类型标签 |
|---|---|---|
| input-1352 | 2575 | **152** |
| verified-1356 | 2727 | **0** |

即官方保存为 152 个原本缺标签的 record 补上了 `<unsigned id="id">`，涉及 9 个 property 代码
（`Pcti` 55、`Pnti` 41、`Pndy` 14、`Csti` 13、`Ctsi` 10、`Ccty` 9、`CSrs` 8、`Crty` 1、`Scti` 1）。
这与 3.1 的 317 个 business 事件完全一致：补的全是类型标签，业务值一个没改。

### 4.4 值封装形态的统计（同批样本）

`new_value` 形态分布：`integer` 2282、`date` 2176、`typed_record(nwvl)` 1980、`boolean` 1807、
`string` 1802、`typed_record(nwvl)+odvl record` 308、`typed_record(exis/capc/seat)` 各 128、
`null` 42、`float` 36 等。

`null` 只出现在 8 个 property 上（`Cdvi/Cndi` 各 22、`Cldi` 4、`Cmag/cnor/csou/ceas/cwes` 各 1），
其中 `cnor/csou/ceas/cwes` 是 table_25（赛事）的赛区/地区字段，带 `odvl` 旧值。
`null` 应理解为"显式清空"，而不是"缺失"——这是本包能给出的最强表述，运行语义未验证。

`enum_coverage.json` 的三态必须分开读：

| 状态 | 数量 | 含义 |
|---|---|---|
| `fully_resolved` | 10 字段 / 372 次 | 观测值**存在于** schema 为该字段声明的枚举表里 |
| `no_enum_ref` | 9 字段 / 134 次 | schema 没给这个字段任何 enum_ref（`sckn`、`ppty`、`txty`、`group_name_type`、`sequence`、`period`、`compare_type`、`use_higher_team_type`、`info`） |
| `no_value_matched_ref` | 1 字段 / 114 次 | `type` 声明 `rsty`，但观测到的 `cup/league/division/all_teams/...` 均不在 `rsty` 中 |

`type` 这一项是**明确的负结果**，不能算作解析成功：`type` 在 schema 中出现于 9 个不同父记录
（`bsrl` 有 `rsty`，其余 8 个无 ref），XML 里它同时表示赛制阶段类型（`cup/league/division`）
和 fate/转会/累积方式分支（`set_league_fate/foreign/yellow_cards`）。同一个字段代码承载多个
枚举域，`rsty` 只覆盖「reserve rules」那一种，其余应保持 unknown 而不是强行套表。

多候选表时采用**一致同意**规则：`stadium_rules`（`nstr`/`strl`）与 `seeding_method`
（`SeMd`/`SeMe`）两个候选表对同一 token 名称一致才判定命中，否则进 unknown 并标注
`candidate_tables_disagree`。这条已在 `--selftest` 中用合成分歧用例覆盖。

## 5. 未完成 / 下一步

1. **默认值语义**：目前只能看到"官方保存会补什么节点"，还不能区分"schema 默认"与"导入时补全"。
   需要同字段、不同初始 XML 的第二个官方样本（CUA 额度见底，标记为待后续）。
2. **枚举 code→运行含义**：372 次命中只证明 token 存在于 schema 表内；运行效果、条件依赖、
   哪些 token 在该父记录下合法，均未验证。`type` 的 9 种父记录语义仍未拆分。
3. **db_changes property 已收敛**：三份样本 92 个不同 property 代码全部归类，0 未匹配；`ADDR/COPY/DELE`
   三个伪操作已从字段映射中分离。剩余问题是这些代码在**其他表**（尤其 table_25）的默认值与条件依赖，
   不是名称映射。
4. **`rlgr` / `wkpm`**：两个 local abbreviation 未解释，保留 unknown，需要独立证据（PE 或新官方样本）。
5. **`no_enum_ref` 的 9 个枚举字段**：schema 侧缺 ref，属于目录缺口，需要从 Editor 资源再提取或用
   oracle 反推；当前未猜。
6. **`null` 语义**：只能确认"显式清空"的封装形态，运行效果未验证。
7. **L4**：本包没有任何游戏内验证；赛事可见性、赛程生成、跨赛季行为仍未验证。

## 6. 边界声明

- 未写主树 `codec_tables.json`，未改共享文档/脚本，未提交、未推送。
- 未 attach、未 GUI、未启动任何模型；Frida 17.26.3 在 Win10.0.28000 的 abort 已记录为环境阻塞，
  未重复 attach，也与本包无关。
- 所有输入为只读；所有输出在本工作树 `reports/b59_rule_wire_fields/` 与 `scratch/b59_rule_wire_fields/`。

---

## 7. schema→DAT 字段对齐引擎（b59_schema_layout.py）— **未完成，自测 rc 1**

更新：2026-11-17。用户要求收工时本任务**未完成**，如实记录。不要把本节读成"对齐已完成"。

### 7.1 磁盘上的真实状态

| 项目 | 状态 |
|---|---|
| `scripts/b59_schema_layout.py` | 已写入，`--help` rc 0 |
| `reports/b59_rule_wire_fields/SCHEMA_LAYOUT_MODEL.json` | **未生成**（要求的机读交付物缺失） |
| `--selftest` | **失败，rc 1** |
| 校准门槛（t21/t2 全 anchor 复现） | **未通过** |
| `scratch/b59_schema_layout/` | 13 个探针脚本 + `m21.json`（t21 单表调试输出） |

### 7.2 真实命令与退出码

```
py -V:3.12 -I scripts/b59_schema_layout.py --help                    # rc 0
py -V:3.12 -I scripts/b59_schema_layout.py --selftest               # rc 1（第一版，schema 顺序装箱）
py -V:3.12 -I scripts/b59_schema_layout.py --selftest --limit 3000  # rc 1（第二版，检测器驱动）
py -V:3.12 -I scripts/b59_schema_layout.py --table 21 --limit 4000 \
        --out scratch/b59_schema_layout/m21.json                     # 写出，rc 未捕获
```

探针全部运行完毕（`probe_invariant/cols/sums/scti/varlen/varlen2/tail/types/widths/srv/det/bind/ladder/final`）。

### 7.3 已实测复现的结构（L1，可重跑）——**这部分是完成的**

**行尾 13 字节模型已实现，48/48 固定表验证成立**（这是协调者要求修的第 1–3 项，已修好）：

```text
+S-13 .. +S-10  u32 rdui   == 0-based 行号
+S-9  .. +S-6    u32 duni
+S-5  .. +S-2    u32 duni 副本（逐字节相等）
+S-1            u8  flag   恒 0x00
=> 业务区 = stride - 13（硬上限，代码内为 IDENTITY_BYTES 常量）
```

`probe_invariant.py`：client 11 张 + server 37 张，rdui 偏移恒 == stride-13、duni 紧随、
flag 恒 0、trail=0，**48/48 全部成立，0 例外**。未填字节已一律归入 `unknown_spans`
（不是自测失败项），自测断言改为 `claimed + unknown == stride - 13`。

**t23 / t56 负向测试已通过**：

| 表 | stride | 业务区 | 引擎输出 | 结果 |
|---|---:|---:|---|---|
| t23 | 14 | 14-13=**1** | business_bytes=1，client 非语言字段 0 个 | PASS |
| t56 | 13 | 13-13=**0** | business_bytes=0，claimed=0 | PASS |

**client 行是 server 行后缀**（逐行比对，`probe_final.py`）：

| 表 | client / server | 后缀相等 |
|---|---|---|
| t21 | 38 / 181 | 48413/48413 |
| t22 | 13 / 79 | 449/449 |
| t0 t2 t23 t35 t56 | 同宽 | payload 完全相同 |
| t5 t6 t19 | 34/48、16/40、45/46 | **0**（字段交错，非纯后缀） |

即"server = server-only 前缀 + client 行"**只对 t21/t22 成立**，不可推广到 t5/t6/t19。

### 7.4 与 b58 已知 offset 的比对（真实结果）

| 表 | 字段 | b58 已知 | 引擎当前 | 判定 |
|---|---|---:|---:|---|
| t21 client | Scti | 3 | 未落位 | **未复现** |
| t21 client | Snbs | 7 | 7 | reproduced |
| t21 client | Slat/Slon | 17 / 21 | 17 | reproduced |
| t21 client | rdui / duni | 25 / 29 | 25 / 29 | reproduced |
| t2 client | Clat / Clon | 1 / 5 | 1 | 部分 |
| t2 client | Cnti | 10 | **21** | **未复现** |
| t2 client | rdui / duni | 30 / 34 | 30 / 34 | reproduced |
| t23 client | rdui / duni | 1 / 5 | 1 / 5 | reproduced |
| t56 client | rdui / duni | 0 / 4 | 0 / 4 | reproduced |

**行尾律与身份区全部复现；业务字段区只部分复现。t21 校准门槛未过，
因此按纪律未向 t0 / t25 / t56 / t10 推广。**

### 7.5 失败原因（已定位，未修复）

自测具体数值：t21 client `claimed=20 / unknown=5`，正确应为 `16 / 9`。

根因是**检测器与 anchor 的优先级写错**，不是缺尾区模型：

1. 检测器先全扫、再贴 anchor，弱信号抢占了 anchor 位置。t21 client +1 被
   `detect_colour` 误判（实为 Scti 高位+填充）；+13 被 `detect_packed_date` 命中，
   但该 4B 在 48413 行是**常量** `01006c07`，按定义不是逐行日期——常量列必须从日期检测器排除。
2. `bind_slots_to_schema` 在无 anchor 时按"下一个同类型未用字段"顺次分配，等价于退回
   schema 顺序；而 schema 顺序**已知不等于行顺序**（t2 会 33B 塞进 30B 区；t21 会把 Scti 放到 0 而非 3）。
3. `detect_reference` 把 t2 Cnti 判成 21：1B 引用（nation 251 行）被 4B 检测器先抢走，
   缺"由目标行数选最窄宽度"的收敛规则。

正确修法（**未实施**）：anchor 先占位并锁区间 → 检测器只在未占区间工作 → 常量列排除 →
引用宽度由目标行数决定。改完预期 t21 得 16/9、t2 得 30B 全满且 Cnti@10。

### 7.6 口径差异备查

- 本任务实测 48 张固定表（client 11 + server 37）；协调者报 52 张。差 4 张未纳入，
  原因未查（疑为 `table_for_old_save_*` / `table_extra_*` 计法差异）。
- 协调者曾给 t21 identity@162、t2 identity@24，与两侧 stride 不自洽；本任务实测为
  t21@29、t2@34，并以 48413/56293 行 `rdui==行号` 为硬证据。若另有依据需重新对账。
- `table_extra_N` 是同实体扩展列区（行数逐一相等）这一结构**未建模**，
  故 server stride 与 extra 区关系仍空缺，不能声称实体字段全集已对齐。

### 7.7 未完成清单

1. 修 7.5 的优先级缺陷，使 `--selftest` rc 0 且 t21/t2 全 anchor 复现。
2. 生成 `SCHEMA_LAYOUT_MODEL.json`（当前缺失）。
3. 校准通过后再推广 t0 / t25 / t56 / t10 / t5 / t6 / t23 / t47。
4. `table_extra_N` 扩展区并入实体字段预算。
5. 变长表（t3/t9/t10/t25-server）行内字段布局：只解出身份区位置，行头/中段未解，全部保持未知。
