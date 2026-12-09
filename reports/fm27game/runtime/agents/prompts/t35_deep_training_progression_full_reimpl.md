# Mega-Track T35-02: 球员全生命周期成长与衰退 1:1 引擎复现（训练 + 比赛经验 + 大器晚成 + 衰老）

## 目标
把前序零散发现（训练 `0x01450290`、大器晚成 `0x037757A0`、衰退 `0x0166BF10`、每日恢复 `0x38667C0`、80,803 条 `PLAYER_PROGRESS_OBSERVATION`）彻底贯通并补全所有缺失环节：
1. 反汇编**比赛经验（Match XP）vs 训练经验（Training XP）**在不同年龄段（15–17、18–21、22–24、25–29、30+）的权重分配函数。
2. 反汇编**训练设施、教练星级、教练工作量、球员 Professionalism / Ambition / Determination / Injury** 对每日/每月属性浮点增长的精确乘数链。
3. 反汇编 **CA 封顶（PA Cap）与位置权重重分配**逻辑（当 CA 逼近 PA 时，训练新位置或某属性暴涨如何反向挤压其他属性）。
4. 写出完整的 **1:1 多赛季球员成长模拟器 `out/reimpl_full_progression_engine.py`**，并在实机 PID `29412` 全部 32,881 名球员与 80,803 条成长观测记录上做统计一致性验证。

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
