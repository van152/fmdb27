# D2 第3轮交付状态

- 新增完整合成真值端到端测试：`test_fm27_experiment_solver.py`。
- RCA 14×54 权重误差 `0.0`；训练56输出系数最大误差 `1.251e-15`；估值 log1p 模型最大残差 `1.747e-10`，均低于 `1e-6`。
- 临时 O4/M8 SQLite fixture 常量指纹检索通过。仅验证接口；候选 RVA 未识别，未读写真实 atlas。
- 求解器和桥接器自测通过。
- 详细使用指南/完整测试报告：`REPORT.md`；机器可读结果：`synthetic_selftest_results.json`。
- 自测为合成数据，不构成 FM27 真机公式证据。D1 仍需输出带语义标签的 multi-diff JSON 后方可跑真实实验。
