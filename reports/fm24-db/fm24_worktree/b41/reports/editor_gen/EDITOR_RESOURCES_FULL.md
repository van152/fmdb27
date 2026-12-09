# Editor 资源根全量盘点（b39 · 一期）

机器可读：`reports/editor_gen/EDITOR_RESOURCES_FULL.json`（本报告的唯一数据源汇总）、
`reports/editor_gen/editor_resource_roots.json`（磁盘普查）、
`reports/editor_gen/editor_root_archive_map.json`（根 → 提供者映射）、
`reports/editor_gen/b39_evidence/tmp/census.json`（36 个 `.fmf` 容器普查，20.8 MB）、
`reports/editor_gen/b39_evidence/DUMP_INDEX.json`（26 份反汇编转储索引）。

证据等级：本报告全部为 **L3（exe 静态 + 磁盘只读普查）**。**无任何 L4（真机加载）证据**，
凡涉及"editor 运行时确实读了某路径"的说法均按 L3 处理，未证项单列 §6。

## 0. 结论先行（数字）

1. `special folders.xml` 声明 **18 条**根。其中 **3 条**在磁盘上是真实目录（`database_folder`、`comps_folder`、`updates_folder`），
   **15 条**在磁盘上不存在、由 **15 个 `.fmf` 容器**提供；**无一条既不在磁盘又无容器**（`roots_unresolved = []`）。
2. 磁盘 3 条合计：`database_folder` 220 文件 / 1,224,958,684 B；`comps_folder` 2 文件 / 1,456,815 B；
   `updates_folder` 1 文件 / 210 B。
3. `.fmf` 普查 **36 条**：34 条 `fmf.` 容器 + 2 条 `afe.` 容器（`game/ads.fmf`、`Stadium improvements.fmf`）；
   带目录的 34 条共 **70,139** 个条目，总字节 **2,979,756,077**。
4. editor.exe 中能找到注册证据（slot + 注册调用点）的根只有 **7 条**（`registered_in_exe`）；
   其余 11 条只能靠 `special folders.xml` 原文，**尚未在 exe 中找到以该名字注册的槽位**。
5. 路径模板展开链已恢复到函数级：`sub_14365DD30`（special folders 解析）→ `sub_1407DB480`（模板展开 10,382 B / 2,584 指令）
   → `sub_1407D9EE0`（资源列表遍历 1,220 B / 314 指令），另有 `sub_1407F84D0` / `sub_1407FFF70` / `sub_141606230` 参与装配。

## 1. `special folders.xml` 18 条根的落地形态

| # | 名字 | 声明路径 | 磁盘 | 容器提供者（条目数） | exe 注册证据 |
|---|---|---|---:|---|---|
| 1 | `app_data_folder` | `data/comp editor` | 无 | `comp editor.fmf` (298) | slot `0x141b597f0` @ `0x1407df65b` (reg2) |
| 2 | `ui_folder` | `data/sitoolkit` | 无 | `sitoolkit.fmf` (15508) | slot `0x141ac0298` @ `0x14014659d` (reg2) |
| 3 | `sigraphics_folder` | `data/sigraphics` | 无 | `sigraphics.fmf` (624) | slot `0x141ac5ff8` @ `0x14024a31c` (reg2) |
| 4 | *(无名)* | `data/sigraphics-{$CLASS}` | 无 | `sigraphics-pc.fmf` (2142) | 未找到（名字由 movabs 拼接） |
| 5 | *(无名)* | `data/sigraphics-{$PLATFORM}` | 无 | `sigraphics-pc.fmf` (2142) | 未找到（同上） |
| 6 | `database_folder` | `data/database` | **是**（220 文件 / 1,224,958,684 B） | — | slot `0x141b5edf0` @ `0x140fc669b` (reg2) |
| 7 | `database_resources_folder` | `data/database/resources` | 无 | `database/resources.fmf` (48) | 未找到 |
| 8 | `match_folder` | `data/simatch` | 无 | `simatch.fmf` (109) | slot `0x141b63968` @ `0x1442e9e2c` (reg2) |
| 9 | `simatchshared_folder` | `data/simatchshared` | 无 | `simatchshared.fmf` (3) | 未找到 |
| 10 | `comps_folder` | `data/sicomps` | **是**（2 文件 / 1,456,815 B） | — | slot `0x141b5acc0` @ `0x1408b7b7c` (reg2) |
| 11 | `restricted_graphics_folder` | `data/game/graphics/pictures` | 无 | `game/graphics.fmf` (37227) | 未找到 |
| 12 | `kits_folder` | `data/game/graphics/pictures` | 无 | `game/graphics.fmf` (37227) | 未找到 |
| 13 | `logos_folder` | `data/game/graphics/pictures` | 无 | `game/graphics.fmf` (37227) | 未找到 |
| 14 | `icons_folder` | `data/game/graphics/pictures` | 无 | `game/graphics.fmf` (37227) | 未找到 |
| 15 | `players_folder` | `data/game/graphics/pictures` | 无 | `game/graphics.fmf` (37227) | 未找到 |
| 16 | `shared_data_folder` | `data/shared` | 无 | `shared.fmf` (77) | 仅 `shared_data_folder` 字符串 site `0x1408185fe`，槽位未命中 |
| 17 | `updates_folder` | `data/game/updates` | **是**（1 文件 / 210 B：`config.xml`） | — | slot `0x141b623c8` @ `0x1440d4c42` (reg2) |
| 18 | `fmgameextras_folder` | `data/fmgameextras` | 无 | `fmgameextras.fmf` (4) | 未找到 |

