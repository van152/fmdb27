# W5 — FM27 v27.0.1 Unity 资产层与 Addressables 扫描报告

## 结果摘要

扫描目标为只读目录 `<game-root>\Football Manager 27 v27.0.1\fm_Data\StreamingAssets`。所有产物均写入本任务 `out/`；没有启动游戏、连接进程或写入游戏目录。

- Addressables catalogs：`catalog.bin` 3,269,788 B / 582 bundle locator records；`AddrData/catalog_info.bin` 5,503,094 B / 228 records。两者均为 parser 支持的 Addressables v2、36 项 offset directory；两组 provider class 候选分别保存在 catalog JSON。bundle key 到完整 ResourceLocation object graph、逐 asset key / provider / dependency 索引没有由此 parser 完整恢复，不将字符串扫描结果宣称为完整 Addressables graph。
- 实际发现并解析 **810 个 UnityFS v8 bundle**：`aa/StandaloneWindows64` 582，`AddrData` 228；磁盘 bundle 总量 5,676,810,183 B。全 810 个外层解析成功，format=8。共 1,315 个 UnityFS 目录 entry：822 个 CAB SerializedFile（全部 version 22 / TypeTree enabled）及 493 个外部资源流 entry（resource/ress 等）。
- SerializedFile 对象总计 **457,789**，对象 payload 字节总量 2,008,683,654；类 ID、PathID、CAB、对象偏移、大小、对象名（能由 TypeTree 解出者）列于 `asset_topology.json`。Unity 类别和 classID 均同时保留；未映射的 Unity built-in class 保留为 `Unknown` + 原 classID，不猜名。
- 对所有 MonoBehaviour（含业务脚本/ScriptableObject 风格的 Unity classID 114）和 TextAsset 执行 TypeTree 解码：**81,133** 个（MonoBehaviour 81,005；TextAsset 128），全部无解码错误、`bytes_consumed + trailing_bytes == byte_size`，trailing 总量为 0。值树、对象名、PathID、大小以及每个字段值均在 `data_driven_objects.json`；索引另见 `data_driven_object_field_index.json`。这覆盖 MonoBehaviour/TextAsset 数据，不代表所有 Unity 内建对象都被反序列化或其流资源码流均解码。

## 资产和业务配置拓扑

`asset_topology.json` 为主资产索引，结构为 Bundle → CAB / resource entry → Object；对象含 `path_id`, `class_id`, `type`, `byte_start`, `byte_size`, `name`。每个 Bundle 另含磁盘大小、SHA-256、UnityFS 版本字段；CAB 记录 Unity 版本、SerializedFile 版本、TypeTree 开关、metadata/data offset、type/object 数和对象表。该索引针对两套实际 catalog 根目录；`addressables_catalog.json` 记录 catalog 的目录表、长度前缀字符串、bundle locator 字段证据与 parser 未解决项。

主要数据驱动/可视资产 classID 计数：MonoBehaviour 88,914；TextAsset 128；Texture2D 41,251；Sprite 23,290；Mesh 7,507；Material 1,341；AudioClip 205；Font 37；Shader 71；另有 GameObject 121,947、AssetBundle 811 及其他内建类型。注意 `asset_topology` 统计所有 CAB 对象；`data_driven_objects` 是对数据驱动类的额外解码子集，不是对象总数。

UI 包内实际对象与配置数据可按下列目标文件检索：

- Tiles/layouts：`ui-tileslayouts_assets_all.bundle`（4,185 objects）
- VisualTreeAssets：游戏世界 preload（5,081）、全局 preload（2,005）对象
- Table views：`ui-tableviews_assets_all.bundle`（910）；data collections：`ui-datacollections_assets_all.bundle`（466）；panel IDs：`ui-panelids_assets_all.bundle`（637）
- 另有 `ui-tablefactories`, `ui-dynamiccardcollections`, `ui-tactics`, `ui-match`, `ui-factoryxml` 等配置均逐对象收录。

