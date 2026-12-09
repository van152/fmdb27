# DBDAT_FORMAT.md — 游戏数据库 `.dat`（`tad.` 表族）只读格式

> **适用范围**：Football Manager 2024（24.x，数据库版本 2430）安装目录下的数据库 `.dat` 文件族；其他版本未经验证。
> **来源声明**：本文基于对本地自有安装文件的静态分析整理，仅描述字节布局与已验证的解析结论；不包含任何游戏资源文件或用户数据。
> **独立性声明**：本仓库与 Sports Interactive / SEGA 无关联；"Football Manager"、"FM" 为 SEGA 及/或其关联方的商标，本文仅在描述兼容性时作指示性使用。
> 未解之处均如实标注；推断与结论分开陈述。

## 1. 结论摘要

- `.dat` 有多种封装。`client_db.dat`、`server_db.dat`、`lang_update_db.dat` 在 `tad.` v3569 外壳内嵌资源 FMF；人物库/历史库与 `summary.dat` 是不同变体。
- `tad.` 头为 8 字节：`03 | 01 | "tad." | u16 version`（本地数据库文件 version=3569，小端 `f1 0d`）。
- `.dat` 与编辑器 `.dbc` 外壳**不同族**：不要把 [DBC_FORMAT.md](DBC_FORMAT.md) 的解密/解压规则套到 `.dat`。
- 固定步长表 `table_21`（stadium）与 `table_25`（competition）已完全按行解码并通过一致性校验；名称索引与语言更新资源结构已解；历史索引的字节布局已解，记录字段语义未解。

## 2. 文件族与外壳变体

| 文件 | 头部观察 | 状态 |
|---|---|---|
| `client_db.dat` | `tad.` v3569 + 内嵌 FMF（31 项）；表项为直接 Zstd 帧 | 目录与表已解压 |
| `server_db.dat` | `tad.` v3569 + 内嵌 FMF（77 项） | 已解压 `table_21` 等表 |
| `lang_update_db.dat` | `tad.` v3569 + 内嵌 FMF（352 项，按 `{language_id}_{table_id}.dat` 组织） | 目录已解析；名称索引已建 |
| `people_db.dat`、`basic_people_db.dat` | `tad.` v3569，偏移 8 直接 Zstd | 内容结构未解 |
| `pl_hist_index.dat`、`non_pl_hist_index.dat` | `tad.` v3569，偏移 8 Zstd | player 部分可解析；non-player 未解 |
| `pl_hist_dt.dat`、`non_pl_hist_dt.dat` | `tadc` v3，偏移 8 起多个串联 Zstd 帧 | 全流可解压；记录语义未解 |
| `pl_hist_id.dat`、`non_pl_hist_id.dat` | `tad.` v1，偏移 8 起原始 u32 对 | player 偏移对已验证 |
| `summary.dat` | `tad.` v3569；无内嵌 FMF/Zstd | 编辑器数据库摘要；布局已解（第 7 节） |

- `client_db.dat`：偏移 8 为 `02 01 "fmf." 08 00 00`（资源 FMF，结构同 [AFE_FORMAT.md](AFE_FORMAT.md) 第 5 节的目录；区别是成员不加密）；目录后接 Zstd 目录帧。31 项表文件均通过边界校验。
- 表项（如 `table_21.dat`）解压后又是一个 `tad.` v3569 头 + 记录计数。

## 3. 固定步长表与 DBID（duni）对齐

### 3.1 `table_21`：stadium

记录尺寸由 payload 全长与 count 校验（本地库）：

```text
client: 14 + 48,413 × 38  + 8 = 1,839,716 字节
server: 14 + 48,413 × 181 + 8 = 8,762,775 字节
```

- 表 payload = 14 字节头 + `count × row_size` + 8 字节尾。
- client 行内：`rdui`（u32）位于 row+25；`duni`（u64）位于 row+29；坐标候选 float32 位于 row+17/+21（纬度/经度）。
- server 行内：`rdui` 位于 row+168；`duni` 位于 row+172。**server 每行末 38 字节与对应 client 行逐字节相同**（server 前 143 字节容纳 server-only 字段）。
- 全表一致性：48,413/48,413 行 `rdui == row_index`；全部 `duni` 的两个 u32 半部相等且全表唯一。

