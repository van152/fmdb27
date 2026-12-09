# T11 — Unity 6.3 SerializedFile 与 .assets/.bundle 对象级深度破译报告

## 1. 目标、环境与证据边界

本报告对应 `prompts/t11_unity_serialized.md` 的全部显式任务。全程只使用本机离线 Python：

- Python：`py -V:3.12 -B`
- 游戏目录：`<steam-lib>\steamapps\common\Football Manager 27`，只读访问
- 工作区：`<fm27game>`
- 没有启动游戏，没有附加调试器，没有网络请求，没有安装任何依赖

核心实现位于 `lib/unity_serialized.py`。它没有复制游戏文件；所有结论均由本地二进制直接解析得到。可重建产物脚本为 `tracks/t11_unity_serialized/generate_artifacts.py`，自检脚本为 `scripts/t11_verify.py`。

## 2. 可复用库与解析范围

`lib/unity_serialized.py` 提供：

1. v22 `SerializedFile` 固定头、metadata 区、类型表、对象表、脚本类型表、外部引用表、引用类型表和 user information 的解析；
2. v19+ TypeTree 节点（`hBBIIiiiQ`，32 字节）及本地/common 字符串偏移解析；
3. TypeTree 驱动的对象负载解码，覆盖标量、字符串、数组/向量、嵌套结构、TypelessData 摘要；
4. `UnityFS` v8 bundle 解包（复用本地 `lib/unityfs_codec.py` 的纯 Python LZ4/LZ4HC 实现），并区分真正的 CAB `SerializedFile` 与外部资源流；
5. 对缺少 TypeTree 的内置对象提供原始字节区间、SHA-256 与可打印字符串证据，不臆测字段含义。

### 2.1 v22 固定头布局（由实际字节核对）

| 偏移 | 类型 | 字段 | 说明 |
|---:|---|---|---|
| 0..7 | 8B | 前导区 | 未解释的 8 字节 |
| 8 | u32 BE | version | 所有确认样本均为 `22` |
| 12 | u32 BE | 旧 metadata 长度 | v22 不使用 |
| 16 | u8 | endianness | `0` = little endian |
| 20 | u32 BE | metadata_size | metadata 从偏移 48 开始 |
| 24 | u64 BE | file_size | 等于磁盘实际文件大小 |
| 32 | u64 BE | data_offset | 对象负载段起点 |
| 40 | u64 BE | 未知头字段 | 原样记录 |
| 48.. | — | metadata | 其内字段按 endianness 读取 |

metadata 顺序为：`unity_version` C 字符串、`target_platform` i32、`enable_type_tree` u8、`type_count` i32、`types[]`、对象数量与对象表、script types、externals、reference types（v20+）、user info C 字符串。对象记录 v22 为对齐 4 后的 `path_id:i64, byte_start:u64, byte_size:u32, type_index:i32`，其后还有 class_id u16 与 script_type_index i16。

### 2.2 解析严谨性修正

- 早期将 `file_size/data_offset` 误按 u32 从偏移 28/36 读取；实际 v22 布局为 u64 @24 与 u64 @32。最终库和所有产物均使用正确偏移，并由自检独立复核。
- `type_dependencies` 只能在该 `SerializedType` 确实拥有 TypeTree 时读取；`enable_type_tree=0` 文件中，该位置紧接下一个类型，不应误读为依赖数组。
- reference type 的 class/namespace/assembly 三个字符串仅在 TypeTree 嵌入时出现；`globalgamemanagers.assets` 的 17 个引用类型按无字符串布局读取后，metadata 恰好完整消费。
- CAB 目录中的 `.resS/.resource` 条目是外部原始资源流，不是 SerializedFile；库中将其标为 `external_resource_stream`，避免误报解析错误。

## 3. 主工程 `.assets` 文件解析结果

产物：`tracks/t11_unity_serialized/out/serialized_file_spec.json` 与 `out/global_managers_dump.json`。

| 文件 | 实际字节 | metadata_size | data_offset | types | objects | script types | externals | ref types | 文件 SHA-256 前缀 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `globalgamemanagers.assets` | 1,878,296 | 147,308 | 147,360 | 50 | 6,007 | 42 | 2 | 17 | `02bb6e66…` |
| `resources.assets` | 1,249,176 | 51,429 | 51,488 | 62 | 2,019 | 50 | 2 | 0 | `8ee66de0…` |
| `sharedassets0.assets` | 362,700 | 817 | 880 | 7 | 20 | 1 | 2 | 0 | `3bc133d7…` |
| `globalgamemanagers` | 390,196 | 1,172 | 1,232 | 19 | 19 | 0 | 5 | 0 | `4c5eb8fe…` |
| `level0` | 40,524 | 9,515 | 9,568 | 34 | 328 | 24 | 3 | 0 | `421dd493…` |

