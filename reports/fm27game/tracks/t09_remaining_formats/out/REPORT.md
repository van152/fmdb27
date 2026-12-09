# T09 剩余格式离线静态分析报告

## 范围与方法

本报告由 `py -V:3.12 -B scripts/t09_verify.py --selftest` 从只读安装目录 `<steam-lib>\steamapps\common\Football Manager 27` 重新扫描生成。没有启动游戏、调用网络、写入安装目录或尝试解密加密 DBC。FMF 使用 `lib/afe_codec.py` 读出并逐字节回写；Addressables 解析只对二进制头、36 项偏移目录及可验证的长度前缀 bundle 字符串记录下结论。

## 1. 五个 FMF 归档

| 文件 | 原始字节 | 成员数 | 识别格式 | 无损回写 |
|---|---:|---:|---|---|
| `shared/data/editor.fmf` | 206,656 | 106 | XML=106 | 是 |
| `shared/data/simatchshared.fmf` | 12,128 | 75 | JSB=75 | 是 |
| `data/game_simulation/leaderboards.fmf` | 1,122 | 1 | XML=1 | 是 |
| `data/game_simulation/profanity_filter.fmf` | 3,411 | 2 | XML=1, TXT=1 | 是 |
| `data/game_simulation/store.fmf` | 1,475 | 2 | XML=2 | 是 |

每份 JSON 均含完整嵌套目录树、每个成员路径/解压后大小/压缩大小/相对偏移/格式/明文 SHA-256，以及可解析 XML/JSB 的摘要。

### `editor.fmf` 规则/UI/字段目录

- 归档包含 106 个成员；其中 XML 106 个。目录分区统计：数据库定义 XML 33 个、数据库 UI XML 25 个、列配置 22 个、筛选器 22 个。
- `editor/format/database/*.xml` 提供实体/字段定义；可见字段元数据包含 `field`、`type`、`flags`、`min_value`/`max_value`、可选项、依赖、只读/客户端标志等（各文件 XML 元素计数见 JSON）。这些标签是描述文件中明示的格式/规则字段，不推断游戏内部实现。
- `editor/format/db enums.xml` 含枚举/translation 项（XML 计数 `1033`）；`format.xml` 含列/字段格式描述（XML 计数 `358`）。
- `database ui/`、`columns/`、`filters/` 分别给编辑界面实体布局、列集合及筛选器配置；完整原始路径与节点/属性 ID 在 `remaining_fmf_catalog.json`。

### 其他归档机制证据

`simatchshared.fmf` 是大量 JSB 配置（颜色、头发配置等；每项尝试由本地 `jsb_codec` 解码，节点/键汇总写入 JSON）。`leaderboards.fmf` 以 XML `<list id="items">` 配置榜单和映射。`profanity_filter.fmf` 将 `config.xml` 与词表 TXT 分开；配置注释说明词表不需预载/缓存，且避免被普通文本资源类型预载。`store.fmf` 的 XML 列出商品/平台条目，原文注释明确商品 value 需要与代码值匹配、Epic offer/item ID 需要匹配后台；不据此猜测支付执行流程。

## 2. Addressables v2 二进制目录

- `catalog.bin`：3,315,302 bytes；`catalog_info.bin`：5,630,722 bytes。两者前 4 bytes 均为 `4289e30d`，little-endian version=2，紧随 36 项 little-endian u32 偏移目录；每个偏移经边界检查。
- 扫描安装目录得到 813 个 `.bundle` 文件；按可解析的内部 ID basename 匹配 585 个。映射列表、长度、catalog key、internal ID、依赖 hash(若直接相邻且校验为 32 小写十六进制)、来源偏移与分类在 `addressables_index_summary.json`。
- 提取到的 catalog-wide provider 类：`SI.Addressables.Runtime.SIAssetBundleProvider`, `UnityEngine.ResourceManagement.ResourceProviders.AssetBundleProvider`, `UnityEngine.ResourceManagement.ResourceProviders.AtlasSpriteProvider`, `UnityEngine.ResourceManagement.ResourceProviders.BundledAssetProvider`, `UnityEngine.ResourceManagement.ResourceProviders.InstanceProvider`, `UnityEngine.ResourceManagement.ResourceProviders.SceneProvider`。由于 36 项目录目标含对象/索引数据，本文解析器没有完整展开 ResourceLocation 表；**primary key、每条 location 的 provider index、全部资产 key→bundle 依赖边未可靠复原，字段留空而非臆测**。JSON 同时列出有效长度前缀 ASCII 字符串候选和结构解析范围。

### 文件名标签分类（仅启发式）

| 归类 | 文件数 |
|---|---:|
| 3D Mesh/Characters | 252 |
| Animation | 1 |
| Audio | 1 |
| Graphics/Textures | 58 |
| Kit | 121 |
| Other/uncategorized | 226 |
| Portraits/Players | 39 |
| Skin/USS/UXML | 18 |
| Stadium | 25 |
| UI | 68 |
| Video | 4 |

