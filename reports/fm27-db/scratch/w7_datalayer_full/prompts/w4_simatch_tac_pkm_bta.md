# W4 — FM27 v27.0.1 比赛、战术、物理与动画数据层全闭合（simatch / tac / pkm / bta / sianim）

## 目标
在主开发仓库 `<fm27-db>` 中，基于已迁入的 T02/T07/T08/T15 成果，把 `<game-root>\Football Manager 27 v27.0.1` 的比赛引擎数据层彻底收尾：
1. **`simatch.fmf` & `simatchshared.fmf`**：全量解析 v27.0.1 中的所有 `.jsb`（198 个 xG 模型、比赛评分/动量/体能/伤病/OOP/定位球表）、`.tac`、`.stra`，并把 T15 剩余未结构化的 27/90 份 `.tac` 尾段以及 `u64` 指令位图、心态/角色/职责字段与 IL2CPP 官方枚举完全对齐。
2. **`test match\match.pkm` 与 `match_female.pkm`**：彻底解析所有区块结构、事件/帧流/球员统计/内嵌战术格式，尽可能提升字节覆盖率至接近 100%。
3. **`ball_physics.bta`**：完整解析 7 张稀疏 3D 表（112,475 行），给出物理量纲与位域（`26/20/10/14/20`）的物理语义验证。
4. **`shared\data\sianim\`**：完整解析 `.amd`、`.cat`（`pack.cat` 5,820 条动作路径）、62 个 JSON、44 个 schema 与 10 套骨架的关联图谱。
5. 产出统一解析脚本、结构化数据摘要 JSON 与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标目录（只读）：
  - `<game-root>\Football Manager 27 v27.0.1\shared\data\simatch.fmf`
  - `<game-root>\Football Manager 27 v27.0.1\shared\data\simatchshared.fmf`
  - `<game-root>\Football Manager 27 v27.0.1\shared\data\sianim\`
  - `<game-root>\Football Manager 27 v27.0.1\data\game_simulation\test match\`
- 已有解码库与报告（优先复用）：
  - `<fm27-db>\fm27game_import\lib\afe_codec.py`
  - `<fm27-db>\fm27game_import\lib\jsb_codec.py`
  - `<fm27-db>\fm27game_import\lib\tac_codec.py` / `tac_semantic.py`
  - `<fm27-db>\fm27game_import\lib\pkm_codec.py`
  - `<fm27-db>\fm27game_import\lib\bta_codec.py` / `bta_bitfields.py`
  - `<fm27-db>\fm27game_import\lib\sianim_codec.py`
  - `<fm27-db>\fm27game_import\lib\il2cpp_enums.py`
  - `<fm27-db>\fm27game_import\tracks\t07_tac_pkm_bta\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t08_sianim_binary\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t15_deep_semantics\out\REPORT.md`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、JSON 数据与最终报告 `REPORT.md` 均写入：
  `<fm27-db>\scratch\w7_datalayer_full\w4_simatch_tac_pkm_bta\out\`