**DBID/duni 关系**（跨表通用）：

- 64-bit `duni` 的高/低两个 u32 相等：`duni = (dbid << 32) | dbid`。
- 已知 32 位 DBID 时可按该公式展开为重复-u32 候选，在已验证固定行偏移处精确命中行。
- 注意：ID 可能是表局部的；同一个 duni 可出现在其他表的引用位置。只有命中"已验证固定行 duni 偏移"时才能返回 `record_index`，裸命中只标为未验证。

### 3.2 `Ssds` 槽位布局（stadium 看台数组）

`stadium` 实体的 `Ssds` 子字段为 `indx, exis, capc, cond, sage, iuse, tclo, seat, roof, rofs, tunn, reno`。server `table_21` 行内 row+64..row+127 有 8 个连续 8 字节槽位（`indx=0..7` 按槽序给出）。通过静态分析确认每槽布局：

```text
capc: 有符号 i32 @ 槽+0    （容量）
sage: 有符号 i16 @ 槽+4
cond: 有符号 i8  @ 槽+6
flags: u8       @ 槽+7
  bit0 = exis（看台存在）
  bit1 = seat（坐席）
  bit2 = iuse（使用中；反相读取）
  bit3 = tunn
  bit4 = roof
  bit5 = rofs
  bit6 = tclo
  bit7 = reno
```

位/偏移结论通过静态分析确认（对 4CC 逐字段访问例程的指令级证据），并与表数据交叉验证：未编辑球场的原始槽位均为 `capc=0, sage=0, cond=0, flags=0x14`（即 `exis=false, seat=false, iuse=false, tunn=1, tclo=1`）。

编辑器对既有空槽位的修改形状 = `lsop=1` 字段更新（`indx` 指明槽位、`exis/seat/capc` 等字段更新），**不是插入新条目**；官方档案使用同款形状。

### 3.3 `table_25`：competition

- client payload 严格满足 `14 + 7,047×127 + 8`；行步长 127 字节。
- 每行 row+118 的 u64 为重复-u32 `duni`；全部 7,047 行满足且唯一。
- 其余字段尚未逐一对齐到 schema（competition 表约 255 个 schema 字段）。

### 3.4 `table_10`：nation 候选

- client count=251；行变长，行边界未解。已观测到重复-u32 duni 模式命中，但**不把裸命中断言为行起始**。
- `database_table_type` 与 schema 实体的对应（经资源 schema 的 `cext` 属性反推）：`10`→nation、`21`→stadium、`25`→competition、`3`→club。

## 4. 名称索引：DBID → 本地化名称

### 4.1 `name_table_*`（生成名池，非 DBID 字典）

client/server 归档各含同一组 6 个资源：`name_table_{0,1,2}.dat` 与 `name_table_extra_{0,1,2}.dat`：

```text
name_table_i:
  tad. v3569 | u32 count | count × 12 字节 metadata 行
  metadata 行: u16 @+0 | u32 string_ordinal @+2 | u16 @+6/+8/+10（语义未定）

name_table_extra_i:
  tad. v3569 | u32 count | 重复 { u32 string_id, u32 utf8_byte_length, UTF-8 字节 }
```

- 三组均验证：metadata `u32@+2` == 同序 extra `string_id`；extra 全部 UTF-8 合法；payload 全量消费。
- **用途边界**：这是序号索引的生成名池（人名素材），不是 `(DBID, name)` 字典；extra 的 string 序号不能当实体 DBID。

### 4.2 实体名称实际来自 `lang_update_db`

| 实体 | 语言文件后缀 `{language}_{table}` | schema 主名称字段 |
|---|---:|---|
| stadium | 21 | `Snam` |
| club | 3 | `Cnam` |
| nation | 9 | `Nnam` |
| competition | 25 | `cnam` |

语言资源表共同结构：payload 为 `tad.` v3569，偏移 8 为记录数；行首为 `u32 DBID + u32 UTF-8 字节长度 + 主字符串`，之后可有其他字段/标记（未全部解析）。按对应基础表的 DBID 候选集过滤后，可按文件位置恢复严格递增 DBID 序列，序列长度与 header count 完全相等。

