# O1 FM27 全量数仓与球员属性：1 字节偏移纠错

## 纠错结论
用户指出的偏移问题成立，已修复 `scripts/o1_sqlite_warehouse.py` 的 player block 提取并重刷 SQLite 的 `player_attributes`。原实现误用 `body[29:98]`，导致位置块末字节混入属性首字节、最后 PDxx 被切掉。现在按原始 player row grammar 与原生 reader 证据使用 `body[30:99]`：位置 `body[30:45]`（15B），PDxx `body[45:99]`（54B）。

**原因定位：** `ext1_people_pure_py.py::x_player_body` 的前缀依次为 `take(10)+u8+take(5)+u16+u32+x_ref_fm27(8)`，总长 30 字节，之后才 `r.take(69)`。此外 Unicorn 原生 reader 实测 69B read 起点也是 body offset 30，reader caller VA `0x140D50E25`。上游 `ext1_people_attributes_l3.py::decode_person` 的 `body[29:98]` 硬编码和 `wire_evidence.block_offset=29` 是错误的；此前自测对比同一错误切片，不能作为独立正确性证据。本文使用 grammar 边界和 Unicorn 原生 reader 重新验真，不再引用旧错位卡片作为真值。

PDxx 次序沿 ext1 的 `PD_CODES` / `PD_OFFSETS` 映射，属性数据是原始 FM byte（有效技能值 0..20），没有 1..100 换算。最后一项 PDcc 在 body[98]，现已纳入。

## 独立校验
`player_attribute_validation.json` 保存每个样本 body[28:100] 原始窗口、正确 69B 块、完整 positions / attributes、选定属性值和原生 reader 比对状态。五个样本的 SQLite 69B 与原生 Unicorn 69B 全部相等，读起点均为 30；位置/属性均为 15/54 字节。

| 球员 | UID | Finishing | Pace | Strength | Passing | 特别核验 |
|---|---:|---:|---:|---:|---:|---|
| Erling Haaland | 29179241 | 19 | 19 | 18 | 13 | ST=20 |
| Kylian Mbappé | 85139014 | 18 | 19 | 12 | 15 | 全 69B native match |
| Lamine Yamal | 2000256231 | 14 | 14 | 12 | 17 | 全 69B native match |
| Rodri | 67217524 | 13 | 14 | 16 | 16 | 全 69B native match |
| Thibaut Courtois | 18026122 | 0 | 11 | 15 | 13 | GK=20, Handling=16, Reflexes=19 |

## SQLite 与 CLI
修正后全量 `player_attributes` 仍有 521,500 行（type2/3），uid、ordinal 唯一，姓名全关联；`v_players_full` 关联 `basic_people` 与简繁中文 `person_names`。SQLite integrity 检查、自测、四名球星及 Courtois 样本均通过。位置+属性查询已实测：`search --pos ST --min-finishing 15 --min-pace 15`。阈值查询限制 0..20 合法值，不把特殊 wire byte 当成高能力。

全量重建用 `py -V:3.12 -B scripts/o1_sqlite_warehouse.py build`；只重建属性表用 `ingest-attributes`；`--selftest` 包含 5 张全量样本与原生 Unicorn 字节比对。

## 证据等级
- **L1**：people 701,095 行完整解码并 EOF/footer 闭合；SQLite integrity ok，521,500 球员 uid/ordinal 唯一。
- **L3**：`editor.exe` Unicorn 机器码原生读取，调用点精确 VA `0x140D50E25`，69B block offset=30；5 个样本 native block 与 SQLite 的 69B 完全相同。属性字典映射见 `scratch/ext1_people/out/attributes/attributes_map.json`。
- **L4=0**：未启动或挂载游戏/编辑器。
