# Mega-Track T35-04: 赛事规则、同分排名、报名配额、奖金分配与洲际资格引擎全解析

## 目标
深入 `GAME_RULE_GROUP_MANAGER`（`0x586B6B0`）与赛事管理单件，彻底解析赛事引擎的核心规则计算逻辑：
1. **联赛积分与同分排序链**：胜负关系、净胜球、进球数、附加赛的完整比较器实现。
2. **注册与上场配额校验**：本国青训（HGN）、本队青训（HGC）、外援/非欧名额、U21 免注册与工资帽校验逻辑。
3. **赛程编排与密集赛程冲突**：杯赛重赛/延期、国际比赛日避让与体能影响钩子。
4. **奖金、转播分成、降落伞条款与欧战资格传递**（含欧冠/欧联/欧协联额外名额与 UEFA 系数联动）。
5. 产出 `out/reimpl_competition_rules.py` 并在实机 PID `29412` 真实赛事对象上验证。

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
