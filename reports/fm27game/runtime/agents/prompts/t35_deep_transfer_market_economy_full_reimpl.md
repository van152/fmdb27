# Mega-Track T35-03: 转会市场博弈、合同谈判与 64 种合同条款全量 1:1 引擎复现

## 目标
将转会报价 AI（`0xDBB790`）、周薪上限/续约（`0x24136A0`/`0x2413CA0`）、经纪人性格与合同条款（`0xA159B0` 跳表 `0x04DDBF40` 全部 64 项）彻底打通并逐项补齐：
1. **彻底解码 `0x04DDBF40` 全部 64 项合同条款跳表**，还原每一种条款的触发条件、结算金额计算与 AI 估值折算权重（二次转会分成、出场费、进球奖金、降级解约、自动续约、买断/强制买断等）。
2. **还原多轮转会谈判与合同谈判状态机**：卖方要价锚定、还价步长、经纪人耐心（Patience）扣减与谈崩阈值、球员加盟意愿评分函数（俱乐部声望、薪资、欧战资格、国家适应度、语言、喜欢的球队/人员）。
3. 产出 **1:1 转会与合同谈判引擎 `out/reimpl_transfer_economy.py`**，在实机 PID `29412` 合同池与经纪人池上全量回测验证。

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
