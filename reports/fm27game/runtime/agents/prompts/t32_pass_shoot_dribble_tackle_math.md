# Track T32-02: 传球/射门/盘带/抢断/争顶核心概率与物理判定公式解析

## 目标
延续前序 `t27_match_ai_decision_pass_shoot` 与 `t28_simatch_jsb_tables_full_extract`，从 `.jsb` 权重和 `simatch` 根指针 `0x586B5B8` 深入 C++ 消费函数，还原五大核心对抗的原始数学公式：
1. **传球**：传球目标评分、球速/弧线、准确度误差分布（Passing / Vision / Technique / Composure / Decisions + 压迫/逆足惩罚）。
2. **射门**：射门选择、命中门框与偏出误差、球速与弧线（Finishing / Long Shots / Composure / Technique / Balance + 角度/距离/逆足）。
3. **盘带与过人**：带球变向成功概率（Dribbling / Agility / Acceleration / Flair vs Tackling / Anticipation / Positioning / Pace）。
4. **抢断与拦截**：下脚时机、断球成功与犯规转化概率。
5. **空中争顶**：起跳高度与胜负判定（Jumping Reach / Heading / Strength / Bravery / Height）。

## 必须产出的文件（写入 `<fm27game>\tracks\t32_pass_shoot_dribble_tackle_math\out\`）
1. `REPORT.md`
2. `me_core_duels_formulas.json`
3. `verify_me_core_duels_live.py`
4. `verify_result.json`
5. `DONE.md`

## 环境与原始材料（全部只读）
- 项目根目录：`<fm27game>`
- 已有 T25–T29 总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`（先快速扫一眼，避免重复已证结论，直接站在已有 RVA/单件/对象池肩膀上深挖）
- 离线数据层已完成（不要重复做文件格式/数据层研究），参考索引：`<fm27-db>\README.md` 与 `<fm27-db>\docs\FM27_FIELD_DICTIONARY.md`
- 目标原生模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build `26797085`，406,938,072 B，`SizeOfImage = 0x1849A000`）
- 目标 Unity IL2CPP 模块：`<game-root>\Football Manager 27\GameAssembly.dll` 与 `<game-root>\Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat`
- 比赛引擎包：`<game-root>\Football Manager 27\data\simatch.fmf`（前序已提取 7 大 `.jsb` 表在 `<fm27game>\tracks\t28_simatch_jsb_tables_full_extract\out\`）
- 实机运行进程：`fm.exe` **PID `29412`**（`module_base = 0x7ff9bede0000`，存档日期 `2027-d305` / `0x7eb0131`）
- 核心工具：
  - 极速 mmap 静态分析：`<fm27game>\scripts\t25_re_toolkit.py`（`rtti / vtable / vtable-name / disasm / xref-call / xref-data / pdata / read-f32`）
  - 实机只读内存单通道代理：`<fm27game>\scripts\t25_live_broker.py`（支持 `--pid 29412`）
  - RTTI 全表：`<fm27game>\runtime\live_t25\rtti_all.txt`
  - 活跃对象池清单：`<fm27game>\tracks\t25_live_singletons_pools\out\`

## 硬性要求
1. **只做游戏原始逻辑解析**（公式、状态机、权重表、阈值、条件分支、RVA、反汇编与实机验证），不做数据层格式研究，不做应用层 UI/工具封装。
2. **只读安全**：严禁调试器/断点/写内存/全进程 dump；实机验证通过 `t25_live_broker.py --pid 29412` 或只读 Win32 ReadProcessMemory。
3. **证据零编造**：所有公式/常量/偏移/RVA 必须来自真实反汇编/IL2CPP 反编译与实机或二进制核验；未闭合边界请诚实标注。
4. **统一验证结果 schema**：`verify_result.json` 顶层必须包含 `"all_pass": true/false`、`"checks": [...]`、`"summary": {"total": N, "passed": P, "failed": F}`，方便统一回归审计。
