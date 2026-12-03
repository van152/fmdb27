# W3 — FM27 v27.0.1 全部 `.fmf` / `.jsb` / `.dbc` / `.lnc` / `.edt` / XML 全量解包与语义总表

## 目标
在主开发仓库 `<BYOG_PATH> 中，对 `<BYOG_PATH> v27.0.1` 中除比赛专用外的所有配置/规则/本地化/模板数据文件完成 100% 解包、语义解码与清单化：`
1. 覆盖全部 `.fmf` 归档：`achievements.fmf`、`constants.fmf`、`filters.fmf`、`languages.fmf`、`leaderboards.fmf`、`media.fmf`、`profanity_filter.fmf`、`settings.fmf`、`store.fmf`、`training.fmf`、`editor.fmf`、`simatchshared.fmf`、`tables.fmf` 等，全部在 `v27.0.1` 上解码为结构化 JSON/清单并验证无损。
2. 覆盖 `shared\data\sicomps\comps.dbc`、`data\game_simulation\versus comps\*.xml`、`shared\data\database\db\2700\{dbc,edt,lnc}`、`data\game_simulation\templates\user_folder\languages\example.ltf`（及 21 语言 `.ltc`）。
3. 重点筛查：
   - 所有 `.jsb` 与 XML 中是否藏有训练参数、能力/声望/转会/财务/AI 常量与权重表；
   - `v27.0.1` 相比早期 FM27 构建在 `.fmf` / `.jsb` / `.dbc` 上有哪些实际数据改动；
   - 产出全量配置数据总目录 JSON、关键表提取结果、可复跑脚本与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标目录（只读）：
  - `<BYOG_PATH> v27.0.1\data\`
  - `<BYOG_PATH> v27.0.1\shared\data\`
- 已有解码库（优先复用）：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、解包索引 JSON 与最终报告 `REPORT.md` 均写入：
  `<BYOG_PATH>`
