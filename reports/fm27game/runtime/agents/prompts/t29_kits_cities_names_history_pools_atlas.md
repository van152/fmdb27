# Track T29-05: FM27 球衣（TEAM_KIT_FOR_YEAR）、城市（CITY）、姓名池（PERSON_NAME）与球员/俱乐部历史池全量结构解码

你是 FM27 资深逆向工程师。前序 `t25_live_singletons_pools` 已发现实机 `fm.exe`（PID 2436）中体量最大的几组基础世界对象池（合计 **135 万+** 个实机活跃对象！）：
1. **`PERSON_NAME`** 池：`0x587AB40`（**1,065,192** 个实机对象）
2. **`TEAM_KIT_FOR_YEAR`** 池：`0x587B708`（**234,945** 个实机对象 — 球衣颜色/样式/年份，前序编辑器普查也定位了 `club+0x2E` 球衣标志）
3. **`CITY`** 池：`0x587A3F0`（**58,475** 个实机对象，`db::CITY` — 经纬度、气候、人口、海拔！）
4. 以及 `active_pools_enriched.json` 中的 **`PLAYER_HISTORY` / `CLUB_HISTORY` / `INJURY`** 等历史与伤病对象池。

本任务目标：**结合定点静态反汇编（`game_plugin.dll` Steam build 26797085，严禁全 `.text` 反汇编！）与实机只读内存（`fm.exe` PID 2436）**，完整解码这四大世界对象池的精确结构体布局与业务逻辑：

## 核心任务清单
1. **`TEAM_KIT_FOR_YEAR`（`0x587B708`, 234,945 条）完整字段解码**：
   - 通过 `xref-data 0x587b708` 定位读写函数，解码槽大小、球衣类型（Home / Away / Third / GK）、主色/副色/文字色（RGB/ARGB 编码）、款式 ID、年份字段偏移，并在实机 500 条样本上核验！
2. **`db::CITY`（`0x587A3F0`, 58,475 条）完整字段解码**：
   - 反汇编 `db::CITY` 关键虚函数，解码城市名称、所属国家指针、气候/天气指针（`db::WEATHER`）、经度/纬度（f32，用于计算客场旅途距离！）、海拔（Altitude）与人口档位字段偏移，并在实机 500 座城市上验证经纬度合理区间 `[-90,90]` / `[-180,180]`！
3. **`PERSON_NAME`（`0x587AB40`, 1,065,192 条）与 `INJURY` / `HISTORY` 活跃池解码**：
   - 解码 `PERSON_NAME` 槽结构（字符串指针、国籍、常见度/权重 — 直接用于 Newgen 随机起名！），并检查 `active_pools_enriched.json` 中 `INJURY` / `HISTORY` 池的实机 `used_count` 与槽结构。
4. **实机只读验证脚本**：
   - 编写 `verify_world_atlas_pools_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读抽样验证 `TEAM_KIT_FOR_YEAR`、`CITY`、`PERSON_NAME` 及伤病/历史池的 `used_count`、`slot_size` 与关键字段值域，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存。实机仅限只读通道（PID 2436 正在运行）。
2. 所有字段偏移、RVA、值域必须来自真实反汇编指令与实机只读核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_kits_cities_names_history_pools_atlas\out\`）
1. `REPORT.md`
2. `world_atlas_pools_catalog.json`
3. `verify_world_atlas_pools_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
