# Mega-Track T35-01: 3D 比赛引擎全量 AI 决策状态机（有球/无球跑位、压迫触发与攻防转换）

## 目标
彻底逆向 `game_plugin.dll` 比赛引擎逐帧（per-tick）AI 决策状态机：
1. **持球人决策树**：持球状态下在传球 / 射门 / 盘带 / 护球 / 解围 / 回传之间的完整效用评分与选择函数链。
2. **无球进攻跑位 AI**：前插（runs into channels）、接应三角、拉边/内切、反越位启动时机与 Off the Ball / Anticipation / Decisions 权重。
3. **无球防守与压迫 AI**：上抢触发距离、协防补位、盯人交接（marking handoff）、防线造越位与队形紧凑度维持公式。
4. **攻防转换（Transition）**：丢球瞬间反抢（Counter-Press）vs 回撤重组（Regroup）的判定窗口与持续秒数。
5. 产出 `out/reimpl_match_ai_fsm.py`（1:1 状态机与决策评分器）及完整校验。

## 环境与深度攻坚铁律（长任务标准，禁止浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机进程：`fm.exe` PID `29412`（`module_base = 0x7ff9bede0000`，仅限只读通道 `scripts\t25_live_broker.py --pid 29412`）
- 静态分析工具：`scripts\t25_re_toolkit.py`（严禁全 `.text` 反汇编，按函数/xref 定点深挖）
- **硬性深度标准**：
  1. 只做**游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、阈值与分支逻辑，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎（`out/reimpl_*.py`）**，并在实机 PID `29412` 全库/大样本（≥ 5,000 条）或蒙特卡洛回测中做高精度统计校验，针对离群误差至少迭代纠偏 2 轮。
  4. 必须产出详尽技术白皮书 `out/REPORT.md`、完整结构化数据 JSON、实机验证脚本 `out/verify_*.py`、统一格式 `out/verify_result.json`（含 `"all_pass"`、`"checks"`、`"summary"`）以及 `out/DONE.md`。
