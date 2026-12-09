# Track T18: Unity 6.3 通用 TypeTree 反序列化引擎与 FM27 全 UI 布局 / 多媒体资产深解

## 工作风格指令
- **放开手脚、主动打穿通用 TypeTree 递归反序列化引擎**，做到直接把 Unity 6.3 (`6000.3.18f1-custom`) 的任意含 TypeTree 对象（特别是 `MonoBehaviour` UI 布局、`Texture2D`、`Sprite`、`Font`、`AudioClip`、`Mesh`、`Shader`）还原成结构化 JSON！
- 纯离线 Python (`py -V:3.12 -B`)；直接复用 `lib/unityfs_codec.py`（不得破坏 T10 已验收接口，新能力写入 `lib/unity_typetree.py`）。只读 `<steam-lib>\steamapps\common\Football Manager 27`。

## 具体任务
1. **通用 Unity 6.3 TypeTree 递归反序列化器 (`lib/unity_typetree.py`)**：
   - 支持全部标准原始类型（`SInt8/16/32/64`, `UInt8/16/32/64`, `float`, `double`, `bool`, `string`, `TypelessData`, `Array`, `vector`, `pair`, `map`, `PPtr<*>`）以及 4-byte 对齐标志（`kAlignBytesFlag = 0x4000`）。
   - 支持直接从 UnityFS `.bundle` 中的 CAB `SerializedFile` 读取任意对象并按 TypeTree 反序列化为 Python dict/JSON。
2. **彻底解构 FM27 UI 布局配置（取代旧版 FM XML 面板的核心 `MonoBehaviour` bundles）**：
   - 在 `fm_Data\StreamingAssets\aa\StandaloneWindows64\` 下扫描并解码以下核心 UI 配置包中的对象结构与样例：
     - `ui-tileslayouts*.bundle`、`ui-tableviews*.bundle`、`ui-tablefactories*.bundle`
     - `ui-datacollections*.bundle`、`ui-dynamiccardcollections*.bundle`
     - `ui-tactics*.bundle`、`ui-match*.bundle`、`ui-panelids*.bundle`、`ui-factoryxml*.bundle`
   - 梳理 FM27 用 Unity ScriptableObject/MonoBehaviour 替代旧版面板 XML 的完整数据架构。
3. **全资产类型抽样解码覆盖（Texture2D / Sprite / Font / AudioClip / Mesh / Shader）**：
   - 从真实 `.bundle` 中各抽取代表性对象完成结构解码：
     - `Texture2D`（宽、高、TextureFormat 如 BC7/DXT5/RGBA32、MipCount、StreamData `.resS` 偏移与大小）
     - `Sprite`（Rect、Border、Pivot、Atlas 引用）
     - `AudioClip`（采样率、声道、压缩格式/FSB5 魔数验证、`.resS` 引用）
     - `Mesh`（顶点数、子网格、VertexData 通道布局、骨骼权重）
     - `Font` / `TextAsset` / `Shader`
4. **交付物与自检**：
   - `<fm27game>\lib\unity_typetree.py`
   - `<fm27game>\tracks\t18_unity_typetree_all\out\ui_layouts_architecture.json`
   - `<fm27game>\tracks\t18_unity_typetree_all\out\asset_types_decoded_samples.json`
   - `<fm27game>\tracks\t18_unity_typetree_all\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t18_verify.py`（支持 `--selftest`，独立验证通用 TypeTree 反序列化在全部 6 大资产类型 + UI 布局 bundle 上解析无报错且字节消耗严格对齐，退出码 `0`）。完成后自行运行确认 `RC=0`。
