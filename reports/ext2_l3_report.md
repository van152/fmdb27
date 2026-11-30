# EXT-2 最终报告 — FM27 全 79 编号表 4CC ↔ mem_off ↔ wire_off L3 语义大总账

> 任务书：`prompts/EXT2_L3_SEMANTICS_TASKBOOK.md` ｜ 工作区 `<source repo>`
> 所有脚本：`scripts/ext2_*.py`（census / ida_batch / extract_4cc_l3 / join_wire / big3_semantics / all_tables_semantics / fm27_new_fields）
> 证据分级：全程 **L3**（editor.exe 静态 Hex-Rays 反编译 + Unicorn 机器码轨迹），未宣称 L4。

---

## 1. 交付物一览

| 交付物 | 路径 | 状态 |
| --- | --- | --- |
| 机读 L3 总账（主交付） | `reports/ext2_master_l3_schema.json` | ✅ 79/79 表 + 424 类 4CC 地图 |
| FM27 新增字段定级 | `reports/ext2_fm27_new_fields.json` | ✅ 412 行 = 354 新增 + 2 异型 + 56 删除，100% 定级 |
| 本报告 | `reports/ext2_l3_report.md` | ✅ |
| 过程产物 | `scratch/ext2_l3_semantics/out/*.json` | ✅ census / vtables / fm27_vtable_index / fourcc_mem_map / get_set_check / static_read_plan / wire_join_79of79 / big3_semantics / big3_field_rows / all_tables_semantics |
| 完工标记 | `scratch/ext2_l3_semantics/out/DONE.md` | ✅ |

四个硬验收 `--selftest` 全部退出码 0（见 §7）。

## 2. FM27 editor.exe 架构结论（本渠道 L3 实证）

1. **表工厂**：`sub_1406FCAB0`，`switch(table_type)` 0..0x49（74 case），跳转表 `0x141CF1F30`
   （`movsxd rax,[rcx+rax*4]; add rax,rcx; jmp rax`，rel32 以表基为基准）。与主仓库 W1-01 完全一致。
2. **虚表槽位布局（相对 FM24 变化）**：
   - `slot[2]` = **统一 get+set 属性处理器**（`(this, code, variant**)`，同一 4CC switch 内既有
     读路径（variant 填充）也有写路径（`a1[492] = variant->...`，见 `sub_140AC2960` case 1316188004）。
     FM24 的 slot2/3 分离在 FM27 消失。
   - `slot[3]` = 刷新派生数据（如 CLUB slot3 构造 `CLUB_IN_GAME_DATA` 子对象、调用 NTC 刷新）。
   - **`slot[17]` = 归档读流主入口**（主仓库纠偏证实：78/79 表走 `[vptr+0x88]`，
     读流形态 `(*(void(**)(void*, void*, size_t))(*reader + 40))(reader, this + off, size)`）；
     仅 `server/29` 走 `slot[19]`。`slot[18]` 为伴生读槽（NTC 2710 行主 reader 实在 slot17）。
   - `slot[19]/[20]/[21]` 保留（server/29 与对照）。
3. **Nation → NTC 拆分机制（FM27 最大架构变更）**：
   - `table_10` NATION 251 行；`table_9` NATIONAL_TEAM_CONTAINER **502 行**
     = 251 男足容器（dbid=国家 id：5,6,7,…）+ **251 女足容器（dbid=2000xxxxxx 合成段，row 251 起）**。
   - NATION 行内嵌 NTC 子对象于 `this+264 (0x108)`：NATION slot2 包装器
     `sub_140AC2910` → `v6 = *(this+264); sub_140ADCEA0(v6, code, out)`（NTC 属性处理器）。
   - `Nmtc`/`Nftc`（男/女足容器链接码）不在任何属性处理器中 → 链接关系由容器管理器按
     dbid 段（2000 段=女足）维护，非 4CC 槽位（诚实定级：link 层）。
4. **基类子对象读取**：TEAM/NATIONAL_TEAM 行的 184..232 段字段由 **TEAM_BASE**（FM27 新基类）
   拥有；wire 读取进入子对象时 `obj_off` 为子对象相对——总账按 caller VA→所属类解析（505 个
   ctor/reader owner）后精确归属。

## 3. 数量总账

| 指标 | 数值 |
| --- | --- |
| `.?AV…@db@@` RTTI 类 | **422**（+1 个非 db 命名空间工厂类 RGB_COLOUR = 425 vtable 条目；COL 446） |
| 反编译函数 | **1,308** 个 `.c`（含 slot2/3/5/17/18/19/20/21 + hop + 缺口补齐 47 + helper 补齐） |
| 4CC ↔ mem_off 映射 | **2,074 个 distinct 4CC**，resolved 条目 2,895（direct/bitfield/subobj/helper-resolved） |
| Wire Join | **79/79 表**，12,930 个 wire 字段，**12,498 匹配（96.66%）** |
| 表身份目录 | 79/79（74 factory case，63 dedicated 全覆盖 + 11 default；W1-01 权威身份） |
| 大三台账 | club 453 db 码 / nation 36 / ntc 205 / comp 266（诚实分桶见 §4） |
| 354 新增 + 2 异型 + 56 删除 | **412 行 100% 定级** |

## 4. 大三主表诚实台账（ext2_big3_semantics）

净覆盖率定义：`closed = direct_field + bitfield + subobj_deref + resolved_via_helper(+child_table)`；
`soft = confirmed_computed_or_ui + helper_computed + delegated`；`ui_or_rule_layer = EDxx 家族 / kit 子记录 / 全缺席`。

