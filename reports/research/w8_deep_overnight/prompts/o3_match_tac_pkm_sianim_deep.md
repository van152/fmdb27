# O3 — 比赛数据层硬骨头专项突破（qme JSB / TAC 尾段 / PKM 区块 / sianim 动作图谱）

## 目标
针对 W4 明确列出的 4 个未闭合硬骨头做深度专项逆向与修复：
1. **修复 `simatch/qme_distribution_data.jsb` 偏移 40999 的 `0x00` 缺口**：分析该字节上下文与 TLV 语义，补齐 `jsb_codec.py`，实现 `simatch.fmf` + `simatchshared.fmf` 全部 228/228 个 `.jsb` 100% 字节无损闭合。
2. **`.tac` / `.stra` 深度闭合**：彻底拆解 90 份 `.tac` 中剩余 27 份未结构化的尾段分支；结合 `il2cpp_enums_all.json` 与 `GameAssembly.dll` / `game_plugin.dll` 静态字符串与常量，进一步实证 `u64` 指令位图、心态、角色/职责与定位球段结构。
3. **`match.pkm` & `match_female.pkm` 深度拆解**：对所有未解释区块做结构扫描、压缩/编码探测、时间戳/事件 ID/球员索引分布分析，尽可能解析比赛事件/帧流与统计块。
4. **`sianim` 闭环**：核清 `pack.cat` 5,819 vs 5,820 的 1 条差异；解析 `.amd`/`.cat` clip 二进制表头与载荷结构，尝试打通 `44 schema ↔ 10 skeleton ↔ pack.cat 动作路径` 的交叉引用图谱。
5. 产出改进后的解析脚本、验证测试与详尽技术报告 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标游戏目录（只读）：`<BYOG_PATH> v27.0.1\`
- 已有产出与库：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH> `tac_codec.py`, `tac_semantic.py`, `pkm_codec.py`, `bta_codec.py`, `sianim_codec.py`）`
  - `<BYOG_PATH>`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<BYOG_PATH>`
