# T36-09: 稳定度（Consistency）、大赛发挥（Important Matches）与抗压（Pressure）有效属性缩放引擎

## 目标
基于前序确认的 `Consistency (0x18B)`、`Important Matches (0x18E)`、`Personality (0x2F8)`：
1. 彻底反汇编比赛初始化阶段如何根据 **Consistency** 抽取本场表现波动系数（1–20 各自对应的正态/均匀波动幅度与受影响的精确属性子集——精神/技术/身体哪些受影响、哪些不受？）。
2. 彻底反汇编 **Important Matches** 与 **Pressure** 在决赛、德比、宿敌战、欧冠淘汰赛、保级生死战、魔鬼客场中的触发判定与有效属性缩放公式。
3. 产出 `reimpl_match_form_scaling.py` 并做 10,000 场蒙特卡洛分布验证。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_consistency_important_matches_pressure\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
