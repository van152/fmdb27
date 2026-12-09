# T37-04 状态

已交付至 `tracks/t37_var_offside_closure/out/`：
- `REPORT.md`：T32 四项失败根因复核及本轮定点反汇编证据。
- `reimpl_var_offside_stoppage.py`：只还原已证实公式片段，不声称完整引擎。
- `verify_var_offside.py`：6000 合成输入回归工具。
- `verify_result.json`：fail-closed 结果，`all_pass=false`。

实机样本数为 0（已有快照未定位 active match/结果流），因此提示要求的 5000 样本实机回测未完成。合成用例指标：MAE 0、最大误差 0、命中率 100%，仅对实现公式的一致性测试有效。VAR 裁决、越位几何、点球概率、补时事件语义均未闭环，见报告。