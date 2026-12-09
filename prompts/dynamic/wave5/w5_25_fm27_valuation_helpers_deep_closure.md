# W5-25｜FM27 身价引擎 `0x166E970` 剩余 8 大子函数深度反汇编闭环（`0x16721F0` / `0x1686290` / `0x1686560` / `0x1687620` / `0x16881D0` / `0x1688520` / `0x16A4460` / `0x16AA690`）

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_25_fm27_valuation_helpers_deep_closure`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_25.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
承接 `W5-18`（已在 `wave5\w5_18_fm27_valuation_0x166e970_static_and_3snap_closure\` 完整拆解 `0x166E970` 主体与 142 个浮点阶段，并精准标出 8 个未拆完的内部辅助函数），请你把这 8 个子函数全部逐指令拆透，完成 FM27 身价引擎的**全静态代码闭环**：
1. **逐一反汇编并重实现以下 8 个子函数**（`bin\game_plugin.dll`，ImageBase `0x180000000`）：
   - `0x16721F0..0x1672F4E`（身价后段/区间或要价引擎）
   - `0x1686290..0x168655F`、`0x1686560..0x1686A4D`
   - `0x1687620..0x16880B9`、`0x16881D0..0x1688511`、`0x1688520..0x16889FA`
   - `0x16A4460..0x16A51A6`
   - `0x16AA690..0x16AA8C4`（重点查明特殊联赛 ID 门控 `0x1FBC1` / `0x59B` 对应的真实赛事/规则——如沙特/美职联/英超？）
2. **还原每个子函数的输入参数、读取字段偏移、查表/分段乘数与返回语义**，合并到 `reimpl_valuation_helpers.py`，并在 `captures\wave4_fm27\snap_t_d243`（13,360 球员）上检验引入这 8 个子函数后的残差改善（R² / MAE / MdAPE 对比 W5-18）。
3. **交付**：`reimpl_valuation_helpers.py`、`verify_w5_25.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁编造，每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
