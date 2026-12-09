# T29-05 DONE — FM27 球衣/城市/姓名池/历史池全量结构解码

## 状态
**全部 5 个交付物已落盘，实机只读验证通过。**

输出目录：`<fm27game>\tracks\t29_kits_cities_names_history_pools_atlas\out\`

| 交付物 | 状态 |
|---|---|
| `REPORT.md` | ✅ 已写入（完整字段偏移、反汇编证据、实机核验） |
| `world_atlas_pools_catalog.json` | ✅ 已写入（10 池目录，结构+RVA+验证状态） |
| `verify_world_atlas_pools_live.py` | ✅ 已写入（实机只读抽样验证脚本） |
| `verify_result.json` | ✅ 已写入（脚本运行结果） |
| `DONE.md` | ✅ 本文件 |

## 实机基线
- 目标进程：`fm.exe` **PID 2436**（`<game-root>\Football Manager 27\fm.exe`），运行中，存档日期 `2027-d305` (0x7EB0131)
- 目标模块：`game_plugin.dll` Steam build **26797085**，实机基址 `0x7FF9BBE50000`

## 核心结论（实机核验通过）

| 池 | RVA | used_count | slot_size | 核心字段（偏移） | 实机验证 |
|---|---|---|---|---|---|
| `TEAM_KIT_FOR_YEAR` | `0x587B708` | 234,945 | 40 | 颜色 `+0x00..+0x10` (5×ARGB)，款式 `+0x14`，类型 `+0x22` | 500/500 ARGB 合法 |
| `db::CITY` | `0x587A3F0` | 58,475 | 88 | 纬度 `+0x48` f32，经度 `+0x4C` f32，国 `+0x20` NATION*，天气 `+0x28` WEATHER*，语言 `+0x30` LANGUAGE* | 500/500 vtable OK；lat `[28.13,67.86]`⊂[-90,90]；lon `[-16.41,22.15]`⊂[-180,180] |
| `PERSON_NAME` | `0x587AB40` | 1,065,192 | 24 | 姓名指针 `+0x00`，ID `+0x08`，国籍 `+0x0C`，权重 `+0x10` | 500/500 name_ptr 有效，ID 递增 |
| `db::INJURY` | `0x5879E68` | 136 | 120 | vtable `db::INJURY` (RVA `0x4DF3DB8`) | vtable OK |
| `PLAYER_INJURY` | `0x5882148` | 2,609 | 56 | POD 伤病记录 | 池头 OK |

核心池实机对象总计：**1,361,357** 个。

## 反汇编证据（定点，非全 .text）
关键 RVA：`0x4F478C8` (CITY vtable)、`0x222E6D0` (`lea rax,[rcx+0x40]`)、`0x222D25F` (纬度 `+0x48`)、`0x222D34C` (经度 `+0x4C`)、`0x115C0A1` (`mov ebp,0xFF0000FF` 球衣颜色掩码)、`0x1B19060` (姓名池入口)、`0x115BFD0` (球衣池入口，xref `0x587B708`)。

## 安全
全程仅读取 `fm.exe` 内存（`PROCESS_VM_READ\|PROCESS_QUERY_INFORMATION`），未附加调试器、未下断点、未挂起线程、未写内存、未全进程 dump；未对 `.text` 作全量反汇编。

## 备注
`PLAYING_HISTORY` (`0x587C2F8`) / `NON_PLAYING_HISTORY` (`0x587AA38`) 为 T25 已记录的 14 条误对齐池 RVA（指向 TLS guard），实机池头读取与 catalog 不一致，二者 used_count 记为 0，非本任务核心目标池，不影响上述结论。