> 第 11–15 条声明路径完全相同（`data/game/graphics/pictures`），在磁盘上不存在；
> 它们由同一个 `game/graphics.fmf`（461,792,512 B / 37,227 条目）提供，靠**容器内条目前缀**区分子类：
> `players` 27,300 / `kits` 4,512 / `logos` 2,576 / `flags` 729 / `__restricted__` 528。

## 2. `.fmf` 容器普查（36 条，只读）

- 两种容器签名：`02 01 "fmf." 08 00 00`（34 条）与 `02 01 "afe." 08 00 00`（2 条）。
  26 字节头：9 字节 magic + `toc` / `base` 偏移；`base` 通常 26，`toc` 指向目录区。
- 最大 3 个：`simatchviewer-pc.fmf` 1,560,585,937 B（3,984 条目）、`game/graphics.fmf` 461,792,512 B（37,227）、
  `simatchviewer.fmf` 310,626,837 B（3,488）。
- 2 条 `afe.` 容器**没有** fmf 目录结构（`entry_count = None`），需要走 afe 解码器（见 `reports/editor_fmf/AFE_FORMAT.md`）。
- 全部条目扩展名分布、每档目录偏移见 `census.json` 的 `extensions` / `toc_offset` / `_entries`。

## 3. exe 侧的注册与展开链（L3，逐 VA 可复现）

### 3.1 注册器

- `sub_14080D0E0`（119 B / 37 指令，reg2）：分配临时字符串 → `0x140809040` 解析 → `0x14080d8e0` 写入槽位 → 释放临时对象。
- `sub_14080D1A0`（reg4，4 参数）：额外比较 `0x4e554c4c`（`"NULL"`）哨兵。
- 特殊文件夹总初始化 `sub_1407DF1D0`（1,417 B / 268 指令）：构建 `data` / `{$DATA}` / `{$INSTALL_DATA}` / `{$PLATFORM}` /
  `{$CLASS}` / `special folders` / `shared ` / `version ` 8 个字符串槽位（`0x141b59790`–`0x141b597d0`），
  再注册 `autocreate`(`0x61746372`) / `settings_file`(`0x534d7366`) / `app_data_folder` / `app_media_folder` /
  `cache_application` / `pregen_cache_application` / `user_folder` / `local_data_application` / `logs_application` /
  `preferences_application` / `shared_user_folder` / `temporary_application` 12 个槽位（`0x141b597b8`–`0x141b59838`），
  并用 `0x1407e4490`（size `0x30`）创建环状列表初始化 `0x141b597d8`。
