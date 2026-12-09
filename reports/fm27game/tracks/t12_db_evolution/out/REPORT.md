# T12：FM23–FM27 数据库二进制演化谱系

## 范围、约束与证据口径

- 只读数据源：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\database\db`；覆盖目录版本 `2300, 2330, 2340, 2400, 2430, 2600, 2620, 2700`，每代扫描其 `{version}_fm` 目录下全部顶层 `.dat`。
- 仅用本机 Python 标准库与已安装 `zstandard`，没有网络请求；游戏安装目录未写入。产物位于仓库 `tracks/t12_db_evolution/out/`。
- JSON 对每个文件保存磁盘大小、前 128 字节、偏移 6 的原始 u16、容器类别/边界；FMF 每个子成员均校验压缩解码长度并提取字面内层头。TADC 的全部 seek-table 大小用于总量统计，首尾及周期抽样帧验证长度和校验和。
- 偏移 6 的 u16 一律称为原始构建字，不将其臆称为格式版本。`inner_header` 偏移 8 的 u32 保留为声明值；精确整除得出的宽度标为候选，不据此虚构字段语义。
- `people_db.dat` 的计数只覆盖解压开头最多 4,000,000 字节中可完整验证的标记记录，不等于全库人员总数；二进制自身没有在此分析中证明球员性别或字段含义，故不声称“男女合库”或新增字段语义。

## 八代资产总览

| 版本 | `.dat` 文件数 | 磁盘总字节 | 可计量未压缩字节* | 文件清单 |
|---|---:|---:|---:|---|
| `2300` | 4 | 168,381,855 | 718,219,696 | `basic_people_db.dat`, `client_db.dat`, `lang_db.dat`, `people_db.dat` |
| `2330` | 4 | 100,241,521 | 491,374,667 | `basic_people_db.dat`, `client_db.dat`, `lang_update_db.dat`, `people_db.dat` |
| `2340` | 4 | 97,256,048 | 481,611,592 | `basic_people_db.dat`, `client_db.dat`, `lang_update_db.dat`, `people_db.dat` |
| `2400` | 10 | 264,434,739 | 1,046,081,175 | `basic_people_db.dat`, `client_db.dat`, `lang_db.dat`, `non_pl_hist_dt.dat`, `non_pl_hist_id.dat`, `non_pl_hist_index.dat`, `people_db.dat`, `pl_hist_dt.dat`, `pl_hist_id.dat`, `pl_hist_index.dat` |
| `2430` | 10 | 197,804,886 | 809,481,410 | `basic_people_db.dat`, `client_db.dat`, `lang_update_db.dat`, `non_pl_hist_dt.dat`, `non_pl_hist_id.dat`, `non_pl_hist_index.dat`, `people_db.dat`, `pl_hist_dt.dat`, `pl_hist_id.dat`, `pl_hist_index.dat` |
| `2600` | 10 | 306,057,867 | 1,207,143,698 | `basic_people_db.dat`, `client_db.dat`, `lang_db.dat`, `non_pl_hist_dt.dat`, `non_pl_hist_id.dat`, `non_pl_hist_index.dat`, `people_db.dat`, `pl_hist_dt.dat`, `pl_hist_id.dat`, `pl_hist_index.dat` |
| `2620` | 10 | 361,693,640 | 1,432,187,721 | `basic_people_db.dat`, `client_db.dat`, `lang_update_db.dat`, `non_pl_hist_dt.dat`, `non_pl_hist_id.dat`, `non_pl_hist_index.dat`, `people_db.dat`, `pl_hist_dt.dat`, `pl_hist_id.dat`, `pl_hist_index.dat` |
| `2700` | 13 | 389,257,858 | 1,549,559,926 | `basic_people_db.dat`, `client_db.dat`, `lang_db.dat`, `lang_db_general.dat`, `non_pl_hist_dt.dat`, `non_pl_hist_id.dat`, `non_pl_hist_index.dat`, `people_db.dat`, `pl_hist_dt.dat`, `pl_hist_id.dat`, `pl_hist_index.dat`, `server_db.dat`, `summary.dat` |

`*` 未压缩字节为各 FMF 子成员之和、Zstd/TADC 解压长度（TADC 按完整 seek table 的 dsize 求和）及原始容器负载长度之和；不代表语义记录数。每代每个文件的精确值、family、shell 长度、u16 构建字及 128 字节头部均在 `db_versions_matrix.json`。

### 文件级头部 / 容器清单

| 版本 | 文件 | 磁盘字节 | family | shell / 起点 | u16@6 | payload 字节 | FMF 成员 / TADC 帧 |
|---|---|---:|---|---:|---:|---:|---:|
| `2300` | `basic_people_db.dat` | 12,073,096 | ZSTD1 | 12 | `0x0db2` | 50,750,476 | — |
| `2300` | `client_db.dat` | 12,555,117 | FMF | 8 | `0x0db2` | 48,888,390 | FMF 30 |
| `2300` | `lang_db.dat` | 71,710,764 | FMF | 8 | `0x0db2` | 241,738,996 | FMF 352 |
| `2300` | `people_db.dat` | 72,042,878 | ZSTD1 | 12 | `0x0db2` | 376,841,834 | — |
| `2330` | `basic_people_db.dat` | 12,162,406 | ZSTD1 | 12 | `0x0db5` | 51,261,008 | — |
| `2330` | `client_db.dat` | 12,420,590 | FMF | 8 | `0x0db5` | 49,124,984 | FMF 30 |
| `2330` | `lang_update_db.dat` | 3,527,318 | FMF | 8 | `0x0db5` | 11,312,472 | FMF 352 |
| `2330` | `people_db.dat` | 72,131,207 | ZSTD1 | 12 | `0x0db5` | 379,676,203 | — |
| `2340` | `basic_people_db.dat` | 12,149,247 | ZSTD1 | 12 | `0x0db5` | 51,177,794 | — |
| `2340` | `client_db.dat` | 12,447,280 | FMF | 8 | `0x0db5` | 49,180,396 | FMF 30 |
| `2340` | `lang_update_db.dat` | 545,848 | FMF | 8 | `0x0db5` | 2,176,214 | FMF 352 |
| `2340` | `people_db.dat` | 72,113,673 | ZSTD1 | 12 | `0x0db5` | 379,077,188 | — |
| `2400` | `basic_people_db.dat` | 12,807,788 | ZSTD1 | 8 | `0x0def` | 53,608,060 | — |
| `2400` | `client_db.dat` | 12,959,864 | FMF | 8 | `0x0def` | 50,937,921 | FMF 31 |
| `2400` | `lang_db.dat` | 71,427,348 | FMF | 8 | `0x0def` | 254,793,097 | FMF 352 |
| `2400` | `non_pl_hist_dt.dat` | 26,911,197 | TADC | 8 | `0x0003` | 75,627,504 | TADC 18464 |
| `2400` | `non_pl_hist_id.dat` | 5,926,312 | TAD | 8 | `0x0001` | 5,926,304 | — |
| `2400` | `non_pl_hist_index.dat` | 4,125,098 | ZSTD1 | 8 | `0x0def` | 5,991,172 | — |
| `2400` | `people_db.dat` | 67,486,128 | ZSTD1 | 8 | `0x0def` | 395,696,497 | — |
| `2400` | `pl_hist_dt.dat` | 55,626,437 | TADC | 8 | `0x0003` | 195,303,240 | TADC 47682 |
| `2400` | `pl_hist_id.dat` | 4,098,696 | TAD | 8 | `0x0001` | 4,098,688 | — |
| `2400` | `pl_hist_index.dat` | 3,065,871 | ZSTD1 | 8 | `0x0def` | 4,098,692 | — |
| `2430` | `basic_people_db.dat` | 12,934,775 | ZSTD1 | 8 | `0x0df1` | 54,060,043 | — |
| `2430` | `client_db.dat` | 13,113,803 | FMF | 8 | `0x0df1` | 51,533,322 | FMF 31 |
| `2430` | `lang_update_db.dat` | 2,317,274 | FMF | 8 | `0x0df1` | 7,390,959 | FMF 352 |
| `2430` | `non_pl_hist_dt.dat` | 27,607,915 | TADC | 8 | `0x0003` | 77,098,632 | TADC 18823 |
| `2430` | `non_pl_hist_id.dat` | 5,972,352 | TAD | 8 | `0x0001` | 5,972,344 | — |
| `2430` | `non_pl_hist_index.dat` | 4,153,253 | ZSTD1 | 8 | `0x0df1` | 6,037,508 | — |
| `2430` | `people_db.dat` | 67,502,767 | ZSTD1 | 8 | `0x0df1` | 400,443,970 | — |
| `2430` | `pl_hist_dt.dat` | 56,996,116 | TADC | 8 | `0x0003` | 198,695,332 | TADC 48510 |
| `2430` | `pl_hist_id.dat` | 4,124,656 | TAD | 8 | `0x0001` | 4,124,648 | — |
| `2430` | `pl_hist_index.dat` | 3,081,975 | ZSTD1 | 8 | `0x0df1` | 4,124,652 | — |
| `2600` | `basic_people_db.dat` | 12,457,646 | ZSTD1 | 12 | `0x0fa0` | 59,560,488 | — |
| `2600` | `client_db.dat` | 15,029,452 | FMF | 12 | `0x0fa0` | 59,209,125 | FMF 31 |
| `2600` | `lang_db.dat` | 88,114,044 | FMF | 12 | `0x0fa0` | 313,598,576 | FMF 400 |
| `2600` | `non_pl_hist_dt.dat` | 31,329,105 | TADC | 8 | `0x0003` | 86,049,096 | TADC 21009 |
| `2600` | `non_pl_hist_id.dat` | 6,956,664 | TAD | 8 | `0x0001` | 6,956,656 | — |
| `2600` | `non_pl_hist_index.dat` | 4,748,370 | ZSTD1 | 12 | `0x0fa0` | 7,018,900 | — |
| `2600` | `people_db.dat` | 75,625,377 | ZSTD1 | 12 | `0x0fa0` | 446,746,477 | — |
| `2600` | `pl_hist_dt.dat` | 63,922,698 | TADC | 8 | `0x0003` | 218,984,392 | TADC 53463 |
| `2600` | `pl_hist_id.dat` | 4,510,000 | TAD | 8 | `0x0001` | 4,509,992 | — |
| `2600` | `pl_hist_index.dat` | 3,364,511 | ZSTD1 | 12 | `0x0fa0` | 4,509,996 | — |
| `2620` | `basic_people_db.dat` | 12,794,636 | ZSTD1 | 12 | `0x0fa0` | 60,147,370 | — |
| `2620` | `client_db.dat` | 15,159,002 | FMF | 12 | `0x0fa0` | 59,613,224 | FMF 31 |
| `2620` | `lang_update_db.dat` | 88,503,840 | FMF | 12 | `0x0fa0` | 315,003,584 | FMF 400 |
| `2620` | `non_pl_hist_dt.dat` | 40,057,458 | TADC | 8 | `0x0003` | 127,927,152 | TADC 31233 |
| `2620` | `non_pl_hist_id.dat` | 3,874,482 | TADC | 8 | `0x0001` | 20,617,640 | TADC 5034 |
| `2620` | `non_pl_hist_index.dat` | 11,561,865 | ZSTD1 | 12 | `0x0fa0` | 20,679,292 | — |
| `2620` | `people_db.dat` | 76,553,773 | ZSTD1 | 12 | `0x0fa0` | 451,072,539 | — |
| `2620` | `pl_hist_dt.dat` | 102,930,646 | TADC | 8 | `0x0003` | 360,422,788 | TADC 87994 |
| `2620` | `pl_hist_id.dat` | 3,995,237 | TADC | 8 | `0x0001` | 8,352,064 | TADC 2040 |
| `2620` | `pl_hist_index.dat` | 6,262,701 | ZSTD1 | 12 | `0x0fa0` | 8,352,068 | — |
| `2700` | `basic_people_db.dat` | 12,541,437 | ZSTD1 | 12 | `0x0fa0` | 58,444,216 | — |
| `2700` | `client_db.dat` | 15,995,917 | FMF | 12 | `0x0fa0` | 62,993,055 | FMF 31 |
| `2700` | `lang_db.dat` | 90,962,133 | FMF | 12 | `0x0fa0` | 332,581,045 | FMF 400 |
| `2700` | `lang_db_general.dat` | 268,919 | FMF | 12 | `0x0fa0` | 887,407 | FMF 400 |
| `2700` | `non_pl_hist_dt.dat` | 31,398,008 | TADC | 8 | `0x0003` | 84,649,080 | TADC 20667 |
| `2700` | `non_pl_hist_id.dat` | 1,870,301 | TADC | 8 | `0x0001` | 5,912,960 | TADC 1444 |
| `2700` | `non_pl_hist_index.dat` | 4,173,352 | ZSTD1 | 12 | `0x0fa0` | 5,973,132 | — |
| `2700` | `people_db.dat` | 76,492,617 | ZSTD1 | 12 | `0x0fa0` | 445,113,621 | — |
| `2700` | `pl_hist_dt.dat` | 74,658,725 | TADC | 8 | `0x0003` | 251,631,556 | TADC 61434 |
| `2700` | `pl_hist_id.dat` | 2,573,767 | TADC | 8 | `0x0001` | 5,168,288 | TADC 1262 |
| `2700` | `pl_hist_index.dat` | 3,840,647 | ZSTD1 | 12 | `0x0fa0` | 5,168,292 | — |
| `2700` | `server_db.dat` | 68,764,863 | FMF | 12 | `0x0fa0` | 285,320,114 | FMF 77 |
| `2700` | `summary.dat` | 5,717,172 | SUMMARY | 12 | `0x0003` | 5,717,160 | — |

## 相邻版本资产与头部演化

| 转换 | 新增文件 | 移除文件 | 共有文件 | 总磁盘净变化（字节） | 内层声明计数变化 | 精确步长候选变化 |
|---|---|---|---:|---:|---:|---:|
| `2300→2330` | lang_update_db.dat | lang_db.dat | 3 | -68,140,334 | 17 | 0 |
| `2330→2340` | — | — | 4 | -2,985,473 | 286 | 84 |
| `2340→2400` | lang_db.dat, non_pl_hist_dt.dat, non_pl_hist_id.dat, non_pl_hist_index.dat, pl_hist_dt.dat, pl_hist_id.dat, pl_hist_index.dat | lang_update_db.dat | 3 | +167,178,691 | 23 | 0 |
| `2400→2430` | lang_update_db.dat | lang_db.dat | 9 | -66,629,853 | 16 | 0 |
| `2430→2600` | lang_db.dat | lang_update_db.dat | 9 | +108,252,981 | 24 | 0 |
| `2600→2620` | lang_update_db.dat | lang_db.dat | 9 | +55,635,773 | 19 | 0 |
| `2620→2700` | lang_db.dat, lang_db_general.dat, server_db.dat, summary.dat | lang_update_db.dat | 9 | +27,564,218 | 19 | 0 |

### 重点跳跃（FM24→FM26→FM27）

#### `2430 → 2600`

- 文件新增：lang_db.dat；移除：lang_update_db.dat。
- 共有文件 9 个；目录总磁盘字节变化 `+108,252,981`；可计量未压缩字节变化 `+397,662,288`。
- 重点文件（磁盘字节；括号内为扫描器可计量 payload 字节）：
  - `client_db.dat`：13,113,803 (51,533,322) → 15,029,452 (59,209,125) 字节。
  - `people_db.dat`：67,502,767 (400,443,970) → 75,625,377 (446,746,477) 字节。
  - `basic_people_db.dat`：12,934,775 (54,060,043) → 12,457,646 (59,560,488) 字节。
  - `pl_hist_dt.dat`：56,996,116 (198,695,332) → 63,922,698 (218,984,392) 字节。
  - `non_pl_hist_dt.dat`：27,607,915 (77,098,632) → 31,329,105 (86,049,096) 字节。
  - `pl_hist_id.dat`：4,124,656 (4,124,648) → 4,510,000 (4,509,992) 字节。
  - `non_pl_hist_id.dat`：5,972,352 (5,972,344) → 6,956,664 (6,956,656) 字节。
  - `lang_db.dat`：缺失 → 88,114,044 (313,598,576) 字节。
  - `lang_update_db.dat`：2,317,274 (7,390,959) → 缺失 字节。
- TADC 帧数变化：`{"non_pl_hist_dt.dat": [18823, 21009], "pl_hist_dt.dat": [48510, 53463]}`。
- 内层 u32 声明计数有变化的成员样例（全部成员见 JSON）：
  - `client_db.dat:client_db/name_table_0.dat`：245,981 → 292,394。
  - `client_db.dat:client_db/name_table_1.dat`：542,060 → 597,675。
  - `client_db.dat:client_db/name_table_2.dat`：85,668 → 93,130。
  - `client_db.dat:client_db/name_table_extra_0.dat`：245,981 → 292,394。
  - `client_db.dat:client_db/name_table_extra_1.dat`：542,060 → 597,675。
  - `client_db.dat:client_db/name_table_extra_2.dat`：85,668 → 93,130。
  - `client_db.dat:client_db/table_0.dat`：3,545 → 3,883。
  - `client_db.dat:client_db/table_18.dat`：1,567 → 1,687。

#### `2600 → 2620`

- 文件新增：lang_update_db.dat；移除：lang_db.dat。
- 共有文件 9 个；目录总磁盘字节变化 `+55,635,773`；可计量未压缩字节变化 `+225,044,023`。
- 重点文件（磁盘字节；括号内为扫描器可计量 payload 字节）：
  - `client_db.dat`：15,029,452 (59,209,125) → 15,159,002 (59,613,224) 字节。
  - `people_db.dat`：75,625,377 (446,746,477) → 76,553,773 (451,072,539) 字节。
  - `basic_people_db.dat`：12,457,646 (59,560,488) → 12,794,636 (60,147,370) 字节。
  - `pl_hist_dt.dat`：63,922,698 (218,984,392) → 102,930,646 (360,422,788) 字节。
  - `non_pl_hist_dt.dat`：31,329,105 (86,049,096) → 40,057,458 (127,927,152) 字节。
  - `pl_hist_id.dat`：4,510,000 (4,509,992) → 3,995,237 (8,352,064) 字节。
  - `non_pl_hist_id.dat`：6,956,664 (6,956,656) → 3,874,482 (20,617,640) 字节。
  - `lang_db.dat`：88,114,044 (313,598,576) → 缺失 字节。
  - `lang_update_db.dat`：缺失 → 88,503,840 (315,003,584) 字节。
- TADC 帧数变化：`{"non_pl_hist_dt.dat": [21009, 31233], "pl_hist_dt.dat": [53463, 87994]}`。
- 内层 u32 声明计数有变化的成员样例（全部成员见 JSON）：
  - `client_db.dat:client_db/name_table_0.dat`：292,394 → 294,103。
  - `client_db.dat:client_db/name_table_1.dat`：597,675 → 599,900。
  - `client_db.dat:client_db/name_table_2.dat`：93,130 → 94,088。
  - `client_db.dat:client_db/name_table_extra_0.dat`：292,394 → 294,103。
  - `client_db.dat:client_db/name_table_extra_1.dat`：597,675 → 599,900。
  - `client_db.dat:client_db/name_table_extra_2.dat`：93,130 → 94,088。
  - `client_db.dat:client_db/table_0.dat`：3,883 → 3,884。
  - `client_db.dat:client_db/table_18.dat`：1,687 → 1,683。

#### `2620 → 2700`

- 文件新增：lang_db.dat, lang_db_general.dat, server_db.dat, summary.dat；移除：lang_update_db.dat。
- 共有文件 9 个；目录总磁盘字节变化 `+27,564,218`；可计量未压缩字节变化 `+117,372,205`。
- 重点文件（磁盘字节；括号内为扫描器可计量 payload 字节）：
  - `server_db.dat`：缺失 → 68,764,863 (285,320,114) 字节。
  - `client_db.dat`：15,159,002 (59,613,224) → 15,995,917 (62,993,055) 字节。
  - `people_db.dat`：76,553,773 (451,072,539) → 76,492,617 (445,113,621) 字节。
  - `basic_people_db.dat`：12,794,636 (60,147,370) → 12,541,437 (58,444,216) 字节。
  - `pl_hist_dt.dat`：102,930,646 (360,422,788) → 74,658,725 (251,631,556) 字节。
  - `non_pl_hist_dt.dat`：40,057,458 (127,927,152) → 31,398,008 (84,649,080) 字节。
  - `pl_hist_id.dat`：3,995,237 (8,352,064) → 2,573,767 (5,168,288) 字节。
  - `non_pl_hist_id.dat`：3,874,482 (20,617,640) → 1,870,301 (5,912,960) 字节。
  - `lang_db.dat`：缺失 → 90,962,133 (332,581,045) 字节。
  - `lang_update_db.dat`：88,503,840 (315,003,584) → 缺失 字节。
- TADC 帧数变化：`{"non_pl_hist_dt.dat": [31233, 20667], "non_pl_hist_id.dat": [5034, 1444], "pl_hist_dt.dat": [87994, 61434], "pl_hist_id.dat": [2040, 1262]}`。
- 内层 u32 声明计数有变化的成员样例（全部成员见 JSON）：
  - `client_db.dat:client_db/name_table_0.dat`：294,103 → 321,665。
  - `client_db.dat:client_db/name_table_1.dat`：599,900 → 644,956。
  - `client_db.dat:client_db/name_table_2.dat`：94,088 → 96,549。
  - `client_db.dat:client_db/name_table_extra_0.dat`：294,103 → 321,665。
  - `client_db.dat:client_db/name_table_extra_1.dat`：599,900 → 644,956。
  - `client_db.dat:client_db/name_table_extra_2.dat`：94,088 → 96,549。
  - `client_db.dat:client_db/table_0.dat`：3,884 → 3,902。
  - `client_db.dat:client_db/table_18.dat`：1,683 → 1,681。

## 内层子表与记录宽度证据

- 每个 FMF 归档的路径、相对/绝对文件偏移、packed/unpacked 长度和内层头均列于矩阵 JSON。若成员以 `03 01 74 61 64 2e` 开始，读取其偏移 6 u16、偏移 8 u32 及负载长度；`exact_stride_candidate_bytes` 仅在 `(payload_bytes−12)` 可被声明计数整除时给出。跨版本中声明计数、payload 与候选宽度的变化全部列于 `schema_transitions.json`。
- 2700 的三个固定步长由本自检直接重解压并逐行校验，而非只做除法；各成员记录数组之后另有 10 字节尾随数据：

| 成员 | 声明行数 | 步长 | 尾随字节 | 行内 ordinal 偏移 | 验证 |
|---|---:|---:|---:|---:|---|
| `server_db.dat:server_db/table_21.dat` | 52,406 | 181 | 10 | 170 | 52,406/52,406 行值等于 0..N−1 |
| `client_db.dat:client_db/table_21.dat` | 52,406 | 38 | 10 | 27 | 52,406/52,406 行值等于 0..N−1 |
| `client_db.dat:client_db/table_25.dat` | 8,084 | 127 | 10 | 116 | 8,084/8,084 行值等于 0..N−1 |

这些仅验证 2700 对应子表；不能单凭宽度变化判定具体新增了哪些字段。历史版本的步长候选及其余未解表保持为结构证据，不赋语义。

## `people_db.dat` 有界前缀记录扫描

| 版本 | 解压前缀内完整记录数 | 检查字节 | 首标记偏移 | 首尾 trailer u32 | trailer/前置 u32 相等 | stride overhead 范围 |
|---|---:|---:|---:|---|---:|---:|
| `2300` | 1,126 | 52,592 / 131,072 | 8 | 617469 → 617286 | 1,126/1,126 | 33..33 |
| `2330` | 1,141 | 53,318 / 131,072 | 8 | 623126 → 623650 | 1,141/1,141 | 33..33 |
| `2340` | 1,145 | 53,505 / 131,072 | 8 | 622770 → 622919 | 1,145/1,145 | 33..33 |
| `2400` | 1,192 | 55,673 / 32,000,000 | 10 | 651924 → 651999 | 1,192/1,192 | 33..33 |
| `2430` | 1,193 | 55,740 / 32,000,000 | 10 | 657483 → 657970 | 1,193/1,193 | 33..33 |
| `2600` | 1,475 | 68,722 / 32,000,000 | 10 | 714853 → 715743 | 1,475/1,475 | 33..33 |
| `2620` | 1,482 | 69,081 / 32,000,000 | 10 | 722292 → 722054 | 1,482/1,482 | 33..33 |
| `2700` | 1,644 | 76,655 / 32,000,000 | 10 | 700659 → 700186 | 1,644/1,644 | 33..33 |

以上是头部样本的标记/长度/8 个零字节/trailer 结构验证，不是全量人员数，也不证明人员类别或性别。未能从这些头部数据严谨推出单条整个人员记录宽度，故没有把名字变长或 compressed file 增长误报为新增字段。

## 文件头十六进制与结构跃迁索引

`db_versions_matrix.json` 的每个文件对象均含 `header_prefix_hex`（实际首 `min(128, 文件大小)` 字节）、`magic_hex`、`shell_len`、`build_word`、FMF/TADC/Zstd 结构信息；`schema_transitions.json` 完整列出 7 组相邻比较、文件增删、磁盘/payload 差、FMF 子成员增删、内层声明计数、payload 长度及候选步长变化。

## 结论与限制

1. 8 个保留版本的文件数与文件名并不齐全；缺失项已作为真实资产差异保留，不按版本号推测补齐。
2. FMF 的目录成员偏移和解压大小由归档目录与逐成员解压相互校验；TADC 总未压缩长度取自完整 seek table，样本帧再逐一校验 frame 长度与存储 checksum。
3. `people_db.dat`、历史库等只报告可复核的字节数、帧数、声明计数及有限样本。数据库增长不能单独证明男女合库、记录数或新字段；此类语义在本报告中明确不作猜测。
4. 所有证据均为本机源二进制路径、偏移、计数或解码值；完整机器可复核数值见两个 JSON 与 `scripts/t12_verify.py`。
