# Track T31-03: FM27 有球/无球（IP/OOP）战术逻辑与 3D 比赛事件状态机桥接解析

## 目标
解析 FM27 新引入/强化的有球（In-Possession）与无球（Out-of-Possession）双阵型战术逻辑，以及 3D 比赛逻辑事件向 Unity 表现层的状态机桥接：
1. 在 `game_plugin.dll` 与 `GameAssembly.dll` 中定位 IP/OOP 阵型校验、角色冲突检查、阵型切换触发条件与球员位置适应度折算逻辑（结合前序 `t28_live_role_registry_539_dump` 和 `t28_simatch_jsb_tables_full_extract` 中的 `oop_attributes_scoring.jsb` / `oop_pitch_proximity_scores.jsb`）。
2. 定位 3D 比赛核心事件枚举（传球、射门、扑救、犯规、越位、角球、换人、天气变化）在 `game_plugin.dll` 与 IL2CPP 中的消费与状态机流转逻辑。
3. 编写只读验证脚本在实机 PID `29412` 与静态二进制中核验相关表、常量与 RVA。

## 必须产出的文件（写入 `<fm27game>\tracks\t31_tactics_ip_oop_and_match_event_bridge\out\`）
1. `REPORT.md`
2. `ip_oop_match_bridge_catalog.json`
3. `verify_ip_oop_bridge_live.py`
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
