# T18：Unity 6.3 TypeTree 递归反序列化与 FM27 UI / 资产解码

## 1. 安全范围与实现

- 游戏安装目录 `<steam-lib>\steamapps\common\Football Manager 27` 只读；本次仅读取 `<steam-lib>\steamapps\common\Football Manager 27\fm_Data\StreamingAssets\aa\StandaloneWindows64` 下 bundle，所有生成文件位于仓库 `tracks/t18_unity_typetree_all/out/`。未运行游戏、未连接进程，也未使用网络或第三方 Python 包。
- 新实现位于 `lib/unity_typetree.py`；未修改 `lib/unityfs_codec.py` 的 T10 接口。使用其 UnityFS 解块、CAB 提取、SerializedFile v22 TypeTree 结构结果，并实现递归值解析、四字节 AlignBytes、标准标量、string、TypelessData、Array/vector/map/pair、PPtr 与 managed-reference 动态类型树。
- 合成二进制自测：148 字节，覆盖 `SInt8/16/32/64, UInt8/16/32/64, float, double, bool, string, TypelessData, Array/vector, pair, map, PPtr, AlignBytes`；解析消费 148 字节，尾随 0。

## 2. 九组 UI MonoBehaviour 配置包

- 对 9 个指定 bundle 的所有 CAB 对象逐个执行 strict TypeTree 解析：对象 6869 个、payload 合计 6873736 字节；各对象 `bytes_consumed == byte_size`，尾随字节总数=0。每个文件的对象 pathID、CAB/File offset、大小、SHA-256、名字、类型树字段与脚本 PPtr 均见 `ui_layouts_architecture.json`。
- UI bundle 清单与对象数：
  - `ui-tileslayouts_assets_all.bundle`：对象 4198，MonoBehaviour 4197，classID 分布 `{'114': 4197, '142': 1}`，TypeTree schema 13 种。CAB `CAB-ee9fb57ee732c9abd565f5c4171f2bad`，CAB size=2985068，metadata 消耗 167581/167581。
  - `ui-tableviews_assets_all.bundle`：对象 914，MonoBehaviour 913，classID 分布 `{'114': 913, '142': 1}`，TypeTree schema 8 种。CAB `CAB-e07a449f01944735267ad1be62a816bc`，CAB size=1845108，metadata 消耗 49511/49511。
  - `ui-tablefactories_assets_all.bundle`：对象 279，MonoBehaviour 278，classID 分布 `{'114': 278, '142': 1}`，TypeTree schema 8 种。CAB `CAB-63c7c2acb30ad7cd8aecae6bec467f34`，CAB size=873640，metadata 消耗 40048/40048。
  - `ui-datacollections_assets_all.bundle`：对象 468，MonoBehaviour 467，classID 分布 `{'114': 467, '142': 1}`，TypeTree schema 9 种。CAB `CAB-fbd8ce9e6cc93af60c3ba729b8162702`，CAB size=563444，metadata 消耗 37874/37874。
  - `ui-dynamiccardcollections_assets_all.bundle`：对象 114，MonoBehaviour 113，classID 分布 `{'114': 113, '142': 1}`，TypeTree schema 6 种。CAB `CAB-6cd0f6de58f6094ea51f0aac5351ca9f`，CAB size=639888，metadata 消耗 48045/48045。
  - `ui-tactics_assets_all.bundle`：对象 211，MonoBehaviour 210，classID 分布 `{'114': 210, '142': 1}`，TypeTree schema 7 种。CAB `CAB-3334bbe2d7ac7af32e86413e81ff46ff`，CAB size=181748，metadata 消耗 65165/65165。
  - `ui-match_assets_all.bundle`：对象 50，MonoBehaviour 49，classID 分布 `{'114': 49, '142': 1}`，TypeTree schema 3 种。CAB `CAB-3fc72348d513e9a6f415bedde9fc935e`，CAB size=28528，metadata 消耗 8861/8861。
  - `ui-panelids_assets_all.bundle`：对象 631，MonoBehaviour 630，classID 分布 `{'114': 630, '142': 1}`，TypeTree schema 4 种。CAB `CAB-e16c6056a53390e132761eee07a04286`，CAB size=239304，metadata 消耗 25941/25941。
  - `ui-factoryxml_assets_all.bundle`：对象 4，MonoBehaviour 3，classID 分布 `{'114': 3, '142': 1}`，TypeTree schema 2 种。CAB `CAB-cc1d22088968aacb56699b2b753e6fc2`，CAB size=5652，metadata 消耗 4337/4337。
- 可观测的数据架构是多类 classID=114 MonoBehaviour 对象：Unity 基类层含 `m_GameObject`、`m_Script`、`m_Name` 等 PPtr/标识字段，之后按各 MonoScript TypeTree 追加配置字段；对象名、脚本 pathID、每种 schema 的字段名和样例值均逐包留档。表格、工厂、数据集合、动态卡片、战术、比赛、面板 ID 与 tiles layout/factory XML 不是一个统一字段结构，而是不同 MonoBehaviour schema 集合。
- `ManagedReferencesRegistry` 不是当作不透明字节跳过：按 CAB `reference_types` 将 RefIds 展开为带 rid/runtime type/data 的结构。字节精确验证覆盖其真实出现的 UI 配置对象。字段含义仅按 TypeTree 中的名称记载，没有依靠猜测补语义。

