# W5-18｜FM27 市场身价引擎 `0x166E970` 完整静态分支拆解 + 13,360 球员多快照实证拟合闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_18_fm27_valuation_0x166e970_static_and_3snap_closure`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_18.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
Wave 4 `W4-01` 已锁定真正写入 `ACTUAL_PLAYER+0x234` 的公共估价引擎 `0x166E970` 及声望报价子函数 `0x1685FB0`（21 档表 `@0x4E8A06C`，位置封顶 `120M/90M/60M/65M/60M`，哨兵 `300,000,000` 与 `-1`），但尚未完成 `0x166E970` 内部分支与实机 13,360 球员全量拟合。请你把这两头打通：
1. **逐块静态反汇编 `0x166E970` 与 `0x1685FB0`（`bin\game_plugin.dll`，ImageBase `0x180000000`）**：
   - 完整提取 `0x166E970` 的所有参数寄存器含义、读取的球员字段偏移（CA/PA/三声望/年龄/合同剩余年限/位置/联赛声望/伤病/状态）与全部浮点/整数乘数表；
   - 明确提取触发 `300,000,000` 与 `-1` 哨兵的精确分支条件。
2. **13,360+ 实机球员跨 8天/33天/46天身价变化实证验证**：
   - 使用 `captures\wave1\players_corpus_all.json`、`captures\wave2_dynamic\clean_snap_t0/t1/t30` 与 `captures\wave4_fm27\snap_t0/t_hook10/t_d243`（可复用 `W5-15` 发现的 `team_ptr@+0x130` 聚合代理声望）；
   - 建立精确重实现 `reimpl_valuation_0x166e970.py`，量化输出：
     - 正常身价区间的 **R²、MAE、中位绝对百分比误差（MdAPE）、分位数残差分布**；
     - 33天/46天内 `+0x234` 变化的方向一致率与步长分布（区分 CA 变动、跨岁、转会/续约触发的身价跳变）；
     - `300M`（945 人）与 `-1`（66 人）哨兵分类精确率与召回率。
3. **交付**：`reimpl_valuation_0x166e970.py`、`verify_w5_18.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁编造，无法动态证实的因子必须 fail-closed 标注，每条结论标 `[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