- `sub_143661AF0`（276 B / 46 指令）：注册 14 个 `*_root`——`application_root`(`0x141b59928`) / `application_executable`(`0x141b598c0`) /
  `cache_root`(`0x141b598e0`) / `documents_root`(`0x141b598e8`) / `documents_root_previous`(`0x141b598c8`) /
  `local_data_root`(`0x141b598f0`) / `logs_root`(`0x141b598f8`) / `pictures_root`(`0x141b598d0`) /
  `preferences_root`(`0x141b59910`) / `shared_documents_root`(`0x141b59900`) / `temporary_root`(`0x141b59908`) /
  `working_root`(`0x141b598d8`) / `application_bundled_resources_root`(`0x141b59920`) / `installed_data_root`(`0x141b59918`)。
- `sub_1436612F0`（295 B / 49 指令）：注册 `*=0x14193aedf` 到 `0x141b59848`，`file` / `container` / `unchanged` /
  `.app` / `.exe` / `.cfg` / `.htm` / `.rtf` / `.tmp` / `.txt` / `.xml` / `.csv` / `.json` 到 `0x141b59850`–`0x141b598b8`。
- `0x1436A5910`（226 B / 45 指令）：注册 `resource_root`(`0x7273726f`) → `0x141b59bd8`、`clear_cache`(`0x636c7263`) → `0x141b59be8`，
  并令 `0x141b59be0 = "/"`（分配 `0x108` 对象 + movabs `0x100000000` + word `0x2f`）、`0x141b59bf0 = 0x14185d758`。
- `sub_14412AAD0`（563 B / 105 指令）：注册 `config` 类型 + 16 个资源扫描键（`dont_scan` `RMds`、`dont_recurse` `RMdr`、
  `preload` `RMpl`、`preload_types` `RMpt`、`supported_types` `RMst`、`type`、`value`、`maps` `RMam`、`substitutions` `RMsu`、
  `cache` `RMca`、`cache_types` `RMct`、`store_resource_list` `RMlr`、`from`、`to`、`filter`、`final`），
  槽位 `0x141b62658`–`0x141b626d0`。与磁盘 `game/updates/config.xml` 的两个键 `dont_scan` / `dont_recurse` 同名，
  `dont_scan` / `dont_recurse` 字符串在整个 exe 中**只有该函数**引用。

### 3.2 解析/展开链

| 函数 | 尺寸 | 角色 | 关键锚点 |
|---|---|---|---|
| `sub_14365DD30` | 646 B / 181 指令 | special folders 高层解析 | `0x14365ddb9` 用 `0x141b597c0`（"special folders"）作默认，`0x14365ddc7` 用 `0x141b598b8`（`.xml`）作 r9；虚表 `+0xd0`/`+0xb8`/`+0xb0`；三处调 `0x1407db480` |
| `sub_1407DB480` | 10,382 B / 2,584 指令 | 路径模板展开核心 | 引用 `settings_file`/`installed_data_root`/`{$DATA}`/`{$INSTALL_DATA}`/`{$PLATFORM}`/`{$CLASS}`/`0x141b597d8`/`autocreate`；多处 `cmp eax,0x4e554c4c`；`0x1407dc974` `cmp eax,0x2f` |
| `sub_1407D9EE0` | 1,220 B / 314 指令 | 资源列表遍历 | 以 `application_bundled_resources_root` 与 `installed_data_root` 为排序边界；`0x1407da281` 引用 `0x141b59790`（"data"）；调 `0x1407db110` |
| `sub_1407F84D0` | 4,269 B / 1,070 指令 | 资源根清单构建 | 引用 `0x141b59bc8`/`0x141b59be0`/`0x141b59ee0`；`0x1407f8b5a` `test rax,rax` 决定用哪个根 |
| `sub_1407FFF70` | 1,621 B / 364 指令 | `resource_root` 列表消费者 | `0x141b59c40` 3 处读写 |
| `sub_141606230` | 2,774 B / 667 指令 | 系统初始化装配 | `0x1416065f0` 写 `0x141b59c40`；读 `working_root`；调 `0x1407d9ee0`/`0x1407ef180`/`0x1407ef8f0` 等 16 个 |
| `sub_1412E4740` | 3,416 B / 973 指令 | config 键读取/默认值 | 引用 `0x141b62658`–`0x141b626b0` 一组键槽 |
| `sub_1408153C0` | 1,170 B / 255 指令 | `0x141b62650` / `0x141b626b0` 消费者 | 调用者 `0x141f64940` |