- 同一 DBID 在不同 language-id 文件有不同名称；这些是实体字段值（`is_language_field=true`），不是 translation_id。
- 默认语言策略：选语言 ID 7（若该 DBID 有英文值），否则首个可用 locale。
- `lang_update_db.dat` 是基础数据库的语言更新资源，**不属于编辑器数据 DBC 叠加输入**（见 [MULTI_FILE_SEMANTICS.md](MULTI_FILE_SEMANTICS.md)）。

## 5. 历史索引（`pl_hist_*`）

- `pl_hist_index.dat` 解压后：`u32 count` + count 对 `(sorted_id, row_index)`；第一列严格递增、第二列恰为 `0..count-1`（本地 count=515,581）。
- `pl_hist_id.dat`：`2×count` 个 u32，即 count 对 `(start, end)` 字节范围；全部满足 `start<=end`，且相邻范围间距恒为 44 字节。
- `pl_hist_dt.dat`：多个串联 Zstd 帧；解压总长恰等于最后一个 indexed end + 44 字节（对齐）。range 内 history record 的字段语义未解。
- non-player 三个文件对应/跳转规则尚未恢复（index 存在重复键与 `0xffffffff` 哨兵）。

## 6. 查找器语义（建议的工具行为）

- `lookup(duni)`：64-bit 输入按小端 duni 原样搜索；32-bit 输入按 `(dbid<<32)|dbid` 扩展候选。
- 只在命中**已验证固定行 duni 偏移**（table_21/25）时返回 `record_index`；其他裸命中标注"边界未验证"。
- 名称查询：先查 `lang_update_db/{lang}_{table}.dat` 的 DBID 键；查无则如实返回 null，不猜测名称。
- 固定步长 row 本身不含字符串；名称与行数据是分离的资源。

## 7. `summary.dat`：编辑器数据库摘要

通过静态分析确认其身份：由赛前编辑器写出的 database summary（`tad.` v3569 外壳，文件名由 `"summary"` + `".dat"` 现场拼接，tag 为 `NULL`；因此安装目录中搜不到连续文件名字面量）。字节记账精确覆盖全文件（本地 1,648,018 字节）：

```text
0x000000  8B    tad. 头：03 | 01 | 'tad.' | u16 3569
0x000008  36B   id 向量段：{u32 count=7}{u32 ×7 = 1..7}
0x00002C  …     block2（未解）：u32 ×5 + 13 字节碎片（碎片内含记录流首个 base 序号）
0x000049  …     记录流：54,086 条，分隔符 = ff ff ff ff(-1) + 类型字节 03
末段      …     收尾段：40B head + {u32 count}{升序 id 数组}×2
                + 63 ×(u32 0..64, float32) 对 + u32 -1 终止符
```

- 记录流两类记录：
  - **标准记录**（53,742 条，17 字节）：`[u32 id][13B payload]`；payload 字节域的值域高度结构化（b0∈{1,2,3}、b1∈{4..7}、三个 u16 共享同一值池等）；id 列全流近似递增。
  - **扩展记录**（≥117 条）：payload12 + 8×00 + `u32 count` + `u32 base`（全流严格递增的全局序号）+ `count × 8B (A,B) 对`；B 列严格递增；数组后可紧跟一条链式子记录。
- **已证伪的假设**：不是表行数汇总（与 31 项表行数全部对不上）；不是 schema 罗塞塔（无任何按表组织的步长/偏移信息）；与存档侧同名 `summary` 文件不同族（存档侧是 `tad.` v22 文本型）。
- 字段级语义（payload 字节域、扩展记录 count 规则、A/B 列实体、收尾段角色）未解——布局与身份已解。

## 8. 未解之处

1. `.dat` 主数据库表的通用行反序列化（仅 table_21/25 固定步长已解）。
2. `table_10` 变长行；table_10/25 全部行字节到 schema 字段的映射。
3. `name_table_*` 剩余 metadata 列语义；server-only 其他表的外键/名称引用。
4. non-player 历史三件套关系；`summary.dat` 记录字段语义。
5. 人物库（`people_db.dat` 等）内容结构。
