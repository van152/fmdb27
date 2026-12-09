# Track T11: Unity 6.3 (`6000.3.18f1-custom`) `SerializedFile` & `.assets` / `.bundle` 对象级深度破译

## 严格环境与离线规则
- **STRICT RULE: Pure offline local Python (`py -V:3.12 -B`) ONLY. NEVER run curl, wget, pip install, web search, or ANY network request.**
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入、不启动游戏）。
- 所有输出写入 `<fm27game>\tracks\t11_unity_serialized\out\`，可复用库写入 `<fm27game>\lib\unity_serialized.py`，自检脚本写入 `<fm27game>\scripts\t11_verify.py`。
- 严禁编造字段；所有偏移、ClassID、TypeTree 节点必须来自真实二进制解析。

## 目标文件
1. 主工程非 bundle 资产文件：
   - `fm_Data\globalgamemanagers.assets` (1.79 MB) + `.resS` (3.98 MB)
   - `fm_Data\resources.assets` (1.19 MB) + `.resS` (1.52 MB)
   - `fm_Data\sharedassets0.assets` (0.35 MB)
2. Addressables UnityFS v8 `.bundle` 样本（可复用 `tracks\t04_assets_sianim\out\bundles_catalog.json` 中的路径和纯 Python LZ4 解压思路）：
   - `ui-styles_assets_*.bundle`（USS 样式表 / ThemeStyleSheet）
   - `ui-backgrounds_assets_*.bundle`（Texture2D / Sprite）
   - `ui-fonts_assets_*.bundle` 或任意 Font / Audio / TextAsset / MonoBehaviour bundle（至少抽样 10 个不同类型 bundle）

## 具体任务
1. **Unity 6.3 (`6000.3.18f1-custom`) `SerializedFile` 解析器 (`lib/unity_serialized.py`)**：
   - 解析 `SerializedFileHeader`（v22+ 大头/小头布局、metadata_size、file_size、version、data_offset、endianess）。
   - 解析 `unity_version`、`target_platform`、`enable_type_tree`、`types`（ClassID、ScriptTypeIndex、OldTypeHash、完整 TypeTree 节点与字符串表）、`objects`（PathID、byte_start、byte_size、type_id）、`script_types`、`externals`。
   - 特别解析 `ui-styles_assets_*.bundle` 中的 `StyleSheet` / `ThemeStyleSheet` 对象二进制结构（提取 USS selectors、properties、strings、floats、colors 等真实样式数据，证明 FM27 皮肤样式可被纯离线完整解析！）。
   - 解析 `globalgamemanagers.assets` 中的核心全局配置对象（PlayerSettings、BuildSettings、GraphicsSettings、TagManager、ResourceManager 等）。
2. **产物与自检**：
   - `<fm27game>\lib\unity_serialized.py`
   - `<fm27game>\tracks\t11_unity_serialized\out\serialized_file_spec.json`
   - `<fm27game>\tracks\t11_unity_serialized\out\global_managers_dump.json`
   - `<fm27game>\tracks\t11_unity_serialized\out\ui_styles_parsed_sample.json`
   - `<fm27game>\tracks\t11_unity_serialized\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t11_verify.py`（支持 `--selftest`，独立验证 3 个 `.assets` + ≥10 个 `.bundle` 内 CAB `SerializedFile` 解析与 `StyleSheet` 样本提取，退出码 `0`）。完成后自行运行确认 `RC=0`。
