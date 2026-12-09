# W4-12｜FM24 ↔ FM27 数据库与实机结构桥接报告

## 结论与范围

本次交付为**证据受限的桥接台账**，不是任务书所述“全量、零冲突、全部解析通过”的闭环。现有资产可支持容器/版本总览、部分 FM24 表身份、跨版本总体表变化统计及原始内存快照完整性检查；不能支持将所有核心表 ID/stride/4CC、FM24↔FM27 每个结构成员偏移都填实。缺证值明确保留为 `null`，没有用猜测填补。

- `[L3-静态反汇编确认]` FM27 atlas 报告 FM27 数据库版本 4000、TAD 头长 12，FM24 版本 3569、头长 8；FMF 成员统计为 FM27 server/client `77/31`、language `400`，FM24 server/client `77/31`、language `352`。
- `[L3-静态反汇编确认]` 跨版本 79 表汇总为 65 表变更、63 表行数变化、4 表 stride 变化；这是 atlas 总体计数，不可据此将某个差异归因到 player/club 等特定核心表。
- `[L4-真机动态实锤]` FM24 pool0/1 快照各声明 3000 条、raw binary 3,072,000 B，严格得到 1024 B/对象；pool2 t1 仅 40 条/40,960 B。FM27 player 索引样本中每条对象切片 `bin_size=1216`，间隔槽位为 1416 B，另关联 200 B contract 切片。原始文件按“文件长度÷玩家数”不能直接当结构步长。
- `[待进一步动态验证]` `ACTUAL_PLAYER` 的 `0x3C8` 结构大小、训练累加器 `+0x1F4`、身价 `+0x234`，FULL_CONTRACT vtable、club/team 声望路径，以及 FM24/FМ27 `+0x40` 链式变化目前只作为待核断言列出；没有本地证据把每个偏移与字段语义绑定，故没有宣称验证通过。

## 数据库桥接表

| 实体 | FM24 table ID | FM27 table ID | stride/字段桥接状态 | 证据 |
|---|---:|---:|---|---|
| player | 1 | 未闭环 | stride、4CC 未跨版闭环 | `[L3-静态反汇编确认]` FM24 stage2 identity；FM27 核心表具体映射缺证 |
| club | 3 | 未闭环 | 同上 | `[L3-静态反汇编确认]` |
| nation | 10 | 未闭环 | 同上 | `[L3-静态反汇编确认]` |
| comp | 4 | 未闭环 | 同上 | `[L3-静态反汇编确认]` |
| city | 2 | 未闭环 | FM24 stride 43；FM27 未闭环 | `[L2/L3]` other_tables_schema 中 city frame closure：`14 + 56293 × 43 + 8 = 2420621` |
| stadium | 21 | 未闭环 | stride、4CC 未闭环 | `[L3-静态反汇编确认]` FM24 other_tables_schema |
| staff | 未闭环 | 未闭环 | 人物/职员语义类型不等于数据库 table identity | `[待进一步动态验证]` |
| contract | 未闭环 | 未闭环 | 未有可核的 core-table row mapping | `[待进一步动态验证]` |

以上 FM24 身份来自 `legacy_mirror/fm24db/reports/stage2_table_identity.json` 的 table_type/entity 项及 `other_tables_schema.json` 的 table_ids。FM27 atlas 给出整体表计数和差异统计，但现有输入未提供足够证据将指定核心名称与两版 ID、row stride 一一对应。因而“FM27 table ID=FM24 table ID”未被默认。

4CC 字段映射不在此伪造：静态字典有字段级资产，但没有在本次输出中完成所列 8 个实体所有字段与跨版行位置的逐项 join。`fm24_fm27_master_schema.json` 中 `fourcc` 数组留空意味着本 bridge 尚未建立该项，而不是字段没有 4CC。

## 内存结构体：实测对象切片与待核断言

`captures/wave4_fm27/snap_t0/players_sample.json` 中样本字段给出 `bin_size=1216`、`contract_bin_size=200`，且 player bin offsets 有规律间隔 1416。`players_sample.bin` 的总字节数还含对象槽位布局，不能通过总长简单推出 `ACTUAL_PLAYER` 的 C++ sizeof。FM24 原生对象池样本对应 1024 B 槽位，但其对象类型语义没有在本任务中完成与 FM27 `ACTUAL_PLAYER` 的同类对照。

| 结构/断言 | 台账处理 | 证据结论 |
|---|---|---|
| `ACTUAL_PLAYER=0x3C8` | 不作为已证 size；FM27 索引记录观察到 1216 B 对象切片 | `[L4-真机动态实锤]` slice 大小可观察；`0x3C8` 与该切片的包含关系/版本含义 `[待进一步动态验证]` |
| `+0x1F4` 9×i8、`+0x234` 真身价 | offset 不落定，仅保留 claimed_offset | `[待进一步动态验证]` 未见字段读取/写入指令与同对象语义因果关联 |
| `FULL_CONTRACT=200B` | 快照 JSON 声明 200B contract 切片；vtable VA/RVA 留空 | `[L4-真机动态实锤]` 切片尺寸；vtable `0x4C5DFB8` `[待进一步动态验证]` |
| club `+0x18→team+0xA8` | 不建已证路径 | `[待进一步动态验证]` |
| NON_PLAYER/STAFF | 未填成员偏移 | `[待进一步动态验证]` 职员语义语料不是原始字段偏移证据 |
| FM24 `0x262597d` / FM27 `0x1407F20`，偏移链差 `+0x40` | RVA、offset chain 均在 schema 标作 claim，不作反汇编结论 | `[待进一步动态验证]` 没有这里可复核的指令字节/基本块与动态命中证据 |

因此没有“纠偏”并宣称新偏移正确。任务书给出的偏移若要晋升为结论，至少需要版本可识别的指令证据，以及命中时对象基址、字段地址和语义 oracle 的关联。

## 复现与实测验证

运行：

```bash
python wave4/w4_12_fm24_fm27_db_live_schema_master_bridge/verify_w4_12.py
```

验证脚本真实读取本地快照及历史 JSON，检查 8 个 schema 实体覆盖、45 条 FM24 table identity 记录形态、FM27 79 表统计、FM24 oracle manifest 数量、FM24 pool 文件尺寸/行数，以及 FM27 player 索引每个对象切片的边界。结果写到本目录 `verification.json`：`all_pass=true`，8 个快照检查均通过，合计按索引记录数 51,579（含 FM27 各代样本及 FM24 快照；该值不是去重人数）。

`PASS_EVIDENCE_BOUNDED` 只表示脚本实际执行的文件完整性、索引边界和声明 stride 检查通过；不代表所有内存字段、FMF 表解析、跨版本 schema 对齐通过。结构化结果中 `database_full_bridge_verified=false`、`semantic_member_offsets_verified=false`，保持 fail-closed。

## 未完成项

1. 从 FM27 原始 table census/row-frame 索引逐一补齐 8 个核心实体的 table ID、archive、header、stride、行数，并与 FM24 对应实体做身份交叉验证。
2. 将 FM24 与 FM27 对应表 4CC 字段清单与 row-wire offset 对齐；保留 variable/empty 表和未映射字段状态。
3. 对 FM24/27 对象分别采集字段因果变化或读写指令证据，验证训练数组、身价、合同 vtable、club→team 路径及所称 +0x40 演化。
4. 用实际目标 `.dat`/FMF 样本执行解包、zstd frame 检查和行级解析；目前报告中的数据库差异基于历史 atlas，而非本任务重新遍历完整容器。
