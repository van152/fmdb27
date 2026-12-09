# Track T34-03: 球探知识增长/遗忘曲线、考察速度与焦点招募（Recruitment Focus）逻辑解析

## 目标
延续前序 `t26_scouting_stars_reputation`（已定位 `SCOUT_MANAGER=0x586CDD8`、`KNOWLEDGE_ARRAY=0x586C200`），还原球探系统的全部动态逻辑：
1. **国家/地区知识曲线**：球探 Adaptability、考察天数、俱乐部卫星链接（Affiliate）如何提升知识百分比（0–100%），以及停止考察后的每日遗忘衰减公式。
2. **考察进度与报告解锁**：从 0% 到 100% 知识所需比赛场次/天数，以及属性区间逐级揭晓的阈值。
3. **焦点招募（Recruitment Focus）与球探包（Scouting Package）**：AI 球探如何按优先级筛选候选池、过滤预算/意愿并生成推荐列表。

## 必须产出的文件（写入 `<fm27game>\tracks\t34_scouting_knowledge_focus_ai\out\`）
1. `REPORT.md`
2. `scouting_knowledge_focus_catalog.json`
3. `verify_scouting_focus_live.py`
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
