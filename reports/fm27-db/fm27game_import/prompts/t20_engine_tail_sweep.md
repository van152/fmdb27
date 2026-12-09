# Track T20: `fm_Data` 引擎启动场景、FMOD 音频 Bank 与 `editor.fmf` 规则编译器结构扫尾（0 盲区收口）

## 工作风格指令
- **放开手脚、把 FM27 8.7 GB 安装目录里所有尚未深度解剖的“边角但关键”底层二进制全部扫成 0 盲区！**
- 纯离线 Python (`py -V:3.12 -B`)；只读 `<steam-lib>\steamapps\common\Football Manager 27`。可复用 `lib/afe_codec.py`, `lib/jsb_codec.py`, `lib/unityfs_codec.py`。

## 四大扫尾目标

### 1. `shared\data\editor.fmf` (200 KB) 深度解剖
- T09 已验证其无损回写；本任务对其内部全部文件（XML/JSB/模板/规则定义/界面约束/验证器）进行深度解析，还原官方 Pre-Game Editor 的规则校验 schema、可编辑实体类型与竞赛规则编辑器内部结构。

### 2. `fm_Data` 主引擎非 bundle 资产与启动管线全解
- 深度解析 `fm_Data\globalgamemanagers`（无扩展名）、`fm_Data\level0`、`fm_Data\boot.config`、`fm_Data\RuntimeInitializeOnLoadManager.json`、`fm_Data\ScriptingAssemblies.json`、`fm_Data\StreamingAssets\aa\settings.json` 以及根目录 `.assets`/`.resS` 之间的依赖图，还原 FM27 Unity 6.3 从启动到加载 Addressables 与 `game_plugin.dll` 的完整初始化链。

### 3. 音频子系统（FMOD / FSB5 / AudioClip `.bundle`）与 `StreamingAssets` 其余文件
- 盘点游戏内全部音频相关资产（`audio-*.bundle` 内的 `AudioClip` / `TextAsset` / FMOD Bank 如有，检查 FSB5 头部、编解码格式如 Vorbis/PCM/ADPCM、采样率与用途分类：球场观众欢呼/裁判哨声/踢球声/UI 音效）。
- 检查安装目录根目录下的其他可执行文件/配置/辅助目录（如 `D3D12/`, `Artifact_Intel/`, `userdata/`, `fm.exe` PE 基本信息只读头、第三方 DLL 清单如 `EOSSDK-Win64-Shipping.dll`, `steam_api64.dll`, `UnityPlayer.dll` 版本信息）。

### 4. FM27 8.7 GB 安装目录「全文件覆盖率审计表」
- 扫描整个 `<steam-lib>\steamapps\common\Football Manager 27`（1,297 个文件，~8.7 GB），把每一个扩展名和子目录精确映射到已完成/进行中的 Track（T01–T20），实证计算**无壳文件字节覆盖率与文件数覆盖率**，确认除了 Denuvo 保护的 `game_plugin.dll` 代码段外是否还有任何未触及的文件格式！

## 交付物与自检
- `<fm27game>\tracks\t20_engine_tail_sweep\out\editor_fmf_deep_spec.json`
- `<fm27game>\tracks\t20_engine_tail_sweep\out\boot_and_audio_spec.json`
- `<fm27game>\tracks\t20_engine_tail_sweep\out\install_coverage_audit.json`
- `<fm27game>\tracks\t20_engine_tail_sweep\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t20_verify.py`（支持 `--selftest`，退出码 `0`）。完成后自行运行确认 `RC=0`。