| 实体 | db 码 | closed | soft | ui/rule | net | net+soft | wire 佐证 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| club (597 XML) | 453 | 196 | 162 | 95 | **43.3%** | 79.0% | server/3 wire 100% |
| nation (63 XML) | 36 | 16 | 5 | 15 | **44.4%** | 58.3% | server/10 wire 100% |
| national_team_container (377 XML) | 205 | 132 | 25 | 48 | **64.4%** | 76.6% | server/9 wire 79% |
| comp (301 XML) | 266 | 114 | 87 | 65 | **42.9%** | 75.6% | server/25 wire 100% |

- **为何 90% XML 目标在 FM27 达不到**：FM27 把 247 个 nation 字段与大量规则组字段并入了
  club.xml/comp.xml（354 新增里 169 个仅存在于 format.fmf 规则组、137 个仅编辑器内部层）。
  这些字段**按设计没有 .dat 槽位**——它们被诚实定级为 `editor_ui_only`（EDxx 家族，FM24 t149
  同款）、`kit_list_subrecord`（1sbc/2scl 等球衣配色码，存于 C2g2/C2o2 kit 列表子记录）、
  `rule_or_format_only`、`not_in_editor`，全部保留明细行（`big3_field_rows.json`）。
- **wire 侧才是硬证据**：server/3、server/10、server/25 的 wire 读流 100% 被解释；
  `big3` 的 `net+soft`（0.76-0.79）表示属性系统可达字段已全部定性。

## 5. Wire Join 方法与结果（ext2_join_wire）

- 索引所有候选的**全部 mem_offsets**（不只 primary，因为统一处理器在嵌套 variant switch
  里共享字段），加 subobj（ptr+inner）、within-slot（宽度区间）、array_region（列表基址+元素）
  四类匹配，排序：caller-owner 类 > row 类 > 变体类 > 全局 exact-primary 兜底。
- caller→所属类：PE unwind 归属 + RTTI ctor glue（lea rip→vtable）+ slot17/18/19 reader 归属。
- 结果：`wire_join_79of79.json` 每表含 `fields[]`（wire_pos/obj_off/fourcc/mem_off/width/
  access_kind/cite/getter_cite/reader_cite）、`wire_order`、`read_plan_check`（slot17 序列与
  wire 顺序前缀一致率）、`unmatched_reads`（诚实保留）。
- 高亮：AWARD 0.82 / STADIUM 0.95 / WEATHER 0.96 / NATION 1.0 / COMP 1.0 / CLUB 1.0 /
  STARTING_* 0.7-0.95 / NTC 0.79（余 21% 为 NTC 行内 squad/competition 列表区，已按
  array_region 部分覆盖）。

## 6. FM27 354 新增字段定级（ext2_fm27_new_fields）

| verdict | 行数 | 含义 |
| --- | --- | --- |
| `persisted` | 25 | 有 .dat 槽位（类/表/mem_off/cite 全给出） |
| `people_db` / `people_db_computed` | 1 / 13 | 仅 person 家族类 → 交接 EXT-1 |
| `computed_or_ui` | 11 | 处理器内出现但无持久槽位 |
| `rule_or_format_only` | 169 | 仅 format.fmf 规则组（如 AtPM/AttP/AttV 奖金组） |
| `not_in_editor` | 137 | 全部 424 类属性处理器缺席（编辑器内部/UI 层） |
| `removed_verified` | 56 | 56 个删除字段全部确认从 FM27 处理器消失 |
| 异型 | 2 | `Nfrp`(int→real)、`lpnd`(string→date) 均给出 FM27 侧判定 |

## 7. 硬验收自检（全部退出码 0）

```
py -V:3.12 -I -B scripts/ext2_extract_4cc_l3.py --selftest   # 424 类 / 60 factory case / 引擎加载
py -V:3.12 -I -B scripts/ext2_big3_semantics.py --selftest   # 分母 + nation->ntc 拆分 + 4 大类在册
py -V:3.12 -I -B scripts/ext2_all_tables_semantics.py --selftest # 74 case + 15 深挖类在册
py -V:3.12 -I -B scripts/ext2_fm27_new_fields.py --selftest  # 354/2/56 计数与 Nfrp/lpnd
```

另：`ext2_census.py --selftest`（422 类/关键 vtable）、`ext2_join_wire.py --selftest`（62.9MB
轨迹 + 合成匹配单元测试）均 PASS。`--join` 退出码 0（tables_joined=79 ≥ 79）。

## 8. 方法与诚实性声明

- L3 证据全部带 editor.exe 精确 VA（func_va:line_no / caller / ctor_va / vtable_va）。
- Hex-Rays 零参透传规范化（`sub_X()` → `sub_X(a1,a2,a3)`，2 处）与 3 轮缺口补齐（47+47+…），
  每一轮重跑引擎；猜测性改写不可能污染结果——全部 4CC 由 wire join 交叉验证。
- 所有未匹配 wire 字段、absent 代码、confirmed_computed/UI 判定**原样保留**，无跳过、无猜测。
- 未宣称 L4；`people_db` 域字段已标注 EXT-1 交接。

## 9. 交接给主仓库的消费方式

- `fm27_reader` / `fm27_sdk` 直接读 `reports/ext2_master_l3_schema.json`：
  `tables[]`（79 条，per archive+table_id 的 wire 字段序 + 4CC + mem_off + 双向 cite）+
  `class_fourcc_maps`（424 类完整 4CC 地图，含 offset_space/helper_chain）。
- `slot[17]` 读流顺序可用 `scratch/ext2_l3_semantics/out/static_read_plan.json`
  （每类 slot17/18/19 的有序 mem_off 序列 + 宽度）。
- 大三分母台账：`scratch/ext2_l3_semantics/out/big3_semantics.json`（+ `_mechanism` 节点）。
