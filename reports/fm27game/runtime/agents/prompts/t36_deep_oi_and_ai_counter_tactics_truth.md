# T36-02: 针对性设置（OI）精确乘数与“AI 适应玩家神阵”真相彻底定案

## 目标
1. **全部针对性设置（Opposition Instructions）**：反汇编紧逼（Trigger Press）、凶狠铲球（Tackling Hard/Easy）、贴身盯防（Tight Marking）、逼迫用逆足（Show Onto Foot）在比赛引擎里的精确浮点乘数、与对应 PI/TI 的叠加规则，以及负面代价（犯规/吃牌/拉扯防线空当）。
2. **“AI 适应玩家战术”真相**：彻底反汇编 AI 主帅赛前心态选择、阵型切换与临场变阵函数，验证 AI 究竟是“真的识别玩家战术克制”还是“仅仅根据球队声望/近期战绩/赔率调整赛前心态（摆大巴/防反）”。
3. 产出 `reimpl_oi_and_ai_tactical_counter.py` 与完整实证校验。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_oi_and_ai_counter_tactics_truth\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
