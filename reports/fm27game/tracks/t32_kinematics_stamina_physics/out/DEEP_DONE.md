# T32-04 deep-dive checkpoint

已追加 `reimpl_kinematics_stamina.py`、属性键处理链分析和增强验证。当前 `verify_result.json` schema 正确，5/5 PASS（PE 身份、候选 RVA 文件字节、属性标签字符串、PID 29412 broker 只读字节匹配、未证公式标记）。

**深挖停止边界：未完成题目要求的物理模型逆向。** `0x35E12C0` 是可证实的属性键处理调用点，不是已确认的运动仿真循环；`0x02EF4700` 下游存在未解析的间接 callback/thunk，不能把它误当数学叶函数。尚未建立 position/velocity/ball/Condition 的比赛帧调用链、参数含义、表格或系数，也未做 ≥5000 样本误差回测。因此没有写出虚构的 90 分钟数值曲线；`simulate_90_minutes()` 明确拒绝运行，要求先有经证实模型。

后续如要真正完成：定位比赛帧状态对象与 update 调用链，解析间接回调目标，再用真实比赛只读多帧样本绑定速度/体能变化与环境变量；确认方程之后才能实现逐常数回归和精度指标。当前交付可复现以上静态事实与实机代码验证，但不能称为深度模型完成或 all-pass physics validation。