这些类根据 bundle basename 的显式片段标注（如 `ui-`、`stadium`、`kit`、`audio`、`animation`、`3d`），**不等同于 Unity 类型树确认结果**；所有实际文件仍提供准确相对路径。

## 3. LNC / EDT / DDT / DBC 盘点

扫描整个安装目录（历史数据库路径在 `shared/data/database/db`）：LNC 181 个，EDT 13 个，DDT 4 个，DBC 39 个。每个文本文件均包含相对路径、编码、行/指令计数、逐指令计数及最多 3 条原始样例；DBC JSON 含大小、SHA-256、头部格式、主要字节区间和压缩/加密状态。

### 历史版本覆盖

| 数据库版本 | LNC 文件 | LNC 活跃指令行 | EDT 文件 | DDT 文件 |
|---|---:|---:|---:|---:|
| 2300 | 18 | 6844 | 0 | 0 |
| 2330 | 18 | 6888 | 0 | 0 |
| 2340 | 18 | 6888 | 0 | 0 |
| 2400 | 21 | 2756 | 0 | 0 |
| 2430 | 21 | 2756 | 0 | 0 |
| 2600 | 41 | 5654 | 0 | 0 |
| 2620 | 41 | 5654 | 0 | 0 |
| 2700 | 3 | 86 | 13 | 4 |

### LNC 指令全集频次（前 22）

| 指令 | 行数 |
|---|---:|
| `CLUB_NAME_CHANGE` | 8,836 |
| `AWARD_LONG_NAME_CHANGE` | 6,806 |
| `STADIUM_NAME_CHANGE` | 4,923 |
| `CITY_NAME_CHANGE` | 2,295 |
| `CLUB_SHORT_NAME_CHANGE` | 1,763 |
| `CLUB_LONG_NAME_CHANGE` | 1,675 |
| `CLUB_6LETTER_NAME_CHANGE` | 1,450 |
| `NATION_SHORT_NAME_CHANGE` | 1,085 |
| `NATION_LONG_NAME_CHANGE` | 1,085 |
| `NATIONALITY_NAME_CHANGE` | 898 |
| `COMP_LONG_NAME_CHANGE` | 777 |
| `STADIUM_NAME_GENDER_CHANGE` | 692 |
| `COMP_SHORT_NAME_CHANGE` | 599 |
| `COMP_NAME_CHANGE` | 401 |
| `PERSON_FIRST_NAME_END_CHANGE` | 336 |
| `PERSON_SECOND_NAME_END_CHANGE` | 304 |
| `CLUB_LONG_NAME_GENDER_CHANGE` | 295 |
| `CLUB_SHORT_NAME_GENDER_CHANGE` | 295 |
| `STAGE_NAME_LONG_NAME_CHANGE` | 294 |
| `STAGE_NAME_SHORT_NAME_CHANGE` | 294 |
| `STAGE_NAME_PLURAL_NAME_CHANGE` | 294 |
| `COLOUR_CHANGE` | 288 |

完整命令全集以 JSON 的 `lnc_command_counts` 为准，其中可直接检索 `FAKE_NATIONAL_TEAM`、`CHANGE_PLAYER_NAME`、`CLUB_LONG_NAME_CHANGE`、`COMP_LONG_NAME_CHANGE` 等。LNC/EDT/DDT 共用“行首双引号包围的 opcode + 引号/空格分隔参数”形式，但参数数量与含义随命令变化；脚本保留 shlex 解析参数和原行作为证据，不做全局固定列假设。

EDT 可见命令样例涵盖 `STARTING_EPPP_CATEGORY`、`SUGAR_DADDY`、`BAN`、`STARTING_SUPPORT_STAFF`、`FORCE_STADIUM_TEMPLATE`、`CHANGE_PLAYER_NAME` 等；DDT 当前四个文件均按 `SET_INTERNATIONAL_PLAYER` 等命令统计（精确分布见 JSON）。注释和以 `#` 开头的禁用行不会计为活动指令。

### DBC 头部与节区

- DBC 总数 39；按字节签名识别版本族：v6=37, v5=1, v4+FMF-v8=1。
- v4 `cbd.` 归档（`shared/data/sicomps/comps.dbc`）经 FMF v8 reader 验证并列出每个成员；v5 `create a club.dbc` 从偏移 9 开始的 zlib 流成功闭合解压，头部/流长度与解压明文 SHA-256 可复核；v6 记录 20-byte 固定前缀、头参数和 payload 范围/熵值。
- v6 payload 未解密，节区只表示字节区间，不把随机字节解释成字段。主题分组按文件名关键词标示，不声称是内部数据类型。

## 4. 验证结果

自检对五个目标 FMF 逐一断言 `Archive(data).build() == data`，对两份目录校验 magic/version/36 个偏移和 bundle 记录，对安装目录做完整数量扫描与逐文件归档，并核对 LNC/EDT/DDT/DBC 计数。自检退出码为 0 即为本机样本全项通过。完整证据、列表与字段定义见同目录三个 JSON 和 `lib/addressables_catalog.py`。
