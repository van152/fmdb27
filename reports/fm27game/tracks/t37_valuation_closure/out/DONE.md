# T37-01 状态

- 交付：`REPORT.md`、`reimpl_valuation_closure.py`、`verify_valuation_closure.py`、`verify_result.json`。
- 已闭合：81 槽位置跳转表的已知目标；`0x1407F20` 字段迟滞 primitive（有符号 i32 / 回绕）。
- 未闭合：`0x1605D50` 完整估值函数与端到端字段数据流；CA/PA、年龄、合同、位置、声望/联赛、挂牌/售价支路语义；本轮新鲜 >=5000 样本回测及 <1% 指标。
- 旧实机结果仅作为来源明确的审计基线引用，不冒充本轮重新采样。
- 汇总：`all_pass=false`；局部 primitive 检查可通过，但主公式准确性目标未达成。