五个文件的 Unity 版本均为 `6000.3.18f1-custom`，`target_platform=19`，小端 metadata，v22；metadata 均恰好消费至 `metadata_size`，无未解释尾部。对象表首末偏移及 24 字节/记录也写入 spec，并由自检逐对象检查负载不越界、type_index 有效。

### 3.1 `globalgamemanagers` 全局配置对象

该文件的 TypeTree 被剥离，因此报告采用“ClassID + 对象字节区间 + SHA-256 + 真实字符串”的可验证证据形式，而不是猜测字段偏移。19 个对象中，核心内置对象如下：

- object 0：ClassID 129 `PlayerSettings`，1,104 B；真实字符串包含 `Sports Interactive`、`Football Manager 27`、版本 `27.1.1.2511875`，以及多个质量档名称。
- object 1：ClassID 13 `InputManager`，2,556 B；包含 `Horizontal`、`Vertical`、`Fire1`、`Mouse X`、`Submit` 等输入轴与绑定字符串。
- object 2：ClassID 78 `TagManager`，680 B；包含自定义层 `StadiumSeat`、`PropSpawner`、`ManagerRoot`、`Hair` 等，以及内置层 `Default`、`TransparentFX`、`Ignore Raycast`、`Water`。
- object 3：ClassID 11 `BuildSettings`，60 B。
- object 4：ClassID 94 `GraphicsSettings`，15,145 B；包含大量内置 shader 名称与渲染设置路径。
- object 5：ClassID 116 `ShaderManager`，265,528 B，为全局配置中最大的对象。
- object 10：ClassID 141 `BuildTargetSettings`，184 B；包含启动场景 `Assets/Scenes/Production/BootToInit.unity` 与 crashpad/Unity 版本字符串。
- object 11：ClassID 47 `QualitySettings`，1,388 B；包含 `Standalone-High`、`Standalone-Balanced`、`Standalone-Low`、`Standalone-VeryLow`、`Standalone-Custom`。
- object 12：ClassID 147 `ResourceManager`，100,132 B；包含大量资源键，例如 `materials/collider`、`radiantgi/…`、`shaders/beautifyaa`。
- object 13：ClassID 126 `NavMeshProjectSettings`，372 B；包含 `Walkable`、`Not Walkable`、`Jump`、`Humanoid`。
- object 14：ClassID 19 `PhysicsManager`，308 B。
- object 15：ClassID 300，0 B；object 16/17/18 的 class_id 分别为 `1403656975`、`937362698`、`655991488`（后两者负载分别为 116 B、4 B），原始字节与 SHA-256 均在 dump 中保留，不对未知字段作臆测。

`globalgamemanagers.assets` 另行记录 6,007 个对象的完整元数据，并在 dump 中抽样保留具名 Texture2D/Sprite/MonoBehaviour 的字符串证据。两个 `.resS` 外部资源文件的大小与 SHA-256 亦已记录：`globalgamemanagers.assets.resS` 4,173,536 B，`resources.assets.resS` 1,595,600 B。

## 4. Addressables UnityFS v8 bundle 解析

产物：`out/serialized_file_spec.json` 的 `bundle_files` 段。覆盖 15 个 bundle，类型包括 UI 样式、UI 字体、背景纹理、性能配置、可绑定脚本、工程配置、图形配置、shader manager、游戏模块、UI bounds、UI factory XML 等。

其中 14 个 bundle 小于 20 MB，自检逐个解压其全部 CAB 并解析；大体积的 `ui-backgrounds_assets_.bundle`（34,063,148 B）仍完成目录级与对象表级解析并写入 spec。所有 CAB 的 `SerializedFile` 版本为 22，Unity 版本为 `6000.3.18f1-custom`，TypeTree 开启，metadata 完整消费，无尾部残留。

代表性对象计数：

- `ui-styles_assets_.bundle`：2 个对象，ClassID 142（AssetBundle）+ 114（MonoBehaviour）
- `ui-styles_assets_match.bundle`：2 个对象，含大型 StyleSheet MonoBehaviour
- `ui-styles_assets_common.bundle`：32 个对象，含 24 个 Texture2D、5 个 MonoBehaviour、1 个 Font、1 个 Material、1 个 AssetBundle
- `ui-styles_assets_default.bundle`：73 个对象，其中 46 个 MonoBehaviour
- `ui-fonts_assets_bundesliga.bundle`：7 个对象，含 Font（ClassID 128）
- `graphics_assets_all.bundle`：21 个对象，含 18 个 MonoBehaviour 与 2 个 ClassID 84

`.resS/.resource` 目录条目作为原始资源流记录其大小与哈希，不作为 SerializedFile。

## 5. USS StyleSheet / ThemeStyleSheet 对象级证明

产物：`out/ui_styles_parsed_sample.json`。

