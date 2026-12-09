# T36-01: FM27“系统局/动量干预/绝杀/橡皮筋”与全引擎 PRNG 真相彻底定案

## 目标
用反汇编实锤终结社区争论 20 年的终极问题：
1. **动量（Momentum）双向因果追踪**：基于前序 `momentum_weightings_data.jsb` 与比赛引擎内存，追踪动量值计算后**究竟是否被比赛决策/失误/射门/体能/士气函数反向消费**；若消费，提取精确乘数与上限；若仅影响士气/展示，给出完整 xref 否定证明。
2. **比分/补时/德比/爆冷/连胜连败修正检查**：反汇编比赛引擎内是否存在领先降智、落后加成、85分钟+绝杀加成、杯赛 Giant Killing 修正或玩家 vs AI 不对称分支。
3. **全引擎 PRNG 架构**：梳理 `0x5851F42D4C957F2D` 等全部 PRNG 实例、种子来源与比赛可复现性机制。
4. 产出 `reimpl_momentum_rng_audit.py` 与完整证据报告。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_scripting_momentum_and_rng_truth\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
