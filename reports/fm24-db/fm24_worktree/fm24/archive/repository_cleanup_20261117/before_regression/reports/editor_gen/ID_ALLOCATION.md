# FM24 记录 ID 与 `vers` / `duni` / `rdui` 语义调查

## 结论摘要

1. **`duni` 是记录身份，不是行号。** 观测到的常见编码是 `duni = (DBID << 32) | DBID`，即低、高 32 位重复。新建记录时按**表类型分别**从已见 DBID 高水位取候选；不能跨表共用一个最大值。
2. **`rdui` 有两个同名但不同上下文的用法。** `table_21.dat` 行里的 `rdui` 是行序号；DBC 的 `db_changes` envelope 中的 `rdui` 是独立的随机样式变更 ID，不是 `row_index`，也不是新记录 DBID。
3. **`vers=3569` 与当前安装的数据库构建标记相符。** `3507` 不是当前安装库版本；官方档案前 3,000 行的采样偏向 3507，而全 16,024 行的众数实际是 3569。低版本值保留在同一官方档案中，像是旧变更行的来源/构建戳；精确发行版映射和编辑器运行时校验规则尚未证明。
4. 新 provider 已实现于 `scripts/editor_id_provider.py`。它能给出候选 `(duni, rdui)`，也实现了 `editor_gen.py --id-provider FILE.py:function` 所需的标量回调。它不会伪称复现编辑器的 RNG：`rdui` 为带碰撞检查的随机样式候选。

完整统计、32 个 `modding_read_dbdat.lookup()` 样例、10 个已知行重算、ADDR ID 清单与 allocator 默认上下文见 `reports/dbdat_decode/id_allocation_samples.json`。

## 数据口径与 7,069 条 ADDR 的来源

实际解码的 12 个用户 DBC 有 **89,464** 条 `db_changes`，其中 `ADDR` **5,302** 条；另有官方 `Stadium improvements` 参考档案 16,024 条。用户 DBC 与官方档案合计 105,488 条。

`reports/editor_gen/property_map.json` 的 ADDR 计数 **7,069** 是来源计数，不是 7,069 个互异操作：

- 12 个用户 DBC：5,302 条 ADDR；
- `reports/editor_data/` 中 3 个重叠 XML 树快照：各重复 589 条，共 1,767 条；
- 5,302 + 1,767 = 7,069，和 property map 精确相符。

因此真正按 DBC 去重后，12 档案共有 **590 个不同的 ADDR 新记录身份**。property map 的 120,355 总记录数也聚合了不同格式/来源的观测，不能当作 12 个 DBC 的去重行数。

## `vers`：按变更行保存的构建戳，不是 DBC 格式号

| 数据来源 | vers 分布 |
|---|---|
| 12 个用户 DBC（89,464 行） | 3569: 89,258；3506: 126；3509: 70；3561: 10 |
| 官方 `Stadium improvements`（16,024 行） | 3569: 5,487；3507: 3,927；3509: 3,405；3561: 2,216；3567: 738；3563: 200；3506: 9；3029: 15；2961: 24；缺失: 3 |
| 官方档案前 3,000 行 | 3507: 2,952；2961: 24；3029: 15；3506: 9 |

官方档案记录按版本段排列：前段主要是 3507，之后依次出现 3509、3561、3563/3567、3569。因此“抽样中 3507 占多数”成立，但**不能代表完整档案**；全档案众数是 3569。

`reports/dbdat_decode/dat_headers.json` 显示当前 `client_db.dat`、`server_db.dat` 等使用 outer `tad.` 版本 3569；`reports/manifest.json` 的安装程序版本为 `24.4.2+2081827`（数据库目录 `2430/2430_fm`）。DBC 容器自身的版本是 `cbd.` v6，与每条变更里的 `vers` 是两回事。

**解释与边界：** 证据支持 `vers` 是每条 `db_changes` 自带的来源/数据库构建版本戳，而不是文件全局版本；当前新写的变更用 3569 有当前库头版本依据。2961、3029 只在官方档案少量旧行中出现，当前安装库头没有这些值，较可能是被保留的历史变更戳；工作区材料无法把它们映射到具体旧发行版。现有静态材料也不能证明编辑器加载时如何校验 `vers`。官方档案中多种旧值共存，至少说明序列化没有把所有行强制改写成同一个当前值。`editor_gen.py` 生成 XML，不应自行伪造 DBC envelope 的 `vers`；若使用自定义 DBC 编码器，新操作应按当前库版本 3569，复制旧行则保留原值。

## `duni` 与 `rdui`：两个上下文必须分开

### DBDAT 行身份

通过 `scripts/modding_read_dbdat.py::lookup()` 对 21 个 table_21 行、11 个 table_25 行进行了 **32 个不同表/行样本**查找：

