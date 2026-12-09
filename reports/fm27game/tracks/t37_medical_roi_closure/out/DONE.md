# T37-02 状态：未闭环

- 静态确认并实现了有限的医疗候选排序、staff 局部因子和伤病恢复日数分支算术。
- 新伤概率、复发、注射风险、设施恢复曲线及货币 ROI 未闭环；全引擎 API fail-closed。
- 只读 broker 已尝试，但当前环境中 PID 29412 不存在可访问的 game_plugin.dll；实机配对样本 0，MAE/最大误差/命中率不可计算。
- `verify_result.json` 如实为 `all_pass=false`。20,202 个辅助函数域测试不等同实机回测。

详见 `REPORT.md`。交付目录：`tracks/t37_medical_roi_closure/out/`。
