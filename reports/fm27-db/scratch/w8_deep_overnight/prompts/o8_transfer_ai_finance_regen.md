# O8 — FM27 v27.0.1 转会 AI / 球员身价估值 / 青训 Regen 生成与财政规则静态逆向

## 目标
深入 `v27.0.1` `game_plugin.dll` 与配置/数据库层，系统逆向 FM27 生涯模拟侧的四大核心子系统：
1. **球员身价与薪资估值（Transfer Value & Wage Demand）**：定位身价计算、年龄/CA/PA/声望/合同剩余年限/联赛声望修正系数与静态表。
2. **AI 转会决策与谈判（Transfer AI）**：定位 AI 俱乐部引援评分、报价策略、违约金/分期/浮动条款评估函数。
3. **青训新人（Regen / Newgen）生成机制**：定位国家青训评分（Youth Rating）、俱乐部青训招募/设施/青训主管性格对生成球员 PA 分布、位置与性格的影响逻辑。
4. **球探知识与隐藏属性揭示 / 财政 FFP 规则**：定位球探星级评估偏差与财政收支关键逻辑。
5. 产出函数 RVA 索引 JSON、关键常量表提取、伪代码分析与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标文件（只读）：
  - `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
  - `<game-root>\Football Manager 27 v27.0.1\data\game_simulation\`
  - `<game-root>\Football Manager 27 v27.0.1\shared\data\`
- 已有研究资产：
  - `<fm27-db>\scratch\w7_datalayer_full\w3_fmf_jsb_xml_all\out\keyword_screen.json`
  - `<fm27-db>\scratch\w7_datalayer_full\w6_il2cpp_data_schema_bridge\out\il2cpp_enums_all.json`
  - `<fm27-db>\reports\w6_master_summary.md`
  - `<fm27-db>\fm27game_import\lib\x64_static_probe.py`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o8_transfer_ai_finance_regen\out\`