## 3. 真实 bundle 资产类型样例

- **Texture2D**：`ui-backgrounds_assets_.bundle`，classID=28，pathID=-8742488337804782581，payload=240 bytes，strict 消耗=240 bytes，对象名=`fm27_skin_uefa-womens-champions league`。
  - 3840×2160，TextureFormat=10 (DXT1)，mips=1；外置流={'path': 'archive:/CAB-d4dfddb366121e50e6f91feb55a21597/CAB-d4dfddb366121e50e6f91feb55a21597.resS', 'offset': 0, 'size': 4147200}，范围验证 `{'entry': 'CAB-d4dfddb366121e50e6f91feb55a21597.resS', 'entry_size': 130917168, 'range_valid': True}`。
- **Sprite**：`ui-icons_assets_1x.bundle`，classID=213，pathID=-9221275919938358267，payload=484 bytes，strict 消耗=484 bytes，对象名=`proposal-offer-made-transfer-pending_small_1x`。
  - Rect={'x': 0.0, 'y': 0.0, 'width': 16.0, 'height': 16.0}，Border={'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 0.0}，Pivot={'x': 0.5, 'y': 0.5}，SpriteAtlas PPtr={'file_id': 2, 'path_id': -671216938452494957}，AtlasTags=['FMImages_1x']。
- **Font**：`ui-fonts_assets_bundesliga.bundle`，classID=128，pathID=1609126561607276364，payload=82154 bytes，strict 消耗=82154 bytes，对象名=`DFLCondensed-bold`。
  - FontSize=16.0，LineSpacing=19.520000457763672，CharacterSpacing=0；FontData 长度=82016，SHA-256=5fcd84cc8bff87a0681484b7c144936b039006c5299e1457417b1e93a3ff3188。
- **AudioClip**：`audio_assets_all.bundle`，classID=83，pathID=-9212467709342287753，payload=172 bytes，strict 消耗=172 bytes，对象名=`FM_crowd_boos_strong`。
  - channels=1，frequency=48000，duration=11.769332885742188s，compressionFormat=2；resource={'path': 'archive:/CAB-4872e92357ef4a1a3d0e31ec6ba1d7bc/CAB-4872e92357ef4a1a3d0e31ec6ba1d7bc.resource', 'offset': 0, 'size': 317888}，字节魔数 `FSB5`，FSB5=True。
- **Mesh**：`art-characters-male-player_assets_all.bundle`，classID=43，pathID=-9149830993916063500，payload=85460 bytes，strict 消耗=85460 bytes，对象名=`TrackTopSubstitute_Male_01_LOD0`。
  - 顶点=898，VertexData bytes=68256，通道数=14，SubMesh=1，BindPose=86；显式压缩骨骼权重项=0，可变权重数组项=0。
- **Shader**：`match-crowd_assets_assets_data_match_crowd_fm27_runtime.bundle`，classID=48，pathID=-8792893046554719599，payload=90728 bytes，strict 消耗=90728 bytes，对象名=``。
  - platforms=1，属性=13，依赖=2，压缩 blob 字节数=76731。属性名样本见资产 JSON。
- **TextAsset**：`initscene-assets_assets_all.bundle`，classID=49，pathID=-5385084587632863328，payload=136 bytes，strict 消耗=136 bytes，对象名=`LineBreaking Leading Characters`。
  - TextAsset 字段 `['m_Name', 'm_Script']`，脚本字符串字符数=38；内容预览保存在 JSON。

## 4. 自检与交付物

- `py -V:3.12 -B scripts/t18_verify.py --selftest`：UI 全对象 strict 解析、6 大资产类及额外 TextAsset 样本解析、合成原始类型/容器/对齐测试均通过。
- `out/ui_layouts_architecture.json`：九组 bundle 的全部对象和 schema 目录、MonoBehaviour 样例、managed-reference schema。
- `out/asset_types_decoded_samples.json`：真实 Texture2D/Sprite/Font/AudioClip/Mesh/Shader/TextAsset 结构化样例。
- `out/strict_decode_coverage.json`：逐对象/样例消费长度和严格字节对齐记录。

## 5. 边界说明

- 抽样资产的流数据按 UnityFS 目录 entry 与序列化的路径/offset/size 做范围交叉验证；TextureFormat 保留数值，名称仅对已列出的常见 Unity 格式 ID 使用常规标签。AudioClip 的 FSB5 结论来自 resource 起点的实际 4 字节 `FSB5`。
- Mesh 样例如 `m_CompressedMesh.m_Weights` 或 `m_VariableBoneCountWeights` 为零，仅报告 TypeTree 实际解出的零项，不将 BindPose/vertex channels 臆测成权重值。TypelessData 输出长度、SHA-256 和前缀摘要，reader 仍消费完整原始范围。
