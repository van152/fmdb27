# DAT 表族结构：主表 + extra + for_old_save（协调者实测）

来源 `db/2430/2430_fm/server_db.dat`，行数取自 raw[8:12]（只读）。

## 决定性证据：行数完全一致

| 主表 | 行数 | 主表 stride | 配套表 | 配套行数 | 配套 stride |
|---|---:|---:|---|---:|---:|
| table_3 (club) | 84,259 | 196.96 (变长) | table_extra_3 | **84,259** | 415.50 (变长) |
| table_24 (team) | 84,507 | 104.36 (变长) | table_extra_24 | **84,507** | **82.00 固定** |
| table_25 (comp) | 7,047 | 217.67 (变长) | table_for_old_save_25 | **7,047** | 207.88 (变长) |
| table_23 | 278 | 14.00 固定 | table_for_old_save_23 | **278** | **14.00 固定** |
| table_9 | 251 | 1225.27 (变长) | table_extra_9 | **251** | 419.15 (变长) |
| name_table_0 | 245,981 | — | name_table_extra_0 | **245,981** | — |
| name_table_1 | 542,060 | — | name_table_extra_1 | **542,060** | — |
| name_table_2 | 85,668 | — | name_table_extra_2 | **85,668** | — |

**行数逐表完全相等**，不是巧合：`table_extra_N` 是同实体同一行的**扩展列区**，
`table_for_old_save_N` 是旧存档兼容副本（stride 略小，字段更少）。

## 含义

1. **"server stride 远大于 client" 的原因**：server 行 = client 字段 + extra 扩展字段。
   例：t21 stadium client 38B → server 181B，差额 143B 应落在 extra/扩展区。
2. **完整实体 = 主表 + extra 表**：解析 club 实体必须同时读 t3 (196.96B) 和 table_extra_3 (415.50B)，
   合计约 612B/行。t9 nation 同理：1225.27 + 419.15。
3. **`table_for_old_save_N` 不是新实体**，是旧版本的窄行副本，可用于**交叉版本对齐**：
   同一实体的两种 stride 对比能反推哪些字段是后来新增的。
4. `name_table_0/1/2` + `name_table_extra_0/1/2` 是三级人名表（person name 的变体/别名），
   行数 24.6万 / 54.2万 / 8.6万，对应 person 的三类名称。

## 对"全解析"的策略修正

之前把 39 张 server-only 表当作"独立未知表"逐个猜，方向错了。正确做法：

1. 先按**行数**把表配成族（主表 ↔ extra ↔ for_old_save）。
2. 每个**实体**只解析一次，字段 = 主表字段 + extra 字段。
3. 剩下的单例表（无配套、行数独有）才是真正的独立小表。

按此分组后，独立解析单元远少于 77，工作量显著收敛。

## 已确认族

- club: t3 + table_extra_3（各 84,259 行）
- team: t24 + table_extra_24（各 84,507 行）
- competition: t25 + table_for_old_save_25（各 7,047 行）
- table_23 族：t23 + table_for_old_save_23（各 278 行）
- nation: t9 + table_extra_9（各 251 行）；t10 也 251 行，与 t9 同族但内容不同（t10 是 nation 实体表）
- person names: name_table_0/1/2 及其 extra

## 待验证

- extra 表内的字段顺序是否与主表 schema 的后半段对应。
- `for_old_save` 与主表的字段差异能否定位到具体 schema 字段（这是理解版本演化的直接证据）。
