# T36-03: 全部 64 种球员习惯动作（PPM）逐项引擎机制、互斥表与学习/遗忘公式

## 目标
基于前序确认的 `player+0x348`（u64 PPM bitmask，62/64 bit 活跃）：
1. 穷举并追踪**全部 64 个 PPM bit**在比赛引擎（传球/射门/盘带/跑位/防守/定位球/门将）中的精确 `bt`/`test` 消费站点 RVA、权重修改值与覆盖规则（例如“尝试用外脚背”“拉边”“前插”“远射”“避免用逆足”等逐一落盘）。
2. 提取游戏内置的 **PPM 互斥表（Mutex Matrix）** 与训练学习/移除 PPM 的成功率公式（年龄、Professionalsim、Adaptability、教练沟通影响）。
3. 产出 `reimpl_ppm_64_engine.py` 并在实机 32,881 名球员上核验 64-bit 分布与互斥零冲突。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_all_64_ppm_mechanics_and_conflicts\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
