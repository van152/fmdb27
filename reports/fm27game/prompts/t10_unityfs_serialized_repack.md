# Track T10: Unity 6.3 (`6000.3.18f1-custom`) UnityFS CAB `SerializedFile` 深度解析与无损重打包闭环

## 目标与定位
本任务属于 `<fm27game>` Wave 2「深度打穿」核心攻坚（交给 `gpt-6-luna` 执行），**不做应用层**。
在 T04 已证实全部 813 个 `.bundle`（5.91 GB）均为 UnityFS v8 / LZ4HC / `flags=0x0243` 且无 CRC、全零 16B hash 的基础上，把 **UnityFS 容器 + 内部 CAB `SerializedFile`（Unity 6000.3.18f1）对象树** 彻底打穿，实现：
1. 纯离线 Python 完整解析 UnityFS v8 容器（Header / BlocksInfo / DirectoryInfo / LZ4HC 解压与压缩）。
2. 纯离线 Python 完整解析 Unity 6.3 CAB `SerializedFile`（Header v22+ / TypeTree / ObjectInfo / ScriptTypes / Externals），重点剖析 UI/Skin 与核心资产包：
   - `ui-styles_assets_*.bundle`（USS StyleSheets / ThemeStyleSheet）
   - `ui-backgrounds_assets_*.bundle`（Texture2D / Sprite）
   - 至少 1 个 `MonoBehaviour` / `TextAsset` / `Font` / `AudioClip` bundle
3. 实现 **UnityFS `.bundle` 无损重打包 + 字节/对象级闭环验证**：
   - 解包 → 解析 `SerializedFile` 对象表 → 修改样本对象（或在内存副本中重序列化）→ LZ4HC 重新打包为合法 UnityFS `.bundle` → 再用解析器读回验证对象表与数据完全一致（绝不写入游戏安装目录，所有输出写入 `tracks/t10_unityfs_repack/out/`）。

## 严格红线
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`。
- 纯离线 Python（`py -V:3.12 -B`），不得依赖网络下载第三方包（如需 LZ4 压缩/解压，直接复用 T04 或在 `lib/unityfs_codec.py` 内实现纯 Python LZ4/LZ4HC 或使用系统已安装库）。
- 交付物：
  - `<fm27game>\lib\unityfs_codec.py`（UnityFS v8 读写 + CAB `SerializedFile` 解析器）
  - `<fm27game>\tracks\t10_unityfs_repack\out\unityfs_serialized_spec.json`
  - `<fm27game>\tracks\t10_unityfs_repack\out\ui_styles_objects_dump.json`
  - `<fm27game>\tracks\t10_unityfs_repack\out\REPORT.md` & `DONE.md`
  - `<fm27game>\scripts\t10_verify.py`（支持 `--selftest`，退出码 `0`）。
