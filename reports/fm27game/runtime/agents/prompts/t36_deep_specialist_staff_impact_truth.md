# T36-10: 定位球教练、数据分析师、技术总监、租借经理与足球总监（DoF）底层真实收益定案

## 目标
彻底核查 FM27 各类“专项职员”在 `game_plugin.dll` 里到底有没有真实数值加成，还是仅用于 UI 报告/委托自动化：
1. **定位球教练（Set Piece Coach）**：对角球/任意球攻防站位、熟练度与进球/失球概率的精确加成公式。
2. **绩效/招募分析师（Performance / Recruitment Analyst）**：对赛前情报、战术克制、球探报告准确度是否有底层数值乘数。
3. **租借经理（Loan Manager）、技术总监（Technical Director）、足球总监（DoF）**：在租借谈判、职员续约、青训/引援决策中的精确算法权重。
4. 产出 `reimpl_specialist_staff_impact.py` 并给出“真有效 vs 纯自动化/UI”确凿反汇编定案表。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_specialist_staff_impact_truth\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
