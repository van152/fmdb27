# T17：FM27 2700_fm 数据库记录级静态解析

## 范围与方法

- 只读来源：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\database\db\2700\2700_fm`；分析脚本只在仓库内写入交付物。
- 外层逐文件解析 `.dat` 容器；FMF 的 TOC/目录树、成员偏移及每个成员的 Zstd 解压长度均做校验。TADC seek table 做完整结构检查，并校验首尾帧。
- 记录级字段仅在字节证据能验证时命名；其余保留为原始 u32/hex，不猜测字段语义。置信度：高=跨记录不变量完整；中高=样例跨文件 UID 一致；未解=只确定边界/字节值。

## 外层文件与容器偏移

| 文件 | 磁盘字节 | 容器 | 壳/帧起始 | 子成员/帧数 | 解压字节 |
|---|---:|---|---:|---:|---:|
| `basic_people_db.dat` | 12,541,437 | single-Zstd | 12 | 单Zstd帧 | 58,444,216 |
| `client_db.dat` | 15,995,917 | FMF-v8 | 12 | FMF成员 31 | 62,993,055 |
| `lang_db.dat` | 90,962,133 | FMF-v8 | 12 | FMF成员 400 | 332,581,045 |
| `lang_db_general.dat` | 268,919 | FMF-v8 | 12 | FMF成员 400 | 887,407 |
| `non_pl_hist_dt.dat` | 31,398,008 | TADC-seekable-Zstd | 8 | TADC帧 20667 | 84,649,080 |
| `non_pl_hist_id.dat` | 1,870,301 | TADC-seekable-Zstd | 8 | TADC帧 1444 | 5,912,960 |
| `non_pl_hist_index.dat` | 4,173,352 | single-Zstd | 12 | 单Zstd帧 | 5,973,132 |
| `people_db.dat` | 76,492,617 | single-Zstd | 12 | 单Zstd帧 | 445,113,621 |
| `pl_hist_dt.dat` | 74,658,725 | TADC-seekable-Zstd | 8 | TADC帧 61434 | 251,631,556 |
| `pl_hist_id.dat` | 2,573,767 | TADC-seekable-Zstd | 8 | TADC帧 1262 | 5,168,288 |
| `pl_hist_index.dat` | 3,840,647 | single-Zstd | 12 | 单Zstd帧 | 5,168,292 |
| `server_db.dat` | 68,764,863 | FMF-v8 | 12 | FMF成员 77 | 285,320,114 |
| `summary.dat` | 5,717,172 | SUMMARY-delimited | 12 | SUMMARY分隔符 314 | — |

FMF 主头 9 字节签名后有两个 little-endian u64 相对值；`base=FMF起点+9+base_rel`、`TOC=FMF起点+9+data_rel`。每个成员目录项给出精确的 `offset/packed_size/size`，并在 JSON 中附有绝对文件 `[start,end)`。四个 FMF 文件共 908 个成员全部解压并逐项校验；其中 `server_db.dat`、`client_db.dat`、`lang_db.dat` 分别为 77、31、400 个，`lang_db_general.dat` 为 400 个；各成员数据连续铺至次级 FMF/TOC。

## 记录级布局与交叉验证

### 1. `lang_db` 名称表与 UID

所有目标子表内层头为 12 字节：`03 01 74 61 64 2e`、u16 原始版本字、u32 声明行数；第一个候选名称记录观察到 `[u32 key][u32 UTF-8字节长度][UTF-8名称]`。表号和语言号保持为路径标识，避免猜语言代码语义。
- `lang_db/8_3.dat`：内层声明 `100,432` 行；候选 `178,190` 个；按经验证的 key 顺序选出 `100,429` 行；未解析 `3` 行。
- `lang_db/8_9.dat`：内层声明 `251` 行；候选 `502` 个；按经验证的 key 顺序选出 `251` 行；未解析 `0` 行。
- `lang_db/8_21.dat`：内层声明 `52,406` 行；候选 `52,640` 个；按经验证的 key 顺序选出 `52,406` 行；未解析 `0` 行。
- `lang_db/8_25.dat`：内层声明 `8,084` 行；候选 `8,084` 个；按经验证的 key 顺序选出 `8,084` 行；未解析 `0` 行。
- 表 3 的严格递增候选序列覆盖 100,429/100,432 行，尚有 3 行未建立名称候选，不把这个缺口伪装成完整解析。表 9 的名称候选为 2×声明行数，按重复字段形态选择每隔一个的主记录；此规则由记录数和 UID 单调性验证。

### 2. Club / Competition / Stadium / Nation

- `client_db/table_3.dat` 声明 100,432 行。对语言表中的俱乐部 UID，逐个在同一客户端子表验证：名称 UTF-8 字节后 160 字节内出现相邻的两个相同 little-endian u32 UID。样例包括 Liverpool (UID 676)、Manchester City (679)、Manchester United (680)。server `table_3` 也含同名文本，但其 UID 字段偏移尚未证实。
- `table_21`（球场）声明 52,406 行。`server_db` 记录步长 181、ordinal 字段相对偏移 170；`client_db` 步长 38、ordinal 偏移 27。对全部行，字段值逐条精确等于 `0..52405`。因此语言表 UID→语言行序号→两边表 ordinal 的关联可全量复核。样例 UID 676=`Anfield`、UID 680=`Old Trafford`。
- `client_db/table_25`（赛事/联赛名称对应表）声明 8,084 行；步长 127、ordinal 字段相对偏移 116，全部 8,084 行逐条等于 `0..8083`。样例 UID 11=`Premier League`、UID 1,301,394=`UEFA Champions League`。server table_25 行宽未定，未编造其记录布局。
- `lang_db/8_9.dat` 提供 251 个主名称；server/client table_9 均声明 502 行。样例 England UID 765 与 United Kingdom UID 219003 均在 client table_9 出现唯一的重复 u32 UID 对。因表行数为语言名表的 2 倍，表 9 的一对一记录边界尚未证实。

#### 已验证可读样本

| 类型 | UID | 名称 | 跨文件字节证据 |
|---|---:|---|---|
| 俱乐部 | 600 | AFC Bournemouth | `client_db/table_3.dat` 名称偏移 30847；UID×2 偏移 30884 |
| 俱乐部 | 602 | Arsenal | `client_db/table_3.dat` 名称偏移 30993；UID×2 偏移 31018 |
| 俱乐部 | 630 | Chelsea | `client_db/table_3.dat` 名称偏移 33013；UID×2 偏移 33038 |
| 俱乐部 | 676 | Liverpool | `client_db/table_3.dat` 名称偏移 36242；UID×2 偏移 36271 |
| 俱乐部 | 679 | Manchester City | `client_db/table_3.dat` 名称偏移 36454；UID×2 偏移 36488 |
| 俱乐部 | 680 | Manchester United | `client_db/table_3.dat` 名称偏移 36527；UID×2 偏移 36562 |
| 俱乐部 | 728 | Tottenham Hotspur | `client_db/table_3.dat` 名称偏移 40009；UID×2 偏移 40042 |
| 赛事 | 11 | Premier League | 客户端 ordinal 7 @ payload+1017 |
| 赛事 | 1301394 | UEFA Champions League | 客户端 ordinal 637 @ payload+81027 |
| 球场 | 676 | Anfield | server ordinal @+12309；client ordinal @+2585 |
| 球场 | 680 | Old Trafford | server ordinal @+13033；client ordinal @+2737 |
| 国家/地区 | 765 | England | client `table_9` 重复 UID 对 @payload+18494 |
| 国家/地区 | 219003 | United Kingdom | client `table_9` 重复 UID 对 @payload+27881 |

### 3. People 与 basic_people

`people_db.dat` 的解压前缀从 2 个零字节开始。首条特殊记录（payload 偏移 2）满足：person-key `701095`、name-key `700659`、marker u32=5、零分隔字节、长度前缀 UTF-8 名称 `Jakub Błaszczykowski`、8 个零字节及重复 name-key trailer。`basic_people_db.dat` 解压 payload 偏移 0 的首 u32 同为 `701095`，形成实际跨文件 UID join。后续前缀记录按 `33+name_len` 走读且重复 key trailer 匹配。
- `basic_people_db` 属性块只以原始 hex 保存。当前没有对出生日期、国籍、性别或属性字节赋予字段含义，因此不报告男女分布或 DOB 统计，避免将猜测写成事实。

### 4. 历史履历区

`pl_hist_id.dat` 解压后有 1,292,072 个 u32 偏移（646,036 对），全局非递减且全体值对 44 取模为 0；`pl_hist_dt.dat` seek table 有 61,434 帧。偏移 0 处 44 字节记录原样输出于 samples JSON。
`non_pl_hist_id.dat` 有 1,478,240 个 u32 偏移，全体值对 24 取模为 0；`non_pl_hist_dt.dat` 首帧包含按 24 字节对齐的履历单元。履历字段语义和 offset→person 的最终主键映射仍标为未解；JSON 保存首部偏移对与记录 hex。

## 限制与置信度

1. 高置信：所有外层 `.dat` 容器、FMF 目录成员边界/解压尺寸、TADC seek-table 帧边界；球场与赛事客户端步长/ordinal 不变量；俱乐部样例 UID×2 字节 join；人员首条 UID 与 basic_people 首 u32 join。
2. 中高置信：语言记录的 key+长度+UTF-8 名称行起点；表 3 有 3 个未命名记录，表 9 有 2:1 行数差异。
3. 未解：table_3/table_9/table_25 server 完整变长行边界；basic_people 属性字段 DOB/国籍/性别；历史明细字段语义及历史索引到 person UID 的全量映射。报告不对这些作语义断言。
4. 所有 byte offsets 在文件内按绝对偏移标注，或明确标为 FMF 成员解压 payload 相对偏移；不会把解压后的偏移冒充磁盘偏移。

## 机器可复核

- 结构规格：`db2700_schema_spec.json`（包括每个 FMF 子成员的精确偏移与尺寸）。
- 样本与跨文件连接：`db2700_decoded_samples.json`。
- 自检：`py -V:3.12 -B scripts/t17_verify.py --selftest`。
