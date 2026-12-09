# Track T30-01: T25–T29 逻辑轨道收尾修复与统一回归审计加固

## 目标
修复昨晚 T25–T29 50 轨中遗留的少量验证失败与盘点缺口，让全部 50 轨达到 100% 干净可审计状态：
1. 诊断并修复 `t28_live_role_registry_539_dump`（原 35/37，1 fail 1 warn）与 `t29_kits_cities_names_history_pools_atlas`（原 8/10，2 fail）的失败原因（注意当前实机 `fm.exe` PID 为 `29412`，重跑实机验证确认真实逻辑与断言）。
2. 检查 `t28_qme_quick_match_engine_decomp` 报告与验证结果，补齐 `out/DONE.md`。
3. 检查 `t25_live_singletons_pools`，补跑只读验证生成 `out/verify_result.json`。
4. 升级 `<fm27game>\scripts\t30_unified_live_regression.py` 的状态推断逻辑（正确识别 `overall_ok`、`summary.result == 'PASS'` 等现有格式，消除误判与 `unknown`），重跑产出更新后的 `<fm27game>\reports\T25_T29_UNIFIED_REGRESSION_AUDIT.json`。
5. 清理 `<fm27game>\nul`、`<fm27game>\tracks\tracks\` 嵌套误写目录（先确认其内容已在正式目录）及 `scripts\_tmp_*.py` 临时调试文件。

## 必须产出的文件（写入 `<fm27game>\tracks\t30_logic_audit_and_fix\out\`）
1. `REPORT.md`
2. `audit_fix_summary.json`
3. `verify_t30_audit_live.py`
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