`0x141b59c40`（resource_root 列表）共 10 个引用，写点只有 `0x1416065f0` 一处，读点 9 个（`0x14080012a`、
`0x140800393`、`0x1408003e2` @ `sub_1407fff70`；`0x141606543`、`0x1416065f3`、`0x1407f000b`、`0x14413551d`、
`0x144677291`、`0x144677332`、`0x1436b1333`）。

## 4. 磁盘根的内容形态

- `database_folder`（`data/database`）：`db/2300`、`db/2330`、`db/2340`（各含 `*_fm/`、`dbc/`、`lnc/`）、
  `db/2400`、`db/2430`（各含 `*_fm/`、`dbc/`、`edt/`、`lnc/`）+ `resources.fmf`。
  扩展名统计：`.lnc` 96、`.dat` 54、`.dbc` 34、`.edt` 22、`.xml` 5、`.bak` 5、`.ddt` 3、`.fmf` 1。
- `comps_folder`（`data/sicomps`）：`comps.dbc` 1,427,001 B（magic `03 01 "cbd."` = 压缩 DBC）、`comps.txt` 29,814 B。
- `updates_folder`（`data/game/updates`）：`config.xml` 210 B，含 `<boolean id="dont_scan" value="true"/>`、
  `<boolean id="dont_recurse" value="true"/>`。
- `.dbc` 两种头：`03 01 "cbd."`（压缩，如 `comps.dbc`、`1_japan_removed_clubs.dbc`）与 `02 01 "cbd."`（如 `create a club.dbc`）。

## 5. 与 schema 的关系（能确定的）

- `comps_folder` 的 `comps.dbc` 是**压缩 DBC**，与 `reports/DBDAT_FORMAT.md` 的 `.dat` 读法不同，需 `cbd.` 解包层。
- `database_folder` 下的 `db/*/dbc/*.dbc` 才是 editor 写出的 db_change 归档所在的同族容器（`SIG` `02/03 01 "cbd."`）。
- `updates_folder` 的 `config.xml` 的键名与 `sub_14412AAD0` 注册表逐字相同（`dont_scan`、`dont_recurse`），
  可确认该 config 键组服务的是**资源扫描器**而非特殊文件夹路径展开（`disasm_1407DB480.txt` 中无 `0x141b626*` 引用）。

## 6. 未解 / 缺口（不得当作已验证）

1. **【推测·未验证】** 15 条容器提供的根在 editor 运行时是否真的走 `.fmf` 虚拟路径（而非直接读磁盘目录）。
   目前只拿到"根 → 容器"的静态可解释映射，没有运行期 IO 证据（无 L4）。
2. **【推测·未验证】** 11 条未找到注册槽位的根（含 4 个 graphics 子类与 `shared_data_folder`）其名字可能由
   `movabs` 拼接或来自 `special folders.xml` 数据驱动，而非硬编码注册；未逐条证实。
3. `sub_1407C5A20` / `sub_1407C7270` 已确认比较 `.fmf` / `.afe` 立即数（`0x2e666d66` / `0x2e656661`）并给出
   `[obj+0x5b] = (ext == ".afe")`，但**未追到**哪个资源加载路径调用它们。
4. `0x1408185D0`（`shared_data_folder` 消费者）与 `sub_1407EF8F0` / `sub_143697F30` 的完整消费链未闭合。
5. `afe.` 与 `fmf.` 两种 `.fmf` 变体在 editor 侧的消费是否同一代码路径未区分（`game/ads.fmf`、`Stadium improvements.fmf` 为 afe）。

## 7. 重放

```powershell
python -I scripts/editor_resource_roots.py          # -> reports/editor_gen/editor_resource_roots.json
python -I scripts/editor_root_archive_map.py        # -> reports/editor_gen/editor_root_archive_map.json
python -I scripts/modding_read_fmf.py --census      # -> b39_evidence/tmp/census.json（36 档，只读）
python -I scripts/editor_b39_dump.py 0x14365DD30 0x1407DB480 0x141606230
```
