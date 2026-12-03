# W4 — FM27 比赛、战术、物理与动画数据层汇总

## 执行边界与复现

仅离线读取 `cfg.GAME_DIR` 下 FM27 v27.0.1 资源；未启动游戏/编辑器，未写入安装目录。统一脚本：`scripts/w4_simatch_full.py`。汇总数据：`w4_simatch_tac_pkm_bta_summary.json`。运行：

```text
py -V:3.12 -B scripts/w4_simatch_full.py --help
py -V:3.12 -B scripts/w4_simatch_full.py --selftest
py -V:3.12 -B scripts/w4_simatch_full.py
```

既有独立复核也已执行并通过：`tools/game_engine/scripts/t07_verify.py --selftest`、`t15_verify.py --selftest`、`t08_verify.py --selftest`。输出级别为离线结构闭合证据，**没有 L4**。

## 结果

- `simatch.fmf` 与 `simatchshared.fmf` 均成功读取：260 与 75 个归档成员；合计 228 个 `.jsb`、90 个 `.tac`、11 个 `.stra`。90 TAC、11 STRA 均通过现有结构解析及编码回写逐字节验证。227 个 JSB 成功逐 token 解析并闭合；`simatch/qme_distribution_data.jsb` 在偏移 40999 遇到解析器未覆盖的 `0x00`（当前解析状态标为 `held_parse_error`，原始尺寸和 SHA-256 已保留），不跳过该字节或宣称其闭合。JSB 各成员节点类型与常见字符串见 JSON。
- `match.pkm`、`match_female.pkm` 均可解析并原样重组；逐成员尺寸、SHA-256 和解析结果写入 JSON。此项证明的是字节 roundtrip，不代表事件/帧流语义已解出。比赛时间轴、事件统计和比分字段仍按 T07/T15 结论保持未确认。
- `ball_physics_22_0_5_0.bta` 解析为 7 表、112,475 行。轴样本数、表偏移、行数、打包 word 数都已记录。T15 对位宽的独立结论为表 0/2/4/5/6 的 26/20/10/14/20 位低字段单调边界；表 1/3 无数据。单位、物理量映射及表轴空间顺序仍未知，不伪称物理量纲闭合。
- `sianim` 遍历到 71 个文件：动画资源 8 个 AMD/CAT、44 个 schema JSON、10 个 skeleton JSON、其余 JSON/XML 配置。AMD/CAT 可复验字段及各文件 SHA-256 入 JSON；`pack.cat` 路径目录由当前统一脚本提取 5,819 个名称。T08 既有独立清单记为 5,820 条；当前解析器统计与之相差 1，作为待核差异保留，不能无证据宣称已完全对齐。10 个骨架配置及 44 个 schema 的摘要已按路径列出，但 schema feature→骨架/AMD/CAT clip 的语义连接关系未被建立。CAT clip 内部、AMD-CAT 对应及动作/骨骼轨道语义未破译。

## 尚未完成的语义闭合（明确保留）

1. TAC 未结构化尾段仍有结构分支/候选引用表未完全解释；`u64` 后缀位图、心态字节、角色/职责及指令位不应仅凭相似整数值与 IL2CPP 枚举强行对齐。现有 T15 中相应解释仍含 hypothesis，未取得带标签的单变量控制证据。
2. PKM 未确认所有未知区间为事件/帧流，不能主张“比赛数据层 100% 语义覆盖”。
3. BTA 的字段位宽闭合不等于物理语义验证；缺轴单位、标定和独立量纲样本。
4. sianim 的词法目录和配置摘要不构成 clip 到 schema、骨架的引用图闭合。

因此，本交付完成的是可复现统一盘点、已知结构解析和既有证据汇集；对目标提出的所有层面“彻底收尾/全语义闭合”不作虚假完成声明。