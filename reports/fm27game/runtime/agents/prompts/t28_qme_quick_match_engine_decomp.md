# Track T28-05: FM27 快速比赛引擎（QME: Quick Match Engine / 非可玩联赛模拟与即时结算）原始逻辑逆向

你是 FM27 资深逆向工程师。前序 `t28_simatch_jsb_tables_full_extract` 发现 `simatch.fmf` 中存在专门驱动快速模拟的 **`qme_distribution_data.jsb`** 与 **`qme_stat_relevant_attribute_data.jsb`**，且已标定 `PLAY_FIXTURE_MANAGER` (`0x586B528`, `vt=0x4E0C5B0`) 与 `MATCH_COORDINATOR` (`0x586B690`, `vt=0x4E1D4E0`)。

本任务目标：**结合静态反汇编（`game_plugin.dll` Steam build 26797085）、磁盘 `simatch.fmf` 内 QME `.jsb` 参数表与实机只读内存（`fm.exe` PID 2436）**，完整挖出 FM27 **快速比赛引擎（QME）** 的真实模拟算法（这也是玩家最关心的“度假/即时比赛/后台联赛结果到底怎么算的——是不是纯看 CA/主客场/声望？”）：

## 核心任务清单
1. **解析 `qme_distribution_data.jsb` 与 `qme_stat_relevant_attribute_data.jsb`**：
   - 从 `simatch.fmf`（或前序解包资产）完整解析这两张 QME 表，导出进球/射门/助攻/红黄牌/评分分布参数，以及哪些球员属性驱动 QME 各项赛场统计！
2. **定位 `game_plugin.dll` 中的 QME / Quick Match / Instant Result 核心类与函数**：
   - 从 `rtti_all.txt` 检索 `QME`、`QUICK_MATCH`、`INSTANT_RESULT`、`SIMULATE_MATCH`、`PLAY_FIXTURE`、`BACKGROUND_MATCH` 相关类与 vtable。
   - 反汇编 `PLAY_FIXTURE_MANAGER` (`0x4E0C5B0`) 核心虚函数及 QME 消费函数（注意：**严禁对整个 .text 做全量反汇编**，只用 `t25_re_toolkit.py` 定点反汇编目标小函数！）。
   - 还原 QME 计算两队强弱比（球队平均 CA/声望/主客场优势/士气/体能/战术熟悉度）、进球数泊松/分布采样、进球者/助攻者分配概率的真实函数 RVA 与常量！
3. **实机只读验证脚本**：
   - 编写 `verify_qme_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `PLAY_FIXTURE_MANAGER`、`MATCH_COORDINATOR`、QME 关键常量与导出的 `.jsb` 分布表完整性，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、参数表、RVA、常量必须来自真实 `.jsb` 文件或真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_qme_quick_match_engine_decomp\out\`）
1. `REPORT.md`
2. `qme_engine_catalog.json`
3. `verify_qme_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
