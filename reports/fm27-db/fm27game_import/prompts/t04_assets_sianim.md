# T04 — FM27 Unity Addressables 3D/2D 资产包 & `sianim` 动作骨骼表情系统全量测绘

先阅读 `<fm27game>\AGENTS.md` 并严格遵守所有只读边界与隔离规则。

## 任务目标（深度长任务）
你是 **Track 04** 负责人，独占写路径：`scripts/t04_verify.py`、`tracks/t04_assets_sianim/`。
FM27 转向 Unity 后，所有 3D 球场、草皮、奖杯、观众、过场动画、角色模型、官方球员头像/球衣以及 UI 样式资源全迁入了 Unity Addressables `.bundle`，同时 `shared/data/sianim/` 下放了一整套全新动作状态机与骨骼表情 JSON。

你的任务是**纯静态**完成 FM27 资产层与动画层的深度解包分析与 Modding 可行性测绘：

## 具体工作项
1. **Unity Addressables `.bundle` 深度扫描与 UnityFS 头解析**：
   - 扫描 `fm_Data/StreamingAssets/aa/StandaloneWindows64/` 与 `fm_Data/StreamingAssets/AddrData/`（以及 `aa/` 根目录下的 `catalog.*`、`settings.json`）下的全部 `.bundle` 文件。
   - 编写纯 Python **UnityFS 文件头与目录块解析器**（解析 signature `UnityFS`、format version、Unity 版本号、压缩标志 LZ4/LZ4HC/LZMA、blocksInfo 与 directoryInfo 内部 CAB 文件列表；如环境中未装 `lz4`，可只解析未压缩头或用纯 Python LZ4 block 解压实现，非常短小约 30 行即可！）。
   - 按领域完整分类全部 `.bundle`：球场/草皮、奖杯、角色/球衣、观众、过场动画、UI/皮肤、球员头像/授权包（`AddrData`）、光照/环境等，统计体积、数量、Unity 版本、压缩算法和内部 CAB 资产清单。
   - 解析 `catalog`（如果是 JSON 或二进制 catalog），建立 **Addressables Key ↔ Bundle 文件** 映射摘要（尤其是 UI/皮肤、球场、奖杯、头像的关键 Key 模式）。
2. **`shared/data/sianim/` 动作、骨骼与面部表情系统全量分析**：
   - 完整解析 `shared/data/sianim/` 下全部目录（`schemas/`、`skeletons/`、`skeletons_dev_ui_data/` 以及任何其他子目录）。
   - 汇总全部动作 schema（如 `kick_skill_flair.json`, `tackle_two_footed_lunge.json`, `referee_give_card.json` 等）的字段结构、参数范围、事件触发点。
   - 对比男足（`male`）与女足（`female`）、球员（`player`）与教练（`manager`）的骨骼层级、关节数量、面部表情 BlendShape/骨骼驱动清单。
3. **FM27 3D/2D 资产与动画 Modding 可行性评估**：
   - 给出清晰的替换/重打包路径（Unity 版本对齐、LZ4 压缩标志、Addressables Catalog CRC/Hash 校验机制分析——检查 `settings.json`/`catalog` 是否开启 CRC 校验！）。

## 必须交付物
1. `<fm27game>\scripts\t04_verify.py`（支持 `--build` 和 `--selftest`，校验全部 `.bundle` UnityFS 头解析成功、`sianim` 全量 JSON 解析成功、`RC=0`）。
2. `<fm27game>\tracks\t04_assets_sianim\out\bundles_catalog.json`（全量 Bundle 清单、分类统计、Unity 版本、压缩类型、CAB 目录样例）。
3. `<fm27game>\tracks\t04_assets_sianim\out\sianim_catalog.json`（全量动作 Schema、男女/教练骨骼与表情对比）。
4. `<fm27game>\tracks\t04_assets_sianim\out\modding_feasibility.json`（CRC/Hash 校验检查、Catalog 结构、可替换资产清单）。
5. `<fm27game>\tracks\t04_assets_sianim\out\REPORT.md`（简体中文深度资产与动画系统分析报告）。
6. `<fm27game>\tracks\t04_assets_sianim\out\DONE.md`

完成后请运行 `py -V:3.12 -B scripts/t04_verify.py --selftest` 确认 `RC=0` 后再结束。