- client 和 server `table_21.dat` 各 48,413 行。两边所有行的 `duni` 都是重复-u32；两边所有行的 `rdui` 都精确等于 `record_index`。字段在 client 行内偏移为 `rdui=25, duni=29`，server 行内为 `rdui=168, duni=172`。
- 大庆球场 DBID 23318212 的 `duni=100150957964512964`，低/高 32 位均为 23318212；client/server `table_21` 行号都是 18795，行内 `rdui=18795`（样例见 `reports/dbdat_decode/stadium_sides_sample.json`）。这验证的是**基础数据库 table_21 行**的 rdui 规则。
- client `table_25.dat` 有 7,047 行，duni 同样均为重复-u32，DBID 最大值 2,000,340,046。当前已验证的 table_25 布局没有确认 `rdui` 字段，不能把 table_21 的行号规则泛化过去。

### DBC `db_changes` envelope 的 rdui

官方档案 `reports/editor_fmf/dbc_decoded/Stadium improvements.json` 中所有 16,024 个 envelope `rdui` 都互异，范围 36,916–999,969,085；十个抽样变更的 `duni` 都可通过 `lookup()` 找到对应的 table_21 行，但其 envelope `rdui` 均不等于该表行号。比如官方首条变更的 DBDAT 行号/rdui 为 12049，而 DBC envelope `rdui=766127289`。

官方 rdui 的十个十进位区间计数为 `[1560,1585,1661,1576,1605,1562,1687,1560,1634,1594]`，呈近似均匀的随机样式。用户每个 DBC 文件内所有 rdui 也互异；同一 ADDR 身份跨版本快照时 rdui 可变。因此：

- **table_21.dat 行 rdui = 行序号**（该结论目前只对 table_21 的已解布局验证）；
- **DBC `db_changes` rdui = 独立的每条变更随机样式 ID**，不是 DBID 或 row index；其确切 RNG、seed 和严格边界未恢复。

两处使用同一个反序字段码 `rdui`，不能据字段名把语义混为一谈。

## ADDR 新记录身份与发号序列

ADDR 的外层记录全部是 `database_table_type=55`，且外层 `duni` **全部为 4294967297（重复-u32 的 1）**。这是 ADDR 操作 envelope 的身份，不是新增实体 ID。新增实体身份在 `ADDR/new_value/record/duni` 中，内部另有 `dtty`（实体表类型）、`dcty`、`duni`。

去重后的 590 个新身份按内部 `dtty` 分组：

| 内部表类型 | 实体候选 | 12 个 DBC 中 ADDR 行数 | 不同身份 | DBID 范围/序列 |
|---:|---|---:|---:|---|
| 1 | person | 4,896 | 544 | 2,002,250,001–2,002,250,544，连续且按序 |
| 3 | club | 288 | 32 | 2,001,250,001–2,001,250,032，连续且按序 |
| 25 | competition | 118 | 14 | 2,000,340,047、2,000,340,058、2,000,341,001–002、2,000,341,010–019；有空洞 |

九个世界版本每个都重复携带同一组 589 个 ADDR（544 person、32 club、13 competition），`工农杯` 再带 1 个 competition ADDR；所以 5,302 行不等于 5,302 个新对象。

5,292/5,302 条 ADDR 行的**嵌套 duni** 为重复-u32（高 32 位等于低 32 位，低位即 DBID），不是高位为零。例外为 2 个 competition duni：

- `0x0b682990773ac45a`：低位 DBID 2,000,340,058，9 个世界版本重复出现；
- `0x3ad26072773ac44f`：低位 DBID 2,000,340,047，只出现在 `工农杯`。

这两个值的高 32 位都不等于低位；其生成规则未解，provider 不会凭低位重造它们，应原样保留。表 25 当前最大 DBID 是 2,000,340,046；ADDR 首个低位 DBID 2,000,340,047 **恰为 max+1**。其余 ID 有缺口（0048–0057、0059–1000、1003–1009），当前档案无法说明这些值是否被其他内容预留。Person/club ID 在观察到的块内严格递增，但安装库对应身份表的完整 high-water mark 尚未解出，所以起始值的前驱 2,002,250,000 / 2,001,250,000 是从连续块推得，不当作独立测得的当前库 max。

ADDR envelope rdui 的 5,302 个来源行范围为 250,794–999,890,845，有 2,220 个不同值；每个档案内部都不重复。跨快照后，576 个嵌套 duni 对应 4 个不同 rdui，12 个对应 1 个、2 个对应 3 个，说明 rdui 不是新实体的 duni，也不稳定等于其数据库行号。

## 可执行候选规则与 provider

有证据支持的规则：

