# Mega-Track T35-06: 全引擎核心逻辑 AOB 特征码自动重定位器与跨系统调用总图

## 目标
为全部已逆向的核心游戏逻辑（覆盖 T25–T34 所有核心单件、活跃对象池、关键函数 RVA 与 `.rdata` 权重表）构建抗版本更新的逻辑定位基础设施：
1. 对全项目核心逻辑入口函数（≥ 80 个核心 RVA）与关键全局单件/池（≥ 50 个）提取唯一 **AOB 字节特征码 / RTTI vtable 链 / 字符串 xref 签名**。
2. 编写 **自动化全量重定位与逻辑回归引擎 `out/reimpl_aob_relocator.py`**，在不硬编码 RVA 的情况下从 `game_plugin.dll` 自动重定位全部核心地址，并与当前 build `26797085` 已知 RVA 做 100% 精确命中校验。
3. 梳理跨系统依赖调用总图（每日 Tick → 训练/体能/伤病/转会/财务/比赛/声望/随机人），写入 `out/REPORT.md` 与 `out/engine_logic_callgraph.json`。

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
