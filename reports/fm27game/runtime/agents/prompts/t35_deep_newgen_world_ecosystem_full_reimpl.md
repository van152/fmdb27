# Mega-Track T35-05: 全球随机人（Newgen）生成生态全链路 1:1 引擎复现

## 目标
将国家青训评分（Youth Rating）、足球重要度（Game Importance）、俱乐部青训招募（Youth Recruitment）、青训指导（Junior Coaching）、青训设施（Youth Facilities）、青训主管（HoYD）性格/偏好阵型与前序已还原的 `0x31546D0` / `0x3156E40` + 560 `NEWGEN_TEMPLATE` 彻底串成一条完整数学链：
1. 反汇编国家级与俱乐部级 **PA 分布生成公式**（均值、方差、顶尖妖人 PA≥160 尾部分布与各国名额分配）。
2. 反汇编 **HoYD（Head of Youth Development）** 对新星性格、位置、身高体重与偏好脚的精确影响权重。
3. 反汇编 **CA 初始值与 54 项属性按 560 模板分配+微调**的完整 PRNG 管线。
4. 写出 **1:1 全球随机人生成模拟器 `out/reimpl_newgen_ecosystem.py`**，模拟生成 10,000 名随机人并与实机 PID `29412` 中 9,133 名 15–18 岁真实随机人的 PA/CA/属性/性格分布做 KS 检验与误差对比！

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