1. **按 `table_type` 隔离 DBID 集合。** 对普通 DBID 编码 `duni=(DBID<<32)|DBID`；table_21 全 48,413 行、table_25 全 7,047 行以及 5,292 条 ADDR 行验证此形状。不能对已知的两个非重复 duni 只保留低位后再写回。
2. **新 DBID 候选取本表已见低 32 位最大值 + 1，并检查碰撞。** table_25 的实际 max+1 精确吻合首个新增 DBID；person/club 两个 ADDR 块也连续递增。此为证据支持的候选策略，不宣称恢复了所有表的编辑器高水位/预留算法。调用方必须给本表完整 `seen_duni`；不能跨表取 max。
3. **DBC 变更 rdui 使用独立、不冲突的随机样式值。** provider 选 1–999,999,999 之间未使用的候选；给 `seed` 可复现，未给 seed 用 `secrets`。这复现观测分布与唯一性要求，不是编辑器历史 RNG 的逐字节重放。
4. **只有建模物理 table_21 行时才把 rdui 取为下一个行序号。** `allocate_ids(..., rdui_scope="dbdat-row")` 仅接受 table_type=21。生成 DBC `db_changes` 时用默认 `rdui_scope="change"`。
5. **新 DBC 变更 `vers` 候选用当前构建戳 3569；复制旧操作时保留原 `vers`。** 若只生成 XML，应把这类 DBC 元数据留给编辑器/写出器。

以当前审计集合为例：table_21 已见最大 DBID 为 2,000,342,654，下一 DBID 候选为 2,000,342,655；若建模物理 table_21 行，下一 row-rdui 是 48,413。table_25 安装库最大值为 2,000,340,046；纳入本地 ADDR 已见 ID 后，下一候选为 2,000,341,020。person/club 的观测块继续值分别为 2,002,250,545 / 2,001,250,033，但由于安装库全集未解，这两个数只是观测块续号，不是可安全默认值；provider 会要求调用方传完整集合。

核心 API：

```python
from editor_id_provider import allocate_ids, record_identity

# seen_duni 必须是该表的完整 DBID/duni 集合；seen_rdui 是同一目标文件中已占用的变更 rdui。
duni, rdui = allocate_ids(25, seen_duni, seen_rdui, seed="my-mod-v1")

# 复算已知 table_21 行（而非分配新行）
duni, row_rdui = record_identity(21, dbid=23318212, rdui=18795)
```

`allocate_ids()` 接受 `(table_type, seen_duni, seen_rdui)` 并返回 `(duni,rdui)`。`provide_id(kind, context)` 与 `editor_gen.py` 的回调签名一致；`kind` 支持 `dbid`、`duni`、`rdui`，以及 `competition`、`stadium` 等实体名（实体名按 DBID 请求处理），context 可含 `table_type` 或 `file_type`。例如：

```powershell
python -I scripts/editor_gen.py --spec reports/editor_gen/new_record.json `
  --out reports/editor_gen/output/new_record.xml `
  --id-provider scripts/editor_id_provider.py:provide_id
```

该 hook 是标量回调；要原子获得 `(duni,rdui)`，直接调用 `allocate_ids()`。调查 JSON 为 hook 提供 table_21/table_25 的本地参考 ID 集；person/club 的安装库 ID 集不完整，provider 会拒绝用不完整默认值发号。对这些表应通过直接 API 传入完整 `seen_duni`，或设置 `FM24_ID_CONTEXT_JSON` 指向工作区 JSON，并在 `allocator_defaults.table_types["1"/"3"]` 提供完整 `seen_duni` 与 `complete_for_analyzed_corpus: true`（`seen_change_rdui` 可提供目标文件已占用的变更 ID）。只有确认集合完整时才应设 true；不得把本报告中的 ADDR 子集当作完整安装库 ID 集。

## 验证与未解项

- 用 `lookup()` 对 21 个 table_21 行、11 个 table_25 行取样，包含大庆行；每个样本均记录 DBDAT 行号、duni 与 rdui。全量 table_21 检查为 client/server 各 48,413/48,413 行满足 `rdui == row_index`。
- provider 的 `record_identity()` 对 10 个已知 table_21 行重算，10/10 的 `(duni,rdui)` 与实际一致（含 DBID 23318212、行号 18795）。
- 对 person/club ADDR 块用各自推断前驱高水位回放，544/544 与 32/32 个 DBID 顺序一致；前驱 max 仍属推断。Competition 首个 DBID 与已测 table_25 max+1 一致，但因 959 个缺口和两个非重复 duni，无法逐个重放所有新增值。
- 已通过 `editor_gen.load_id_provider("scripts/editor_id_provider.py:provide_id")` 的回调加载 smoke test；没有启动编辑器/游戏，也没有声称通过其运行时导入。
- 未解：编辑器 `rdui` RNG/seed；person/club 当前库的完整最大 DBID；competition 缺口来源及两个 64 位 duni 例外；旧 `vers` 到具体发行版的映射；编辑器是否在加载时拒绝特定 `vers`。

重建样例 JSON（只读扫描游戏 DBDAT，输出仅在工作区）：

```powershell
python -I scripts/editor_id_provider.py --audit
```
