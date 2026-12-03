# W5 — FM27 v27.0.1 Unity 资产层、Addressables 与 UI 数据绑定全解析

## 目标
在主开发仓库 `<BYOG_PATH> 中，针对 `<BYOG_PATH> v27.0.1\fm_Data\` 完成 Unity 资产与前端配置数据层的全量扫描、语义解析与索引化：`
1. 全量解析 Addressables `catalog.bin` / `catalog_info.bin`、核心 `SerializedFile`（v22）以及全部 UnityFS v8 `.bundle`（800+ 文件），构建 `v27.0.1` 完整资产拓扑清单（Bundle → CAB → PathID → Type → Name/Size）。
2. 利用 TypeTree 通用反序列化，深度提取所有数据驱动类 `MonoBehaviour` / `ScriptableObject` / `TextAsset`（包含 UI 样式表、Lattice `skin.json`、界面绑定配置、表格/列定义、图标/资源映射、FSB5 音频清单），检查里面包含的所有业务数据表与 UI 属性绑定键。
3. 结合 `il2cpp.usym` 与 `global-metadata.dat`，建立“UI 面板 / ScriptableObject ↔ 绑定属性键/数据类型”的映射清单。
4. 产出资产总索引 JSON、关键配置提取结果、可复跑脚本与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标目录（只读）：`<BYOG_PATH> v27.0.1\fm_Data\`
- 已有解码库与报告（优先复用）：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、资产索引 JSON 与最终报告 `REPORT.md` 均写入：
  `<BYOG_PATH>`