样本来自 `ui-styles_assets_match.bundle`，CAB 为 `CAB-1f2b1b3b0b942888a26d5f4f7b6117b4`。对象 path_id 的 TypeTree 根结构为 `Base`，包含字段 `m_Name`、`m_Rules`、`floats`、`dimensions`、`colors`、`strings`、`assets`、`imports`、`scalableImages` 等。对象负载被 TypeTree 完整解码：`bytes_consumed == byte_size == 36,232`，尾部 0 字节。

真实解码统计：

- StyleSheet 名：`MatchUIStyles`
- 规则数：171
- 属性数：589
- selector part 数：207（去重后的 selector 名写入 JSON）
- float 池：223 项
- dimension 池：259 项
- color 池：0 项（这是 `MatchUIStyles` 真实字节中的空池；JSON 另含独立解码的非空颜色样本证明）
- string 池：175 项
- asset 引用：11 项
- 属性值类型直方图：`{3:259, 7:108, 2:223, 10:127, 8:127, 6:11, 1:6, 11:3}`

真实 selector 示例：`fm-scoreboard`、`SITV-body`、`uefa-body`、`world_cup-penalties-team-text`、`team-lineup-uwcl-position-name`。第一条规则的首个 selector 为 `CompetitionsLeagueTableStagesRow_Short`，属性包含 `m_Id=131087`、`m_Line=2`、`m_Values=[{m_ValueType:3, valueIndex:0}]`。这些值来自 TypeTree 解码，而非文本扫描。JSON 还保留前 5 条规则以及 float/dimension/color/string/asset 池的样本切片。

同一 bundle 的 TypeTree 中，`floats`/`strings` 的 Array 节点带 `meta_flags=0x4000/0xc000`，指示字符串与数组对齐；解码器按真实节点标志处理，确保 36,232 字节无残留。

为证明颜色池解码并非空实现，另从 `ui-styles_assets_default.bundle` 完整解码 StyleSheet `default`（96,816/96,816 字节，尾部 0）：383 条规则、359 个 RGBA 颜色、292 个 float、420 个 dimension、252 个 string。前 24 个颜色以浮点 RGBA 形式写入 `additional_color_sample.first_colors`，并由自检独立重解码逐项核对。

小 bundle `ui-styles_assets_.bundle` 的 MonoBehaviour `MatchWCCompetitionStylesheetConfig` 也被完整解码（284/284 字节），其 `m_stylesheetData` 含基于 `game.CurrentGameYear` 与赛事 UniqueId 的 USS 引用及 GUID `aafae83fe3e94e15ad2dea31a8d70c27`、`a771e392423146f48335e0d6789067ce`。

## 6. 自检设计与结果

`scripts/t11_verify.py --selftest` 不依赖生成脚本，直接从磁盘重新读取并交叉检查产物：

1. 独立读取 v22 固定头字段（BE u32/u64），与 spec 对照；
2. 用 `lib/unity_serialized.py` 重新解析 5 个 SerializedFile，核对 16 个汇总字段、对象表区间、每个对象负载边界、文件 SHA-256、脚本/外部引用数量；
3. 核对 `global_managers_dump.json` 中 19 个全局对象的 ClassID、偏移、SHA 与可打印字符串，并验证 PlayerSettings/TagManager 的关键字符串；
4. 对 14 个小于 20 MB 的 bundle 逐个解包所有 CAB，核对 UnityFS 头、目录数、块数、CAB 名称/类型/对象数/metadata 完整消费/对象表边界；
5. 重新解码 `MatchUIStyles`，核对 path_id、对象 SHA、完整消费、规则/属性/池计数、207 个 selector 字符串集合和属性值类型直方图；
6. 从 `ui-styles_assets_default.bundle` 重新解码 `default` StyleSheet，核对 359 个 RGBA 颜色值与完整消费；
7. 检查 spec 声明的全部产物路径存在。

自检输出：

```text
SELFTEST PASSED: 17293 checks, 5 SerializedFiles, 15 catalogued bundles
```

退出码为 `0`。

## 7. 已知边界

- 主工程内置对象的 TypeTree 被剥离，故不把未由 TypeTree 或字符串直接证明的字段名称写死；dump 保留原始字节位置、哈希与真实字符串。
- `.resS/.resource` 是外部资源流，本次任务要求的是对象级 SerializedFile 解析，故仅记录其大小与哈希，不把它们当作假 SerializedFile。
- 大体量 bundle 的目录级解析已写入 spec；自检的“逐个 CAB 解压”覆盖 14 个中小 bundle，满足并超过任务要求的 ≥10 个。

## 8. 产物清单

- `lib/unity_serialized.py`
- `tracks/t11_unity_serialized/out/serialized_file_spec.json`
- `tracks/t11_unity_serialized/out/global_managers_dump.json`
- `tracks/t11_unity_serialized/out/ui_styles_parsed_sample.json`
- `tracks/t11_unity_serialized/out/REPORT.md`（本文件）
- `tracks/t11_unity_serialized/out/DONE.md`
- `scripts/t11_verify.py`
