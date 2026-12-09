# T36-07: 双足/逆足（Weak Foot）CA 精确消耗、位置重训（Retraining）与青少年身高体重发育公式

## 目标
1. 延续 `t25_ca_rca_engine`（`0x017590D0`），彻底拆解**左/右脚熟练度（1–20）**如何精确进入 RCA 权重求解器——量化逆足每提升 1 点消耗多少 CA（双足怪“吃 CA”的精确数学公式）。
2. 还原**训练新位置（Position Retraining）**的熟练度每日增长、停止训练后的遗忘衰减、受 `Versatility (0x190)` 与年龄的影响公式，以及多位置熟练度如何触发 CA 重算与属性反向挤压。
3. 还原 15–20 岁年轻球员身高（cm）/体重（kg）发育曲线公式。
4. 产出 `reimpl_weak_foot_retraining.py` 并在实机 32,881 名球员上全量验证。

## 环境与深水区长任务铁律（严禁浅层几分钟收尾！）
- 项目根目录：`<fm27game>`（参考总报告：`<fm27game>\reports\T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`）
- 目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（build `26797085`）、`GameAssembly.dll`、`simatch.fmf`
- 实机只读通道：`<fm27game>\scripts\t25_live_broker.py`（自动发现 `fm.exe`，严禁调试器/断点/写内存/全进程 dump）
- 静态分析工具：`<fm27game>\scripts\t25_re_toolkit.py`（定点反汇编，严禁全 `.text` 反汇编，严禁对 406MB DLL 写慢正则扫描！）
- **硬性深度标准**：
  1. 只做**纯游戏原始逻辑解析**（不做数据层文件格式，不做应用层 UI）。
  2. 必须追穿完整调用链（callee depth >= 3–5），提取全部跳转表枚举、`.rdata` 常数数组、浮点乘数、阈值与条件分支，每条公式标注精确 RVA。
  3. 必须写出 **1:1 可执行 Python 精确还原引擎**（写入本轨道专属绝对路径 `out/reimpl_*.py`，禁止写到根目录 `out/`！），并在实机或二进制表上做大规模回测验证，针对离群误差迭代修正。
  4. 必须将全部交付物写入本轨道专属绝对路径 `<fm27game>\tracks\t36_deep_weak_foot_ca_cost_and_retraining\out\`：`REPORT.md`、结构化数据 JSON、`reimpl_*.py`、`verify_*.py`、`verify_result.json`（含 `"all_pass": true/false`、`"checks"`、`"summary"`）和 `DONE.md`。
