# b63 具体任务：固定表业务区字段切分

任务号 b63。工作树 `<work-root>\fm24_worktree\b63`。只写本树。

## 目标
52 张固定 stride 表已有确定的行边界与 `业务区 = stride - 13` 字节。
现在要在业务区内**切分具体字段偏移**。当前只有 t23 完整解出。

## 优先顺序（按字段少、可验证性强）
1. **t5 continent**：client stride 34，业务区 21B，schema 16 字段，7 行
2. **t6 injury**：client stride 16，业务区 3B，schema 27 字段，115 行
3. **t35**：client stride 15，业务区 2B，890 行
4. **t19**：client stride 45，业务区 32B，28 行
5. **t0 award**：client stride 77，业务区 64B，schema 65 字段，3,545 行
6. **t21 stadium**：client stride 38，业务区 25B，schema 60 字段，48,413 行（已有 b47 部分槽位）
7. **t25 competition**：client stride 127，业务区 114B，schema 302 字段，7,047 行
8. **t2 city**：client stride 43，业务区 30B，schema 15 字段，56,293 行
9. **t47 local_region**：业务区 31B，2,488 行
10. **t22**：业务区 0B（纯身份表，验证为负例）

## 已知锚点（直接用，勿重算）
- t21 client：rdui@25 duni@29；b47 已确认 Scti@3(4B)、Slat@17(float32)、Slon@21(float32)
- t2 client：rdui@30 duni@34；已知 Clat@+1 Clon@+5（相对业务区，需核对绝对偏移）
- t23：`u8 pad + u32 rdui + u32 duni + u32 duni副本 + u8 pad`
- schema 在 `<work-root>\fm24\reports\editor_schema\master.json`，
  每实体字段**有序**，含 `type`/`is_client_field`/`is_language_field`
- 字段类型：unique_id/integer/boolean/enum/date/string/real/cash/short_distance/colour/
  database_record_unique_id/list/button

## 关键约束（来自 b59 的失败教训）
- **schema 顺序不等于行内顺序**。不要按 schema 顺序硬填。
- 必须有**独立锚点**才能定字段位置：常量列、范围约束、唯一性、与已确认表的外键交集。
- 弱检测器不要抢占强锚点位置（b59 就是 `+1` 被误判 colour、`+13` 误判 date）。
- 常量列必须从"日期/枚举"检测器中排除。
- 引用字段宽度选择：**按目标表行数选最窄可行宽度**（t2 Cnti 应是 1B 不是 4B）。
- 业务区上限硬编码 `stride-13`，未填字节归 unresolved，不算失败。

## 交付
- `scripts/b63_field_split.py`：`--help/--source-root/--out/--table/--entity/--selftest`
- `reports/b63_field_split/FIELD_LAYOUTS.json`：每表每字段
  `{field, offset, width, type, evidence_class, confidence, value_samples}`
- 自测必须含：t23 得 1 字节业务区、t56/t22 得 0 字节业务区、t21 得 25 字节
- 至少完整解出 3 张表的全部业务字段（不只是部分）
- 每字段标注证据类别（常量列/唯一性/范围/外键/官方XML值）
- `HANDOFF.md`

## 拒绝
- 不按 schema 顺序硬填。
- 不把"值域相似"当字段语义。
- 不改主树 schema 或 codec 表。
