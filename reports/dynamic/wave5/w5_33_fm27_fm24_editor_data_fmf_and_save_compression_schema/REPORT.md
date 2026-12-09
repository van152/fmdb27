# W5-33｜FM27 + FM24 存档（.fm）与编辑器数据包（.fmf/.dbc）序列化区块头、压缩算法与版本号跨代 Schema

> 轨道：`<fm-dynamic>\wave5\w5_33_fm27_fm24_editor_data_fmf_and_save_compression_schema`
> 交付物：`serialization_schema_fm27_fm24.json`、`verify_w5_33.py`、`verification.json`、`REPORT.md`（全部落盘轨道根目录且非空）
> 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`

---

## 1. 概述

对 `bin\game_plugin.dll`（FM27，Steam build 26797085）与 `bin\fm24\fm.exe`（FM24，AppID 2252570）中纯数据序列化/存档读写模块做全量静态普查（L3 静态反汇编确认）。**未触碰** `bin\fm24\fm.exe` 的 `.arch` 保护区段；**未执行真机动态（L4）**。结论偏移以 TRUTH_TABLE.md 约定：FM27 为 RVA，FM24 为 `.sdata` 内 VA。

## 2. 二进制基线（L3）

| 对象 | 路径 | 大小 | SHA-256 | ImageBase | 寻址 |
|---|---|---:|---|---|---|
| FM27 `game_plugin.dll` | `bin/game_plugin.dll` | 406,938,072 | `47814394…c9875ee` | `0x180000000` | RVA |
| FM24 `fm.exe` | `bin/fm24/fm.exe` | 491,339,776 | `e1059eee…e3ab48` | `0x140000000` | `.sdata` VA |

## 3. 版本号跨代（L3）

### FM27（game_plugin.dll）
- 产品字符串：`Football Manager 27`，偏移 `79942705` (`0x4C3D431`)
- 发行标识：`fm27-rel-04-update1`，偏移 `79942725` (`0x4C3D449`)
- 构建版本：`27.1.1+2511875`，偏移 `79943986` (`0x4C3D93A`)
- 版本常量：`MAJOR_VERSION`，偏移 `79942691` (`0x4C3D42B`)，上下文 `FM 27.FM 20MAJOR_VERSION.Football Manager 27.fm27-rel-04-update1`
- 源码锚：`game_plugin::APPLICATION::startup`（`%s plugin version: %s (%s)`）

### FM24（fm.exe）
- 产品字符串：`Football Manager 2024`，偏移 `90181938` (`0x5601132`)
- 游戏配置版本字段：`major_version`(`95378917`)、`minor_version`(`95378931`)、`fix_version`(`95378945`)、`network_version`(`95378957`)
- 存档版本字段（偏移 `94735887` `0x5A58E67`）：`savegame.branch.rule_group_version`、`earliest_xml_save`、`latest_xml_save`、`xml_file_to_replace`、`version_to_set`、`comp_format_to_use`

### FM24 → FM27 版本变更清单
1. 产品版本：`Football Manager 2024` → `Football Manager 27`（内部标识 `fm27-rel-04-update1`，构建 `27.1.1+2511875`）。
2. 版本字段体系：FM24 使用 `major_version/minor_version/fix_version/network_version` 四字段；FM27 静态串中出现 `MAJOR_VERSION` 常量。
3. 存档版本字段：FM24 存档携带 `rule_group_version` / `version_to_set` / `comp_format_to_use`；FM27 未在静态串中孤立到等价字段名。
4. 整数版本常量 / 实际 magic 数值未通过静态扫描孤立为立即数，**标注待孤立**。

## 4. 区块头与魔数（L3）

| 标识 | FM27 | FM24 | 结论 |
|---|---|---|---|
| `fmf` ASCII | 18 命中（`21837942`…`359833786`） | 62 命中（`3591084`…`12180027`） | 均为字符串子串（测试/审计特征、MFC 成就字段），**未孤立为对齐的 `.fmf` 文件头魔数** |
| `tad` ASCII | 844 命中 | 1548 命中 | 绝大多数为非魔数子串（代码/符号中的 `ad` 片段），**未孤立为 `.tad`/区块头魔数** |
| zstd 帧魔数 `28 b5 2f fd` | `72021936`, `72102598`, `72102622`, `72102712` | `86568114`, `86576798`, `86660127`, `86660151`, `86660273` | 字节 dump 证实嵌入于 x86-64 机器码立即数（如 `41 c7 04 24 28 b5 2f fd`），**误报，非 zstd 压缩流** |
| zlib 魔数 `0x78 9c/01/da` | 出现在 OpenSSL 扩展名表 | 出现在 OpenSSL 扩展名表 | `'zlib compression'`/`'Zstandard compression'`/`'Brotli compression'` TLS 扩展字面量，**非存档压缩流** |
| `.fm` 存档头魔数 | 未孤立 | 未孤立 | 存档读写入口锚定为 `save_system.cpp` |

### 存档读写入口（L3）
- FM27：`save_system.cpp` 命中 `81901792` / `81902472` / `81902505` / `81902603`；绝对路径 `C:\TeamCity\work\fm27-native\apps\game\libraries\game_simulation\generic\main\save_system.cpp`
- FM24：`save_system.cpp` 命中 `95200285` / `95201328` / `95201357` / `95201455`；相对路径 `..\..\generic\main\save_system.cpp`；字符串 `Save failed writing number of times saved`（偏移 `95201293`）

## 5. 压缩算法（L3）

二进制中仅见 OpenSSL TLS 扩展表中的 `zlib` / `zstd` / `brotli` 压缩名称字面量，以及 zstd 帧魔数作为代码立即数。**未通过静态扫描孤立到存档（.fm）与编辑器包（.fmf/.dbc）的真实压缩算法与压缩块头**。具体压缩算法需 L4 动态实锤或进一步反汇编 `save_system`。

## 6. RTTI 与序列化元数据类（L3）

MSVC RTTI 类名（`?AV...@@` / `?AV?$CLASS_INFO_TEMPLATE@...@@@sicore@@`）两代同构存在，`CLASS_INFO_TEMPLATE` 为反射/序列化元数据承载类，佐证实体类存在于序列化体系：

| 类 | FM27 偏移 | FM24 偏移 |
|---|---|---|
| `GAME_ACTUAL_PLAYER` | `81845032`, `92374683`, `92374740` | `95172856`, `104002939`, `104002996` |
| `GAME_ACTUAL_PERSON` | present | present |
| `EXTERN_ACTUAL_PERSON@db` | present | present |
| `GAME_AGENT_PLAYER_DEMANDS` | present | present |

代表性 RTTI：`?AV?$CLASS_INFO_TEMPLATE@VGAME_ACTUAL_PLAYER@@@sicore@@` / `?AVGAME_ACTUAL_PLAYER@@` / `...CTUAL_PLAYER@db@@`

FM27 调试计数串（偏移 `81766933`）：`PERSON count: %zu.ACTUAL_PLAYER count: %zu.ACTUAL_NON_PLAYER count: %zu.CLUB count: %zu`

## 7. 核心实体 Tag / 4CC 清单对比（L3）

| 实体 | FM27 证据 | FM24 证据 | FM24→FM27 增删 |
|---|---|---|---|
| `ACTUAL_PLAYER` | `ACTUAL_PLAYER count: %zu`；RTTI `GAME_ACTUAL_PLAYER/GAME_ACTUAL_PERSON/EXTERN_ACTUAL_PERSON@db` | RTTI 同构；`CTUAL_PLAYER@db`、`DATABASE_TABLE@...ACTUAL_PLAYER@db` | RTTI 同构；FM27 新增调试计数串；**4CC/字段 Tag 表未孤立** |
| `CLUB` | `CLUB count: %zu`；`CLUB` 字符串 2419 命中 | `CLUB` 字符串 2776 命中 | FM27 新增 `CLUB count: %zu`；**Tag 表未孤立** |
| `COMPETITION` | `competitionID/competitionType/competitionYear/competitionPrimaryColour/matchGender/trophyType/stageType/subCompetition` 443 命中 | 同类字段名簇 | 字段名簇基本同构，**未孤立增删 Tag** |
| `CONTRACT` | `Contract Offer/ContractCancelNegotiations/FULL_CONTRACT/BASIC_CONTRACT` 485 命中 | `CONTRACT/ontract` 680 命中 | 合同字符串两代均存在，**未孤立 Tag 增删** |
| `TACTIC` | `tactical/tactics/…styles/tactical_role` 424 命中 | `tactical/tactics/…styles` 919 命中 | **`.fmf` 战术文件头与 TACTIC 块 Tag 未定位** |

### 字段 Tag 名称库（ASCII 字符串，非二进制 4CC Tag，未孤立为 Tag 常量）
- FM24 存档字段：`rule_group_version`、`version_to_set`、`comp_format_to_use`、`earliest_xml_save`、`latest_xml_save`、`xml_file_to_replace`、`savegame.branch`
- FM24 游戏配置字段：`major_version`、`minor_version`、`fix_version`、`network_version`
- FM27 调试计数字段：`ACTUAL_PLAYER`、`ACTUAL_NON_PLAYER`、`CLUB`、`PERSON`
- FM27 竞赛字段样本：`competitionID`、`competitionType`、`competitionYear`、`competitionPrimaryColour`、`matchGender`、`trophyType`、`stageType`、`subCompetition`

## 8. 结论（L3，标注证据级）

1. FM27 产品版本为 `Football Manager 27` / 内部标识 `fm27-rel-04-update1` / 构建 `27.1.1+2511875`；FM24 为 `Football Manager 2024`，版本字段 `major_version/minor_version/fix_version/network_version`。[L3]
2. 存档读写入口均锚定为 `save_system.cpp`（FM27 绝对 TeamCity 路径，FM24 相对路径）；FM24 存档携带 `rule_group_version` / `version_to_set` / `comp_format_to_use` 等版本字段。[L3]
3. RTTI 反射类 `GAME_ACTUAL_PLAYER` / `GAME_ACTUAL_PERSON` / `EXTERN_ACTUAL_PERSON@db` / `GAME_AGENT_PLAYER_DEMANDS` 两代同构存在；`CLASS_INFO_TEMPLATE` 为序列化元数据类。[L3]
4. `.fm`/`.fmf`/`.dbc` 文件头魔数、压缩算法常量、4CC 块 Tag、实体字段 Tag 表，**均未通过静态扫描孤立为独立常量，标注为待 L4 动态实锤或进一步反汇编**。zstd/zlib 帧魔数命中已证实为机器码立即数或 OpenSSL TLS 扩展字符串，**不作为压缩标识**。[L3]
5. **未触碰** `bin\fm24\fm.exe` 的 `.arch` 保护区段。[规约遵守]

## 9. 局限与待办

- 实际 `.fm` 存档头魔数与版本整数未孤立；需要 `save_system` 反汇编或 L4 内存快照。
- 压缩算法在存档中的真实使用未证实；二进制中仅见 TLS/代码立即数痕迹。
- `ACTUAL_PLAYER/CLUB/COMPETITION/CONTRACT/TACTIC` 的 4CC 块 Tag 与字段 Tag 列表未展开（`CLASS_INFO_TEMPLATE` 元数据未解析）。
- `.fmf` 战术文件头与 `TACTIC` 序列化 Tag 未定位。
- FM24 `.arch` 区段因规约未被读取，FM24 侧结论覆盖度受此限制。

## 10. 验证

运行 `py -3.14 verify_w5_33.py`，产出 `verification.json`；字段含义：`all_pass`、`artifact_verification_pass`、`exact_engine_closed`、`samples`、`checks`、`scope`、`binary`。见轨道根目录 `verification.json`。