解析出的顶层 TypeTree 字段键来自真实配置，例如 `m_bindingExpect`、`m_expectRemaps`、`m_placementBindings`、`m_optionalConditions`、`m_gridComponents`、`m_layoutMode`、`m_layoutPreset`、`m_Rules`、`floats`、`dimensions`、`colors`、`strings`、`assets` 等；完整对象级字段和值请以 JSON 为准。`data_driven_object_field_index.json` 将对象按 bundle/CAB/PathID 索引，并给出字段键名和消费长度。这里的字段出现不自动意味着运行时 UI 的最终 binding 成功或解释每个键的应用语义。

## Lattice 与 IL2CPP 静态语义关联（证据范围）

本任务的资产侧数据与仓库已有静态分析成果并列引用：

- `fm27game_import/tracks/t19_gameassembly_disasm/out/lattice_skin_loader_re.json` 和 `REPORT.md`：GameAssembly、`global-metadata.dat`、`il2cpp.usym` 的静态结果确认 `FM.Lattice.SkinCatalog` 字段 `m_skinsRoot, m_registration, m_skins`，`FM.Lattice.SkinManifest` 字段 `Name, Sheets`，以及字面量 `skin.json`；报告也将它们审慎限定为 metadata 候选序列化成员，不擅自推断 serializer 细节。
- `fm27game_import/tracks/t18_unity_typetree_all/out/ui_layouts_architecture.json`：9 组 UI 布局/表格/工厂/数据集/动态卡/战术/比赛/panel ID/factory XML 配置对象与各自 TypeTree 字段结构的先前完整字节级解码结果。
- `fm27game_import/tracks/t03_il2cpp_unity_bridge/out/ui_skin_architecture.json`：已有托管侧 UI / skin 架构索引。

上述资源与 T19/T18 结果组成“资产配置字段 ↔ 托管侧声明/loader”的证据交叉引用；本次没有重新解析 IL2CPP 元数据或 USYM，也没有将任何同名字符串强行关联成一条已闭合的运行时调用/binding 图。UI 面板名到具体游戏数据属性类型、动态 binding 的最终解析目标尚未全部证明，均应视为待验证；不能把所有 UI 属性键都声称已归因到后端数据库字段。

## 方法与边界

脚本复用本仓库 `fm27game_import/lib/` 的 Addressables、UnityFS、SerializedFile v22 和 TypeTree 解析器。bundle 顺序扫描、逐 CAB 对象表解析；对 MonoBehaviour/TextAsset 用 `unity_typetree.deserialize(strict=False)`，因此允许记录 TypeTree 有意未覆盖的尾部，但扫描结果此次全为零尾部。UnityFS 外部资源 entry 仅记录为资源流及大小，不将其冒充 CAB 或宣称已解码纹理/音频像素/采样内容。catalog parser 能确认 bundle locator 字符串与目录结构，不完整还原 Addressables 二进制对象索引；没有猜测 primary key、asset-to-bundle dependency 或 locator provider 关联。

与历史安装目录扫描结果不同，本次目标是用户明确指定的 v27.0.1 路径；现场 count 为 582 + 228 = 810。不要把不同目录/不同安装版本的旧 bundle 数直接合并。本扫描 `scan_errors.json` 为空，810 个 Bundle 状态均为 `ok`。

## 交付物与复核

- `w5_unity_assets_catalog.py`：离线扫描脚本，支持 `--help`、`--selftest`；输入根路径在脚本中集中定义，输出限本 `out/` 目录。若扫描因时限中断，可依据 `.partial.json` 断点续跑。
- `asset_topology.json`：810 bundle / 822 SerializedFile CAB 的完整拓扑索引。
- `addressables_catalog.json`：两份 Addressables v2 catalog 的结构化解析。
- `data_driven_objects.json`：81,133 个 MonoBehaviour/TextAsset TypeTree 解码对象。
- `data_driven_object_field_index.json`：上项字段键/对象导航索引。
- `asset_scan_summary.json`：数量、对象类型、catalog 和字节对齐汇总。
- `scan_errors.json`：扫描错误（当前为空数组）。
- `summarize_w5.py`：从索引重建汇总并校正对象/CAB 计数。

复核命令：

```text
py -V:3.12 -B scratch/w7_datalayer_full/w5_unity_assets_catalog/out/w5_unity_assets_catalog.py --selftest
```

实测通过：810 bundles、457,789 objects、81,133 decoded MonoBehaviour/TextAsset；全部 81,133 个解码对象消费长度与 payload size 完全闭合。