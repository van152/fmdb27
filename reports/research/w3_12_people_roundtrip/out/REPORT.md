# W3-12 people_db / basic_people_db 位级无损重编码与实改回写报告

## Stage 1 — 全量位级无损重编码

| 项目 | people_db.dat | basic_people_db.dat |
|---|---:|---:|
| 解压 payload | 445,113,621 B | 58,444,216 B |
| 行数 | 701,095 | 701,095 |
| 原始 SHA-256 | `a49dc1f2a17a2c561b360bd968726c59384de3f3db143d625b0b63ae9ddb8fac` | `67595fb9c254cb75aa50d9ca72929a64129613ddbd87fcaea7e4c8fb4c04c13c` |
| 重编码 SHA-256 | `a49dc1f2a17a2c561b360bd968726c59384de3f3db143d625b0b63ae9ddb8fac` | `67595fb9c254cb75aa50d9ca72929a64129613ddbd87fcaea7e4c8fb4c04c13c` |
| 逐字节 diff | 0 | 0 |
| 容器头 | `03017461642ea00fa90e0900` | `03017461642ea00fa90e0900` |
| 原 Zstd 帧头 | `28b52ffd0460fcf5` | `28b52ffd046044f9` |
| 重建帧头 | `28b52ffd0460d402` | `28b52ffd0460b44a` |
| 原档案体积 | 76,492,617 B | 12,541,437 B |
| 重打包体积 | 92,651,644 B | 15,211,465 B |
| payload_byte_exact | True | True |
| container_byte_exact | False | False |

逐行解码使用已验收 `ext1_people_pure_py.decode_row`；`RecordingWire` 记录每个原语字段实际消耗的 wire 字节并顺序重放，不跳过任何分支。重新解压 `.dat` 容器后 SHA-256 与原始 payload 完全一致。Zstd 压缩参数（level=3, window_log=22, checksum=true, content_size=false）可完整回读，但未复现原盘的压缩字节流，因此诚实记录 `container_byte_exact=False`、`payload_byte_exact=True`。

类型分布：`people_db` = {1: 171034, 2: 517459, 3: 4041, 4: 6917, 5: 1644}；`basic_people_db` = {1: 171034, 2: 517459, 3: 4041, 4: 6917, 5: 1644}。

## Stage 2 — 三名真实人物实改

| 人物 | 类型 | 字段 | 修改前 | 修改后 | wire 绝对偏移 |
|---|---:|---|---:|---:|---:|
| Kylian Mbappé | 2 | PDfn | 18 | 20 | 255270543 |
| Kylian Mbappé | 2 | PDpc | 15 | 17 | 255270579 |
| Kylian Mbappé | 2 | CA | 192 | 195 | 255270503 |
| Kylian Mbappé | 2 | PA | 197 | 199 | 255270505 |
| Kylian Mbappé | 2 | current_ability | 192 | 195 | 21723303 |
| Kylian Mbappé | 2 | potential_ability | 197 | 199 | 21723305 |
| Aitana Bonmatí | 2 | PDfn | 18 | 19 | 105444882 |
| Aitana Bonmatí | 2 | PDsm | 16 | 17 | 105444917 |
| Aitana Bonmatí | 2 | CA | 190 | 191 | 105444842 |
| Aitana Bonmatí | 2 | PA | 192 | 193 | 105444844 |
| Aitana Bonmatí | 2 | current_ability | 190 | 191 | 31019553 |
| Aitana Bonmatí | 2 | potential_ability | 192 | 193 | 31019555 |
| Alex Ferguson | 1 | NDca | 17 | 18 | 125625537 |
| Alex Ferguson | 1 | NDtk | 13 | 14 | 125625536 |

补丁人选自 `attributes_validation.json` 中 EXT-1 L3 已验证的真实卡片：顶级球员、女足球员、主教练各一名。`PDxx` / `NDxx` 的 wire 偏移直接来自 `reports/ext1_people_l3_schema.json` 的 GET/SET 双证据；非球员 `NDxx` 使用 slot[17] 原生读块起点 `22 + 7*n + object_offset - 8`。

## 双路独立回读

- 路径 1（纯 Python）：patched `people_db` 全量 701,095 行、diff=0，变更字节 10 个，全部落在 3 个目标行的预期字段；patched `basic_people_db` 全量 701,095 行、diff=0，变更字节 4 个，其余 701,092 行逐字节一致。
- 路径 2（Unicorn L3）：`editor.exe` 工厂 VA 0x140c09f10，vtable slot[17]；未启动任何进程。

| 人物 | 类型 | slot[17] VA | 消费字节 | RIP | 结果 |
|---|---:|---|---:|---|---|
| Kylian Mbappé | 2 | 0x140d527e0 | 1474/1474 | 0x220000000 | PASS |
| Aitana Bonmatí | 2 | 0x140d527e0 | 842/842 | 0x220000000 | PASS |
| Alex Ferguson | 1 | 0x140cb0e50 | 997/997 | 0x220000000 | PASS |

## 资源与证据

- 总耗时 116.1 s；峰值 RSS 1102.7 MB。逐行 recorder 仅保留当前行的字段块，未把 701,095 个大 dict 一次装入内存。
- 证据级别：L1 全量字节闭合/SHA/diff；L2 basic-person 身份交叉核验；L3 真实机器码 Unicorn slot[17]；**L4=0**（未启动 editor.exe / fm.exe，未伪称真机加载）。
